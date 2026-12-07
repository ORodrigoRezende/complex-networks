"""
Coloca as paradas de ônibus no grafo de São João del-Rei e liga cada linha pelas RUAS.

Entradas : paradas.csv, linhas_normalizadas.json, sao_joao_del_rei.graphml
           correcoes.csv (opcional): canonico,lat,lon  -> correções manuais (sempre vencem)
Saídas   : sjdr_com_paradas.graphml, relatorio_paradas.csv, geocache.csv

Como decide a posição de cada parada
  1. Manual (correcoes.csv): fixa.
  2. Geocodificador (Nominatim, ou Google com --google CHAVE): é só uma PISTA. Se a posição
     contradiz a rota da linha, é descartada.
  3. Rota da linha: para cada linha escolhe-se, entre as posições possíveis, o conjunto mais
     coerente (paradas vizinhas próximas; na mesma rua, distância ~ diferença de numeração).
  4. Sem número/sem geocodificador: centro da rua, ou vizinhança na linha (aproximado).

Uso:
  pip install networkx numpy geopy requests
  python paradas_no_grafo.py                       # Nominatim (grátis, ~7 min na 1ª vez)
  python paradas_no_grafo.py --google SUA_CHAVE    # Google Geocoding API (mais preciso)
  python paradas_no_grafo.py --offline             # só usa cache/correções/rota
"""
import ast, csv, json, os, sys, re, difflib, unicodedata, time
from collections import defaultdict
import networkx as nx, numpy as np
from paths import ENTRADA, PROCESSADOS, REVISAO, RESULTADOS

ARGS = sys.argv[1:]
OFFLINE = "--offline" in ARGS
SEM_NUM = "--sem-numero" in ARGS
SEM_ROTA = "--sem-rota" in ARGS
SEM_CENTRO_RUA = "--sem-centro-rua" in ARGS
SEM_VIZINHANCA = "--sem-vizinhanca" in ARGS
SEM_VIZINHANCA_UNICA = "--sem-vizinhanca-unica" in ARGS
GKEY = ARGS[ARGS.index("--google") + 1] if "--google" in ARGS else (None if "--nominatim" in ARGS else os.environ.get("GOOGLE_MAPS_KEY"))
GRAFO, SAIDA = ENTRADA / "sao_joao_del_rei.graphml", RESULTADOS / "sjdr_com_paradas.graphml"
LIMITE_RUA_M, LIMITE_ENCAIXE_M, LIMITE_SALTO_M, TOLERANCIA_GEO_M = 300, 150, 1500, 120
PESO = {"alta": 1.0, "media": 0.5, "baixa": 0.2}   # custo (por metro) de se afastar do ponto geocodificado

def norm(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9 ]", "", s).strip()

def le_csv(p):
    if not os.path.exists(p): return []
    with open(p, encoding="utf-8-sig", newline="") as f: return list(csv.DictReader(f))

def dist_m(lat, lon, arr):
    p1, p2 = np.radians(lat), np.radians(arr[:, 0])
    a = np.sin((p2 - p1) / 2) ** 2 + np.cos(p1) * np.cos(p2) * np.sin(np.radians(arr[:, 1] - lon) / 2) ** 2
    return 2 * 6371000 * np.arcsin(np.sqrt(a))

# ======================= dados =======================
paradas = {r["canonico"]: r for r in le_csv(PROCESSADOS / "paradas.csv")}
linhas = json.load(open(PROCESSADOS / "linhas_normalizadas.json", encoding="utf-8"))

# ---- linhas excluídas (distritos) e paradas descartadas ----
def le_lista(p):
    if not os.path.exists(p): return []
    return [l.strip() for l in open(p, encoding="utf-8-sig") if l.strip() and not l.lstrip().startswith("#")]
_excl = [e.upper() for e in le_lista(REVISAO / "linhas_excluir.txt")]
_removidas = [n for n in linhas if any(e in n.upper() for e in _excl)]
linhas = {n: sq for n, sq in linhas.items() if n not in _removidas}
_desc = set(le_lista(REVISAO / "paradas_descartadas.txt"))
linhas = {n: [p for p in sq if p not in _desc] for n, sq in linhas.items()}
_usadas = {p for sq in linhas.values() for p in sq}
_todas_paradas = set(paradas)
_orfas = [c for c in paradas if c not in _usadas and c not in _desc]
paradas = {c: r for c, r in paradas.items() if c in _usadas}
print(f"linhas: {len(linhas)} mantidas, {len(_removidas)} removidas {_removidas}")
print(f"paradas: {len(paradas)} mantidas | {len(_orfas)} só existiam nas linhas removidas | {len(_desc)} descartadas")

