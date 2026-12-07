"""Caminhos compartilhados pelos scripts do projeto."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "scripts"
ENTRADA = ROOT / "dados" / "entrada"
PROCESSADOS = ROOT / "dados" / "processados"
REVISAO = ROOT / "dados" / "revisao"
RESULTADOS = ROOT / "resultados"
