"""Robustez da rede viária dirigida sob remoção progressiva de nós.

Estratégias de ataque:
  - degree, betweenness e closeness: os nós são removidos do maior para o
    menor valor da centralidade, calculada uma vez no grafo original;
  - random: ordem aleatória, repetida REPETICOES_ALEATORIAS vezes.

A cada INTERVALO_PERCENTUAL % de nós removidos calcula a eficiência global
dirigida, usando o comprimento das vias (metros) como distância.

Uso (na raiz do projeto):
    python3 analise_robustez.py

Saídas em resultados/results_<rep>inte_<intervalo>porcent/:
    robustez_direcionada.csv / .png, ordens_remocao.csv,
    nos_primeiro_1_porcento.csv e tempos_execucao.csv

Atenção: com intervalo de 1% a execução leva horas, já que a eficiência é
um all-pairs Dijkstra repetido ~100 vezes por estratégia.
"""

import random
from time import perf_counter

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import networkx as nx
import pandas as pd

from comum import (
    ARQUIVO_GRAFO,
    ARQUIVO_NOS_1PCT,
    ARQUIVO_ORDENS,
    ARQUIVO_ROBUSTEZ,
    ARQUIVO_TEMPOS,
    INTERVALO_PERCENTUAL,
    PASTA_EXPERIMENTO,
    REPETICOES_ALEATORIAS,
    exigir_arquivo,
)


# "length" mede os caminhos em metros. Com None cada trecho vale 1.
ATRIBUTO_DISTANCIA = "length"
SEMENTE = 42
ESTRATEGIAS_CENTRALIDADE = ("degree", "betweenness", "closeness")


def eficiencia_global_dirigida(grafo: nx.DiGraph, peso: str | None) -> float:
    """Média de 1/d(i, j) sobre todos os pares ordenados (i != j).

    Pares sem caminho contribuem com 0, como na definição de Latora e Marchiori.
    """
    n = grafo.number_of_nodes()
    if n < 2:
        return 0.0

    soma = 0.0
    for origem, distancias in nx.all_pairs_dijkstra_path_length(grafo, weight=peso):
        soma += sum(
            1.0 / distancia
            for destino, distancia in distancias.items()
            if destino != origem and distancia > 0
        )
    return soma / (n * (n - 1))


def ordem_por_centralidade(grafo: nx.MultiDiGraph, estrategia: str, peso: str | None) -> list:
    """Nós ordenados do mais central para o menos central (empate: pelo id)."""
    if estrategia == "degree":
        valores = dict(grafo.degree())
    elif estrategia == "betweenness":
        valores = nx.betweenness_centrality(grafo, weight=peso, normalized=True)
    elif estrategia == "closeness":
        # em grafo dirigido o networkx usa as distâncias que CHEGAM ao nó
        valores = nx.closeness_centrality(grafo, distance=peso, wf_improved=True)
    else:
        raise ValueError(f"Estratégia desconhecida: {estrategia}")
    return sorted(grafo.nodes, key=lambda no: (-valores[no], str(no)))


def pontos_de_avaliacao(n: int) -> list[int]:
    """Quantidades de nós removidos em que a eficiência é medida."""
    passo = max(1, round(n * INTERVALO_PERCENTUAL / 100))
    pontos = list(range(0, n, passo))
    if not pontos or pontos[-1] != n:
        pontos.append(n)
    return pontos


def simular_remocao(grafo: nx.MultiDiGraph, ordem: list, estrategia: str,
                    repeticao: int | None, peso: str | None) -> tuple[list[dict], float]:
    inicio = perf_counter()
    total = grafo.number_of_nodes()
    atual = grafo.copy()
    pontos = set(pontos_de_avaliacao(total))

    def registro(removidos: int) -> dict:
        return {
            "estrategia": estrategia,
            "repeticao": repeticao,
            "nos_removidos": removidos,
            "fracao_removida": removidos / total,
            "eficiencia_global": eficiencia_global_dirigida(atual, peso),
        }

    registros = []
    removidos = 0
    if 0 in pontos:
        registros.append(registro(0))
    for no in ordem:
        if no in atual:
            atual.remove_node(no)
            removidos += 1
        if removidos in pontos:
            registros.append(registro(removidos))
    return registros, perf_counter() - inicio


