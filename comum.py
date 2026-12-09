"""Caminhos e funções compartilhados pelos scripts da raiz do projeto."""

from pathlib import Path

import networkx as nx


RAIZ = Path(__file__).resolve().parent
PASTA_DADOS = RAIZ / "dados"
PASTA_FIGURAS = RAIZ / "figuras"
PASTA_CACHE = RAIZ / "cache"
PASTA_RESULTADOS = RAIZ / "resultados"

ARQUIVO_GRAFO = PASTA_DADOS / "sao_joao_del_rei.graphml"
ARQUIVO_GRAFO_ONIBUS = RAIZ / "RedeOnibus" / "resultados" / "sjdr_com_paradas.graphml"

# Parâmetros do experimento de robustez. Eles também dão nome à pasta onde
# os resultados ficam (ex.: resultados/results_20inte_1porcent).
REPETICOES_ALEATORIAS = 20
INTERVALO_PERCENTUAL = 1
PASTA_EXPERIMENTO = (
    PASTA_RESULTADOS
    / f"results_{REPETICOES_ALEATORIAS}inte_{INTERVALO_PERCENTUAL}porcent"
)

ARQUIVO_ROBUSTEZ = PASTA_EXPERIMENTO / "robustez_direcionada.csv"
ARQUIVO_ORDENS = PASTA_EXPERIMENTO / "ordens_remocao.csv"
ARQUIVO_TEMPOS = PASTA_EXPERIMENTO / "tempos_execucao.csv"
ARQUIVO_NOS_1PCT = PASTA_EXPERIMENTO / "nos_primeiro_1_porcento.csv"


def exigir_arquivo(caminho: Path, dica: str = "") -> None:
    if not caminho.is_file():
        mensagem = f"Arquivo não encontrado: {caminho}"
        if dica:
            mensagem += f". {dica}"
        raise FileNotFoundError(mensagem)


def carregar_grafo_para_plot(caminho: Path = ARQUIVO_GRAFO) -> nx.MultiDiGraph:
    """Lê o GraphML e converte coordenadas e geometrias para o formato do OSMnx.

    O GraphML guarda tudo como texto, então x/y viram float e a geometria das
    arestas (WKT) vira objeto do shapely, senão o ox.plot_graph não desenha.
    """
    from shapely import wkt

    exigir_arquivo(caminho, "Rode antes o grafo_sao_joao_del_rei.py")
    grafo = nx.read_graphml(caminho)
    for _, dados in grafo.nodes(data=True):
        dados["x"] = float(dados["x"])
        dados["y"] = float(dados["y"])
    for _, _, _, dados in grafo.edges(keys=True, data=True):
        if isinstance(dados.get("geometry"), str):
            dados["geometry"] = wkt.loads(dados["geometry"])
    return grafo
