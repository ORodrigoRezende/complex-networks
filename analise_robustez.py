"""Robustez da rede viária dirigida por remoção progressiva de nós.

Executar na raiz do projeto: python3 analise_robustez.py
Resultados: resultados/robustez_direcionada.csv e .png
"""

from pathlib import Path
import random
from time import perf_counter

import matplotlib.pyplot as plt
import networkx as nx
import pandas as pd


PASTA = Path(__file__).resolve().parent
ARQUIVO_GRAFO = PASTA / "dados" / "sao_joao_del_rei.graphml"
PASTA_RESULTADOS = PASTA / "resultados"

# "length" mede caminhos em metros. Use None para tratar cada trecho como 1.
ATRIBUTO_DISTANCIA = "length"
REPETICOES_ALEATORIAS = 20
SEMENTE = 42
# Avalia a eficiência a cada percentual removido (1 = cada 1%).
INTERVALO_PERCENTUAL = 5


def eficiencia_global_dirigida(grafo: nx.DiGraph, peso: str | None) -> float:
    """Média de 1/distância mínima sobre pares ordenados; inalcançáveis valem 0."""
    n = grafo.number_of_nodes()
    if n < 2:
        return 0.0

    soma = 0.0
    for origem, distancias in nx.all_pairs_dijkstra_path_length(
        grafo, weight=peso
    ):
        soma += sum(1.0 / distancia for destino, distancia in distancias.items()
                    if destino != origem and distancia > 0)
    return soma / (n * (n - 1))


def centralidades(grafo: nx.MultiDiGraph, estrategia: str, peso: str | None):
    if estrategia == "degree":
        valores = dict(grafo.degree())
    elif estrategia == "betweenness":
        valores = nx.betweenness_centrality(grafo, weight=peso, normalized=True)
    elif estrategia == "closeness":
        # No grafo dirigido, closeness padrão mede distâncias que chegam ao nó.
        valores = nx.closeness_centrality(grafo, distance=peso, wf_improved=True)
    else:
        raise ValueError(f"Estratégia desconhecida: {estrategia}")
    return sorted(grafo.nodes, key=lambda no: (-valores[no], str(no)))


def checkpoints(n: int) -> list[int]:
    intervalo = max(1, round(n * INTERVALO_PERCENTUAL / 100))
    pontos = list(range(0, n, intervalo))
    if not pontos or pontos[-1] != n:
        pontos.append(n)
    return pontos


def simular(grafo: nx.MultiDiGraph, ordem: list, estrategia: str,
            repeticao: int | None, peso: str | None) -> tuple[list[dict], float]:
    inicio = perf_counter()
    atual = grafo.copy()
    pontos = set(checkpoints(grafo.number_of_nodes()))
    registros = []
    removidos = 0
    if 0 in pontos:
        registros.append({"estrategia": estrategia, "repeticao": repeticao,
                          "nos_removidos": 0, "fracao_removida": 0.0,
                          "eficiencia_global": eficiencia_global_dirigida(atual, peso)})
    for no in ordem:
        if no in atual:
            atual.remove_node(no)
            removidos += 1
        if removidos in pontos:
            registros.append({
                "estrategia": estrategia,
                "repeticao": repeticao,
                "nos_removidos": removidos,
                "fracao_removida": removidos / grafo.number_of_nodes(),
                "eficiencia_global": eficiencia_global_dirigida(atual, peso),
            })
    return registros, perf_counter() - inicio


def registros_ordem_remocao(grafo: nx.MultiDiGraph, ordem: list,
                             estrategia: str, repeticao: int | None) -> list[dict]:
    """Guarda a identidade e as coordenadas dos nós na sequência de remoção."""
    total = grafo.number_of_nodes()
    registros = []
    for posicao, no in enumerate(ordem, start=1):
        atributos = grafo.nodes[no]
        registros.append({
            "estrategia": estrategia,
            "repeticao": repeticao,
            "ordem_remocao": posicao,
            "fracao_removida": posicao / total,
            "node_id": no,
            "longitude": atributos.get("x"),
            "latitude": atributos.get("y"),
        })
    return registros


