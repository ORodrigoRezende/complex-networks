"""Gera mapas de arestas coloridas conforme a importância dos nós adjacentes.

Cada trecho recebe a prioridade do seu nó mais importante (o que aparece
primeiro na ordem de remoção). Execute na raiz: python3 mapa_importancia_arestas.py
"""

from pathlib import Path

import matplotlib.pyplot as plt
import networkx as nx
import osmnx as ox
import pandas as pd
from matplotlib.colors import Normalize
from shapely import wkt


PASTA = Path(__file__).resolve().parent
ARQUIVO_GRAFO = PASTA / "dados" / "sao_joao_del_rei.graphml"
ARQUIVO_ORDENS = PASTA / "resultados" / "ordens_remocao.csv"
PASTA_SAIDA = PASTA / "resultados" / "mapas_importancia_arestas"

ESTRATEGIAS = {
    "betweenness": "Betweenness centrality",
    "degree": "Degree centrality",
    "closeness": "Closeness centrality",
}
COLORMAP = "RdYlBu"
ESPESSURA_ARESTA = 1.15


def gerar_mapa(grafo, ordens: pd.DataFrame, estrategia: str, titulo: str) -> Path:
    ranking = ordens.loc[ordens["estrategia"].eq(estrategia)].copy()
    ranking["node_id"] = ranking["node_id"].astype(str)
    fracao_por_no = ranking.drop_duplicates("node_id").set_index("node_id")[
        "fracao_removida"
    ].astype(float).to_dict()

    arestas = ox.graph_to_gdfs(grafo, nodes=False, fill_edge_geometry=True)
    fracoes = []
    for origem, destino, _ in arestas.index:
        rank_origem = fracao_por_no.get(str(origem), 1.0)
        rank_destino = fracao_por_no.get(str(destino), 1.0)
        # A aresta herda a prioridade do extremo mais importante (removido antes).
        fracoes.append(min(rank_origem, rank_destino))
    arestas = arestas.copy()
    arestas["ordem_normalizada"] = fracoes

    figura, eixo = plt.subplots(figsize=(11, 11))
    arestas.plot(
        ax=eixo,
        column="ordem_normalizada",
        cmap=COLORMAP,
        norm=Normalize(0, 1),
        linewidth=ESPESSURA_ARESTA,
        legend=False,
        zorder=2,
    )
    mapeador = plt.cm.ScalarMappable(norm=Normalize(0, 1), cmap=COLORMAP)
    mapeador.set_array([])
    barra = figura.colorbar(mapeador, ax=eixo, fraction=0.035, pad=0.02)
    barra.set_label("Prioridade herdada do nó mais importante na extremidade")
    barra.set_ticks([0, 0.25, 0.5, 0.75, 1])
    barra.set_ticklabels(["0%\nmais importante", "25%", "50%", "75%", "100%\nmenos importante"])
    eixo.set_title(titulo)
    eixo.set_axis_off()
    figura.tight_layout()

    caminho = PASTA_SAIDA / f"arestas_{estrategia}.png"
    figura.savefig(caminho, dpi=250, bbox_inches="tight", facecolor="white")
    plt.close(figura)
    return caminho


def main() -> None:
    if not ARQUIVO_GRAFO.exists():
        raise FileNotFoundError(f"Grafo não encontrado: {ARQUIVO_GRAFO}")
    if not ARQUIVO_ORDENS.exists():
        raise FileNotFoundError(
            f"Arquivo de ordens não encontrado: {ARQUIVO_ORDENS}. "
            "Execute primeiro analise_robustez.py."
        )

    grafo = nx.read_graphml(ARQUIVO_GRAFO)
    for _, dados in grafo.nodes(data=True):
        dados["x"] = float(dados["x"])
        dados["y"] = float(dados["y"])
    for _, _, _, dados in grafo.edges(keys=True, data=True):
        if isinstance(dados.get("geometry"), str):
            dados["geometry"] = wkt.loads(dados["geometry"])

    ordens = pd.read_csv(ARQUIVO_ORDENS, dtype={"node_id": str})
    PASTA_SAIDA.mkdir(parents=True, exist_ok=True)
    for estrategia, titulo in ESTRATEGIAS.items():
        caminho = gerar_mapa(grafo, ordens, estrategia, titulo)
        print(f"Mapa de arestas {estrategia} salvo em: {caminho}")


if __name__ == "__main__":
    main()