G = nx.read_graphml(GRAFO)
for n, d in G.nodes(data=True): d["x"], d["y"] = float(d["x"]), float(d["y"])
for u, v, d in G.edges(data=True): d["length"] = float(d.get("length", 0))
ids = list(G.nodes)
xy = np.array([[G.nodes[n]["y"], G.nodes[n]["x"]] for n in ids])
U = nx.Graph(); Dg = nx.DiGraph()
for u, v, d in G.edges(data=True):
    if not U.has_edge(u, v) or U[u][v]["length"] > d["length"]: U.add_edge(u, v, length=d["length"])
    if not Dg.has_edge(u, v) or Dg[u][v]["length"] > d["length"]: Dg.add_edge(u, v, length=d["length"])

def no_mais_proximo(lat, lon):
    d = dist_m(lat, lon, xy); j = int(d.argmin()); return ids[j], float(d[j])

ruas = defaultdict(list); ruas_arestas = defaultdict(list)
for u, v, d in G.edges(data=True):
    if d.get("name"):
        nomes = ast.literal_eval(d["name"]) if d["name"].startswith("[") else [d["name"]]
        for nome in nomes:
            k_nome = norm(nome)
            ruas_arestas[k_nome].append((u, v, d["length"]))
            for n in (u, v): ruas[k_nome].append((G.nodes[n]["y"], G.nodes[n]["x"]))
ruas = {k: np.array(v) for k, v in ruas.items()}
nos_da_rua = {k: sorted({n for u, v, _ in e for n in (u, v)}) for k, e in ruas_arestas.items()}
ALIASES_GRAFO = {
    "avenida vicente rosa": "rua vicente rosa",
    "rua joao wilsom": "rua joao wilson de souza",
    "avenida trinta e um de marco": "avenida 31 de marco",
}
def _sem_tipo(k): return re.sub(r"^(rua|avenida|travessa|rodovia|praca)\s+", "", k)
_ruas_sem_tipo = {}
for _k in ruas: _ruas_sem_tipo.setdefault(_sem_tipo(_k), _k)

def rua_da_parada(c):
    m = re.match(r"(.+?),\s*\d+[A-Za-z]?$", c)
    k = norm(m.group(1)) if m else None
    if k is None: return None
    k = ALIASES_GRAFO.get(k, k)
    if k in ruas: return k
    corpo = _sem_tipo(k)
    if len(corpo) >= 6:
        r = difflib.get_close_matches(corpo, list(_ruas_sem_tipo), 1, 0.85)
        if r: return _ruas_sem_tipo[r[0]]
    return None

def num_e_rua(c):
    m = re.match(r"(.+?),\s*(\d+)[A-Za-z]?$", c)
    return (rua_da_parada(c), int(m.group(2))) if m else (None, None)
info = {c: num_e_rua(c) for c, p in paradas.items() if p["tipo"] == "endereco"}

res = {}   # posição final: canonico -> dict(lat, lon, fonte, motivo)
def set_res(c, lat, lon, fonte, motivo=""): res[c] = dict(lat=lat, lon=lon, fonte=fonte, motivo=motivo)

# ======================= 1. manual =======================
box = (xy[:, 0].min() - .02, xy[:, 0].max() + .02, xy[:, 1].min() - .02, xy[:, 1].max() + .02)

def le_csv_flex(p):
    """Lê CSV com vírgula, ponto-e-vírgula (Excel/LibreOffice em português) ou tab."""
    if not os.path.exists(p): return []
    linhas_ = open(p, encoding="utf-8-sig").read().splitlines()
    if not linhas_: return []
    h = linhas_[0]; delim = ";" if h.count(";") > h.count(",") else ("\t" if "\t" in h else ",")
    return list(csv.DictReader(linhas_, delimiter=delim))

