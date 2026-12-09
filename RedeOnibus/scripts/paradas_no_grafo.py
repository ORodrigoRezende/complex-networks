"""Posiciona as paradas de ônibus no grafo viário e liga cada linha pelas ruas.

Entradas:
    dados/processados/paradas.csv e linhas_normalizadas.json (do normaliza.py)
    grafo viário (../dados/sao_joao_del_rei.graphml)
    dados/revisao/correcoes.csv           coordenadas manuais, sempre vencem
    dados/revisao/linhas_excluir.txt      linhas que ficam de fora (distritos)
    dados/revisao/paradas_descartadas.txt

Saídas:
    resultados/sjdr_com_paradas.graphml   grafo viário + nós das paradas
    resultados/relatorio_paradas.csv      posição e problemas de cada parada
    dados/processados/geocache.csv        cache das consultas ao geocodificador

Como a posição de cada parada é decidida:
    1. correção manual (correcoes.csv);
    2. geocodificador (Google com chave, ou Nominatim). O resultado é tratado
       só como pista: se contradiz a rota da linha, é descartado;
    3. coerência da rota: para cada linha escolhe-se, entre os nós candidatos
       de cada parada, a sequência mais coerente (Viterbi). Paradas vizinhas
       devem estar próximas e, na mesma rua, a distância deve acompanhar a
       diferença de numeração;
    4. sem nenhuma pista: centro da rua ou interpolação entre as paradas
       vizinhas na linha.

Normalmente é chamado pelo unir_grafos.py, mas pode rodar sozinho:
    python3 paradas_no_grafo.py                  # Google se houver GOOGLE_MAPS_KEY, senão Nominatim
    python3 paradas_no_grafo.py --google CHAVE
    python3 paradas_no_grafo.py --nominatim
    python3 paradas_no_grafo.py --offline        # só cache, correções e rota
"""

import argparse
import ast
import csv
import difflib
import json
import os
import re
import sys
import time
import unicodedata
from collections import defaultdict

import networkx as nx
import numpy as np

from paths import GRAFO_VIARIO, PROCESSADOS, RESULTADOS, REVISAO


ARQUIVO_SAIDA = RESULTADOS / "sjdr_com_paradas.graphml"
ARQUIVO_CACHE = PROCESSADOS / "geocache.csv"

LIMITE_RUA_M = 300        # pista do geocodificador mais longe que isso da rua é rejeitada
LIMITE_ENCAIXE_M = 150    # parada mais longe que isso do nó da rua gera alerta
LIMITE_SALTO_M = 1500     # distância aos dois vizinhos que indica posição errada
TOLERANCIA_GEO_M = 120    # quanto a pista pode se afastar da posição escolhida pela rota

# Custo por metro de se afastar do ponto geocodificado, conforme a precisão
PESO_PRECISAO = {"alta": 1.0, "media": 0.5, "baixa": 0.2}

# Nomes de rua do itinerário que não batem com o OSM
ALIASES_GRAFO = {
    "avenida vicente rosa": "rua vicente rosa",
    "rua joao wilsom": "rua joao wilson de souza",
    "avenida trinta e um de marco": "avenida 31 de marco",
}

INF = 1e5
FONTES_VIZINHANCA = ("vizinhanca", "vizinhanca_unica")
FONTES_APROXIMADAS = ("vizinhanca", "vizinhanca_unica", "centro_da_rua", "rota_e_numero")


# ---------------------------------------------------------------------------
# utilidades
# ---------------------------------------------------------------------------

def normalizar(texto):
    texto = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9 ]", "", texto).strip()


def sem_tipo(k):
    return re.sub(r"^(rua|avenida|travessa|rodovia|praca)\s+", "", k)


def distancias_m(lat, lon, pontos):
    """Distância (haversine, em metros) de (lat, lon) até cada linha [lat, lon] de `pontos`."""
    p1, p2 = np.radians(lat), np.radians(pontos[:, 0])
    a = (np.sin((p2 - p1) / 2) ** 2
         + np.cos(p1) * np.cos(p2) * np.sin(np.radians(pontos[:, 1] - lon) / 2) ** 2)
    return 2 * 6371000 * np.arcsin(np.sqrt(a))


def distancia_m(lat1, lon1, lat2, lon2):
    return distancias_m(lat1, lon1, np.array([[lat2, lon2]]))[0]


