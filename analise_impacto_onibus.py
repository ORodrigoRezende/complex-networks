"""Impacto da remoção dos nós críticos (primeiro 1%) sobre as linhas de ônibus.

Cruza os nós do primeiro 1% de cada estratégia da análise de robustez com o
grafo unido (ruas + paradas) gerado em RedeOnibus/. Para cada estratégia:

  - linhas interceptadas: a rota passa por algum nó removido;
  - linhas rompidas sem desvio: algum trecho entre duas paradas consecutivas
    perde a ligação, ou seja, não existe outro caminho dirigido entre elas
    na malha viária sem os nós removidos.

Uso (na raiz do projeto):
    python3 analise_impacto_onibus.py

Saídas em resultados/impacto_onibus_1_porcento/:
    resumo_estrategias_onibus.csv, gargalos_betweenness_onibus.csv,
    corredores_mais_linhas.csv e impacto_multimodal_1_porcento.png
"""

from __future__ import annotations

import ast
from collections import defaultdict
from dataclasses import dataclass, field
import re

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
import networkx as nx
import numpy as np
import pandas as pd

from comum import (
    ARQUIVO_GRAFO_ONIBUS,
    ARQUIVO_NOS_1PCT,
    ARQUIVO_ROBUSTEZ,
    PASTA_RESULTADOS,
    exigir_arquivo,
)


PASTA_SAIDA = PASTA_RESULTADOS / "impacto_onibus_1_porcento"
TIPOS_ARTIFICIAIS = ("acesso", "linha")  # arestas criadas pelo RedeOnibus, não são ruas
ESTRATEGIAS = ("betweenness", "closeness", "degree", "random")


@dataclass
class RedeOnibus:
    """Linhas de ônibus projetadas sobre os nós e arestas da malha viária."""
    nos_por_linha: dict[str, set[str]] = field(default_factory=lambda: defaultdict(set))
    linhas_por_no: dict[str, set[str]] = field(default_factory=lambda: defaultdict(set))
    trechos_por_no: dict[str, int] = field(default_factory=lambda: defaultdict(int))
    linhas_por_aresta: dict[tuple[str, str], set[str]] = field(default_factory=lambda: defaultdict(set))
    # cada trecho: (nó inicial, nó final, conjunto de nós percorridos)
    trechos_por_linha: dict[str, list[tuple[str, str, set[str]]]] = field(
        default_factory=lambda: defaultdict(list)
    )

    @property
    def total_linhas(self) -> int:
        return len(self.nos_por_linha)

    @property
    def total_trechos(self) -> int:
        return sum(len(t) for t in self.trechos_por_linha.values())


def nomes_das_vias(grafo: nx.MultiDiGraph, no: str) -> list[str]:
    nomes: set[str] = set()
    arestas = list(grafo.in_edges(no, data=True)) + list(grafo.out_edges(no, data=True))
    for _, _, dados in arestas:
        if dados.get("tipo") in TIPOS_ARTIFICIAIS:
            continue
        bruto = dados.get("name") or dados.get("ref")
        if not bruto:
            continue
        texto = str(bruto)
        # o OSMnx salva vias com mais de um nome como lista em texto
        if texto.startswith("["):
            nomes.update(str(item) for item in ast.literal_eval(texto) if item)
        else:
            nomes.add(texto)
    return sorted(nomes)


def polilinha(grafo: nx.MultiDiGraph, u: str, v: str, dados: dict) -> tuple[list[float], list[float]]:
    geometria = dados.get("geometry")
    if geometria:
        pontos = re.findall(r"(-?\d+\.?\d*) (-?\d+\.?\d*)", str(geometria))
        if pontos:
            return [float(x) for x, _ in pontos], [float(y) for _, y in pontos]
    return (
        [float(grafo.nodes[u]["x"]), float(grafo.nodes[v]["x"])],
        [float(grafo.nodes[u]["y"]), float(grafo.nodes[v]["y"])],
    )


def subgrafo_viario(grafo: nx.MultiDiGraph) -> tuple[nx.DiGraph, dict]:
    """DiGraph só com as ruas; entre arestas paralelas fica a mais curta."""
    viario = nx.DiGraph()
    geometria: dict[tuple[str, str], dict] = {}
    for u, v, dados in grafo.edges(data=True):
        if dados.get("tipo") in TIPOS_ARTIFICIAIS:
            continue
        comprimento = float(dados.get("length", 0.0))
        if not viario.has_edge(u, v) or viario[u][v]["length"] > comprimento:
            viario.add_edge(u, v, length=comprimento)
            geometria[(u, v)] = dados
    return viario, geometria