def parse_coord(r):
    """Aceita a coluna 'coordenada' (como o Google Maps copia: -21.13, -44.26) ou colunas lat e lon."""
    v = (r.get("coordenada") or "").strip()
    if v:
        nums = re.findall(r"-?\d+\.\d+", v) if "." in v else re.findall(r"-?\d+,\d+", v)
        if len(nums) >= 2: return float(nums[0].replace(",", ".")), float(nums[1].replace(",", "."))
    la, lo = (r.get("lat") or "").strip(), (r.get("lon") or "").strip()
    if la and lo: return float(la.replace(",", ".")), float(lo.replace(",", "."))
    return None

manual = set(); ignoradas = []
for r in le_csv_flex(REVISAO / "correcoes.csv"):
    nome = (r.get("canonico") or "").strip()
    if not nome: continue
    try: pos = parse_coord(r)
    except ValueError: ignoradas.append((nome, "coordenada ilegível")); continue
    if pos is None: continue                                   # linha ainda não preenchida
    if nome not in paradas:
        ignoradas.append((nome, "só aparece em linhas removidas/descartada (ignorada)" if nome in _todas_paradas else "nome não existe em paradas.csv (confira a grafia)")); continue
    if not (box[0] < pos[0] < box[1] and box[2] < pos[1] < box[3]):
        ignoradas.append((nome, "coordenada fora de São João del-Rei (lat/lon trocados?)")); continue
    set_res(nome, pos[0], pos[1], "manual"); manual.add(nome)
print(f"correções manuais usadas: {len(manual)}")
for nome, motivo in ignoradas: print(f"  IGNORADA em correcoes.csv: {nome} -> {motivo}")

# ======================= 2. geocodificar (só uma pista) =======================
box = (xy[:, 0].min() - .02, xy[:, 0].max() + .02, xy[:, 1].min() - .02, xy[:, 1].max() + .02)
SERVICO = "google" if GKEY else "nominatim"
cache = {r["canonico"]: r for r in le_csv(PROCESSADOS / "geocache.csv") if "canonico" in r and "precisao" in r
         and (OFFLINE or r.get("servico") == SERVICO)}   # não mistura resultados do Nominatim com os do Google
cache_norm = {norm(k): v for k, v in cache.items()}

def geocode_google(q):
    import requests
    r = requests.get("https://maps.googleapis.com/maps/api/geocode/json", timeout=20, params={
        "address": q, "key": GKEY, "region": "br", "components": "country:BR|administrative_area:MG",
        "bounds": f"{box[0]},{box[2]}|{box[1]},{box[3]}"}).json()
    if r["status"] == "ZERO_RESULTS": return None
    if r["status"] != "OK": raise RuntimeError(f"Google: {r['status']} {r.get('error_message', '')}")
    g = r["results"][0]; loc = g["geometry"]["location"]
    boa = g["geometry"]["location_type"] in ("ROOFTOP", "RANGE_INTERPOLATED") and not g.get("partial_match")
    return loc["lat"], loc["lng"], "alta" if boa else "baixa"

geocode_nom = None
if not OFFLINE and not GKEY:
    from geopy.geocoders import Nominatim
    from geopy.extra.rate_limiter import RateLimiter
    geocode_nom = RateLimiter(Nominatim(user_agent="grafo-onibus-sjdr").geocode, min_delay_seconds=1.1)

