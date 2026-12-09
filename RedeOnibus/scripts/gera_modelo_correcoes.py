"""Gera correcoes_modelo.csv com as paradas que precisam de conferência manual.

Uso:
    python3 gera_modelo_correcoes.py          # só FALHOU e REVISAR
    python3 gera_modelo_correcoes.py --todas  # inclui também as 'ok'

Como preencher (LibreOffice Calc, Excel ou Google Planilhas):
    1. Abra o link da coluna link_maps para localizar o ponto no Google Maps.
    2. Clique com o botão direito no local da parada e copie a coordenada
       (ex.: -21.13567, -44.26123).
    3. Cole na coluna 'coordenada'.
    4. Importe a planilha com: python3 unir_grafos.py --importar-revisao
"""

import argparse
import csv
import urllib.parse

from paths import PROCESSADOS, RESULTADOS, REVISAO


ORDEM_STATUS = {"FALHOU": 0, "REVISAR": 1, "ok": 2}


def ler_argumentos() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--todas", action="store_true", help="Inclui também as paradas com status ok")
    return parser.parse_args()


def main() -> None:
    args = ler_argumentos()

    with open(RESULTADOS / "relatorio_paradas.csv", encoding="utf-8-sig", newline="") as f:
        relatorio = list(csv.DictReader(f))
    with open(PROCESSADOS / "paradas.csv", encoding="utf-8-sig", newline="") as f:
        paradas = {r["canonico"]: r for r in csv.DictReader(f)}

    selecionadas = [
        r for r in relatorio
        if (args.todas or r["status"] != "ok") and r["fonte"] != "manual"
    ]
    selecionadas.sort(key=lambda r: (ORDEM_STATUS[r["status"]], r["parada"]))

    destino = REVISAO / "correcoes_modelo.csv"
    with open(destino, "w", newline="", encoding="utf-8-sig") as f:
        escritor = csv.writer(f)
        escritor.writerow(["canonico", "coordenada", "status", "estimativa_atual", "problemas", "link_maps"])
        for r in selecionadas:
            c = r["parada"]
            consulta = paradas[c]["consulta_geocoder"] or f"{c}, São João del-Rei, MG"
            atual = f'{float(r["lat"]):.6f}, {float(r["lon"]):.6f}' if r["lat"] else ""
            link = "https://www.google.com/maps/search/?api=1&query=" + urllib.parse.quote(consulta)
            escritor.writerow([c, "", r["status"], atual, r["problemas"], link])

    print(f"correcoes_modelo.csv: {len(selecionadas)} paradas para conferir")


if __name__ == "__main__":
    main()
