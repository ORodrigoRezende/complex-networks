#!/usr/bin/env python3
"""Ponto único de execução do fluxo de montagem do grafo de ônibus.

Os arquivos auxiliares continuam separados para facilitar manutenção, mas o usuário
executa o projeto por este arquivo. Correções manuais e caches nunca são removidos.
"""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import subprocess
import sys


PASTA = Path(__file__).resolve().parent
SCRIPTS = PASTA / "scripts"
ENTRADA = PASTA / "dados" / "entrada"
PROCESSADOS = PASTA / "dados" / "processados"
REVISAO = PASTA / "dados" / "revisao"
RESULTADOS = PASTA / "resultados"


def executar(etapa: str, script: str, *args: str) -> None:
    caminho = SCRIPTS / script
    if not caminho.is_file():
        raise SystemExit(f"Etapa '{etapa}' não pode ser executada: arquivo ausente: {script}")
    print(f"\n{'=' * 68}\nETAPA: {etapa}\n{'=' * 68}", flush=True)
    subprocess.run([sys.executable, str(caminho), *args], cwd=PASTA, check=True)


def argumentos() -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="Executa o fluxo completo de preparação, união e revisão dos grafos.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    p.add_argument("--geocodificador", choices=("automatico", "google", "nominatim", "offline"),
                   default="automatico", help="Fonte de coordenadas; automático usa Google se houver chave")
    p.add_argument("--somente-google", action="store_true",
                   help="Usa exclusivamente a Google Geocoding API; exige GOOGLE_MAPS_KEY ou --chave-google")
    p.add_argument("--chave-google", help="Chave da Google Geocoding API (ou variável GOOGLE_MAPS_KEY)")
    p.add_argument("--sem-numero", action="store_true",
                   help="Desativa candidatos baseados no número do endereço")
    p.add_argument("--sem-rota", action="store_true", help="Desativa a escolha de posições pela coerência da linha")
    p.add_argument("--sem-centro-rua", action="store_true", help="Desativa o recurso ao centro da rua")
    p.add_argument("--sem-vizinhanca", action="store_true", help="Desativa a estimativa entre duas paradas conhecidas")
    p.add_argument("--sem-vizinhanca-unica", action="store_true",
                   help="Desativa a estimativa de início/fim com apenas uma parada vizinha")
    p.add_argument("--pular-normalizacao", action="store_true",
                   help="Usa paradas.csv e linhas_normalizadas.json já existentes")
    p.add_argument("--importar-revisao", metavar="ARQUIVO", nargs="?", const="correcoes_modelo.csv",
                   help="Importa uma planilha revisada e atualiza correcoes.csv e paradas_descartadas.txt")
    p.add_argument("--pular-planilha", action="store_true",
                   help="Não gera/atualiza a planilha de revisão depois de unir os grafos")
    p.add_argument("--atualizar-planilha", action="store_true",
                   help="Substitui a planilha de revisão existente pela versão recém-gerada")
    p.add_argument("--pular-mapas", action="store_true", help="Não cria imagens de visualização")
    p.add_argument("--somente-mapas", action="store_true",
                   help="Gera mapas do grafo já criado, sem refazer normalização, geocodificação ou união")
    p.add_argument("--linha", help="Cria também uma imagem detalhada desta linha")
    p.add_argument("--todas-linhas", action="store_true", help="Desenha todas as linhas na imagem geral")
    p.add_argument("--nomes", action="store_true", help="Inclui nomes das paradas no mapa geral")
    return p.parse_args()


def main() -> None:
    a = argumentos()
    for pasta in (PROCESSADOS, REVISAO, RESULTADOS):
        pasta.mkdir(parents=True, exist_ok=True)
    if a.somente_mapas:
        if not (RESULTADOS / "sjdr_com_paradas.graphml").is_file():
            raise SystemExit("Não encontrei resultados/sjdr_com_paradas.graphml. Rode primeiro o fluxo completo.")
        mapa_args = ["--linhas"] if a.todas_linhas else []
        if a.nomes:
            mapa_args.append("--nomes")
        if a.linha:
            executar(f"criar mapa da linha {a.linha}", "mostra_grafo.py", "--linha", a.linha)
        else:
            executar("criar mapa geral", "mostra_grafo.py", *mapa_args)
        return

    faltantes = []
    if not (ENTRADA / "linhas.txt").is_file():
        faltantes.append("dados/entrada/linhas.txt")
    if not (ENTRADA / "sao_joao_del_rei.graphml").is_file() and not (PASTA.parent / "dados" / "sao_joao_del_rei.graphml").is_file():
        faltantes.append("dados/entrada/sao_joao_del_rei.graphml (ou ../dados/sao_joao_del_rei.graphml)")
    if faltantes:
        raise SystemExit("Arquivos necessários ausentes: " + ", ".join(faltantes))

    if not a.pular_normalizacao:
        executar("normalizar linhas e paradas", "normaliza.py")

    if a.importar_revisao:
        executar("importar revisão manual", "importa_revisao.py", a.importar_revisao)
    elif not (REVISAO / "correcoes.csv").is_file():
        print("Aviso: correcoes.csv não existe; serão usadas apenas as estimativas automáticas.")

    if not (PROCESSADOS / "paradas.csv").is_file() or not (PROCESSADOS / "linhas_normalizadas.json").is_file():
        raise SystemExit("Faltam arquivos normalizados. Rode sem --pular-normalizacao.")

    args_grafo: list[str] = []
    chave = a.chave_google or os.environ.get("GOOGLE_MAPS_KEY")
    servico = a.geocodificador
    if a.somente_google:
        if servico != "automatico":
            raise SystemExit("Use --somente-google sozinho ou escolha --geocodificador, não ambos.")
        servico = "google"
    if servico == "automatico":
        servico = "google" if chave else "nominatim"
    if servico == "google":
        if not chave:
            raise SystemExit("Google foi selecionado, mas não há chave. Use --chave-google ou GOOGLE_MAPS_KEY.")
        args_grafo.extend(["--google", chave])
    elif servico == "nominatim":
        args_grafo.append("--nominatim")
    elif servico == "offline":
        args_grafo.append("--offline")
    if a.sem_numero:
        args_grafo.append("--sem-numero")
    for opcao in ("sem_rota", "sem_centro_rua", "sem_vizinhanca", "sem_vizinhanca_unica"):
        if getattr(a, opcao):
            args_grafo.append("--" + opcao.replace("_", "-"))
    executar("posicionar paradas e unir os grafos", "paradas_no_grafo.py", *args_grafo)

    modelo = REVISAO / "correcoes_modelo.csv"
    if not a.pular_planilha and (a.atualizar_planilha or not modelo.exists()):
        executar("gerar planilha para revisão manual", "gera_modelo_correcoes.py")
    elif not a.pular_planilha:
        print("Planilha existente preservada. Use --atualizar-planilha para recriá-la.")

    if not a.pular_mapas:
        mapa_args = ["--linhas"] if a.todas_linhas else []
        if a.nomes:
            mapa_args.append("--nomes")
        executar("criar mapa geral", "mostra_grafo.py", *mapa_args)
        if a.linha:
            executar(f"criar mapa da linha {a.linha}", "mostra_grafo.py", "--linha", a.linha)

    print("\nFluxo concluído. Consulte a pasta resultados/ para o grafo, relatório e mapas; "
          "a planilha de revisão fica em dados/revisao/.")


if __name__ == "__main__":
    main()
