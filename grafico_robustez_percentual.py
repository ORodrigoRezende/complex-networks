"""Curvas de robustez em porcentagem da eficiência inicial.

Painel (a): zoom de 0% a 25% de nós removidos, onde as estratégias se
separam. Painel (b): a curva inteira, de 0% a 100%.

Uso (na raiz do projeto, depois do analise_robustez.py):
    python3 grafico_robustez_percentual.py
"""

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from comum import ARQUIVO_ROBUSTEZ, PASTA_EXPERIMENTO, exigir_arquivo


FIG_SAIDA = PASTA_EXPERIMENTO / "robustez_direcionada_pct.png"

CORES = {
    "betweenness": "#1f77b4",
    "closeness": "#ff7f0e",
    "degree": "#2ca02c",
    "random": "#d62728",
}
ROTULOS = {
    "betweenness": "Betweenness",
    "closeness": "Closeness",
    "degree": "Degree",
    "random": "Aleatória (média ± DP)",
}
DIRECIONADAS = ("betweenness", "closeness", "degree")
LIMITE_ZOOM = 0.255  # fração máxima mostrada no painel (a), com folga para o ponto de 25%


def media_aleatoria(dados: pd.DataFrame, e0: float) -> pd.DataFrame:
    resumo = (
        dados.loc[dados["estrategia"].eq("random")]
        .groupby(["nos_removidos", "fracao_removida"], as_index=False)["eficiencia_global"]
        .agg(media="mean", dp="std")
        .sort_values("fracao_removida")
    )
    resumo["pct"] = 100.0 * resumo["media"] / e0
    resumo["dp_pct"] = 100.0 * resumo["dp"].fillna(0.0) / e0
    return resumo


def plotar_aleatoria(eixo, resumo: pd.DataFrame, **estilo) -> None:
    x = resumo["fracao_removida"] * 100.0
    eixo.plot(x, resumo["pct"], color=CORES["random"], label=ROTULOS["random"], **estilo)
    eixo.fill_between(
        x,
        (resumo["pct"] - resumo["dp_pct"]).clip(lower=0.0),
        resumo["pct"] + resumo["dp_pct"],
        color=CORES["random"],
        alpha=0.16,
    )


def painel_zoom(eixo, dados: pd.DataFrame, resumo_rand: pd.DataFrame, e0: float) -> None:
    estilo = dict(marker="o", markersize=3.6, lw=2.0)
    for est in DIRECIONADAS:
        serie = dados.loc[dados["estrategia"].eq(est)].sort_values("fracao_removida")
        serie = serie.loc[serie["fracao_removida"] <= LIMITE_ZOOM]
        eixo.plot(
            serie["fracao_removida"] * 100.0,
            serie["eficiencia_global"] / e0 * 100.0,
            color=CORES[est],
            label=ROTULOS[est],
            **estilo,
        )
    plotar_aleatoria(eixo, resumo_rand.loc[resumo_rand["fracao_removida"] <= LIMITE_ZOOM], **estilo)

    for marco in (1, 5, 10):
        eixo.axvline(marco, color="#9ca3af", ls="--", lw=0.9, zorder=1)

    # valores da betweenness em 1%, 5% e 10% escritos direto no gráfico
    bw = dados.loc[dados["estrategia"].eq("betweenness")].set_index("nos_removidos")
    n = int(dados["nos_removidos"].max())
    for pct, deslocamento in ((1, (6, 4)), (5, (6, 4)), (10, (6, 5))):
        nos_removidos = round(n * pct / 100)
        x = float(bw.loc[nos_removidos, "fracao_removida"]) * 100.0
        y = float(bw.loc[nos_removidos, "eficiencia_global"]) / e0 * 100.0
        eixo.annotate(
            f"{y:.1f}%".replace(".", ","),
            xy=(x, y),
            xytext=deslocamento,
            textcoords="offset points",
            fontsize=8.2,
            fontweight="bold",
            color=CORES["betweenness"],
            bbox=dict(boxstyle="round,pad=0.12", fc="white", ec="none", alpha=0.85),
        )

    eixo.set_xlim(0, 25)
    eixo.set_ylim(0, 105)
    eixo.set_xticks([0, 1, 5, 10, 15, 20, 25])
    eixo.set_xlabel("Nós removidos (%)", fontsize=10)
    eixo.set_ylabel("Eficiência Global relativa à inicial (%)", fontsize=10)
    eixo.set_title("(a) Detalhe inicial (0% a 25% dos nós removidos)", fontsize=11, fontweight="bold")
    eixo.grid(alpha=0.25)
    eixo.legend(loc="lower left", fontsize=8.8, framealpha=0.92)


def painel_completo(eixo, dados: pd.DataFrame, resumo_rand: pd.DataFrame, e0: float) -> None:
    for est in DIRECIONADAS:
        serie = dados.loc[dados["estrategia"].eq(est)].sort_values("fracao_removida")
        eixo.plot(
            serie["fracao_removida"] * 100.0,
            serie["eficiencia_global"] / e0 * 100.0,
            lw=1.9,
            color=CORES[est],
            label=ROTULOS[est],
        )
    plotar_aleatoria(eixo, resumo_rand, lw=1.9)
    eixo.axhline(100, color="#9ca3af", ls=":", lw=0.9)

    # No fim da remoção sobram poucos nós muito próximos entre si e a
    # eficiência dispara. O pico fica fora da escala, então só é indicado.
    direcionadas = dados.loc[dados["estrategia"].isin(DIRECIONADAS)]
    pico = direcionadas.loc[direcionadas["eficiencia_global"].idxmax()]
    n = int(dados["nos_removidos"].max())
    eixo.annotate(
        f"Pico em {pico['fracao_removida'] * 100:.0f}% "
        f"({pico['eficiencia_global'] / e0 * 100:.0f}%)\n"
        f"com {n - int(pico['nos_removidos'])} nós restantes",
        xy=(95.5, 146),
        xytext=(56, 128),
        fontsize=8,
        color="#c2410c",
        arrowprops=dict(arrowstyle="->", color="#c2410c", lw=1.0),
    )

    eixo.set_xlim(0, 100)
    eixo.set_ylim(0, 150)
    eixo.set_xlabel("Nós removidos (%)", fontsize=10)
    eixo.set_ylabel("Eficiência Global relativa à inicial (%)", fontsize=10)
    eixo.set_title("(b) Curva completa (0% a 100% dos nós removidos)", fontsize=11, fontweight="bold")
    eixo.grid(alpha=0.25)
    eixo.legend(loc="upper left", fontsize=8.8, framealpha=0.92)


def main() -> None:
    exigir_arquivo(ARQUIVO_ROBUSTEZ, "Rode antes o analise_robustez.py")
    dados = pd.read_csv(ARQUIVO_ROBUSTEZ)
    e0 = float(dados.loc[dados["nos_removidos"] == 0, "eficiencia_global"].iloc[0])
    resumo_rand = media_aleatoria(dados, e0)

    fig, (ax_zoom, ax_full) = plt.subplots(1, 2, figsize=(13.5, 5.4), dpi=250)
    painel_zoom(ax_zoom, dados, resumo_rand, e0)
    painel_completo(ax_full, dados, resumo_rand, e0)
    fig.tight_layout()
    fig.savefig(FIG_SAIDA, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print(f"Gráfico salvo em: {FIG_SAIDA}")


if __name__ == "__main__":
    main()