def ler_csv(caminho):
    if not os.path.exists(caminho):
        return []
    with open(caminho, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def ler_csv_flexivel(caminho):
    """Lê CSV separado por vírgula, ponto e vírgula (Excel/LibreOffice em pt-BR) ou tab."""
    if not os.path.exists(caminho):
        return []
    with open(caminho, encoding="utf-8-sig") as f:
        linhas = f.read().splitlines()
    if not linhas:
        return []
    cabecalho = linhas[0]
    if cabecalho.count(";") > cabecalho.count(","):
        delimitador = ";"
    elif "\t" in cabecalho:
        delimitador = "\t"
    else:
        delimitador = ","
    return list(csv.DictReader(linhas, delimiter=delimitador))


def ler_lista(caminho):
    """Lê um .txt com um item por linha, ignorando linhas vazias e comentários (#)."""
    if not os.path.exists(caminho):
        return []
    with open(caminho, encoding="utf-8-sig") as f:
        return [l.strip() for l in f if l.strip() and not l.lstrip().startswith("#")]


def ler_coordenada(registro):
    """Aceita a coluna 'coordenada' (do jeito que o Google Maps copia: -21.13, -44.26)
    ou as colunas lat e lon."""
    valor = (registro.get("coordenada") or "").strip()
    if valor:
        if "." in valor:
            numeros = re.findall(r"-?\d+\.\d+", valor)
        else:
            numeros = re.findall(r"-?\d+,\d+", valor)
        if len(numeros) >= 2:
            return float(numeros[0].replace(",", ".")), float(numeros[1].replace(",", "."))
    lat = (registro.get("lat") or "").strip()
    lon = (registro.get("lon") or "").strip()
    if lat and lon:
        return float(lat.replace(",", ".")), float(lon.replace(",", "."))
    return None


def argumentos():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--google", metavar="CHAVE", help="usa a Google Geocoding API com esta chave")
    p.add_argument("--nominatim", action="store_true", help="força o Nominatim mesmo com GOOGLE_MAPS_KEY")
    p.add_argument("--offline", action="store_true", help="não consulta nenhum geocodificador")
    p.add_argument("--sem-numero", action="store_true", help="ignora o número do endereço")
    p.add_argument("--sem-rota", action="store_true", help="não usa a coerência da linha")
    p.add_argument("--sem-centro-rua", action="store_true", help="não usa o centro da rua como posição")
    p.add_argument("--sem-vizinhanca", action="store_true", help="não interpola entre paradas vizinhas")
    p.add_argument("--sem-vizinhanca-unica", action="store_true",
                   help="não copia a posição do único vizinho (início/fim de linha)")
    args = p.parse_args()
    if args.google is None and not args.nominatim:
        args.google = os.environ.get("GOOGLE_MAPS_KEY")
    return args


# ---------------------------------------------------------------------------
# malha viária
# ---------------------------------------------------------------------------

class MalhaViaria:
    """Grafo viário com os índices usados para posicionar as paradas."""

    def __init__(self, caminho):
        self.G = nx.read_graphml(caminho)
        for _, d in self.G.nodes(data=True):
            d["x"], d["y"] = float(d["x"]), float(d["y"])
        for _, _, d in self.G.edges(data=True):
            d["length"] = float(d.get("length", 0))

        self.ids = list(self.G.nodes)
        self.latlon = np.array([[self.G.nodes[n]["y"], self.G.nodes[n]["x"]] for n in self.ids])

        # U ignora o sentido das vias (usado para estimar posições);
        # Dg respeita mão única (usado para ligar as paradas de cada linha)
        self.U = nx.Graph()
        self.Dg = nx.DiGraph()
        for u, v, d in self.G.edges(data=True):
            if not self.U.has_edge(u, v) or self.U[u][v]["length"] > d["length"]:
                self.U.add_edge(u, v, length=d["length"])
            if not self.Dg.has_edge(u, v) or self.Dg[u][v]["length"] > d["length"]:
                self.Dg.add_edge(u, v, length=d["length"])

        # nome normalizado da rua -> coordenadas dos nós e lista de nós
        pontos_rua = defaultdict(list)
        arestas_rua = defaultdict(list)
        for u, v, d in self.G.edges(data=True):
            if not d.get("name"):
                continue
            nomes = ast.literal_eval(d["name"]) if d["name"].startswith("[") else [d["name"]]
            for nome in nomes:
                k = normalizar(nome)
                arestas_rua[k].append((u, v))
                for n in (u, v):
                    pontos_rua[k].append((self.G.nodes[n]["y"], self.G.nodes[n]["x"]))
        self.ruas = {k: np.array(v) for k, v in pontos_rua.items()}
        self.nos_da_rua = {k: sorted({n for u, v in e for n in (u, v)}) for k, e in arestas_rua.items()}
        self.ruas_sem_tipo = {}
        for k in self.ruas:
            self.ruas_sem_tipo.setdefault(sem_tipo(k), k)

        # retângulo da cidade com folga, para rejeitar coordenadas absurdas
        self.caixa = (
            self.latlon[:, 0].min() - .02, self.latlon[:, 0].max() + .02,
            self.latlon[:, 1].min() - .02, self.latlon[:, 1].max() + .02,
        )

        self._dist_U = {}
        self._dist_Dg = {}

    def dentro_da_cidade(self, lat, lon):
        c = self.caixa
        return c[0] < lat < c[1] and c[2] < lon < c[3]

    def latlon_no(self, n):
        return self.G.nodes[n]["y"], self.G.nodes[n]["x"]

    def no_mais_proximo(self, lat, lon):
        d = distancias_m(lat, lon, self.latlon)
        j = int(d.argmin())
        return self.ids[j], float(d[j])

    def distancias_nao_dirigidas(self, n):
        """Distâncias pela malha (sem sentido) a partir de n, até 4 km. Fica em cache."""
        if n not in self._dist_U:
            self._dist_U[n] = nx.single_source_dijkstra_path_length(self.U, n, cutoff=4000, weight="length")
        return self._dist_U[n]

    def distancia_dirigida(self, u, v):
        """Distância respeitando mão única (até 6 km); 1e6 se não houver caminho."""
        if u not in self._dist_Dg:
            self._dist_Dg[u] = nx.single_source_dijkstra_path_length(self.Dg, u, cutoff=6000, weight="length")
        return self._dist_Dg[u].get(v, 1e6)

    def rua_do_endereco(self, nome_parada):
        """Chave da rua no grafo para uma parada do tipo 'Rua X, 123' (ou None)."""
        m = re.match(r"(.+?),\s*\d+[A-Za-z]?$", nome_parada)
        if not m:
            return None
        k = normalizar(m.group(1))
        k = ALIASES_GRAFO.get(k, k)
        if k in self.ruas:
            return k
        corpo = sem_tipo(k)
        if len(corpo) >= 6:
            parecida = difflib.get_close_matches(corpo, list(self.ruas_sem_tipo), 1, 0.85)
            if parecida:
                return self.ruas_sem_tipo[parecida[0]]
        return None

    def rua_e_numero(self, nome_parada):
        m = re.match(r"(.+?),\s*(\d+)[A-Za-z]?$", nome_parada)
        if not m:
            return None, None
        return self.rua_do_endereco(nome_parada), int(m.group(2))

    def nos_candidatos_encaixe(self, lat, lon):
        """Nós da rua próximos o bastante da parada para servir de ligação."""
        d = distancias_m(lat, lon, self.latlon)
        dmin = float(d.min())
        limite = min(dmin + 25.0, max(dmin + 5.0, 55.0))
        js = [int(j) for j in np.argsort(d)[:8] if d[j] <= limite]
        return [(self.ids[j], float(d[j])) for j in js]


# ---------------------------------------------------------------------------
# leitura das paradas, linhas e correções
# ---------------------------------------------------------------------------

def carregar_paradas_e_linhas():
    paradas = {r["canonico"]: r for r in ler_csv(PROCESSADOS / "paradas.csv")}
    with open(PROCESSADOS / "linhas_normalizadas.json", encoding="utf-8") as f:
        linhas = json.load(f)

    excluir = [e.upper() for e in ler_lista(REVISAO / "linhas_excluir.txt")]
    removidas = [n for n in linhas if any(e in n.upper() for e in excluir)]
    linhas = {n: seq for n, seq in linhas.items() if n not in removidas}

    descartadas = set(ler_lista(REVISAO / "paradas_descartadas.txt"))
    linhas = {n: [p for p in seq if p not in descartadas] for n, seq in linhas.items()}

    usadas = {p for seq in linhas.values() for p in seq}
    todas = set(paradas)
    orfas = [c for c in paradas if c not in usadas and c not in descartadas]
    paradas = {c: r for c, r in paradas.items() if c in usadas}

    print(f"linhas: {len(linhas)} mantidas, {len(removidas)} removidas {removidas}")
    print(f"paradas: {len(paradas)} mantidas | {len(orfas)} só existiam nas linhas removidas "
          f"| {len(descartadas)} descartadas")
    return paradas, linhas, todas


def ler_correcoes_manuais(malha, paradas, todas_paradas):
    """Devolve {parada: (lat, lon)} com as correções válidas do correcoes.csv."""
    manuais, ignoradas = {}, []
    for r in ler_csv_flexivel(REVISAO / "correcoes.csv"):
        nome = (r.get("canonico") or "").strip()
        if not nome:
            continue
        try:
            pos = ler_coordenada(r)
        except ValueError:
            ignoradas.append((nome, "coordenada ilegível"))
            continue
        if pos is None:  # linha ainda não preenchida
            continue
        if nome not in paradas:
            if nome in todas_paradas:
                motivo = "só aparece em linhas removidas/descartada (ignorada)"
            else:
                motivo = "nome não existe em paradas.csv (confira a grafia)"
            ignoradas.append((nome, motivo))
            continue
        if not malha.dentro_da_cidade(*pos):
            ignoradas.append((nome, "coordenada fora de São João del-Rei (lat/lon trocados?)"))
            continue
        manuais[nome] = pos

    print(f"correções manuais usadas: {len(manuais)}")
    for nome, motivo in ignoradas:
        print(f"  IGNORADA em correcoes.csv: {nome} -> {motivo}")
    return manuais


# ---------------------------------------------------------------------------
# geocodificação (só uma pista)
# ---------------------------------------------------------------------------

class Geocodificador:
    def __init__(self, malha, chave_google, offline):
        self.malha = malha
        self.chave = chave_google
        self.offline = offline
        self.servico = "google" if chave_google else "nominatim"
        # não mistura resultados do Nominatim com os do Google (no modo offline usa tudo)
        self.cache = {
            r["canonico"]: r for r in ler_csv(ARQUIVO_CACHE)
            if "canonico" in r and "precisao" in r and (offline or r.get("servico") == self.servico)
        }
        self.cache_normalizado = {normalizar(k): v for k, v in self.cache.items()}
        self._nominatim = None
        if not offline and not chave_google:
            from geopy.extra.rate_limiter import RateLimiter
            from geopy.geocoders import Nominatim
            self._nominatim = RateLimiter(
                Nominatim(user_agent="grafo-onibus-sjdr").geocode, min_delay_seconds=1.1
            )

    def _google(self, consulta):
        import requests
        c = self.malha.caixa
        resposta = requests.get(
            "https://maps.googleapis.com/maps/api/geocode/json",
            timeout=20,
            params={
                "address": consulta,
                "key": self.chave,
                "region": "br",
                "components": "country:BR|administrative_area:MG",
                "bounds": f"{c[0]},{c[2]}|{c[1]},{c[3]}",
            },
        ).json()
        if resposta["status"] == "ZERO_RESULTS":
            return None
        if resposta["status"] != "OK":
            raise RuntimeError(f"Google: {resposta['status']} {resposta.get('error_message', '')}")
        resultado = resposta["results"][0]
        local = resultado["geometry"]["location"]
        precisa = (resultado["geometry"]["location_type"] in ("ROOFTOP", "RANGE_INTERPOLATED")
                   and not resultado.get("partial_match"))
        return local["lat"], local["lng"], "alta" if precisa else "baixa"

    def consultar(self, consulta):
        if self.chave:
            time.sleep(0.05)
            return self._google(consulta), "google"
        # no Nominatim tenta primeiro com o número e depois só com a rua
        sem_numero = re.sub(r",\s*\d+[A-Za-z]?,", ",", consulta, 1)
        for q in (consulta, sem_numero):
            local = self._nominatim(q)
            if local:
                return (local.latitude, local.longitude, "media" if q == consulta else "baixa"), "nominatim"
        return None, "nominatim"

    def salvar_cache(self):
        if self.offline:
            return
        with open(ARQUIVO_CACHE, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, ["canonico", "lat", "lon", "precisao", "servico"])
            w.writeheader()
            w.writerows(self.cache.values())

    def pistas(self, paradas, manuais, info):
        """Devolve (pistas, rejeitadas). pistas: {parada: (lat, lon, precisão, serviço)}."""
        pistas, rejeitadas = {}, {}
        try:
            for c, p in paradas.items():
                if c in manuais:
                    continue
                if c not in self.cache and not self.offline and p["consulta_geocoder"]:
                    r, servico = self.consultar(p["consulta_geocoder"])
                    if len(self.cache) % 25 == 0:
                        print(f"  geocodificando... {len(self.cache)} consultas feitas", flush=True)
                    self.cache[c] = dict(
                        canonico=c,
                        lat=r[0] if r else "",
                        lon=r[1] if r else "",
                        precisao=r[2] if r else "",
                        servico=servico,
                    )
                item = self.cache.get(c) or self.cache_normalizado.get(normalizar(c))
                if item is None or item["lat"] == "":
                    continue
                lat, lon, precisao = float(item["lat"]), float(item["lon"]), item["precisao"]
                if not self.malha.dentro_da_cidade(lat, lon):
                    rejeitadas[c] = "geocodificador devolveu ponto fora da cidade"
                    continue
                rua = info.get(c, (None,))[0]
                if (rua is not None and precisao != "alta"
                        and distancias_m(lat, lon, self.malha.ruas[rua]).min() > LIMITE_RUA_M):
                    rejeitadas[c] = f"geocodificador devolveu ponto a >{LIMITE_RUA_M} m da rua"
                    continue
                pistas[c] = (lat, lon, precisao, item["servico"])
        except RuntimeError as e:
            sys.exit(f"\nParou: {e}\nO que já foi consultado ficou salvo em geocache.csv; "
                     "corrija o problema e rode de novo.")
        except Exception as e:
            sys.exit(f"\nParou por erro de conexão/consulta: {e}\n"
                     "O que já foi consultado ficou salvo em geocache.csv; rode de novo.")
        finally:
            self.salvar_cache()
        return pistas, rejeitadas


# ---------------------------------------------------------------------------
# posicionamento pela rota
# ---------------------------------------------------------------------------

def custo_transicao(D, passos, mesma_rua, diferenca_numero):
    """Custo de ir de um candidato a outro entre duas paradas da linha.

    D é a matriz de distâncias pela malha. Se as duas paradas são da mesma rua
    e consecutivas, a distância deve ser parecida com a diferença de numeração;
    caso contrário penaliza distâncias longas (acima de 600 m por parada).
    """
    Dm = np.where(np.isnan(D), INF, D)
    if mesma_rua and passos == 1:
        return 200 * np.abs(np.log((Dm + 60) / (diferenca_numero + 60)))
    por_passo = Dm / passos
    return 0.3 * por_passo + np.maximum(0, por_passo - 600)


class Posicionador:
    def __init__(self, malha, paradas, linhas, opcoes):
        self.malha = malha
        self.paradas = paradas
        self.linhas = linhas
        self.opcoes = opcoes
        # parada -> (rua no grafo, número) para as paradas do tipo endereço
        self.info = {c: malha.rua_e_numero(c) for c, p in paradas.items() if p["tipo"] == "endereco"}
        # posição final: parada -> dict(lat, lon, fonte, motivo)
        self.res = {}
        self.pistas = {}
        self.rejeitadas = {}

    def definir(self, c, lat, lon, fonte, motivo=""):
        self.res[c] = dict(lat=lat, lon=lon, fonte=fonte, motivo=motivo)

    def distancia_entre(self, a, b):
        return distancia_m(self.res[a]["lat"], self.res[a]["lon"], self.res[b]["lat"], self.res[b]["lon"])

    # -- candidatos e Viterbi -------------------------------------------------

    def candidatos(self, c, pistas):
        """(nós candidatos, custo de escolher cada um) para a parada c."""
        m = self.malha
        if self.opcoes.sem_rota:
            return [], np.zeros(0)
        if c in self.res and self.res[c]["fonte"] == "manual":
            return [m.no_mais_proximo(self.res[c]["lat"], self.res[c]["lon"])[0]], np.zeros(1)

        rua = self.info.get(c, (None, None))[0] if not self.opcoes.sem_numero else None
        if c in pistas:
            lat, lon, precisao, _ = pistas[c]
            d = distancias_m(lat, lon, m.latlon)
            perto = [m.ids[j] for j in np.argsort(d)[:60] if d[j] < 400]
            # também considera os nós da própria rua quando a pista é fraca
            usar_rua = rua and (not perto or precisao != "alta"
                                or distancias_m(lat, lon, m.ruas[rua]).min() <= 1000)
            nos = list(dict.fromkeys(perto + (m.nos_da_rua[rua] if usar_rua else [])))
            dist = np.array([distancia_m(lat, lon, *m.latlon_no(n)) for n in nos])
            return nos, PESO_PRECISAO.get(precisao, .5) * np.minimum(dist, 2000)
        if rua:
            return m.nos_da_rua[rua], np.zeros(len(m.nos_da_rua[rua]))
        return [], np.zeros(0)

    def votar_pela_rota(self, pistas):
        """Roda o Viterbi em cada linha; cada linha 'vota' num nó para cada parada."""
        votos = defaultdict(lambda: defaultdict(int))
        cache = {}
        for seq in self.linhas.values():
            itens = []
            for i, c in enumerate(seq):
                if c not in cache:
                    cache[c] = self.candidatos(c, pistas)
                if len(cache[c][0]):
                    itens.append((i, c, *cache[c]))
            if len(itens) < 2:
                continue

            custo = itens[0][3].copy()
            retorno = []
            for (i0, c0, nos0, _), (i1, c1, nos1, emissao1) in zip(itens, itens[1:]):
                D = np.array([[self.malha.distancias_nao_dirigidas(a).get(b, np.nan) for b in nos1]
                              for a in nos0])
                r0 = self.info.get(c0, (None, None))
                r1 = self.info.get(c1, (None, None))
                mesma = r0[0] is not None and r0[0] == r1[0] and r0[1] and r1[1]
                dif = abs(r0[1] - r1[1]) if mesma else 0
                total = custo[:, None] + custo_transicao(D, i1 - i0, mesma, dif) + emissao1[None, :]
                retorno.append(total.argmin(axis=0))
                custo = total.min(axis=0)

            j = int(custo.argmin())
            escolha = [j]
            for r in reversed(retorno):
                j = int(r[j])
                escolha.append(j)
            escolha.reverse()
            for (_, c, nos, _), j in zip(itens, escolha):
                votos[c][nos[j]] += 1
        return votos

    def preencher_pela_rota(self, pistas):
        for c in list(self.res):
            if self.res[c]["fonte"] != "manual":
                del self.res[c]
        votos = self.votar_pela_rota(pistas)

        for c in self.paradas:
            if c in self.res:
                continue
            if c in votos:
                ordem = sorted(votos[c].items(), key=lambda x: -x[1])
                lat_n, lon_n = self.malha.latlon_no(ordem[0][0])
                discordam = len(ordem) > 1 and distancia_m(lat_n, lon_n, *self.malha.latlon_no(ordem[1][0])) > 300
                if c in pistas:
                    lat, lon, precisao, servico = pistas[c]
                    dg = distancia_m(lat, lon, lat_n, lon_n)
                    tolerancia = 400 if precisao == "alta" else TOLERANCIA_GEO_M
                    if dg <= tolerancia:
                        motivo = "" if precisao != "baixa" else "geocodificador pouco preciso"
                        self.definir(c, lat, lon, servico, motivo)
                    else:
                        self.definir(c, lat_n, lon_n, "rota_e_numero",
                                     f"geocodificação descartada: a {dg:.0f} m da posição coerente com a rota")
                else:
                    self.definir(c, lat_n, lon_n, "rota_e_numero",
                                 "linhas discordam sobre a posição" if discordam else "")
            elif c in pistas:
                lat, lon, precisao, servico = pistas[c]
                self.definir(c, lat, lon, servico, "geocodificador pouco preciso" if precisao == "baixa" else "")

    # -- paradas que sobraram -------------------------------------------------

    def vizinhos_resolvidos(self, c, so_firmes):
        """Para cada ocorrência de c nas linhas: (seq, i, índice anterior, índice seguinte)
        das paradas vizinhas que já têm posição."""
        saida = []
        for seq in self.linhas.values():
            for i, s in enumerate(seq):
                if s != c:
                    continue

                def resolvida(j):
                    return seq[j] in self.res and (
                        not so_firmes or self.res[seq[j]]["fonte"] not in FONTES_VIZINHANCA)

                anterior = next((j for j in range(i - 1, -1, -1) if resolvida(j)), None)
                seguinte = next((j for j in range(i + 1, len(seq)) if resolvida(j)), None)
                saida.append((seq, i, anterior, seguinte))
        return saida

    def posicao_entre(self, seq, i, anterior, seguinte):
        """Ponto do caminho entre as duas vizinhas, proporcional à posição na sequência."""
        m = self.malha
        a, _ = m.no_mais_proximo(self.res[seq[anterior]]["lat"], self.res[seq[anterior]]["lon"])
        b, _ = m.no_mais_proximo(self.res[seq[seguinte]]["lat"], self.res[seq[seguinte]]["lon"])
        caminho = nx.shortest_path(m.U, a, b, weight="length")
        acumulado = np.cumsum([0] + [m.U[x][y]["length"] for x, y in zip(caminho, caminho[1:])])
        alvo = acumulado[-1] * (i - anterior) / (seguinte - anterior)
        n = caminho[int(np.abs(acumulado - alvo).argmin())]
        return m.latlon_no(n)

    def preencher_restantes(self):
        op = self.opcoes

        # centro da rua
        for c, p in self.paradas.items():
            if op.sem_centro_rua or c in self.res or p["tipo"] != "endereco":
                continue
            rua = self.malha.rua_do_endereco(c)
            if rua is not None:
                pts = self.malha.ruas[rua]
                self.definir(c, pts[:, 0].mean(), pts[:, 1].mean(), "centro_da_rua")

        # entre a parada anterior e a seguinte; primeiro só com vizinhas "firmes"
        for so_firmes in (() if op.sem_vizinhanca else (True, False)):
            mudou = True
            while mudou:
                mudou = False
                for c in self.paradas:
                    if c in self.res:
                        continue
                    posicoes = []
                    for seq, i, ant, seg in self.vizinhos_resolvidos(c, so_firmes):
                        if ant is not None and seg is not None and seq[ant] != seq[seg]:
                            try:
                                posicoes.append(self.posicao_entre(seq, i, ant, seg))
                            except nx.NetworkXNoPath:
                                pass
                    if posicoes:
                        inconsistente = (len(posicoes) > 1
                                         and max(distancias_m(*posicoes[0], np.array(posicoes))) > 300)
                        self.definir(c, *posicoes[0], "vizinhanca",
                                     "linhas discordam sobre a posição" if inconsistente else "")
                        mudou = True

        # início/fim de linha: só tem um vizinho, copia a posição dele
        for c in (() if op.sem_vizinhanca_unica else self.paradas):
            if c in self.res:
                continue
            for seq, i, ant, seg in self.vizinhos_resolvidos(c, False):
                j = ant if ant is not None else seg
                if j is not None:
                    self.definir(c, self.res[seq[j]]["lat"], self.res[seq[j]]["lon"], "vizinhanca_unica",
                                 "só um vizinho resolvido (início/fim de linha)")
                    break

    def detectar_saltos(self):
        """Paradas longe das duas vizinhas, formando um 'bico' na rota."""
        saltos = set()
        for seq in self.linhas.values():
            for i in range(1, len(seq) - 1):
                a, b, c = seq[i - 1], seq[i], seq[i + 1]
                if a == b or b == c or a == c or not all(x in self.res for x in (a, b, c)):
                    continue
                if self.res[b]["fonte"] == "manual" or (b in self.pistas and self.pistas[b][2] == "alta"):
                    continue
                da, dc, dac = self.distancia_entre(b, a), self.distancia_entre(b, c), self.distancia_entre(a, c)
                if da > 1000 and dc > 1000 and (da + dc) > 1.8 * max(dac, 400):
                    saltos.add(b)
        return saltos

    def posicionar(self, manuais, pistas, rejeitadas):
        self.pistas = pistas
        self.rejeitadas = rejeitadas
        for c, (lat, lon) in manuais.items():
            self.definir(c, lat, lon, "manual")

        self.preencher_pela_rota(self.pistas)
        self.preencher_restantes()

        # 1ª passada: pistas do geocodificador que geram salto são descartadas e refaz
        saltos_geo = [b for b in self.detectar_saltos() if b in self.pistas]
        if saltos_geo:
            for b in saltos_geo:
                self.pistas.pop(b, None)
                self.rejeitadas[b] = "geocodificação descartada: salto inconsistente com a rota"
            self.preencher_pela_rota(self.pistas)
            self.preencher_restantes()

        # 2ª passada: o que ainda salta é reestimado pela vizinhança
        if not self.opcoes.sem_vizinhanca:
            saltos = self.detectar_saltos()
            if saltos:
                for b in saltos:
                    self.res.pop(b, None)
                    self.rejeitadas.setdefault(b, "posição inicial descartada: salto inconsistente com a rota")
                self.preencher_restantes()

    # -- alertas ---------------------------------------------------------------

    def alertas(self):
        alerta = defaultdict(list)
        for c, r in self.res.items():
            if r["motivo"]:
                alerta[c].append(r["motivo"])
            if r["fonte"] in FONTES_APROXIMADAS:
                alerta[c].append(f"posição aproximada ({r['fonte']})")
        for c, motivo in self.rejeitadas.items():
            alerta[c].append(motivo)
        for seq in self.linhas.values():
            for i in range(1, len(seq) - 1):
                a, b, c = seq[i - 1], seq[i], seq[i + 1]
                if not all(x in self.res for x in (a, b, c)):
                    continue
                da, dc = self.distancia_entre(b, a), self.distancia_entre(b, c)
                if da > LIMITE_SALTO_M and dc > LIMITE_SALTO_M and not any("salto" in x for x in alerta[b]):
                    alerta[b].append(f"salto: a {da:.0f} m e {dc:.0f} m dos vizinhos na linha (posição errada?)")
        return alerta


# ---------------------------------------------------------------------------
# grafo unido
# ---------------------------------------------------------------------------

def escolher_nos_de_encaixe(malha, res, linhas):
    """Escolhe o nó da rua onde cada parada se liga.

    Em avenidas de pista dupla há um nó de cada lado; um segundo Viterbi,
    agora com distâncias dirigidas, escolhe o lado coerente com o sentido
    da linha. Cada linha vota e fica o nó mais votado.
    """
    candidatos = {c: malha.nos_candidatos_encaixe(r["lat"], r["lon"]) for c, r in res.items()}
    votos = defaultdict(lambda: defaultdict(int))
    for seq in linhas.values():
        seq = [p for p in seq if p in res]
        if len(seq) < 2:
            continue
        cands = [candidatos[c] for c in seq]
        custo = [2.0 * d for _, d in cands[0]]
        retorno = []
        for anteriores, atuais in zip(cands, cands[1:]):
            novo_custo, novo_retorno = [], []
            for nb, db in atuais:
                melhor, melhor_i = 1e12, 0
                for i, (na, _) in enumerate(anteriores):
                    total = custo[i] + malha.distancia_dirigida(na, nb) + 2.0 * db
                    if total < melhor:
                        melhor, melhor_i = total, i
                novo_custo.append(melhor)
                novo_retorno.append(melhor_i)
            custo = novo_custo
            retorno.append(novo_retorno)
        idx = int(np.argmin(custo))
        escolha = [idx]
        for r in reversed(retorno):
            idx = r[idx]
            escolha.append(idx)
        escolha.reverse()
        for c, cand, j in zip(seq, cands, escolha):
            votos[c][cand[j][0]] += 1

    encaixe = {}
    for c in res:
        if c in votos:
            no = max(votos[c].items(), key=lambda x: x[1])[0]
            dist = next(d for n, d in candidatos[c] if n == no)
        else:
            no, dist = candidatos[c][0]
        encaixe[c] = (no, dist)
    return encaixe


def montar_grafo_unido(malha, res, linhas, alerta):
    G = malha.G
    encaixe = escolher_nos_de_encaixe(malha, res, linhas)

    no_da_parada = {}
    for i, (c, r) in enumerate(sorted(res.items())):
        no, dist = encaixe[c]
        if dist > LIMITE_ENCAIXE_M:
            alerta[c].append(f"encaixe longe da rua ({dist:.0f} m)")
        r["no_rua"], r["dist_encaixe"] = no, dist
        n = f"parada_{i}"
        no_da_parada[c] = n
        G.add_node(n, y=r["lat"], x=r["lon"], nome=c, tipo="parada", fonte=r["fonte"], dist_encaixe=dist)
        G.add_edge(n, no, length=dist, tipo="acesso")
        G.add_edge(no, n, length=dist, tipo="acesso")

    # cada par de paradas consecutivas vira uma aresta "linha" com o caminho pelas ruas
    sem_caminho = mao_unica = 0
    for nome, seq in linhas.items():
        for a, b in zip(seq, seq[1:]):
            if a not in no_da_parada or b not in no_da_parada or a == b:
                continue
            na, nb = res[a]["no_rua"], res[b]["no_rua"]
            respeita = "1"
            try:
                caminho = nx.shortest_path(malha.Dg, na, nb, weight="length")
            except nx.NetworkXNoPath:
                respeita = "0"
                mao_unica += 1
                try:
                    caminho = nx.shortest_path(malha.U, na, nb, weight="length")
                except nx.NetworkXNoPath:
                    caminho = []
                    sem_caminho += 1
                    alerta[a].append(f"sem caminho no grafo até {b}")
            base = malha.Dg if respeita == "1" else malha.U
            comprimento = sum(base[x][y]["length"] for x, y in zip(caminho, caminho[1:])) if caminho else 0.0
            G.add_edge(
                no_da_parada[a], no_da_parada[b],
                tipo="linha",
                linha=nome,
                length=comprimento + res[a]["dist_encaixe"] + res[b]["dist_encaixe"],
                caminho=" ".join(caminho),
                mao_unica_respeitada=respeita,
            )
    nx.write_graphml(G, ARQUIVO_SAIDA)
    return mao_unica, sem_caminho


# ---------------------------------------------------------------------------
# relatório
# ---------------------------------------------------------------------------

def escrever_relatorio(paradas, linhas, res, alerta, grafo, mao_unica, sem_caminho):
    def status(c):
        if c not in res:
            return "FALHOU"
        if res[c]["fonte"] == "manual":
            return "ok"
        return "REVISAR" if alerta.get(c) else "ok"

    ordem_status = {"FALHOU": 0, "REVISAR": 1, "ok": 2}
    with open(RESULTADOS / "relatorio_paradas.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["status", "parada", "tipo", "fonte", "lat", "lon", "problemas"])
        for c in sorted(paradas, key=lambda c: (ordem_status[status(c)], c)):
            r = res.get(c, {})
            problemas = list(alerta.get(c, []))
            if c not in res:
                problemas = ["nenhuma fonte achou coordenada"] + problemas
            w.writerow([status(c), c, paradas[c]["tipo"], r.get("fonte", ""), r.get("lat", ""),
                        r.get("lon", ""), " | ".join(dict.fromkeys(problemas))])

    contagem, fontes = defaultdict(int), defaultdict(int)
    for c in paradas:
        contagem[status(c)] += 1
    for r in res.values():
        fontes[r["fonte"]] += 1
    pares = [
        distancia_m(res[a]["lat"], res[a]["lon"], res[b]["lat"], res[b]["lon"])
        for seq in linhas.values() for a, b in zip(seq, seq[1:])
        if a in res and b in res and a != b
    ]
    print(f"{len(paradas)} paradas | ok: {contagem['ok']} | REVISAR: {contagem['REVISAR']} "
          f"| FALHOU: {contagem['FALHOU']}")
    print("por fonte:", dict(fontes))
    print(f"distância entre paradas consecutivas: mediana {np.median(pares):.0f} m "
          f"| >800 m em {100 * np.mean(np.array(pares) > 800):.0f}% dos pares")
    print(f"grafo salvo em {ARQUIVO_SAIDA}: {grafo.number_of_nodes()} nós, {grafo.number_of_edges()} arestas "
          f"| trechos que precisaram ignorar mão única: {mao_unica} | sem caminho: {sem_caminho}")
    print("detalhes em relatorio_paradas.csv (comece pelos FALHOU e REVISAR)")


def main():
    opcoes = argumentos()
    paradas, linhas, todas_paradas = carregar_paradas_e_linhas()
    malha = MalhaViaria(GRAFO_VIARIO)
    posicionador = Posicionador(malha, paradas, linhas, opcoes)

    manuais = ler_correcoes_manuais(malha, paradas, todas_paradas)
    geocodificador = Geocodificador(malha, opcoes.google, opcoes.offline)
    pistas, rejeitadas = geocodificador.pistas(paradas, manuais, posicionador.info)

    posicionador.posicionar(manuais, pistas, rejeitadas)
    alerta = posicionador.alertas()
    mao_unica, sem_caminho = montar_grafo_unido(malha, posicionador.res, linhas, alerta)
    escrever_relatorio(paradas, linhas, posicionador.res, alerta, malha.G, mao_unica, sem_caminho)


if __name__ == "__main__":
    main()