def mapear_linhas(grafo: nx.MultiDiGraph) -> RedeOnibus:
    rede = RedeOnibus()
    for _, _, dados in grafo.edges(data=True):
        if dados.get("tipo") != "linha":
            continue
        linha = str(dados["linha"])
        caminho = str(dados.get("caminho", "")).split()
        if not caminho:
            continue
        nos = set(caminho)
        rede.trechos_por_linha[linha].append((caminho[0], caminho[-1], nos))
        for no in nos:
            rede.nos_por_linha[linha].add(no)
            rede.linhas_por_no[no].add(linha)
            rede.trechos_por_no[no] += 1
        for a, b in zip(caminho, caminho[1:]):
            rede.linhas_por_aresta[(a, b)].add(linha)
    return rede


def avaliar_remocao(rede: RedeOnibus, viario: nx.DiGraph, removidos: set[str]) -> tuple[int, int, int, int]:
    """Retorna (linhas interceptadas, trechos interceptados, linhas rompidas, trechos rompidos)."""
    linhas_interceptadas = sum(1 for nos in rede.nos_por_linha.values() if nos & removidos)
    trechos_interceptados = sum(
        1 for trechos in rede.trechos_por_linha.values() for _, _, nos in trechos if nos & removidos
    )

    reduzido = viario.copy()
    reduzido.remove_nodes_from(removidos)
    linhas_rompidas = 0
    trechos_rompidos = 0
    for trechos in rede.trechos_por_linha.values():
        rompeu = False
        for inicio, fim, nos in trechos:
            if not (nos & removidos):
                continue
            if inicio in removidos or fim in removidos or not nx.has_path(reduzido, inicio, fim):
                rompeu = True
                trechos_rompidos += 1
        if rompeu:
            linhas_rompidas += 1
    return linhas_interceptadas, trechos_interceptados, linhas_rompidas, trechos_rompidos


def linha_resumo(estrategia: str, n_nos: int, queda: float, rede: RedeOnibus,
                 media: np.ndarray, desvio: np.ndarray, casas: int | None) -> dict:
    """Monta uma linha do CSV de resumo. `casas=None` mantém os valores sem arredondar."""
    def arred(valor: float) -> float:
        return float(valor) if casas is None else round(float(valor), casas)

    def pct(valor: float, total: int) -> float:
        return round(100.0 * float(valor) / total, 2)

    li, ti, lr, tr = media
    return {
        "estrategia": estrategia,
        "nos_removidos": n_nos,
        "queda_eficiencia_viaria_pct": round(queda, 2),
        "linhas_interceptadas_media": arred(li),
        "linhas_interceptadas_dp": arred(desvio[0]),
        "linhas_interceptadas_pct": pct(li, rede.total_linhas),
        "trechos_interceptados_media": arred(ti),
        "trechos_interceptados_pct": pct(ti, rede.total_trechos),
        "linhas_rompidas_sem_desvio_media": arred(lr),
        "linhas_rompidas_sem_desvio_dp": arred(desvio[2]),
        "linhas_rompidas_sem_desvio_pct": pct(lr, rede.total_linhas),
        "trechos_rompidos_sem_desvio_media": arred(tr),
        "trechos_rompidos_sem_desvio_pct": pct(tr, rede.total_trechos),
    }


def resumo_por_estrategia(rede: RedeOnibus, viario: nx.DiGraph, nos_1pct: pd.DataFrame,
                          robustez: pd.DataFrame) -> pd.DataFrame:
    n_1pct = int(nos_1pct.loc[nos_1pct["estrategia"] == "betweenness", "node_id"].nunique())

    # queda da eficiência viária com 1% removido, para comparar com o efeito nos ônibus
    e0 = float(robustez.loc[robustez["nos_removidos"] == 0, "eficiencia_global"].iloc[0])
    queda = {}
    for est in ESTRATEGIAS:
        filtro = (robustez["estrategia"] == est) & (robustez["nos_removidos"] == n_1pct)
        queda[est] = 100.0 * (1.0 - float(robustez.loc[filtro, "eficiencia_global"].mean()) / e0)

    registros = []
    for est in ("betweenness", "closeness", "degree"):
        removidos = set(nos_1pct.loc[nos_1pct["estrategia"] == est, "node_id"])
        resultado = np.array(avaliar_remocao(rede, viario, removidos), dtype=float)
        registros.append(
            linha_resumo(est, len(removidos), queda[est], rede, resultado, np.zeros(4), None)
        )

    # na aleatória, média e desvio padrão entre as repetições
    aleatoria = nos_1pct.loc[nos_1pct["estrategia"] == "random"]
    repeticoes = sorted(aleatoria["repeticao"].dropna().unique())
    amostras = np.array([
        avaliar_remocao(rede, viario, set(aleatoria.loc[aleatoria["repeticao"] == r, "node_id"]))
        for r in repeticoes
    ], dtype=float)
    registros.append(linha_resumo(
        "random", n_1pct, queda["random"], rede, amostras.mean(axis=0), amostras.std(axis=0), 2
    ))
    return pd.DataFrame(registros)


