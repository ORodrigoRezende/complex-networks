"""
Desenha o grafo de São João del-Rei destacando as paradas de ônibus.

Uso:
    python mostra_grafo.py                          # mapa geral -> mapa_paradas.png
    python mostra_grafo.py --linha "CIDADE/TREVO"   # destaca uma linha (traço + paradas numeradas)
    python mostra_grafo.py --nomes                  # escreve o nome de cada parada (poluído, use com zoom)
    python mostra_grafo.py --lista                  # só lista os nomes das linhas
Precisa: pip install networkx matplotlib   (e do sjdr_com_paradas.graphml gerado pelo outro script)
"""
import re, sys
import networkx as nx
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from paths import RESULTADOS

ARQ = RESULTADOS / "sjdr_com_paradas.graphml"
args = sys.argv[1:]
linha = args[args.index("--linha") + 1] if "--linha" in args else None
nomes = "--nomes" in args
todas = "--linhas" in args
G = nx.read_graphml(ARQ)

nomes_linhas = sorted({d["linha"] for _, _, d in G.edges(data=True) if d.get("tipo") == "linha"})
if "--lista" in args:
    print("\n".join(nomes_linhas)); sys.exit()
if linha and linha not in nomes_linhas:
    sys.exit(f"Linha '{linha}' não existe. Use --lista para ver as opções.")

def xy(n): return float(G.nodes[n]["x"]), float(G.nodes[n]["y"])
def traco(u, v, d):
    g = d.get("geometry")
    if g:
        pts = re.findall(r"(-?\d+\.?\d*) (-?\d+\.?\d*)", g)
        return [float(a) for a, _ in pts], [float(b) for _, b in pts]
    (x1, y1), (x2, y2) = xy(u), xy(v)
    return [x1, x2], [y1, y2]

def pontos_caminho(u, v, d):
    """Polilinha da aresta de linha u->v seguindo as ruas (usa a geometria das ruas quando existe)."""
    nos = d.get("caminho", "").split()
    X, Y = [xy(u)[0]], [xy(u)[1]]
    if nos:
        X.append(xy(nos[0])[0]); Y.append(xy(nos[0])[1])
        for p, q in zip(nos, nos[1:]):
            ed = G.get_edge_data(p, q) or G.get_edge_data(q, p)
            if ed:
                dd = min(ed.values(), key=lambda e: float(e.get("length", 0)))
                if (G.get_edge_data(p, q) is None):          # aresta só existe no sentido contrário
                    xs, ys = traco(q, p, dd); xs, ys = xs[::-1], ys[::-1]
                else: xs, ys = traco(p, q, dd)
                X += xs; Y += ys
        X.append(xy(v)[0]); Y.append(xy(v)[1])
    else: X.append(xy(v)[0]); Y.append(xy(v)[1])
    return X, Y

paradas = [n for n, d in G.nodes(data=True) if d.get("tipo") == "parada"]
fig, ax = plt.subplots(figsize=(14, 14), dpi=150)

# ruas
for u, v, d in G.edges(data=True):
    if d.get("tipo") in ("acesso", "linha"): continue
    xs, ys = traco(u, v, d)
    ax.plot(xs, ys, color="#c9c9c9", lw=0.6, zorder=1, solid_capstyle="round")

# cores por qualidade da coordenada
COR = {"nominatim": "#1b9e77", "google": "#1b9e77", "manual": "#1b9e77", "rota_e_numero": "#3b7dd8", "vizinhanca_unica": "#9467bd", "vizinhanca": "#e6850e", "centro_da_rua": "#d62728"}
ROT = {"nominatim": "geocodificada (Nominatim)", "google": "geocodificada (Google)", "manual": "manual", "vizinhanca_unica": "aproximada (só um vizinho)",
       "rota_e_numero": "estimada pela rota + número da casa", "vizinhanca": "aproximada (vizinhança na linha)", "centro_da_rua": "aproximada (centro da rua)"}

if linha:
    seq, ordem = [], {}
    arestas = [(u, v) for u, v, d in G.edges(data=True) if d.get("tipo") == "linha" and d.get("linha") == linha]
    prox = dict(arestas)
    inicio = next((u for u, _ in arestas if u not in {v for _, v in arestas}), arestas[0][0])
    n = inicio
    while n is not None and n not in seq:
        seq.append(n); n = prox.get(n)
    for a, b in zip(seq, seq[1:]):
        d = next(dd for u, v, dd in G.edges(data=True) if u == a and v == b and dd.get("tipo") == "linha" and dd.get("linha") == linha)
        X, Y = pontos_caminho(a, b, d)
        ax.plot(X, Y, color="#1f4e9c", lw=2.2, alpha=.85, zorder=3, solid_joinstyle="round")
        k = max(1, len(X) // 2)                                   # seta no meio do trecho
        ax.annotate("", xy=(X[k], Y[k]), xytext=(X[k - 1], Y[k - 1]), zorder=4,
                    arrowprops=dict(arrowstyle="-|>", color="#1f4e9c", lw=1.2, mutation_scale=9))
    for i, n in enumerate(seq, 1):
        x, y = xy(n); f = G.nodes[n].get("fonte", "")
        ax.scatter(x, y, s=70, color=COR.get(f, "#555"), edgecolor="black", lw=.6, zorder=5)
        ax.annotate(str(i), (x, y), xytext=(4, 4), textcoords="offset points", fontsize=7, zorder=6)
    ax.set_title(f"Linha {linha}  ({len(seq)} paradas)", fontsize=14)
    xs_, ys_ = zip(*[xy(n) for n in seq]); mx, my = .004, .004
    ax.set_xlim(min(xs_) - mx, max(xs_) + mx); ax.set_ylim(min(ys_) - my, max(ys_) + my)
else:
    if todas:
        cores = plt.get_cmap("tab20")
        for idx, nm in enumerate(nomes_linhas):
            for u, v, dd in G.edges(data=True):
                if dd.get("tipo") == "linha" and dd.get("linha") == nm:
                    X, Y = pontos_caminho(u, v, dd); ax.plot(X, Y, color=cores(idx % 20), lw=1.4, alpha=.55, zorder=2)
    for f in COR:
        pts = [xy(n) for n in paradas if G.nodes[n].get("fonte") == f]
        if pts:
            xs_, ys_ = zip(*pts)
            ax.scatter(xs_, ys_, s=22, color=COR[f], edgecolor="black", lw=.4, zorder=4)
    ax.set_title(f"São João del-Rei — {len(paradas)} paradas de ônibus", fontsize=14)

if nomes:
    for n in paradas:
        x, y = xy(n); ax.annotate(G.nodes[n]["nome"], (x, y), xytext=(3, 3), textcoords="offset points", fontsize=4, zorder=7)

fontes_presentes = {G.nodes[n].get("fonte") for n in paradas}
ax.legend(handles=[Line2D([], [], marker="o", ls="", color=COR[f], markeredgecolor="black", label=ROT[f])
                   for f in COR if f in fontes_presentes], loc="lower left", framealpha=.9)
ax.set_aspect("equal"); ax.axis("off")
saida = "mapa_" + (re.sub(r"[^A-Za-z0-9]+", "_", linha).strip("_") if linha else "paradas") + ".png"
destino = RESULTADOS / saida
fig.savefig(destino, bbox_inches="tight"); print("salvo em", destino)