def main() -> None:
    if not ARQUIVO_GRAFO.exists():
        raise FileNotFoundError(
            f"Grafo não encontrado: {ARQUIVO_GRAFO}. Gere-o primeiro pelo script do projeto."
        )
    grafo = nx.read_graphml(ARQUIVO_GRAFO)
    if not grafo.is_directed():
        raise ValueError("O GraphML carregado não é dirigido.")
    if not grafo.is_multigraph():
        grafo = nx.MultiDiGraph(grafo)
    if ATRIBUTO_DISTANCIA is not None:
        for u, v, chave, dados in grafo.edges(keys=True, data=True):
            if ATRIBUTO_DISTANCIA not in dados:
                raise ValueError(f"Aresta ({u}, {v}, {chave}) sem atributo "
                                 f"{ATRIBUTO_DISTANCIA!r}.")
            try:
                dados[ATRIBUTO_DISTANCIA] = float(dados[ATRIBUTO_DISTANCIA])
            except (TypeError, ValueError) as erro:
                raise ValueError(
                    f"Aresta ({u}, {v}, {chave}) tem valor não numérico "
                    f"para {ATRIBUTO_DISTANCIA!r}: "
                    f"{dados[ATRIBUTO_DISTANCIA]!r}."
                ) from erro

    n = grafo.number_of_nodes()
    print(f"Grafo dirigido: {n} nós, {grafo.number_of_edges()} arestas")
    print("Distância:", "número de trechos" if ATRIBUTO_DISTANCIA is None
          else f"atributo {ATRIBUTO_DISTANCIA!r} (metros)")
    linhas = []
    ordens = []
    tempos = []
    inicio_total = perf_counter()
    for estrategia in ("degree", "betweenness", "closeness"):
        print(f"Simulando remoção direcionada por {estrategia}...")
        inicio_centralidade = perf_counter()
        ordem = centralidades(grafo, estrategia, ATRIBUTO_DISTANCIA)
        duracao_centralidade = perf_counter() - inicio_centralidade
        ordens.extend(registros_ordem_remocao(grafo, ordem, estrategia, None))
        registros, duracao_simulacao = simular(
            grafo, ordem, estrategia, None, ATRIBUTO_DISTANCIA
        )
        linhas.extend(registros)
        tempos.append({
            "estrategia": estrategia, "repeticao": None,
            "tempo_centralidade_segundos": duracao_centralidade,
            "tempo_simulacao_segundos": duracao_simulacao,
            "tempo_total_segundos": duracao_centralidade + duracao_simulacao,
        })
        print(f"  centralidade: {duracao_centralidade:.1f}s; "
              f"simulação: {duracao_simulacao:.1f}s")

    gerador = random.Random(SEMENTE)
    print(f"Simulando {REPETICOES_ALEATORIAS} remoções aleatórias...")
    nos = list(grafo.nodes)
    for repeticao in range(1, REPETICOES_ALEATORIAS + 1):
        ordem = nos.copy()
        gerador.shuffle(ordem)
        ordens.extend(registros_ordem_remocao(grafo, ordem, "random", repeticao))
        registros, duracao_simulacao = simular(
            grafo, ordem, "random", repeticao, ATRIBUTO_DISTANCIA
        )
        linhas.extend(registros)
        tempos.append({
            "estrategia": "random", "repeticao": repeticao,
            "tempo_centralidade_segundos": 0.0,
            "tempo_simulacao_segundos": duracao_simulacao,
            "tempo_total_segundos": duracao_simulacao,
        })
        print(f"  repetição {repeticao}/{REPETICOES_ALEATORIAS}: "
              f"{duracao_simulacao:.1f}s")

    duracao_total = perf_counter() - inicio_total

    PASTA_RESULTADOS.mkdir(exist_ok=True)
    dados = pd.DataFrame(linhas)
    caminho_csv = PASTA_RESULTADOS / "robustez_direcionada.csv"
    dados.to_csv(caminho_csv, index=False)
    caminho_ordens = PASTA_RESULTADOS / "ordens_remocao.csv"
    pd.DataFrame(ordens).to_csv(caminho_ordens, index=False)
    caminho_tempos = PASTA_RESULTADOS / "tempos_execucao.csv"
    pd.DataFrame(tempos).to_csv(caminho_tempos, index=False)

    resumo = (dados.loc[dados.estrategia.eq("random")]
              .groupby(["nos_removidos", "fracao_removida"], as_index=False)
              .eficiencia_global.agg(eficiencia_global="mean", desvio_padrao="std"))
    resumo["estrategia"] = "random"
    dados_plot = pd.concat(
        [dados.loc[~dados.estrategia.eq("random"),
                   ["nos_removidos", "fracao_removida", "eficiencia_global", "estrategia"]],
         resumo[["nos_removidos", "fracao_removida", "eficiencia_global", "estrategia"]]],
        ignore_index=True,
    )

    fig, ax = plt.subplots(figsize=(9, 6))
    rotulos = {"random": "Aleatória (média)", "degree": "Degree",
               "betweenness": "Betweenness", "closeness": "Closeness"}
    for estrategia, serie in dados_plot.groupby("estrategia"):
        serie = serie.sort_values("fracao_removida")
        ax.plot(serie.fracao_removida * 100, serie.eficiencia_global,
                label=rotulos[estrategia])
    if not resumo.empty:
        resumo = resumo.sort_values("fracao_removida")
        desvio = resumo.desvio_padrao.fillna(0)
        ax.fill_between(resumo.fracao_removida * 100,
                        (resumo.eficiencia_global - desvio).clip(lower=0),
                        resumo.eficiencia_global + desvio, alpha=0.15)
    ax.set(xlabel="Nós removidos (%)", ylabel="Eficiência global dirigida",
           title="Robustez da rede viária de São João del-Rei")
    ax.set_xlim(0, 100)
    ax.set_ylim(bottom=0)
    ax.grid(alpha=0.25)
    ax.legend()
    fig.tight_layout()
    caminho_figura = PASTA_RESULTADOS / "robustez_direcionada.png"
    fig.savefig(caminho_figura, dpi=200)
    plt.close(fig)
    print(f"CSV salvo em: {caminho_csv}")
    print(f"Ordens de remoção e coordenadas salvas em: {caminho_ordens}")
    print(f"Tempos por estratégia salvos em: {caminho_tempos}")
    print(f"Gráfico salvo em: {caminho_figura}")
    print(f"Tempo total da análise (sem salvar arquivos): {duracao_total:.1f}s")


if __name__ == "__main__":
    main()