def detalhar_betweenness(grafo, rede: RedeOnibus, nos_1pct: pd.DataFrame) -> pd.DataFrame:
    selecionados = nos_1pct.loc[nos_1pct["estrategia"] == "betweenness"].sort_values("ordem_remocao")
    registros = []
    for _, linha in selecionados.iterrows():
        no = str(linha["node_id"])
        linhas = sorted(rede.linhas_por_no.get(no, set()))
        registros.append({
            "ordem_remocao": int(linha["ordem_remocao"]),
            "node_id": no,
            "latitude": float(linha["latitude"]),
            "longitude": float(linha["longitude"]),
            "vias": " / ".join(nomes_das_vias(grafo, no)),
            "num_linhas_onibus": len(linhas),
            "num_trechos_onibus": int(rede.trechos_por_no.get(no, 0)),
            "linhas": "; ".join(linhas),
        })
    return pd.DataFrame(registros)


def ranking_corredores(grafo, rede: RedeOnibus, nos_1pct: pd.DataFrame, quantidade: int = 30) -> pd.DataFrame:
    """Nós viários por onde passam mais linhas de ônibus."""
    top_bw = set(nos_1pct.loc[nos_1pct["estrategia"] == "betweenness", "node_id"].astype(str))
    top_cl = set(nos_1pct.loc[nos_1pct["estrategia"] == "closeness", "node_id"])
    ordenados = sorted(
        rede.linhas_por_no.items(),
        key=lambda item: (-len(item[1]), -rede.trechos_por_no[item[0]], item[0]),
    )
    registros = []
    for no, linhas in ordenados[:quantidade]:
        registros.append({
            "node_id": no,
            "latitude": float(grafo.nodes[no]["y"]),
            "longitude": float(grafo.nodes[no]["x"]),
            "vias": " / ".join(nomes_das_vias(grafo, no)),
            "num_linhas_onibus": len(linhas),
            "num_trechos_onibus": int(rede.trechos_por_no[no]),
            "no_top1pct_betweenness": no in top_bw,
            "no_top1pct_closeness": no in top_cl,
        })
    return pd.DataFrame(registros)


def painel_mapa(eixo, grafo, rede: RedeOnibus, geometria: dict, df_bw: pd.DataFrame) -> None:
    """Malha viária com a espessura proporcional ao número de linhas + nós críticos."""
    max_linhas = max((len(v) for v in rede.linhas_por_aresta.values()), default=1)
    for (u, v), dados in geometria.items():
        xs, ys = polilinha(grafo, u, v, dados)
        qtd = max(len(rede.linhas_por_aresta.get((u, v), set())),
                  len(rede.linhas_por_aresta.get((v, u), set())))
        if qtd > 0:
            eixo.plot(
                xs, ys,
                color="#2b6cb0",
                lw=0.8 + 2.4 * (qtd / max_linhas),
                alpha=0.35 + 0.55 * (qtd / max_linhas),
                zorder=2,
                solid_capstyle="round",
            )
        else:
            eixo.plot(xs, ys, color="#d0d5dd", lw=0.45, zorder=1)

    com_onibus = df_bw.loc[df_bw["num_linhas_onibus"] > 0]
    sem_onibus = df_bw.loc[df_bw["num_linhas_onibus"] == 0]
    if not sem_onibus.empty:
        eixo.scatter(sem_onibus["longitude"], sem_onibus["latitude"],
                     s=38, color="#f59e0b", edgecolor="#1f2937", lw=0.5, zorder=4)
    if not com_onibus.empty:
        eixo.scatter(com_onibus["longitude"], com_onibus["latitude"],
                     s=42 + 7.5 * com_onibus["num_linhas_onibus"],
                     color="#dc2626", edgecolor="white", lw=0.6, zorder=5)

    eixo.set_title("(a) Corredores de ônibus e nós críticos (top 1% Betweenness)",
                   fontsize=11, fontweight="bold")
    eixo.set_aspect("equal")
    eixo.axis("off")
    eixo.legend(
        handles=[
            Line2D([], [], color="#2b6cb0", lw=2.4, label="Corredores de ônibus (espessura = nº de linhas)"),
            Line2D([], [], marker="o", ls="", color="#dc2626", markeredgecolor="white",
                   markersize=7, label=f"Top 1% Betweenness com ônibus ({len(com_onibus)} nós)"),
            Line2D([], [], marker="o", ls="", color="#f59e0b", markeredgecolor="#1f2937",
                   markersize=6, label=f"Top 1% Betweenness sem ônibus ({len(sem_onibus)} nós)"),
        ],
        loc="lower left",
        fontsize=8,
        framealpha=0.92,
    )