def registros_ordem_remocao(grafo: nx.MultiDiGraph, ordem: list,
                            estrategia: str, repeticao: int | None) -> list[dict]:
    """Guarda id e coordenadas dos nós na sequência em que foram removidos."""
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


def carregar_grafo() -> nx.MultiDiGraph:
    exigir_arquivo(ARQUIVO_GRAFO, "Rode antes o grafo_sao_joao_del_rei.py")
    grafo = nx.read_graphml(ARQUIVO_GRAFO)
    if not grafo.is_directed():
        raise ValueError("O GraphML carregado não é dirigido.")
    if not grafo.is_multigraph():
        grafo = nx.MultiDiGraph(grafo)

    if ATRIBUTO_DISTANCIA is None:
        return grafo
    # o GraphML lê os atributos como texto
    for u, v, chave, dados in grafo.edges(keys=True, data=True):
        if ATRIBUTO_DISTANCIA not in dados:
            raise ValueError(f"Aresta ({u}, {v}, {chave}) sem atributo {ATRIBUTO_DISTANCIA!r}.")
        try:
            dados[ATRIBUTO_DISTANCIA] = float(dados[ATRIBUTO_DISTANCIA])
        except (TypeError, ValueError) as erro:
            raise ValueError(
                f"Aresta ({u}, {v}, {chave}) tem valor não numérico para "
                f"{ATRIBUTO_DISTANCIA!r}: {dados[ATRIBUTO_DISTANCIA]!r}."
            ) from erro
    return grafo


def salvar_grafico(dados: pd.DataFrame, caminho) -> None:
    """Curvas de eficiência; para a aleatória plota a média com faixa de ±1 DP."""
    resumo = (
        dados.loc[dados.estrategia.eq("random")]
        .groupby(["nos_removidos", "fracao_removida"], as_index=False)
        .eficiencia_global.agg(eficiencia_global="mean", desvio_padrao="std")
    )
    resumo["estrategia"] = "random"
    colunas = ["nos_removidos", "fracao_removida", "eficiencia_global", "estrategia"]
    dados_plot = pd.concat(
        [dados.loc[~dados.estrategia.eq("random"), colunas], resumo[colunas]],
        ignore_index=True,
    )

    rotulos = {
        "random": "Aleatória (média)",
        "degree": "Degree",
        "betweenness": "Betweenness",
        "closeness": "Closeness",
    }
    fig, ax = plt.subplots(figsize=(9, 6))
    for estrategia, serie in dados_plot.groupby("estrategia"):
        serie = serie.sort_values("fracao_removida")
        ax.plot(serie.fracao_removida * 100, serie.eficiencia_global, label=rotulos[estrategia])
    if not resumo.empty:
        resumo = resumo.sort_values("fracao_removida")
        desvio = resumo.desvio_padrao.fillna(0)
        ax.fill_between(
            resumo.fracao_removida * 100,
            (resumo.eficiencia_global - desvio).clip(lower=0),
            resumo.eficiencia_global + desvio,
            alpha=0.15,
        )
    ax.set(
        xlabel="Nós removidos (%)",
        ylabel="Eficiência global dirigida",
        title="Robustez da rede viária de São João del-Rei",
    )
    ax.set_xlim(0, 100)
    ax.set_ylim(bottom=0)
    ax.grid(alpha=0.25)
    ax.legend()
    fig.tight_layout()
    fig.savefig(caminho, dpi=200)
    plt.close(fig)


