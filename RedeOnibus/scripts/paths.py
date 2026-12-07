"""Caminhos compartilhados pelos scripts do projeto."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "scripts"
ENTRADA = ROOT / "dados" / "entrada"
PROCESSADOS = ROOT / "dados" / "processados"
REVISAO = ROOT / "dados" / "revisao"
RESULTADOS = ROOT / "resultados"
_GRAFO_LOCAL = ENTRADA / "sao_joao_del_rei.graphml"
GRAFO_VIARIO = _GRAFO_LOCAL if _GRAFO_LOCAL.is_file() else (ROOT.parent / "dados" / "sao_joao_del_rei.graphml")
