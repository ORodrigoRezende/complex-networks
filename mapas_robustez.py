"""Mapas da importância dos nós segundo cada estratégia de remoção.

Gera três conjuntos de figuras a partir das ordens salvas pelo
analise_robustez.py:

  mapas_importancia/          nós coloridos pela posição na ordem de remoção
  mapas_importancia_arestas/  cada trecho herda a cor do extremo mais importante
  mapas_nos_1_porcento/       só os nós do primeiro 1% removido

Uso (na raiz do projeto):
    python3 mapas_robustez.py
"""

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import osmnx as ox
import pandas as pd
from matplotlib.colors import Normalize

from comum import (
    ARQUIVO_NOS_1PCT,
    ARQUIVO_ORDENS,
    PASTA_EXPERIMENTO,
    carregar_grafo_para_plot,
    exigir_arquivo,
)


TITULOS = {
    "betweenness": "Betweenness centrality",
    "degree": "Degree centrality",
    "closeness": "Closeness centrality",
}
# repetição aleatória usada como exemplo no mapa do primeiro 1%
REPETICAO_ALEATORIA_EXEMPLO = 1
COLORMAP = "RdYlBu"
ROTULOS_BARRA = ["0%\nmais importante", "25%", "50%", "75%", "100%\nmenos importante"]

PASTA_MAPAS_NOS = PASTA_EXPERIMENTO / "mapas_importancia"
PASTA_MAPAS_ARESTAS = PASTA_EXPERIMENTO / "mapas_importancia_arestas"
PASTA_MAPAS_1PCT = PASTA_EXPERIMENTO / "mapas_nos_1_porcento"


def fracao_por_no(ordens: pd.DataFrame, estrategia: str) -> pd.Series:
    """Fração da rede já removida quando cada nó sai (0 = primeiro a sair)."""
    ranking = ordens.loc[ordens["estrategia"].eq(estrategia)].copy()
    ranking["node_id"] = ranking["node_id"].astype(str)
    return ranking.drop_duplicates("node_id").set_index("node_id")["fracao_removida"].astype(float)


def salvar(figura, caminho: Path) -> Path:
    figura.savefig(caminho, dpi=250, bbox_inches="tight", facecolor="white")
    plt.close(figura)
    return caminho


def mapa_nos(grafo, ordens: pd.DataFrame, estrategia: str) -> Path:
    fracoes = fracao_por_no(ordens, estrategia)
    nos = [no for no in grafo.nodes if str(no) in fracoes.index]
    if not nos:
        raise ValueError(f"Nenhum nó do grafo corresponde a {estrategia}.")

    posicoes = np.array([[float(grafo.nodes[no]["x"]), float(grafo.nodes[no]["y"])] for no in nos])
    cores = fracoes.loc[[str(no) for no in nos]]

    figura, eixo = ox.plot_graph(
        grafo, show=False, close=False, node_size=0,
        edge_color="#aeb7c2", edge_linewidth=0.45, bgcolor="white",
    )
    pontos = eixo.scatter(
        posicoes[:, 0], posicoes[:, 1],
        c=cores.to_numpy(), cmap=COLORMAP, norm=Normalize(0, 1),
        s=9, linewidths=0, zorder=3,
    )
    barra = figura.colorbar(pontos, ax=eixo, fraction=0.035, pad=0.02)
    barra.set_label("Fração da rede removida quando o nó é selecionado")
    barra.set_ticks([0, 0.25, 0.5, 0.75, 1])
    barra.set_ticklabels(ROTULOS_BARRA)
    eixo.set_title(TITULOS[estrategia])
    figura.tight_layout()
    return salvar(figura, PASTA_MAPAS_NOS / f"nos_{estrategia}.png")


