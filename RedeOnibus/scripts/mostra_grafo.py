"""Desenha o grafo de São João del-Rei destacando as paradas de ônibus.

Uso:
    python3 mostra_grafo.py                          # mapa geral -> mapa_paradas.png
    python3 mostra_grafo.py --linha "CIDADE/TREVO"   # destaca uma linha com paradas numeradas
    python3 mostra_grafo.py --linhas                 # desenha todas as linhas no mapa geral
    python3 mostra_grafo.py --nomes                  # escreve o nome de cada parada
    python3 mostra_grafo.py --lista                  # só lista os nomes das linhas

Requer resultados/sjdr_com_paradas.graphml gerado por paradas_no_grafo.py.
"""

import argparse
import re
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
import networkx as nx

from paths import RESULTADOS


ARQUIVO_GRAFO = RESULTADOS / "sjdr_com_paradas.graphml"

COR = {
    "nominatim": "#1b9e77",
    "google": "#1b9e77",
    "manual": "#1b9e77",
    "rota_e_numero": "#3b7dd8",
    "vizinhanca_unica": "#9467bd",
    "vizinhanca": "#e6850e",
    "centro_da_rua": "#d62728",
}

ROTULO_FONTE = {
    "nominatim": "geocodificada (Nominatim)",
    "google": "geocodificada (Google)",
    "manual": "manual",
    "vizinhanca_unica": "aproximada (só um vizinho)",
    "rota_e_numero": "estimada pela rota + número da casa",
    "vizinhanca": "aproximada (vizinhança na linha)",
    "centro_da_rua": "aproximada (centro da rua)",
}


def ler_argumentos() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--linha", help="Destaca o trajeto e a ordem das paradas dessa linha")
    parser.add_argument("--nomes", action="store_true", help="Escreve o nome de cada parada no mapa")
    parser.add_argument("--linhas", action="store_true", help="Desenha todas as linhas no mapa geral")
    parser.add_argument("--lista", action="store_true", help="Lista os nomes das linhas e sai")
    return parser.parse_args()


def coordenadas(grafo: nx.Graph, no: str) -> tuple[float, float]:
    return float(grafo.nodes[no]["x"]), float(grafo.nodes[no]["y"])


def traco_aresta(grafo: nx.Graph, u: str, v: str, dados: dict) -> tuple[list[float], list[float]]:
    geom = dados.get("geometry")
    if geom:
        pts = re.findall(r"(-?\d+\.?\d*) (-?\d+\.?\d*)", geom)
        return [float(x) for x, _ in pts], [float(y) for _, y in pts]
    (x1, y1), (x2, y2) = coordenadas(grafo, u), coordenadas(grafo, v)
    return [x1, x2], [y1, y2]


def pontos_caminho(grafo: nx.Graph, u: str, v: str, dados: dict) -> tuple[list[float], list[float]]:
    """Polilinha da aresta de linha u->v acompanhando a geometria das ruas."""
    nos = dados.get("caminho", "").split()
    xs = [coordenadas(grafo, u)[0]]
    ys = [coordenadas(grafo, u)[1]]
    if nos:
        x0, y0 = coordenadas(grafo, nos[0])
        xs.append(x0)
        ys.append(y0)
        for p, q in zip(nos, nos[1:]):
            ed = grafo.get_edge_data(p, q) or grafo.get_edge_data(q, p)
            if ed:
                dd = min(ed.values(), key=lambda e: float(e.get("length", 0)))
                if grafo.get_edge_data(p, q) is None:
                    tx, ty = traco_aresta(grafo, q, p, dd)
                    tx, ty = tx[::-1], ty[::-1]
                else:
                    tx, ty = traco_aresta(grafo, p, q, dd)
                xs += tx
                ys += ty
    xv, yv = coordenadas(grafo, v)
    xs.append(xv)
    ys.append(yv)
    return xs, ys


def desenhar_ruas(ax, grafo: nx.Graph) -> None:
    for u, v, dados in grafo.edges(data=True):
        if dados.get("tipo") in ("acesso", "linha"):
            continue
        xs, ys = traco_aresta(grafo, u, v, dados)
        ax.plot(xs, ys, color="#c9c9c9", lw=0.6, zorder=1, solid_capstyle="round")


