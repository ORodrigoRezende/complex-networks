"""
Gera correcoes_modelo.csv: planilha só com as paradas que precisam de conferência.

Uso:  python gera_modelo_correcoes.py          (depois de rodar paradas_no_grafo.py)
      python gera_modelo_correcoes.py --todas  (inclui também as 'ok')

Como preencher (no LibreOffice/Excel/Google Planilhas):
  1. Clique no link da coluna link_maps -> abre a parada no Google Maps.
  2. Ache o ponto de ônibus de verdade e clique com o botão DIREITO no local: o 1º item do menu
     é a coordenada (ex.: -21.13567, -44.26123). Clique nela para copiar.
  3. Cole na coluna 'coordenada' (pode colar do jeito que o Google copia).
  4. Salve como correcoes.csv (CSV, UTF-8) na mesma pasta e rode paradas_no_grafo.py de novo.
Linhas com 'coordenada' vazia são ignoradas.
"""
import csv, sys, urllib.parse
from paths import PROCESSADOS, RESULTADOS, REVISAO

rel = list(csv.DictReader(open(RESULTADOS / "relatorio_paradas.csv", encoding="utf-8-sig")))
par = {r["canonico"]: r for r in csv.DictReader(open(PROCESSADOS / "paradas.csv", encoding="utf-8-sig"))}
ordem = {"FALHOU": 0, "REVISAR": 1, "ok": 2}
usadas = [r for r in rel if "--todas" in sys.argv or r["status"] != "ok"]
usadas = [r for r in usadas if r["fonte"] != "manual"]
usadas.sort(key=lambda r: (ordem[r["status"]], r["parada"]))
with open(REVISAO / "correcoes_modelo.csv", "w", newline="", encoding="utf-8-sig") as f:
    w = csv.writer(f)
    w.writerow(["canonico", "coordenada", "status", "estimativa_atual", "problemas", "link_maps"])
    for r in usadas:
        c = r["parada"]; q = par[c]["consulta_geocoder"] or f"{c}, São João del-Rei, MG"
        atual = f'{float(r["lat"]):.6f}, {float(r["lon"]):.6f}' if r["lat"] else ""
        link = "https://www.google.com/maps/search/?api=1&query=" + urllib.parse.quote(q)
        w.writerow([c, "", r["status"], atual, r["problemas"], link])
print(f"correcoes_modelo.csv: {len(usadas)} paradas para conferir")