def mapa_arestas(grafo, ordens: pd.DataFrame, estrategia: str) -> Path:
    fracoes = fracao_por_no(ordens, estrategia).to_dict()
    arestas = ox.graph_to_gdfs(grafo, nodes=False, fill_edge_geometry=True).copy()
    # o trecho fica com a prioridade do extremo removido antes
    arestas["ordem_normalizada"] = [
        min(fracoes.get(str(origem), 1.0), fracoes.get(str(destino), 1.0))
        for origem, destino, _ in arestas.index
    ]

    figura, eixo = plt.subplots(figsize=(11, 11))
    arestas.plot(
        ax=eixo, column="ordem_normalizada", cmap=COLORMAP, norm=Normalize(0, 1),
        linewidth=1.15, legend=False, zorder=2,
    )
    mapeador = plt.cm.ScalarMappable(norm=Normalize(0, 1), cmap=COLORMAP)
    mapeador.set_array([])
    barra = figura.colorbar(mapeador, ax=eixo, fraction=0.035, pad=0.02)
    barra.set_label("Prioridade herdada do nó mais importante na extremidade")
    barra.set_ticks([0, 0.25, 0.5, 0.75, 1])
    barra.set_ticklabels(ROTULOS_BARRA)
    eixo.set_title(TITULOS[estrategia])
    eixo.set_axis_off()
    figura.tight_layout()
    return salvar(figura, PASTA_MAPAS_ARESTAS / f"arestas_{estrategia}.png")


def mapa_primeiro_1pct(grafo, nos_1pct: pd.DataFrame, estrategia: str,
                       repeticao: int | None, titulo: str) -> Path:
    selecionados = nos_1pct.loc[nos_1pct["estrategia"].eq(estrategia)].copy()
    if repeticao is not None:
        selecionados = selecionados.loc[
            pd.to_numeric(selecionados["repeticao"], errors="coerce").eq(repeticao)
        ]
    if selecionados.empty:
        raise ValueError(f"Não há nós para {estrategia}, repetição {repeticao}.")

    selecionados = selecionados.sort_values("ordem_remocao")
    coordenadas = selecionados[["longitude", "latitude"]].astype(float).to_numpy()
    ordens = selecionados["ordem_remocao"].astype(int).to_numpy()

    figura, eixo = ox.plot_graph(
        grafo, show=False, close=False, node_size=0,
        edge_color="#c4cbd3", edge_linewidth=0.45, bgcolor="white",
    )
    pontos = eixo.scatter(
        coordenadas[:, 0], coordenadas[:, 1],
        c=ordens, cmap=COLORMAP, norm=Normalize(1, int(ordens.max())),
        s=32, edgecolors="#20252b", linewidths=0.35, zorder=4,
    )
    barra = figura.colorbar(pontos, ax=eixo, fraction=0.035, pad=0.02)
    barra.set_label("Posição na ordem de remoção (1 = selecionado primeiro)")
    eixo.set_title(titulo)
    figura.tight_layout()

    sufixo = f"{estrategia}_rep{repeticao}" if repeticao is not None else estrategia
    return salvar(figura, PASTA_MAPAS_1PCT / f"nos_{sufixo}.png")


def main() -> None:
    dica = "Rode antes o analise_robustez.py"
    exigir_arquivo(ARQUIVO_ORDENS, dica)
    exigir_arquivo(ARQUIVO_NOS_1PCT, dica)

    grafo = carregar_grafo_para_plot()
    ordens = pd.read_csv(ARQUIVO_ORDENS, dtype={"node_id": str})
    nos_1pct = pd.read_csv(ARQUIVO_NOS_1PCT)
    for pasta in (PASTA_MAPAS_NOS, PASTA_MAPAS_ARESTAS, PASTA_MAPAS_1PCT):
        pasta.mkdir(parents=True, exist_ok=True)

    for estrategia in TITULOS:
        print("Mapa salvo em:", mapa_nos(grafo, ordens, estrategia))
    for estrategia in TITULOS:
        print("Mapa salvo em:", mapa_arestas(grafo, ordens, estrategia))

    mapas_1pct = [
        (estrategia, None, f"{estrategia.capitalize()}: nós do primeiro 1%")
        for estrategia in TITULOS
    ]
    mapas_1pct.append((
        "random",
        REPETICAO_ALEATORIA_EXEMPLO,
        f"Aleatória: repetição {REPETICAO_ALEATORIA_EXEMPLO}, primeiro 1%",
    ))
    for estrategia, repeticao, titulo in mapas_1pct:
        print("Mapa salvo em:", mapa_primeiro_1pct(grafo, nos_1pct, estrategia, repeticao, titulo))


if __name__ == "__main__":
    main()
