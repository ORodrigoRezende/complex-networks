"""Normaliza os nomes das paradas dos itinerários.

O linhas.txt foi digitado a partir dos horários das linhas, então a mesma
rua aparece escrita de jeitos diferentes (abreviações, sem acento, nome
antigo...). Aqui cada parada recebe um nome canônico, de preferência igual
ao nome da rua no OSM, para o paradas_no_grafo.py conseguir achá-la.

Saídas em dados/processados/:
    mapa_paradas.json          nome original -> nome canônico
    linhas_normalizadas.json   sequência de paradas de cada linha já normalizada
    paradas.csv                lista de paradas únicas e texto usado no geocodificador
"""

import ast
import collections
import csv
import difflib
import json
import re
import unicodedata

import networkx as nx

from paths import ENTRADA, GRAFO_VIARIO, PROCESSADOS


ABREVIACOES = {
    "av.": "Avenida", "r.": "Rua", "rua": "Rua", "tv.": "Travessa", "rod.": "Rodovia",
    "dr.": "Doutor", "eng.": "Engenheiro", "gen.": "General", "sra.": "Senhora",
    "visc.": "Visconde", "pç.": "Praça", "c.": "Córrego", "min.": "Ministro",
    "ver.": "Vereador", "profa.": "Professora", "pref.": "Prefeito",
}

# Ruas cujo nome no itinerário é diferente demais do OSM para o casamento
# aproximado resolver. Conferidas uma a uma no mapa.
ALIASES_RUA = {
    "rua antonio francisco goncalves": "Rua Vereador Antônio F. Gonçalves",
    "rua antonio floriano": "Rua Antônio Floriano da Silva",
    "rua escrivao farnese": "Rua Escrivão Farense Silva",
    "rua jorn beline dos santos": "Rua Jornalista José Beline dos Santos",
    "rua nina barbosa neves": "Rua Nina Lobosque Neves",
    "avenida vicente rosa": "Avenida Vicente Rosa",
    "avenida oito de dezembro": "Avenida 8 de Dezembro",
    "rua bg": "Rua B G",
    "rua bn": "Rua B N",
    "rua antonio abreu": "Rua Antônio de Abreu",
    "rua andradas": "Rua dos Andradas",
}

# Texto de busca melhor para alguns pontos nomeados (conferidos no Google Maps).
# None = não geocodificar; a posição vem do correcoes.csv.
CONSULTA = {
    "Santa Casa": "Santa Casa de Misericórdia, Avenida Tiradentes",
    "Campus CTAN": "UFSJ Campus Tancredo Neves, BR-494, km 2",
    "UNIPTAN": "UNIPTAN, São João del-Rei",
    "Rodoviária": None,
    "Rodoviária (volta Leite de Castro)": None,
    "Rodoviária (sentido Matosinhos)": None,
    "Terminal Rodoviário": "Rodoviária Prefeito Octávio de Almeida Neves, Rua Vereador Eli Araújo, 599",
    "HOSPITAL": None,
    "João dos Santos": "Escola Estadual João dos Santos, Avenida Leite de Castro, 1101",
    "Posto Ale": "Posto Canadá, Avenida Trinta e Um de Março, 30",
    "C. Independente": "Independente Esporte Clube, Avenida dos Independentes",
}

RE_ENDERECO_COM_NUMERO = re.compile(
    r"^((?:Avenida|Av|Rua|R|Travessa|Tv|Rodovia|Rod)\.?\s.+?)[,\s]+(\d+[A-Za-z]?)$"
)
RE_ENDERECO = re.compile(r"^(Avenida|Av|Rua|R|Travessa|Tv|Rodovia|Rod)\b\.?\s")


def sem_acento(texto: str) -> str:
    return unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode().lower()


def chave(texto: str) -> str:
    """Forma usada para comparar nomes: minúsculo, sem acento e sem pontuação."""
    return re.sub(r"[^a-z0-9 ]", "", sem_acento(texto)).strip()


def sem_tipo(k: str) -> str:
    """Tira o 'rua', 'avenida' etc. do começo de uma chave."""
    return re.sub(r"^(rua|avenida|travessa|rodovia|praca)\s+", "", k)


def expandir_abreviacoes(rua: str) -> str:
    return " ".join(ABREVIACOES.get(palavra.lower(), palavra) for palavra in rua.split())


def ler_linhas() -> dict[str, list[str]]:
    # o arquivo é o "miolo" de um dicionário Python: "LINHA": [paradas...],
    texto = (ENTRADA / "linhas.txt").read_text(encoding="utf-8")
    return ast.literal_eval("{" + texto.strip().rstrip(",") + "}")


def indexar_ruas_do_grafo() -> dict[str, str]:
    """chave -> nome da rua como está no OSM (todas as ruas com nome)."""
    grafo = nx.read_graphml(GRAFO_VIARIO)
    ruas = {}
    for _, _, dados in grafo.edges(data=True):
        nome = dados.get("name")
        if not nome:
            continue
        # trechos com mais de um nome vêm como lista em texto
        nomes = ast.literal_eval(nome) if nome.startswith("[") else [nome]
        for nm in nomes:
            ruas[chave(nm)] = nm
    return ruas


