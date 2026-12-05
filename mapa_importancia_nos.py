"""Gera mapas dos nós coloridos pela ordem de remoção de cada centralidade.

Execute na raiz do projeto: python3 mapa_importancia_nos.py
Requer resultados/ordens_remocao.csv e dados/sao_joao_del_rei.graphml.
"""

from pathlib import Path

import matplotlib.pyplot as plt
import networkx as nx
import numpy as np
import osmnx as ox
import pandas as pd
from matplotlib.colors import Normalize
from shapely import wkt


PASTA = Path(__file__).resolve().parent
ARQUIVO_GRAFO = PASTA / "dados" / "sao_joao_del_rei.graphml"
ARQUIVO_ORDENS = PASTA / "resultados" / "ordens_remocao.csv"
PASTA_SAIDA = PASTA / "resultados" / "mapas_importancia"

ESTRATEGIAS = {
    "betweenness": "Betweenness centrality",
    "degree": "Degree centrality",
    "closeness": "Closeness centrality",
}
COLORMAP = "RdYlBu"
TAMANHO_NO = 9


def gerar_mapa(grafo, ordens: pd.DataFrame, estrategia: str, titulo: str) -> Path:
    ranking = ordens.loc[ordens["estrategia"].eq(estrategia)].copy()
    ranking["node_id"] = ranking["node_id"].astype(str)
    ranking = ranking.drop_duplicates("node_id").set_index("node_id")

    nos = [no for no in grafo.nodes if str(no) in ranking.index]
    if not nos:
        raise ValueError(f"Nenhum nó do grafo corresponde a {estrategia}.")

    posicoes = np.array([
        [float(grafo.nodes[no]["x"]), float(grafo.nodes[no]["y"])]
        for no in nos
    ])
    fracao = ranking.loc[[str(no) for no in nos], "fracao_removida"].astype(float)

    figura, eixo = ox.plot_graph(
        grafo,
        show=False,
        close=False,
        node_size=0,
        edge_color="#aeb7c2",
        edge_linewidth=0.45,
        bgcolor="white",
    )
    pontos = eixo.scatter(
        posicoes[:, 0], posicoes[:, 1],
        c=fracao.to_numpy(),
        cmap=COLORMAP,
        norm=Normalize(0, 1),
        s=TAMANHO_NO,
        linewidths=0,
        zorder=3,
    )
    barra = figura.colorbar(pontos, ax=eixo, fraction=0.035, pad=0.02)
    barra.set_label("Fração da rede removida quando o nó é selecionado")
    barra.set_ticks([0, 0.25, 0.5, 0.75, 1])
    barra.set_ticklabels(["0%\nmais importante", "25%", "50%", "75%", "100%\nmenos importante"])
    eixo.set_title(titulo)
    figura.tight_layout()

    caminho = PASTA_SAIDA / f"nos_{estrategia}.png"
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
        print(f"Mapa {estrategia} salvo em: {caminho}")


if __name__ == "__main__":
    main()