def salva_cache():
    if OFFLINE: return
    with open(PROCESSADOS / "geocache.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, ["canonico", "lat", "lon", "precisao", "servico"]); w.writeheader(); w.writerows(cache.values())

def consulta(q):
    if GKEY: time.sleep(0.05); return geocode_google(q), "google"
    sem_num = re.sub(r",\s*\d+[A-Za-z]?,", ",", q, 1)
    for qq in (q, sem_num):
        loc = geocode_nom(qq)
        if loc: return (loc.latitude, loc.longitude, "media" if qq == q else "baixa"), "nominatim"
    return None, "nominatim"

geo = {}          # canonico -> (lat, lon, precisao, servico)   — pista, não verdade
rejeitado = {}
try:
    for c, p in paradas.items():
        if c in manual: continue
        if c not in cache and not OFFLINE and p["consulta_geocoder"]:
            r, serv = consulta(p["consulta_geocoder"])
            if len(cache) % 25 == 0: print(f"  geocodificando... {len(cache)} consultas feitas", flush=True)
            cache[c] = dict(canonico=c, lat=r[0] if r else "", lon=r[1] if r else "", precisao=r[2] if r else "", servico=serv)
        item_cache = cache.get(c) or cache_norm.get(norm(c))
        if item_cache is not None and item_cache["lat"] != "":
            lat, lon, prec = float(item_cache["lat"]), float(item_cache["lon"]), item_cache["precisao"]
            if not (box[0] < lat < box[1] and box[2] < lon < box[3]): rejeitado[c] = "geocodificador devolveu ponto fora da cidade"; continue
            k = info.get(c, (None,))[0]
            if k is not None and prec != "alta" and dist_m(lat, lon, ruas[k]).min() > LIMITE_RUA_M: rejeitado[c] = f"geocodificador devolveu ponto a >{LIMITE_RUA_M} m da rua"; continue
            geo[c] = (lat, lon, prec, item_cache["servico"])
except RuntimeError as e:
    salva_cache()
    sys.exit(f"\nParou: {e}\nO que já foi consultado ficou salvo em geocache.csv; corrija o problema e rode de novo.")
except Exception as e:
    salva_cache()
    sys.exit(f"\nParou por erro de conexão/consulta: {e}\nO que já foi consultado ficou salvo em geocache.csv; rode de novo.")
finally:
    salva_cache()

# ======================= 3. escolhe a posição de cada parada pela rota (Viterbi) =======================
_dij = {}
def dists_de(n):
    if n not in _dij: _dij[n] = nx.single_source_dijkstra_path_length(U, n, cutoff=4000, weight="length")
    return _dij[n]

def candidatos(c, geo_ativo):
    """(nós candidatos, custo de escolher cada um) para a parada c."""
    if SEM_ROTA:
        return [], np.zeros(0)
    if c in res and res[c]["fonte"] == "manual":
        return [no_mais_proximo(res[c]["lat"], res[c]["lon"])[0]], np.zeros(1)
    k = info.get(c, (None, None))[0] if not SEM_NUM else None
    if c in geo_ativo:
        lat, lon, prec, _ = geo_ativo[c]
        d = dist_m(lat, lon, xy); perto = [ids[j] for j in np.argsort(d)[:60] if d[j] < 400]
        extra_rua = nos_da_rua[k] if (k and (not perto or prec != "alta" or dist_m(lat, lon, ruas[k]).min() <= 1000)) else []
        nos = list(dict.fromkeys(perto + extra_rua))
        dd = np.array([dist_m(lat, lon, np.array([[G.nodes[n]["y"], G.nodes[n]["x"]]]))[0] for n in nos])
        return nos, PESO.get(prec, .5) * np.minimum(dd, 2000)
    if k: return nos_da_rua[k], np.zeros(len(nos_da_rua[k]))
    return [], np.zeros(0)

INF = 1e5
def custo_transicao(D, g, mesma, dn):
    Dm = np.where(np.isnan(D), INF, D)
    if mesma and g == 1: return 200 * np.abs(np.log((Dm + 60) / (dn + 60)))   # mesma rua: distância ~ nº
    de = Dm / g
    return 0.3 * de + np.maximum(0, de - 600)

def resolver_por_rota(geo_ativo):
    votos = defaultdict(lambda: defaultdict(int))
    cand_cache = {}
    for nome, seq in linhas.items():
        itens = []
        for i, c in enumerate(seq):
            if c not in cand_cache: cand_cache[c] = candidatos(c, geo_ativo)
            if len(cand_cache[c][0]): itens.append((i, c, *cand_cache[c]))
        if len(itens) < 2: continue
        custo = itens[0][3].copy(); volta = []
        for (i0, c0, k0, e0), (i1, c1, k1, e1) in zip(itens, itens[1:]):
            D = np.array([[dists_de(a_).get(b_, np.nan) for b_ in k1] for a_ in k0])
            r0, r1 = info.get(c0, (None, None)), info.get(c1, (None, None))
            mesma = r0[0] is not None and r0[0] == r1[0] and r0[1] and r1[1]
            tot = custo[:, None] + custo_transicao(D, i1 - i0, mesma, abs(r0[1] - r1[1]) if mesma else 0) + e1[None, :]
            volta.append(tot.argmin(axis=0)); custo = tot.min(axis=0)
        j = int(custo.argmin()); escolha = [j]
        for v in reversed(volta): j = int(v[j]); escolha.append(j)
        escolha.reverse()
        for (i, c, ks, _), j in zip(itens, escolha): votos[c][ks[j]] += 1
    return votos

def preencher_posicoes(geo_ativo):
    for c in list(res):
        if res[c]["fonte"] != "manual": del res[c]
    votos = resolver_por_rota(geo_ativo)
    for c in paradas:
        if c in res: continue
        if c in votos:
            ordem = sorted(votos[c].items(), key=lambda x: -x[1]); n = ordem[0][0]
            lat_n, lon_n = G.nodes[n]["y"], G.nodes[n]["x"]
            disc = len(ordem) > 1 and dist_m(lat_n, lon_n, np.array([[G.nodes[ordem[1][0]]["y"], G.nodes[ordem[1][0]]["x"]]]))[0] > 300
            if c in geo_ativo:
                lat, lon, prec, serv = geo_ativo[c]
                dg = dist_m(lat, lon, np.array([[lat_n, lon_n]]))[0]
                tol = 400 if prec == "alta" else TOLERANCIA_GEO_M
                if dg <= tol: set_res(c, lat, lon, serv, "" if prec != "baixa" else "geocodificador pouco preciso")
                else: set_res(c, lat_n, lon_n, "rota_e_numero", f"geocodificação descartada: a {dg:.0f} m da posição coerente com a rota")
            else:
                set_res(c, lat_n, lon_n, "rota_e_numero", "linhas discordam sobre a posição" if disc else "")
        elif c in geo_ativo:
            lat, lon, prec, serv = geo_ativo[c]; set_res(c, lat, lon, serv, "geocodificador pouco preciso" if prec == "baixa" else "")

def vizinhos_resolvidos(c, firmes):
    out = []
    for seq in linhas.values():
        for i, s in enumerate(seq):
            if s != c: continue
            ok = lambda j: seq[j] in res and (not firmes or res[seq[j]]["fonte"] not in ("vizinhanca", "vizinhanca_unica"))
            ant = next((j for j in range(i - 1, -1, -1) if ok(j)), None)
            nxt = next((j for j in range(i + 1, len(seq)) if ok(j)), None)
            out.append((seq, i, ant, nxt))
    return out

def posicao_entre(seq, i, ant, nxt):
    a, _ = no_mais_proximo(res[seq[ant]]["lat"], res[seq[ant]]["lon"]); b, _ = no_mais_proximo(res[seq[nxt]]["lat"], res[seq[nxt]]["lon"])
    caminho = nx.shortest_path(U, a, b, weight="length")
    acum = np.cumsum([0] + [U[x][y]["length"] for x, y in zip(caminho, caminho[1:])])
    n = caminho[int(np.abs(acum - acum[-1] * (i - ant) / (nxt - ant)).argmin())]
    return G.nodes[n]["y"], G.nodes[n]["x"]

def preencher_restantes():
    for c, p in paradas.items():                                   # centro da rua
        if SEM_CENTRO_RUA or c in res or p["tipo"] != "endereco": continue
        k = rua_da_parada(c)
        if k is not None: pts = ruas[k]; set_res(c, pts[:, 0].mean(), pts[:, 1].mean(), "centro_da_rua")
    for firmes in (() if SEM_VIZINHANCA else (True, False)):         # vizinhança: entre anterior e próxima
        mudou = True
        while mudou:
            mudou = False
            for c in paradas:
                if c in res: continue
                cs = []
                for seq, i, ant, nxt in vizinhos_resolvidos(c, firmes):
                    if ant is not None and nxt is not None and seq[ant] != seq[nxt]:
                        try: cs.append(posicao_entre(seq, i, ant, nxt))
                        except nx.NetworkXNoPath: pass
                if cs:
                    incons = len(cs) > 1 and max(dist_m(cs[0][0], cs[0][1], np.array(cs))) > 300
                    set_res(c, cs[0][0], cs[0][1], "vizinhanca", "linhas discordam sobre a posição" if incons else ""); mudou = True
    for c in (() if SEM_VIZINHANCA_UNICA else paradas):             # início/fim de linha: só um vizinho
        if c in res: continue
        for seq, i, ant, nxt in vizinhos_resolvidos(c, False):
            j = ant if ant is not None else nxt
            if j is not None:
                set_res(c, res[seq[j]]["lat"], res[seq[j]]["lon"], "vizinhanca_unica", "só um vizinho resolvido (início/fim de linha)"); break

def detectar_saltos_descartaveis():
    descartar = set()
    for seq in linhas.values():
        for i in range(1, len(seq) - 1):
            a, b, c3 = seq[i - 1], seq[i], seq[i + 1]
            if a == b or b == c3 or a == c3 or not all(x in res for x in (a, b, c3)): continue
            if res[b]["fonte"] == "manual" or (b in geo and geo[b][2] == "alta"): continue
            da = dist_m(res[b]["lat"], res[b]["lon"], np.array([[res[a]["lat"], res[a]["lon"]]]))[0]
            dc = dist_m(res[b]["lat"], res[b]["lon"], np.array([[res[c3]["lat"], res[c3]["lon"]]]))[0]
            dac = dist_m(res[a]["lat"], res[a]["lon"], np.array([[res[c3]["lat"], res[c3]["lon"]]]))[0]
            if da > 1000 and dc > 1000 and (da + dc) > 1.8 * max(dac, 400):
                descartar.add(b)
    return descartar

preencher_posicoes(geo)
preencher_restantes()
outliers_geo = [b for b in detectar_saltos_descartaveis() if b in geo]
if outliers_geo:
    for b in outliers_geo:
        geo.pop(b, None)
        rejeitado[b] = "geocodificação descartada: salto inconsistente com a rota"
    preencher_posicoes(geo)
    preencher_restantes()
if not SEM_VIZINHANCA:
    outliers_pos = detectar_saltos_descartaveis()
    if outliers_pos:
        for b in outliers_pos:
            res.pop(b, None)
            rejeitado.setdefault(b, "posição inicial descartada: salto inconsistente com a rota")
        preencher_restantes()

# ======================= checagens =======================
alerta = defaultdict(list)
for c, r in res.items():
    if r["motivo"]: alerta[c].append(r["motivo"])
    if r["fonte"] in ("vizinhanca", "vizinhanca_unica", "centro_da_rua", "rota_e_numero"): alerta[c].append(f"posição aproximada ({r['fonte']})")
for c, m in rejeitado.items(): alerta[c].append(m)
for seq in linhas.values():
    for i in range(1, len(seq) - 1):
        a, b, c3 = seq[i - 1], seq[i], seq[i + 1]
        if all(x in res for x in (a, b, c3)):
            da = dist_m(res[b]["lat"], res[b]["lon"], np.array([[res[a]["lat"], res[a]["lon"]]]))[0]
            dc = dist_m(res[b]["lat"], res[b]["lon"], np.array([[res[c3]["lat"], res[c3]["lon"]]]))[0]
            if da > LIMITE_SALTO_M and dc > LIMITE_SALTO_M and not any("salto" in x for x in alerta[b]):
                alerta[b].append(f"salto: a {da:.0f} m e {dc:.0f} m dos vizinhos na linha (posição errada?)")

# ======================= grafo: nós das paradas + linhas seguindo as ruas =======================
def candidatos_no_rua(lat, lon):
    d = dist_m(lat, lon, xy); dmin = float(d.min())
    lim = min(dmin + 25.0, max(dmin + 5.0, 55.0))
    js = [int(j) for j in np.argsort(d)[:8] if d[j] <= lim]
    return [(ids[j], float(d[j])) for j in js]

_dij_dir = {}
def dist_dir(u, v):
    if u not in _dij_dir: _dij_dir[u] = nx.single_source_dijkstra_path_length(Dg, u, cutoff=6000, weight="length")
    return _dij_dir[u].get(v, 1e6)

_cands_rua = {c: candidatos_no_rua(r["lat"], r["lon"]) for c, r in res.items()}
_votos_rua = defaultdict(lambda: defaultdict(int))
for _seq in linhas.values():
    _sq = [p for p in _seq if p in res]
    if len(_sq) < 2: continue
    _cs = [_cands_rua[c] for c in _sq]
    _cost = [2.0 * d for _, d in _cs[0]]; _back = []
    for _prev, _cur in zip(_cs, _cs[1:]):
        _nc, _bk = [], []
        for _nb, _db in _cur:
            _bc, _bi = 1e12, 0
            for _i, (_na, _) in enumerate(_prev):
                _tot = _cost[_i] + dist_dir(_na, _nb) + 2.0 * _db
                if _tot < _bc: _bc, _bi = _tot, _i
            _nc.append(_bc); _bk.append(_bi)
        _cost = _nc; _back.append(_bk)
    _idx = int(np.argmin(_cost)); _ch = [_idx]
    for _bk in reversed(_back): _idx = _bk[_idx]; _ch.append(_idx)
    _ch.reverse()
    for _c, _cand, _j in zip(_sq, _cs, _ch):
        _votos_rua[_c][_cand[_j][0]] += 1

nid = {}
for i, (c, r) in enumerate(sorted(res.items())):
    if c in _votos_rua:
        j = max(_votos_rua[c].items(), key=lambda x: x[1])[0]
        d = next(dd for nn, dd in _cands_rua[c] if nn == j)
    else:
        j, d = _cands_rua[c][0]
    if d > LIMITE_ENCAIXE_M: alerta[c].append(f"encaixe longe da rua ({d:.0f} m)")
    r["no_rua"], r["dist_encaixe"] = j, d
    n = f"parada_{i}"; nid[c] = n
    G.add_node(n, y=r["lat"], x=r["lon"], nome=c, tipo="parada", fonte=r["fonte"], dist_encaixe=d)
    G.add_edge(n, j, length=d, tipo="acesso"); G.add_edge(j, n, length=d, tipo="acesso")

sem_caminho = mao_unica = 0
for nome, seq in linhas.items():
    for a, b in zip(seq, seq[1:]):
        if a not in nid or b not in nid or a == b: continue
        na, nb = res[a]["no_rua"], res[b]["no_rua"]; respeita = "1"
        try: caminho = nx.shortest_path(Dg, na, nb, weight="length")
        except nx.NetworkXNoPath:
            respeita = "0"; mao_unica += 1
            try: caminho = nx.shortest_path(U, na, nb, weight="length")
            except nx.NetworkXNoPath: caminho = []; sem_caminho += 1; alerta[a].append(f"sem caminho no grafo até {b}")
        comp = sum((Dg if respeita == "1" else U)[x][y]["length"] for x, y in zip(caminho, caminho[1:])) if caminho else 0.0
        G.add_edge(nid[a], nid[b], tipo="linha", linha=nome, length=comp + res[a]["dist_encaixe"] + res[b]["dist_encaixe"],
                   caminho=" ".join(caminho), mao_unica_respeitada=respeita)
nx.write_graphml(G, SAIDA)

# ======================= relatório =======================
def status(c):
    if c not in res: return "FALHOU"
    if res[c]["fonte"] == "manual": return "ok"
    return "REVISAR" if alerta.get(c) else "ok"
with open(RESULTADOS / "relatorio_paradas.csv", "w", newline="", encoding="utf-8-sig") as f:
    w = csv.writer(f); w.writerow(["status", "parada", "tipo", "fonte", "lat", "lon", "problemas"])
    ordem = {"FALHOU": 0, "REVISAR": 1, "ok": 2}
    for c in sorted(paradas, key=lambda c: (ordem[status(c)], c)):
        r = res.get(c, {}); pr = list(alerta.get(c, []))
        if c not in res: pr = ["nenhuma fonte achou coordenada"] + pr
        w.writerow([status(c), c, paradas[c]["tipo"], r.get("fonte", ""), r.get("lat", ""), r.get("lon", ""), " | ".join(dict.fromkeys(pr))])

cont, fontes = defaultdict(int), defaultdict(int)
for c in paradas: cont[status(c)] += 1
for r in res.values(): fontes[r["fonte"]] += 1
print(f"{len(paradas)} paradas | ok: {cont['ok']} | REVISAR: {cont['REVISAR']} | FALHOU: {cont['FALHOU']}")
print("por fonte:", dict(fontes))
pares = [dist_m(res[a]["lat"], res[a]["lon"], np.array([[res[b]["lat"], res[b]["lon"]]]))[0]
         for seq in linhas.values() for a, b in zip(seq, seq[1:]) if a in res and b in res and a != b]
print(f"distância entre paradas consecutivas: mediana {np.median(pares):.0f} m | >800 m em {100 * np.mean(np.array(pares) > 800):.0f}% dos pares")
print(f"grafo salvo em {SAIDA}: {G.number_of_nodes()} nós, {G.number_of_edges()} arestas | trechos que precisaram ignorar mão única: {mao_unica} | sem caminho: {sem_caminho}")
print("detalhes em relatorio_paradas.csv (comece pelos FALHOU e REVISAR)")