def main() -> None:
    grafo = carregar_grafo()
    n = grafo.number_of_nodes()
    print(f"Grafo dirigido: {n} nós, {grafo.number_of_edges()} arestas")
    print("Distância:", "número de trechos" if ATRIBUTO_DISTANCIA is None
          else f"atributo {ATRIBUTO_DISTANCIA!r} (metros)")

    curvas, ordens, tempos = [], [], []
    inicio_total = perf_counter()

    for estrategia in ESTRATEGIAS_CENTRALIDADE:
        print(f"Simulando remoção direcionada por {estrategia}...")
        t0 = perf_counter()
        ordem = ordem_por_centralidade(grafo, estrategia, ATRIBUTO_DISTANCIA)
        tempo_centralidade = perf_counter() - t0

        ordens.extend(registros_ordem_remocao(grafo, ordem, estrategia, None))
        registros, tempo_simulacao = simular_remocao(
            grafo, ordem, estrategia, None, ATRIBUTO_DISTANCIA
        )
        curvas.extend(registros)
        tempos.append({
            "estrategia": estrategia,
            "repeticao": None,
            "tempo_centralidade_segundos": tempo_centralidade,
            "tempo_simulacao_segundos": tempo_simulacao,
            "tempo_total_segundos": tempo_centralidade + tempo_simulacao,
        })
        print(f"  centralidade: {tempo_centralidade:.1f}s; simulação: {tempo_simulacao:.1f}s")

    gerador = random.Random(SEMENTE)
    print(f"Simulando {REPETICOES_ALEATORIAS} remoções aleatórias...")
    nos = list(grafo.nodes)
    for repeticao in range(1, REPETICOES_ALEATORIAS + 1):
        ordem = nos.copy()
        gerador.shuffle(ordem)
        ordens.extend(registros_ordem_remocao(grafo, ordem, "random", repeticao))
        registros, tempo_simulacao = simular_remocao(
            grafo, ordem, "random", repeticao, ATRIBUTO_DISTANCIA
        )
        curvas.extend(registros)
        tempos.append({
            "estrategia": "random",
            "repeticao": repeticao,
            "tempo_centralidade_segundos": 0.0,
            "tempo_simulacao_segundos": tempo_simulacao,
            "tempo_total_segundos": tempo_simulacao,
        })
        print(f"  repetição {repeticao}/{REPETICOES_ALEATORIAS}: {tempo_simulacao:.1f}s")

    duracao_total = perf_counter() - inicio_total

    PASTA_EXPERIMENTO.mkdir(parents=True, exist_ok=True)
    dados = pd.DataFrame(curvas)
    dados.to_csv(ARQUIVO_ROBUSTEZ, index=False)
    df_ordens = pd.DataFrame(ordens)
    df_ordens.to_csv(ARQUIVO_ORDENS, index=False)
    pd.DataFrame(tempos).to_csv(ARQUIVO_TEMPOS, index=False)

    # recorte do primeiro 1% de cada ordem, usado pelos mapas e pela análise dos ônibus
    limite_1pct = max(1, round(n * 0.01))
    df_ordens.loc[df_ordens["ordem_remocao"] <= limite_1pct].to_csv(ARQUIVO_NOS_1PCT, index=False)

    caminho_figura = PASTA_EXPERIMENTO / "robustez_direcionada.png"
    salvar_grafico(dados, caminho_figura)

    print(f"CSV salvo em: {ARQUIVO_ROBUSTEZ}")
    print(f"Ordens de remoção e coordenadas salvas em: {ARQUIVO_ORDENS}")
    print(f"Primeiro 1% ({limite_1pct} nós por ordem) salvo em: {ARQUIVO_NOS_1PCT}")
    print(f"Tempos por estratégia salvos em: {ARQUIVO_TEMPOS}")
    print(f"Gráfico salvo em: {caminho_figura}")
    print(f"Tempo total da análise (sem salvar arquivos): {duracao_total:.1f}s")


if __name__ == "__main__":
    main()