def desenhar_linha(ax, grafo: nx.Graph, linha: str) -> None:
    arestas = [
        (u, v) for u, v, d in grafo.edges(data=True)
        if d.get("tipo") == "linha" and d.get("linha") == linha
    ]
    proximo = dict(arestas)
    inicio = next((u for u, _ in arestas if u not in {v for _, v in arestas}), arestas[0][0])

    sequencia = []
    no = inicio
    while no is not None and no not in sequencia:
        sequencia.append(no)
        no = proximo.get(no)

    for a, b in zip(sequencia, sequencia[1:]):
        dados = next(
            dd for u, v, dd in grafo.edges(data=True)
            if u == a and v == b and dd.get("tipo") == "linha" and dd.get("linha") == linha
        )
        xs, ys = pontos_caminho(grafo, a, b, dados)
        ax.plot(xs, ys, color="#1f4e9c", lw=2.2, alpha=0.85, zorder=3, solid_joinstyle="round")
        k = max(1, len(xs) // 2)  # seta no meio do trecho indicando o sentido
        ax.annotate(
            "",
            xy=(xs[k], ys[k]),
            xytext=(xs[k - 1], ys[k - 1]),
            zorder=4,
            arrowprops=dict(arrowstyle="-|>", color="#1f4e9c", lw=1.2, mutation_scale=9),
        )

    for i, no in enumerate(sequencia, 1):
        x, y = coordenadas(grafo, no)
        fonte = grafo.nodes[no].get("fonte", "")
        ax.scatter(x, y, s=70, color=COR.get(fonte, "#555"), edgecolor="black", lw=0.6, zorder=5)
        ax.annotate(str(i), (x, y), xytext=(4, 4), textcoords="offset points", fontsize=7, zorder=6)

    ax.set_title(f"Linha {linha}  ({len(sequencia)} paradas)", fontsize=14)
    xs_lim, ys_lim = zip(*(coordenadas(grafo, no) for no in sequencia))
    margem = 0.004
    ax.set_xlim(min(xs_lim) - margem, max(xs_lim) + margem)
    ax.set_ylim(min(ys_lim) - margem, max(ys_lim) + margem)


def desenhar_mapa_geral(ax, grafo: nx.Graph, paradas: list[str],
                        nomes_linhas: list[str], todas_linhas: bool) -> None:
    if todas_linhas:
        cores = plt.get_cmap("tab20")
        for idx, nome in enumerate(nomes_linhas):
            for u, v, dd in grafo.edges(data=True):
                if dd.get("tipo") == "linha" and dd.get("linha") == nome:
                    xs, ys = pontos_caminho(grafo, u, v, dd)
                    ax.plot(xs, ys, color=cores(idx % 20), lw=1.4, alpha=0.55, zorder=2)

    for fonte in COR:
        pts = [coordenadas(grafo, n) for n in paradas if grafo.nodes[n].get("fonte") == fonte]
        if pts:
            xs, ys = zip(*pts)
            ax.scatter(xs, ys, s=22, color=COR[fonte], edgecolor="black", lw=0.4, zorder=4)

    ax.set_title(f"São João del-Rei — {len(paradas)} paradas de ônibus", fontsize=14)


def main() -> None:
    args = ler_argumentos()
    grafo = nx.read_graphml(ARQUIVO_GRAFO)

    nomes_linhas = sorted({
        d["linha"] for _, _, d in grafo.edges(data=True) if d.get("tipo") == "linha"
    })
    if args.lista:
        print("\n".join(nomes_linhas))
        return
    if args.linha and args.linha not in nomes_linhas:
        sys.exit(f"Linha '{args.linha}' não existe. Use --lista para ver as opções.")

    paradas = [n for n, d in grafo.nodes(data=True) if d.get("tipo") == "parada"]
    fig, ax = plt.subplots(figsize=(14, 14), dpi=150)

    desenhar_ruas(ax, grafo)
    if args.linha:
        desenhar_linha(ax, grafo, args.linha)
    else:
        desenhar_mapa_geral(ax, grafo, paradas, nomes_linhas, args.linhas)

    if args.nomes:
        for n in paradas:
            x, y = coordenadas(grafo, n)
            ax.annotate(
                grafo.nodes[n]["nome"], (x, y),
                xytext=(3, 3), textcoords="offset points", fontsize=4, zorder=7,
            )

    fontes_presentes = {grafo.nodes[n].get("fonte") for n in paradas}
    ax.legend(
        handles=[
            Line2D([], [], marker="o", ls="", color=COR[f], markeredgecolor="black", label=ROTULO_FONTE[f])
            for f in COR if f in fontes_presentes
        ],
        loc="lower left",
        framealpha=0.9,
    )
    ax.set_aspect("equal")
    ax.axis("off")

    nome_arquivo = "mapa_" + (
        re.sub(r"[^A-Za-z0-9]+", "_", args.linha).strip("_") if args.linha else "paradas"
    ) + ".png"
    destino = RESULTADOS / nome_arquivo
    fig.savefig(destino, bbox_inches="tight")
    plt.close(fig)
    print("salvo em", destino)


if __name__ == "__main__":
    main()