def painel_barras(eixo, df_resumo: pd.DataFrame) -> None:
    rotulos = {
        "betweenness": "Betweenness",
        "closeness": "Closeness",
        "degree": "Degree",
        "random": "Aleatória\n(média)",
    }
    series = [
        ("linhas_interceptadas_pct", "Linhas c/ rota interceptada (%)", "#3b82f6"),
        ("linhas_rompidas_sem_desvio_pct", "Linhas rompidas sem desvio (%)", "#dc2626"),
        ("queda_eficiencia_viaria_pct", "Queda na eficiência viária (%)", "#4b5563"),
    ]
    tabela = df_resumo.set_index("estrategia").loc[list(ESTRATEGIAS)]
    x = np.arange(len(ESTRATEGIAS))
    largura = 0.26

    for deslocamento, (coluna, legenda, cor) in zip((-largura, 0, largura), series):
        barras = eixo.bar(x + deslocamento, tabela[coluna], largura, label=legenda, color=cor)
        for barra in barras:
            valor = barra.get_height()
            texto = f"{valor:.0f}%" if abs(valor - round(valor)) < 0.05 else f"{valor:.1f}%"
            eixo.annotate(
                texto,
                xy=(barra.get_x() + barra.get_width() / 2, valor),
                xytext=(0, 3),
                textcoords="offset points",
                ha="center",
                va="bottom",
                fontsize=7.5,
            )

    n_nos = int(tabela["nos_removidos"].iloc[0])
    eixo.set_xticks(x)
    eixo.set_xticklabels([rotulos[e] for e in ESTRATEGIAS], fontsize=9.5)
    eixo.set_ylabel("Impacto percentual (%)", fontsize=10)
    eixo.set_ylim(0, 114)
    eixo.grid(axis="y", alpha=0.25)
    eixo.set_title(f"(b) Impacto da remoção do primeiro 1% dos nós ({n_nos} interseções)",
                   fontsize=11, fontweight="bold")
    eixo.legend(loc="upper right", fontsize=8.5, framealpha=0.92)


def main() -> None:
    exigir_arquivo(ARQUIVO_GRAFO_ONIBUS, "Rode antes o RedeOnibus/unir_grafos.py")
    exigir_arquivo(ARQUIVO_NOS_1PCT, "Rode antes o analise_robustez.py")
    exigir_arquivo(ARQUIVO_ROBUSTEZ, "Rode antes o analise_robustez.py")

    PASTA_SAIDA.mkdir(parents=True, exist_ok=True)
    grafo = nx.read_graphml(ARQUIVO_GRAFO_ONIBUS)
    nos_1pct = pd.read_csv(ARQUIVO_NOS_1PCT, dtype={"node_id": str})
    robustez = pd.read_csv(ARQUIVO_ROBUSTEZ)

    viario, geometria = subgrafo_viario(grafo)
    rede = mapear_linhas(grafo)

    df_resumo = resumo_por_estrategia(rede, viario, nos_1pct, robustez)
    df_bw = detalhar_betweenness(grafo, rede, nos_1pct)
    df_corredores = ranking_corredores(grafo, rede, nos_1pct)
    df_resumo.to_csv(PASTA_SAIDA / "resumo_estrategias_onibus.csv", index=False)
    df_bw.to_csv(PASTA_SAIDA / "gargalos_betweenness_onibus.csv", index=False)
    df_corredores.to_csv(PASTA_SAIDA / "corredores_mais_linhas.csv", index=False)

    fig, (ax_mapa, ax_barras) = plt.subplots(
        1, 2, figsize=(14.5, 6.8), dpi=250, gridspec_kw={"width_ratios": [1.18, 1.0]}
    )
    painel_mapa(ax_mapa, grafo, rede, geometria, df_bw)
    painel_barras(ax_barras, df_resumo)
    fig.tight_layout()
    fig.savefig(PASTA_SAIDA / "impacto_multimodal_1_porcento.png", bbox_inches="tight", facecolor="white")
    plt.close(fig)

    total_viarios = viario.number_of_nodes()
    nos_com_onibus = len(rede.linhas_por_no)
    com_onibus = int((df_bw["num_linhas_onibus"] > 0).sum())
    print(
        f"Nós viários percorridos pelas {rede.total_linhas} linhas: "
        f"{nos_com_onibus}/{total_viarios} ({100.0 * nos_com_onibus / total_viarios:.1f}%)"
    )
    print(f"Top 1% Betweenness que interceptam linhas de ônibus: {com_onibus}/{len(df_bw)} nós")
    print(f"\nResumo por estratégia (1% = {int(df_resumo['nos_removidos'].iloc[0])} nós removidos):")
    print(df_resumo.to_string(index=False))
    print("\nTop 10 interseções com maior número de linhas de ônibus:")
    print(df_corredores.head(10).to_string(index=False))
    print(f"\nArquivos salvos em: {PASTA_SAIDA}")


if __name__ == "__main__":
    main()
