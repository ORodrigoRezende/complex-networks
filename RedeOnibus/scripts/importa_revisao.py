"""Converte a planilha revisada (correcoes_modelo.csv) para correcoes.csv.

Uso:
    python3 importa_revisao.py [planilha.csv]   # padrão: correcoes_modelo.csv

Regras aplicadas nesta ordem para cada linha da planilha:
    1. coluna 'coordenada' preenchida             -> usa essa coordenada
    2. coordenada colada em 'estimativa_atual'    -> usa (se tiver >= 8 casas decimais)
    3. status = OK (sem coordenada nova)          -> aceita a estimativa atual e fixa
    4. status = DESCARTAR                         -> adiciona em paradas_descartadas.txt
    5. status = SLA (ou REVISAR / vazio)          -> segue pendente

Saídas em dados/revisao/: correcoes.csv e paradas_descartadas.txt
"""

import argparse
import csv
import re
from pathlib import Path

from paths import REVISAO


def ler_argumentos() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "planilha",
        nargs="?",
        default=str(REVISAO / "correcoes_modelo.csv"),
        help="Caminho da planilha revisada (padrão: dados/revisao/correcoes_modelo.csv)",
    )
    return parser.parse_args()


def ler_coordenadas(texto: str | None) -> tuple[float, float] | None:
    s = (texto or "").strip()
    numeros = re.findall(r"-?\d+\.\d+", s) if "." in s else re.findall(r"-?\d+,\d+", s)
    if len(numeros) < 2:
        return None
    return float(numeros[0].replace(",", ".")), float(numeros[1].replace(",", "."))


def casas_decimais(texto: str | None) -> int:
    # A estimativa gerada pelo script tem 6 casas; quando alguém cola direto do
    # Google Maps costumam vir ~14 casas decimais.
    return max((len(x) for x in re.findall(r"-?\d+\.(\d+)", texto or "")), default=0)


def carregar_planilha(caminho_arg: str) -> list[dict]:
    caminho = Path(caminho_arg)
    if not caminho.is_absolute() and not caminho.exists():
        caminho = REVISAO / caminho
    with open(caminho, encoding="utf-8-sig") as f:
        linhas = f.read().splitlines()
    delimitador = ";" if linhas[0].count(";") > linhas[0].count(",") else ","
    return list(csv.DictReader(linhas, delimiter=delimitador))


def main() -> None:
    args = ler_argumentos()
    linhas = carregar_planilha(args.planilha)

    correcoes = []
    descartadas = []
    pendentes = []
    contagem = {"coordenada": 0, "colada em estimativa_atual": 0, "OK (estimativa aceita)": 0}

    for r in linhas:
        status = (r.get("status") or "").strip().upper()
        nome = r["canonico"].strip()
        if status == "DESCARTAR":
            descartadas.append(nome)
            continue

        coord = ler_coordenadas(r.get("coordenada"))
        if coord:
            contagem["coordenada"] += 1
        elif casas_decimais(r.get("estimativa_atual")) >= 8:
            coord = ler_coordenadas(r.get("estimativa_atual"))
            contagem["colada em estimativa_atual"] += 1
        elif status == "OK":
            coord = ler_coordenadas(r.get("estimativa_atual"))
            contagem["OK (estimativa aceita)"] += 1

        if coord:
            correcoes.append((nome, *coord))
        else:
            pendentes.append((nome, status))

    with open(REVISAO / "correcoes.csv", "w", newline="", encoding="utf-8") as f:
        escritor = csv.writer(f)
        escritor.writerow(["canonico", "lat", "lon"])
        escritor.writerows(correcoes)

    with open(REVISAO / "paradas_descartadas.txt", "w", encoding="utf-8") as f:
        if descartadas:
            f.write("\n".join(descartadas) + "\n")

    print(f"correcoes.csv: {len(correcoes)} posições fixas  {contagem}")
    print(f"descartadas: {descartadas}")
    print(f"pendentes: {len(pendentes)} (SLA: {[n for n, s in pendentes if s == 'SLA']})")


if __name__ == "__main__":
    main()