class NormalizadorRuas:
    def __init__(self, ruas: dict[str, str]):
        self.ruas = ruas
        self.ruas_sem_tipo: dict[str, list[str]] = {}
        for k, nome in ruas.items():
            self.ruas_sem_tipo.setdefault(sem_tipo(k), []).append(nome)

    def canonico(self, rua: str) -> tuple[str, bool]:
        """Devolve (nome canônico, se a rua existe no grafo)."""
        expandida = expandir_abreviacoes(rua)
        k = chave(expandida)
        if k in ALIASES_RUA:
            alvo = ALIASES_RUA[k]
            if chave(alvo) in self.ruas:
                return self.ruas[chave(alvo)], True
            return alvo, False
        if k in self.ruas:
            return self.ruas[k], True
        # Casamento aproximado só no corpo do nome e com pelo menos 6
        # letras; com nomes curtos ("Rua AF") ele casava com a rua errada.
        corpo = sem_tipo(k)
        if len(corpo) >= 6:
            parecidos = difflib.get_close_matches(corpo, list(self.ruas_sem_tipo), 1, 0.85)
            if parecidos:
                return self.ruas_sem_tipo[parecidos[0]][0], True
        return expandida.replace("Sao ", "São "), False


def normalizar_parada(parada: str, normalizador: NormalizadorRuas) -> dict:
    m = RE_ENDERECO_COM_NUMERO.match(parada.strip())
    if not m and not RE_ENDERECO.match(parada):
        return {"tipo": "nomeado", "canonico": re.sub(r"\s+", " ", parada).strip()}

    if m:
        rua, numero = m.group(1), m.group(2)
    else:
        rua, numero = re.sub(r",?\s*$", "", parada), None
    rua = re.sub(r",?\s*BR\s*265", "", rua).rstrip(", ")
    nome, no_grafo = normalizador.canonico(rua)
    return {
        "tipo": "endereco",
        "rua": nome,
        "numero": numero,
        "rua_no_grafo": no_grafo,
        "canonico": f"{nome}, {numero}" if numero else nome,
    }


def canonico_na_linha(mapa: dict, sequencia: list[str], i: int) -> str:
    """Nome canônico da i-ésima parada, separando a Rodoviária pelo sentido.

    A Rodoviária tem dois pontos: um para quem contorna e volta para a
    Av. Leite de Castro e outro para quem segue sentido Matosinhos. Dá para
    saber qual é olhando a parada seguinte.
    """
    nome = mapa[sequencia[i]]["canonico"]
    if nome != "Rodoviária":
        return nome
    proxima = mapa[sequencia[i + 1]]["canonico"] if i + 1 < len(sequencia) else ""
    if "Agostini" in proxima or "Kleber Vasques" in proxima:
        return "Rodoviária (sentido Matosinhos)"
    return "Rodoviária (volta Leite de Castro)"


def mostrar_diagnostico(mapa: dict) -> None:
    grupos = collections.defaultdict(list)
    for original, info in mapa.items():
        grupos[chave(info["canonico"])].append(original)
    duplicatas = {k: v for k, v in grupos.items() if len(v) > 1}
    enderecos = sum(info["tipo"] == "endereco" for info in mapa.values())
    fora = sorted({
        info["rua"] for info in mapa.values()
        if info["tipo"] == "endereco" and not info["rua_no_grafo"]
    })
    print("duplicatas:", duplicatas)
    print("enderecos", enderecos, "nomeados", len(mapa) - enderecos)
    print("ruas fora do grafo:", fora)
    print([p for p, info in mapa.items() if info["tipo"] == "nomeado"])


def texto_para_geocodificador(nome: str, tipo: str) -> str:
    if tipo == "endereco":
        return f"{nome}, São João del-Rei, MG, Brasil"
    consulta = CONSULTA.get(nome, nome)
    return f"{consulta}, São João del-Rei, MG, Brasil" if consulta else ""


def salvar_json(dados, nome_arquivo: str) -> None:
    with open(PROCESSADOS / nome_arquivo, "w", encoding="utf-8") as f:
        json.dump(dados, f, ensure_ascii=False, indent=1)


def main() -> None:
    linhas = ler_linhas()
    normalizador = NormalizadorRuas(indexar_ruas_do_grafo())

    todas_paradas = sorted({p for sequencia in linhas.values() for p in sequencia})
    mapa = {p: normalizar_parada(p, normalizador) for p in todas_paradas}
    mostrar_diagnostico(mapa)
    salvar_json(mapa, "mapa_paradas.json")

    linhas_norm = {
        nome: [canonico_na_linha(mapa, seq, i) for i in range(len(seq))]
        for nome, seq in linhas.items()
    }
    salvar_json(linhas_norm, "linhas_normalizadas.json")

    # depois da separação, a "Rodoviária" genérica pode não ser mais usada
    for rotulo in ("Rodoviária (volta Leite de Castro)", "Rodoviária (sentido Matosinhos)"):
        if any(rotulo in seq for seq in linhas_norm.values()):
            mapa[rotulo] = {"tipo": "nomeado", "canonico": rotulo}
    if not any(p == "Rodoviária" for seq in linhas_norm.values() for p in seq):
        mapa.pop("Rodoviária", None)

    # uma linha por nome canônico (grafias diferentes da mesma parada viram uma só)
    unicas: dict[str, dict] = {}
    for info in mapa.values():
        unicas.setdefault(chave(info["canonico"]), info)

    with open(PROCESSADOS / "paradas.csv", "w", newline="", encoding="utf-8") as f:
        escritor = csv.writer(f)
        escritor.writerow(["canonico", "tipo", "consulta_geocoder", "rua_no_grafo"])
        for info in sorted(unicas.values(), key=lambda i: i["canonico"]):
            nome = info["canonico"]
            escritor.writerow([
                nome,
                info["tipo"],
                texto_para_geocodificador(nome, info["tipo"]),
                info.get("rua_no_grafo", ""),
            ])
    print(len(unicas), "paradas únicas após normalizar")


if __name__ == "__main__":
    main()
