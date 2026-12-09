#!/usr/bin/env python3
"""Ponto de entrada do módulo RedeOnibus.

Orquestra as etapas em scripts/ (normalização, importação de revisão,
posicionamento das paradas, planilha de conferência e mapas). As correções
manuais e o cache de geocodificação nunca são apagados automaticamente.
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


def ler_argumentos() -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="Executa o fluxo completo de preparação, união e revisão dos grafos.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    p.add_argument(
        "--geocodificador",
        choices=("automatico", "google", "nominatim", "offline"),
        default="automatico",
        help="Fonte de coordenadas; automático usa Google se houver chave",
    )
    p.add_argument(
        "--somente-google",
        action="store_true",
        help="Usa exclusivamente a Google Geocoding API; exige GOOGLE_MAPS_KEY ou --chave-google",
    )
    p.add_argument("--chave-google", help="Chave da Google Geocoding API (ou variável GOOGLE_MAPS_KEY)")
    p.add_argument("--sem-numero", action="store_true", help="Desativa candidatos baseados no número do endereço")
    p.add_argument("--sem-rota", action="store_true", help="Desativa a escolha de posições pela coerência da linha")
    p.add_argument("--sem-centro-rua", action="store_true", help="Desativa o recurso ao centro da rua")
    p.add_argument("--sem-vizinhanca", action="store_true", help="Desativa a estimativa entre duas paradas conhecidas")
    p.add_argument(
        "--sem-vizinhanca-unica",
        action="store_true",
        help="Desativa a estimativa de início/fim com apenas uma parada vizinha",
    )
    p.add_argument("--pular-normalizacao", action="store_true", help="Usa paradas.csv e linhas_normalizadas.json já existentes")
    p.add_argument(
        "--importar-revisao",
        metavar="ARQUIVO",
        nargs="?",
        const="correcoes_modelo.csv",
        help="Importa uma planilha revisada e atualiza correcoes.csv e paradas_descartadas.txt",
    )
    p.add_argument("--pular-planilha", action="store_true", help="Não gera/atualiza a planilha de revisão depois de unir os grafos")
    p.add_argument("--atualizar-planilha", action="store_true", help="Substitui a planilha de revisão existente pela versão recém-gerada")
    p.add_argument("--pular-mapas", action="store_true", help="Não cria imagens de visualização")
    p.add_argument(
        "--somente-mapas",
        action="store_true",
        help="Gera mapas do grafo já criado, sem refazer normalização, geocodificação ou união",
    )
    p.add_argument("--linha", help="Cria também uma imagem detalhada desta linha")
    p.add_argument("--todas-linhas", action="store_true", help="Desenha todas as linhas na imagem geral")
    p.add_argument("--nomes", action="store_true", help="Inclui nomes das paradas no mapa geral")
    return p.parse_args()


def verificar_entradas() -> None:
    faltantes = []
    if not (ENTRADA / "linhas.txt").is_file():
        faltantes.append("dados/entrada/linhas.txt")
    grafo_local = ENTRADA / "sao_joao_del_rei.graphml"
    grafo_raiz = PASTA.parent / "dados" / "sao_joao_del_rei.graphml"
    if not grafo_local.is_file() and not grafo_raiz.is_file():
        faltantes.append("dados/entrada/sao_joao_del_rei.graphml (ou ../dados/sao_joao_del_rei.graphml)")
    if faltantes:
        raise SystemExit("Arquivos necessários ausentes: " + ", ".join(faltantes))


def montar_args_posicionamento(args: argparse.Namespace) -> list[str]:
    resultado: list[str] = []
    chave = args.chave_google or os.environ.get("GOOGLE_MAPS_KEY")
    servico = args.geocodificador

    if args.somente_google:
        if servico != "automatico":
            raise SystemExit("Use --somente-google sozinho ou escolha --geocodificador, não ambos.")
        servico = "google"

    if servico == "automatico":
        servico = "google" if chave else "nominatim"

    if servico == "google":
        if not chave:
            raise SystemExit("Google foi selecionado, mas não há chave. Use --chave-google ou GOOGLE_MAPS_KEY.")
        resultado.extend(["--google", chave])
    elif servico == "nominatim":
        resultado.append("--nominatim")
    elif servico == "offline":
        resultado.append("--offline")

    if args.sem_numero:
        resultado.append("--sem-numero")
    for opcao in ("sem_rota", "sem_centro_rua", "sem_vizinhanca", "sem_vizinhanca_unica"):
        if getattr(args, opcao):
            resultado.append("--" + opcao.replace("_", "-"))
    return resultado


def gerar_mapas(args: argparse.Namespace) -> None:
    mapa_args = ["--linhas"] if args.todas_linhas else []
    if args.nomes:
        mapa_args.append("--nomes")
    if args.somente_mapas and args.linha:
        executar(f"criar mapa da linha {args.linha}", "mostra_grafo.py", "--linha", args.linha)
        return
    executar("criar mapa geral", "mostra_grafo.py", *mapa_args)
    if args.linha:
        executar(f"criar mapa da linha {args.linha}", "mostra_grafo.py", "--linha", args.linha)


def main() -> None:
    args = ler_argumentos()
    for pasta in (PROCESSADOS, REVISAO, RESULTADOS):
        pasta.mkdir(parents=True, exist_ok=True)

    if args.somente_mapas:
        if not (RESULTADOS / "sjdr_com_paradas.graphml").is_file():
            raise SystemExit("Não encontrei resultados/sjdr_com_paradas.graphml. Rode primeiro o fluxo completo.")
        gerar_mapas(args)
        return

    verificar_entradas()

    if not args.pular_normalizacao:
        executar("normalizar linhas e paradas", "normaliza.py")

    if args.importar_revisao:
        executar("importar revisão manual", "importa_revisao.py", args.importar_revisao)
    elif not (REVISAO / "correcoes.csv").is_file():
        print("Aviso: correcoes.csv não existe; serão usadas apenas as estimativas automáticas.")

    if not (PROCESSADOS / "paradas.csv").is_file() or not (PROCESSADOS / "linhas_normalizadas.json").is_file():
        raise SystemExit("Faltam arquivos normalizados. Rode sem --pular-normalizacao.")

    args_pos = montar_args_posicionamento(args)
    executar("posicionar paradas e unir os grafos", "paradas_no_grafo.py", *args_pos)

    modelo = REVISAO / "correcoes_modelo.csv"
    if not args.pular_planilha and (args.atualizar_planilha or not modelo.exists()):
        executar("gerar planilha para revisão manual", "gera_modelo_correcoes.py")
    elif not args.pular_planilha:
        print("Planilha existente preservada. Use --atualizar-planilha para recriá-la.")

    if not args.pular_mapas:
        gerar_mapas(args)

    print(
        "\nFluxo concluído. Consulte a pasta resultados/ para o grafo, relatório e mapas; "
        "a planilha de revisão fica em dados/revisao/."
    )


if __name__ == "__main__":
    main()
