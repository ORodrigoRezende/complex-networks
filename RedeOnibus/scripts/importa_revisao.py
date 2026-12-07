"""
Converte a planilha revisada (correcoes_modelo.csv) em correcoes.csv, que o paradas_no_grafo.py lê.

Uso:  python importa_revisao.py [planilha.csv]      (padrão: correcoes_modelo.csv)

Regras (na ordem), para cada linha:
  1. coluna 'coordenada' preenchida                         -> usa essa coordenada
  2. coordenada colada na coluna 'estimativa_atual'         -> usa (Google Maps cola com ~14 casas decimais;
     (a estimativa do script tem só 6 casas)                    se a coluna tem mais que isso, foi você que colou)
  3. status = OK (sem coordenada nova)                      -> aceita a estimativa atual e TRAVA a posição
  4. status = DESCARTAR                                     -> parada removida (paradas_descartadas.txt)
  5. status = SLA (ou REVISAR / vazio)                      -> segue pendente, o script continua estimando

Saídas: correcoes.csv (canonico,lat,lon)  e  paradas_descartadas.txt
"""
import csv, re, sys
from pathlib import Path
from paths import REVISAO

src = sys.argv[1] if len(sys.argv) > 1 else str(REVISAO / "correcoes_modelo.csv")
src = str((REVISAO / src) if not Path(src).is_absolute() and not Path(src).exists() else src)
linhas_ = open(src, encoding="utf-8-sig").read().splitlines()
h = linhas_[0]; delim = ";" if h.count(";") > h.count(",") else ","
rows = list(csv.DictReader(linhas_, delimiter=delim))

def coords(s):
    s = (s or "").strip()
    nums = re.findall(r"-?\d+\.\d+", s) if "." in s else re.findall(r"-?\d+,\d+", s)
    if len(nums) < 2: return None
    return float(nums[0].replace(",", ".")), float(nums[1].replace(",", "."))
def casas(s): return max((len(x) for x in re.findall(r"-?\d+\.(\d+)", s or "")), default=0)

out, desc, pend, uso = [], [], [], {"coordenada": 0, "colada em estimativa_atual": 0, "OK (estimativa aceita)": 0}
for r in rows:
    st = (r.get("status") or "").strip().upper(); nome = r["canonico"].strip()
    if st == "DESCARTAR": desc.append(nome); continue
    c = coords(r.get("coordenada"))
    if c: uso["coordenada"] += 1
    elif casas(r.get("estimativa_atual")) >= 8: c = coords(r["estimativa_atual"]); uso["colada em estimativa_atual"] += 1
    elif st == "OK": c = coords(r.get("estimativa_atual")); uso["OK (estimativa aceita)"] += 1
    if c: out.append((nome, *c))
    else: pend.append((nome, st))
with open(REVISAO / "correcoes.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f); w.writerow(["canonico", "lat", "lon"]); w.writerows(out)
open(REVISAO / "paradas_descartadas.txt", "w", encoding="utf-8").write("\n".join(desc) + ("\n" if desc else ""))
print(f"correcoes.csv: {len(out)} posições fixas  {uso}")
print(f"descartadas: {desc}")
print(f"pendentes: {len(pend)} (SLA: {[n for n, s in pend if s == 'SLA']})")
