"""Plota no grafo os nós do primeiro 1% de cada estratégia.

Execute na raiz do projeto: python3 mapa_nos_primeiro_1_porcento.py
Usa resultados/nos_primeiro_1_porcento.csv e o GraphML do projeto.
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
ARQUIVO_NOS = PASTA / "resultados" / "nos_primeiro_1_porcento.csv"
PASTA_SAIDA = PASTA / "resultados" / "mapas_nos_1_porcento"
REPETICAO_ALEATORIA_DE_REFERENCIA = 1

ESTRATEGIAS = [
    ("betweenness", None, "Betweenness: nós do primeiro 1%"),
    ("degree", None, "Degree: nós do primeiro 1%"),
    ("closeness", None, "Closeness: nós do primeiro 1%"),
    ("random", REPETICAO_ALEATORIA_DE_REFERENCIA,
     f"Aleatória: repetição {REPETICAO_ALEATORIA_DE_REFERENCIA}, primeiro 1%"),
]


def plotar(grafo, dados: pd.DataFrame, estrategia: str,
           repeticao: int | None, titulo: str) -> Path:
    selecionados = dados.loc[dados["estrategia"].eq(estrategia)].copy()
    if repeticao is not None:
        selecionados = selecionados.loc[
            pd.to_numeric(selecionados["repeticao"], errors="coerce").eq(repeticao)
        ]
    if selecionados.empty:
        raise ValueError(f"Não há nós para {estrategia}, repetição {repeticao}.")

    selecionados = selecionados.sort_values("ordem_remocao")
    coordenadas = selecionados[["longitude", "latitude"]].astype(float).to_numpy()
    ordens = selecionados["ordem_remocao"].astype(int).to_numpy()
    max_ordem = int(ordens.max())

    figura, eixo = ox.plot_graph(
        grafo,
        show=False,
        close=False,
        node_size=0,
        edge_color="#c4cbd3",
        edge_linewidth=0.45,
        bgcolor="white",
    )
    pontos = eixo.scatter(
        coordenadas[:, 0], coordenadas[:, 1],
        c=ordens,
        cmap="RdYlBu",
        norm=Normalize(1, max_ordem),
        s=32,
        edgecolors="#20252b",
        linewidths=0.35,
        zorder=4,
    )
    barra = figura.colorbar(pontos, ax=eixo, fraction=0.035, pad=0.02)
    barra.set_label("Posição na ordem de remoção (1 = selecionado primeiro)")
    eixo.set_title(titulo)
    figura.tight_layout()

    sufixo = f"{estrategia}_rep{repeticao}" if repeticao is not None else estrategia
    caminho = PASTA_SAIDA / f"nos_{sufixo}.png"
    figura.savefig(caminho, dpi=250, bbox_inches="tight", facecolor="white")
    plt.close(figura)
    return caminho


def main() -> None:
    if not ARQUIVO_GRAFO.exists():
        raise FileNotFoundError(f"Grafo não encontrado: {ARQUIVO_GRAFO}")
    if not ARQUIVO_NOS.exists():
        raise FileNotFoundError(
            f"CSV não encontrado: {ARQUIVO_NOS}. Gere primeiro os resultados da análise."
        )

    grafo = nx.read_graphml(ARQUIVO_GRAFO)
    for _, dados_no in grafo.nodes(data=True):
        dados_no["x"] = float(dados_no["x"])
        dados_no["y"] = float(dados_no["y"])
    for _, _, _, dados_aresta in grafo.edges(keys=True, data=True):
        if isinstance(dados_aresta.get("geometry"), str):
            dados_aresta["geometry"] = wkt.loads(dados_aresta["geometry"])

    dados = pd.read_csv(ARQUIVO_NOS)
    PASTA_SAIDA.mkdir(parents=True, exist_ok=True)
    for estrategia, repeticao, titulo in ESTRATEGIAS:
        caminho = plotar(grafo, dados, estrategia, repeticao, titulo)
        print(f"Mapa salvo em: {caminho}")


if __name__ == "__main__":
    main()
