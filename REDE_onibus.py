"""Análise de robustez da rede de paradas de ônibus de São João del-Rei.

Modela as 31 linhas diretamente como um grafo dirigido cujos nós são os
pontos de parada e as arestas ligam paradas consecutivas nos itinerários.
Compara remoção aleatória (50 repetições) e ataques por centralidade
(degree, betweenness e closeness) usando eficiência global e componentes
fortemente conexas.

Uso (na raiz do projeto):
    python3 REDE_onibus.py
"""

import networkx as nx
import numpy as np
import matplotlib.pyplot as plt
import random

# ----------------------- FUNÇÕES ----------------------- #
def comparar_rankings(ordem_closeness, ordem_betweenness, k=10):

    top_closeness = set(ordem_closeness[:k])
    top_betweenness = set(ordem_betweenness[:k])

    comuns = top_closeness.intersection(top_betweenness)
    diferentes = top_closeness.symmetric_difference(top_betweenness)

    uniao = top_closeness.union(top_betweenness)

    jaccard = len(comuns) / len(uniao) if uniao else 0

    print(f"\nComparação dos {k} primeiros vértices")
    print("Vértices em comum:", len(comuns))
    print("Vértices em comum:", comuns)
    print("Vértices que aparecem em apenas um ranking:", diferentes)
    print(f"Índice de Jaccard: {jaccard:.4f}")

    return comuns, jaccard

def global_efficiency_referencia_original(REDE, N_original):

    if N_original <= 1:
        return 0

    soma = 0

    for origem in REDE.nodes():
        distancias = nx.single_source_shortest_path_length(REDE, origem)

        for destino, distancia in distancias.items():
            if origem != destino:
                soma += 1 / distancia

    return soma / (N_original * (N_original - 1))

def global_efficiency(REDE):

    N = REDE.number_of_nodes()

    if N <= 1:
        return 0

    distancias = dict(nx.all_pairs_shortest_path_length(REDE))

    soma = 0

    for i in REDE.nodes():
        for j in REDE.nodes():

            if i != j:

                if j in distancias[i]:
                    soma += 1 / distancias[i][j]

    return soma / (N * (N - 1))


def numero_componentes(REDE):
    if REDE.number_of_nodes() == 0:
        return 0

    return nx.number_strongly_connected_components(REDE)


def tamanho_maior_componente(REDE):
    if REDE.number_of_nodes() == 0:
        return 0

    componentes = nx.strongly_connected_components(REDE)

    return max(len(c) for c in componentes)


def degree_centrality(REDE):
    degree = nx.degree_centrality(REDE)

    ordem_degree = sorted(degree, key=degree.get, reverse=True)

    return ordem_degree


def betwenness_centrality(REDE):
    betwenness = nx.betweenness_centrality(REDE, normalized=True)

    ordem_betwenness = sorted(betwenness, key=betwenness.get, reverse=True)

    return ordem_betwenness


def closeness_centrality(REDE):
    closeness = nx.closeness_centrality(REDE)

    ordem_closeness = sorted(closeness, key=closeness.get, reverse=True)

    return ordem_closeness


# ----------------------- LINHAS DE ÔNIBUS ----------------------- #

linhas = {

    "CIDADE/TREVO": ["BAHAMAS MIX", "Av. Josué de Queiros, 2841", "Av. Josué de Queiros, 1381", "Av. Josué de Queiros, 1093",
    "Av. Josué de Queiros, 879", "Av. Josué de Queiros, 671", "Av. Josué de Queiros, 395", "Av. Josué de Queiros, 189",
    "Igreja Senhor Bom Jesus", "R. José Falconeri dos Santos, 117", "R. Antônio Agostini, 104", "R. Frei Cândido, 22",
    "Av. Leite de Castro, 571",  "Av. Leite de Castro, 125", "Rua Paulo Freitas, 75", "Terminal Turístico",
    "Santa Casa", "Av. Tiradentes, 792", "Biquinha", "R. Padre Rocha, 104", "R. Padre Rocha, 277", "R. Sao João, 124",
    "R. Sao João, 354", "Iago Pimentel", "Av. Maria Alves Barbosa, 328", "Av. Maria Alves Barbosa, 474", "Av. Maria Alves Barbosa, 736",
    "Av. Maria Alves Barbosa, 1074", "Av. Maria Alves Barbosa, 1385"],

    "TREVO/CIDADE": ["Av. Maria Alves Barbosa, 1385", "Av. Maria Alves Barbosa, 1090", "Av. Maria Alves Barbosa, 880",
    "Av. Maria Alves Barbosa, 507", "Av. Maria Alves Barbosa, 325", "Iago Pimentel", "R. Sao João, 349", "R. Sao João, 124",
    "R. Sao João, 159", "R. Padre Rocha, 277", "R. Padre Rocha, 199", "R. Padre Rocha, 17",
    "Igreja São Francisco", "Praça dos Expedicionários", "R. Hermilio Alves, 276", "R. Antônio Rocha, 271", "Aureliano Pimentel",
    "Av. Leite de Castro, 250", "Rodoviária", "R. Antônio Agostini, 133", "R. Dr. Kleber Vasques Filgueiras, 84",
    "Av. Josué de Queiros, 12", "Av. Josué de Queiros, 200", "Av. Josué de Queiros, 434", "Av. Josué de Queiros, 699",
    "Av. Josué de Queiros, 1094", "Av. Josué de Queiros, 2674", "Av. Josué de Queiros, 1958", "Av. Josué de Queiros, 3688", "BAHAMAS MIX"],

    "RISOLETA NEVES II/COHAB": ["R. Ana Dias, 94", "R. Domingos E. dos Reis, 191", "R. Domingos E. dos Reis, 41", "Av. Maria Alves Barbosa, 1456",
    "Av. Maria Alves Barbosa, 1385", "Av. Maria Alves Barbosa, 1090", "Av. Maria Alves Barbosa, 880", "Av. Maria Alves Barbosa, 474",
    "Av. Maria Alves Barbosa, 325", "Iago Pimentel", "R. Sao João, 349", "R. Sao João, 159", "R. Padre Rocha, 199", "R. Padre Rocha, 17", "Igreja São Francisco",
    "Praça dos Expedicionários", "Av. Nossa Sra. do Pilar, 11", "R. Hermilio Alves, 276", "R. Antônio Rocha, 271", "Aureliano Pimentel", "Av. Leite de Castro, 250",
    "Rodoviária", "R. Antônio Agostini, 133", "R. Dr. Kleber Vasques Filgueiras, 84", "Igreja Senhor Bom Jesus", "Av. Sete de Setembro, 128", "Ponto INOOCOP", "C. Independente",
    "Av. do Contorno, 173", "Av. do Contorno, 1033", "Av. do Contorno, 745", "R. Eng. José Luis Amarante, 175"],

    "COHAB/RISOLETA NEVES II": ["R. Eng. José Luis Amarante, 175", "R. Eng. José Luis Amarante, 13A", "Av. do Contorno, 41", "Av. do Contorno, 9", "C. Independente",
    "Ponto INOOCOP", "Av. Sete de Setembro, 75", "Av. Sete de Setembro, 311", "R. José Falconeri dos Santos, 117", "R. Antônio Agostini, 104", "R. Frei Cândido, 22", "Av. Leite de Castro, 571",
    "Av. Leite de Castro, 125", "Rua Paulo Freitas, 75", "Terminal Turístico", "Santa Casa", "Av. Tiradentes, 792", "Biquinha", "R. Padre Rocha, 104", "R. Padre Rocha, 277", "R. Sao João, 124",
    "R. Sao João, 354", "Iago Pimentel", "Av. Maria Alves Barbosa, 328", "Av. Maria Alves Barbosa, 474", "Av. Maria Alves Barbosa, 736", "R. José Alves de Abreu, 58",
    "R. Ana Dias, 151", "R. Ana Dias, 492", "R. Ana Dias, 94",],

    "TEJUCO/SOLAR DA SERRA": ["R. José Rodrigues de Souza, 89", "R. José Rodrigues de Souza, 136", "R. Paulo Severino, 233", "R. Paulo Severino, 4", "R. Mario Mazzoni, 225",
    "R. Mario Mazzoni, 51", "R. Sao José Operario, 691", "R. Sao José Operario, 553", "R. Sao José Operario, 361", "R. Sao José Operario, 51", "Av. Gen. Osório, 717", "Av. Gen. Osório, 571",
    "R. Padre Rocha, 17", "Igreja São Francisco", "Praça dos Expedicionários", "R. Hermilio Alves, 276", "R. Antônio Rocha, 271", "Aureliano Pimentel", "Av. Leite de Castro, 250",
    "Rodoviária", "Av. Leite de Castro, 708", "Av. Leite de Castro, 854", "Av. Leite de Castro, 1092", "Av. Leite de Castro, 1322", "Av. Leite de Castro, 1380",
    "Av. Leite de Castro, 2254", "Posto Ale", "Av. Trinta e Um de Março, 572", "Av. Trinta e Um de Março, 742", "Av. Trinta e Um de Março, 1000",
    "Av. Trinta e Um de Março, 1470", "Av. Trinta e Um de Março, 1715", "Av. Trinta e Um de Março, 2322", "R. Angelo Cipriano, 30", "R. Angelo Cipriano, 110",
    "R. Américo Deodoro, 601", "R. Américo Deodoro, 115", "R. Américo Deodoro, 950", "Av. Loredo Vianini, 31", "R. Santo Agostinho, 49", "R. Santo Agostinho, 88",
    "R. Santo Agostinho, 210", "Av. Antonina De Almeida Neves, 95", "Av. Antonina De Almeida Neves, 515", "Av. Antonina De Almeida Neves, 590", "Av. Antonina De Almeida Neves, 777", 
    "Av. Antonina De Almeida Neves, 941", "R. José Luis Vieira, 79"],

    "SOLAR DA SERRA/TEJUCO": ["R. José Luis Vieira, 79", "Av. Antonina De Almeida Neves, 890", "Av. Antonina De Almeida Neves, 741", "Av. Antonina De Almeida Neves, 592", 
    "Av. Antonina De Almeida Neves, 410", "Av. Antonina De Almeida Neves, 236", "Av. Antonina De Almeida Neves, 30", "R. Santo Agostinho, 88", "R. Santo Agostinho, 210",
    "R. Santo Agostinho, 49", "Av. Loredo Vianini, 41", "R. Américo Deodoro, 950", "R. Américo Deodoro, 115", "R. Américo Deodoro, 619",
    "R. Américo Deodoro, 419", "R. Angelo Cipriano, 11", "Av. Trinta e Um de Março, 2307", "Av. Trinta e Um de Março, 1721", "Av. Trinta e Um de Março, 1467",
    "Av. Trinta e Um de Março, 1003", "Av. Trinta e Um de Março, 709", "Av. Leite de Castro, 1195", "Av. Leite de Castro, 1495", "E.E. Garcia de Lima", "João dos Santos",
    "Av. Leite de Castro, 571", "Av. Leite de Castro, 125", "Rua Paulo Freitas, 75", "Terminal Turístico", "Santa Casa", "Av. Tiradentes, 792", "Biquinha", "Av. Gen. Osório, 560",
    "Av. Gen. Osório, 736", "R. Sao José Operario, 48", "R. Sao José Operario, 362", "R. Sao José Operario, 512", "R. Sao José Operario, 680", "R. Mario Mazzoni, 97",
    "R. Mario Mazzoni, 176", "R. Paulo Severino, 4", "R. Paulo Severino, 233", "R. José Rodrigues de Souza, 117", "R. José Rodrigues de Souza, 45"], 

    "TEJUCO/BENGO": ["R. José Rodrigues de Souza, 89", "R. José Rodrigues de Souza, 136", "R. Paulo Severino, 233", "R. Paulo Severino, 4", "R. Mario Mazzoni, 225",
    "R. Mario Mazzoni, 51", "R. Sao José Operario, 691", "R. Sao José Operario, 553", "R. Sao José Operario, 361", "R. Sao José Operario, 51", "Av. Gen. Osório, 571",
    "R. Padre Rocha, 17", "Igreja São Francisco", "Praça dos Expedicionários", "R. Hermilio Alves, 276", "R. Antônio Rocha, 271", "Aureliano Pimentel", "Av. Leite de Castro, 250",
    "Rodoviária", "Av. Leite de Castro, 708", "Av. Leite de Castro, 854", "Av. Leite de Castro, 1092", "Av. Leite de Castro, 1322", "Av. Leite de Castro, 1380", "Av. Leite de Castro, 2254",
    "Bar último Gole", "Posto Felipão", "Av. Visc. do Rio Preto", "Ponto do Frigorífico", "Ponto do Pombal", "Ponto Pousada",
    "R. São Matheus de Lucena", "Ponto do Cunha"],

    "BENGO/TEJUCO": ["Ponto do Cunha", "R. São Matheus de Lucena", "Ponto do Pombal", "Ponto do Frigorífico", "VIVA VIDA", "Av. Leite de Castro, 1495", "E.E. Garcia de Lima", 
    "João dos Santos", "Av. Leite de Castro, 571", "Av. Leite de Castro, 125", "Rua Paulo Freitas, 75", "Terminal Turístico", "Santa Casa", "Av. Tiradentes, 792", "Biquinha", "Av. Gen. Osório, 560",
    "Av. Gen. Osório, 736", "R. Sao José Operario, 48", "R. Sao José Operario, 512", "R. Sao José Operario, 680", "R. Mario Mazzoni, 97",
    "R. Mario Mazzoni, 225", "R. Paulo Severino, 4", "R. José Rodrigues de Souza, 117", "R. José Rodrigues de Souza, 45"],

    "BARRO PRETO/PIO XII": ["R. Juvenal Vaz Guimarães, 59", "R. João D'Angelo, 276", "R. João D'Angelo, 65", "Av. Maria Alves Barbosa, 507", 
    "Av. Maria Alves Barbosa, 474", "Av. Maria Alves Barbosa, 325", "Iago Pimentel", "R. Sao João, 349", "R. Sao João, 159", "R. Padre Rocha, 199",
    "R. Padre Rocha, 104", "R. Padre Rocha, 17", "Biquinha", "Igreja São Francisco", "Praça dos Expedicionários", "R. Hermilio Alves, 276", "R. Antônio Rocha, 271", "Aureliano Pimentel",
    "Av. Leite de Castro, 250", "Rodoviária", "R. Antônio Agostini, 133", "R. Dr. Kleber Vasques Filgueiras, 84", "R. José Falconeri dos Santos, 117",
    "Igreja Senhor Bom Jesus", "Av. Josué de Queiros, 12", "Av. Josué de Queiros, 200", "Av. Josué de Queiros, 395", "Av. Josué de Queiros, 434",
    "Av. Josué de Queiros, 681", "R. Santa Madalena, 132", "R. Santa Madalena, 146", "R. Santa Madalena, 470", "R. Santa Madalena, 469",
    "R. Pedro Farnese, 454", "R. Pedro Farnese, 688", "R. Pedro Farnese, 721", "R. Pedro Farnese, 719", "R. das Açucenas, 263", "R. Pedro Farnese, 276",
    "R. Vitória Régia, 597", "R. dos Crisantemos, 321", "R. dos Crisantemos, 273", "R. das Orquídeas, 186"],

    "PIO XII/BARRO PRETO": ["R. das Orquídeas, 186", "R. das Orquídeas, 272", "R. das Orquídeas, 331", "R. Vitória Régia, 597", "R. das Açucenas, 276",
    "R. Pedro Farnese, 719", "R. Pedro Farnese, 721", "R. Pedro Farnese, 501", "R. Pedro Farnese, 454", "R. Jorn Beline dos Santos, 533",
    "R. Santa Madalena, 469", "R. Santa Madalena, 132", "Av. Josué de Queiros, 681", "Av. Josué de Queiros, 417", "Av. Josué de Queiros, 200",
    "Av. Josué de Queiros, 12", "R. José Falconeri dos Santos, 117", "R. Antônio Agostini, 104", "R. Frei Cândido, 22", "Av. Leite de Castro, 571",
    "Av. Leite de Castro, 125", "Terminal Turístico", "Santa Casa", "Biquinha", "R. Padre Rocha, 17", "Av. Gen. Osório, 560", "R. Sao José Operario, 48", 
    "R. Sao José Operario, 362", "Tv. Henriqueta Conceicao, 21", "Av. Maria Alves Barbosa, 328", "Av. Maria Alves Barbosa, 325",
    "Av. Maria Alves Barbosa, 474", "R. João D'Angelo, 276", "R. Juvenal Vaz Guimarães, 59"],

    "BONFIM/SENHOR DOS MONTES": ["R. BN, 301", "R. João Domingos da Silva, 241", "R. BG, 121", "R. Antonio Floriano, 167", "R. Antonio Floriano, 265",
    "R. Antonio Abreu, 135", "R. José Santana da Silva, 85", "R. Escrivao Farnese, 246", "R. Escrivao Farnese, 21", "R. João da Mata, 111",
    "R. Dr. João Salustiano, 131", "Av. Nossa Sra. do Pilar, 11", "R. Hermilio Alves, 276", "R. Antônio Rocha, 271", "Aureliano Pimentel", 
    "Av. Leite de Castro, 250", "Rodoviária", "R. Frei Cândido, 274", "R. Frei Cândido, 26", "R. Padre João Pimentel, 129", "R. João Meirinho, 14",
    "R. Padre Machado, 312", "Praça Sao Geraldo", "R. Carmelo Cardoso, 46", "R. João Wilsom, 31", "R. Angelo Tirapeli, 31",
    "R. Benjamin Resende, 261", "R. Benjamin Resende, 103", "R. Benjamin Resende, 9", "R. José Pereira Filho, 41", "R. João Henrique, 78"],

    "SENHOR DOS MONTES/BONFIM": ["R. João Henrique, 78", "R. José Pereira Filho, 10", "R. José Pereira Filho, 86", "R. Andradas, 300", "R. João Wilsom, 54",
    "R. João Wilsom, 117", "R. João Wilsom, 3", "R. Carmelo Cardoso, 1", "Igreja Sao Geraldo", "R. Padre Machado, 321", "R. Barbara Heliodora, 8",
    "R. Padre João Pimentel, 121", "R. Dom Silvério, 26", "Av. Leite de Castro, 571", "Av. Leite de Castro, 125", "Rua Paulo Freitas, 75", "Terminal Turístico", 
    "Santa Casa", "Av. Tiradentes, 792", "Biquinha", "Igreja São Francisco", "R. Dr. José Bastos, 74", "R. Dr. José Bastos, 4",
    "R. Dr. João Salustiano, 131", "R. João da Mata, 88", "R. Escrivao Farnese, 20", "Praça Bonfim", "R. Geraldo Pinto Lima, 425", "R. Geraldo Pinto Lima, 700", 
    "R. Buri, 197", "R. Olimpia, 186", "R. Gama, 426", "Trevo Bonfim", "Rod. Miguel Batista BR265", "Rod. Acesso Trevo Tejuco", "R. BN, 301"],

    "CTAN/BIQUINHA - VIA MATOSINHOS": ["Campus CTAN", "Posto Felipão", "VIVA VIDA", "Av. Leite de Castro, 1195", 
    "Av. Leite de Castro, 1495", "E.E. Garcia de Lima", "João dos Santos", "Rodoviária", "R. Dr. Kleber Vasques Filgueiras, 84",
    "R. José Falconeri dos Santos, 117", "R. Antônio Agostini, 104", "R. Frei Cândido, 22", "Av. Leite de Castro, 571",
    "Av. Leite de Castro, 125", "Rua Paulo Freitas, 75", "Santa Casa", "Av. Tiradentes, 792", "Biquinha", "R. Padre Rocha, 31"],

    "CTAN/BIQUINHA - DIRETO": ["Campus CTAN", "Posto Felipão", "VIVA VIDA", "Av. Leite de Castro, 1195", 
    "Av. Leite de Castro, 1495", "E.E. Garcia de Lima", "João dos Santos", "Av. Leite de Castro, 571",
    "Av. Leite de Castro, 125", "Rua Paulo Freitas, 75", "Santa Casa", "Av. Tiradentes, 792", "Biquinha", "R. Padre Rocha, 31"],

    "CTAN/BONFIM": ["Campus CTAN", "Posto Felipão", "VIVA VIDA", "Av. Leite de Castro, 1195", 
    "Av. Leite de Castro, 1495", "E.E. Garcia de Lima", "João dos Santos", "R. Frei Cândido, 274", "R. Dom Silvério, 26",
    "Rodoviária", "R. Antônio Agostini, 133", "R. Dr. Kleber Vasques Filgueiras, 84", "Av. Josué de Queiros, 12", "Av. Josué de Queiros, 200",
    "Av. Josué de Queiros, 434", "Av. Sete de Setembro, 293", "Av. Sete de Setembro, 75", "Av. Sete de Setembro, 311",
    "R. José Falconeri dos Santos, 117", "R. Antônio Agostini, 104", "R. Frei Cândido, 22", "Av. Leite de Castro, 571", "Av. Leite de Castro, 125", 
    "Rua Paulo Freitas, 75", "Santa Casa", "Av. Tiradentes, 792", "Igreja São Francisco", "R. Dr. José Bastos, 74", "R. Dr. José Bastos, 4",
    "R. Dr. João Salustiano, 131", "R. João da Mata, 88", "R. Escrivao Farnese, 20", "Praça Bonfim", "R. Expedicionario Geraldo Soares, 8",
    "R. Expedicionario Geraldo Soares, 186", "R. Nina Barbosa Neves, 30", "R. AF, 222", "R. Frei Galvao, 121", "R. BN, 301"], 

    "BIQUINHA/CTAN - VIA MATOSINHOS": ["R. Padre Rocha, 31", "Biquinha", "Igreja São Francisco", "R. Hermilio Alves, 276",
    "R. Antônio Rocha, 271", "Aureliano Pimentel", "Av. Leite de Castro, 250", "Rodoviária", "R. Antônio Agostini, 133", "R. Dr. Kleber Vasques Filgueiras, 84", 
    "R. Antônio Agostini, 104", "R. Frei Cândido, 22", "Av. Leite de Castro, 708", "Av. Leite de Castro, 854", "Av. Leite de Castro, 1092", 
    "Av. Leite de Castro, 1322", "Av. Leite de Castro, 1380", "Av. Leite de Castro, 2254", "Bar último Gole", "Posto Felipão", "Campus CTAN"],

    "BIQUINHA/CTAN - VIA IGREJA SAO FRANCISCO": ["Igreja São Francisco", "R. Hermilio Alves, 276",
    "R. Antônio Rocha, 271", "Aureliano Pimentel", "Av. Leite de Castro, 250","Av. Leite de Castro, 708",
    "Av. Leite de Castro, 854", "Av. Leite de Castro, 1092", "Av. Leite de Castro, 1322", "Av. Leite de Castro, 1380",
    "Av. Leite de Castro, 2254", "Bar último Gole", "Posto Felipão", "Campus CTAN"],

    "BIQUINHA/CTAN - DIRETO": ["R. Padre Rocha, 31", "Biquinha", "Igreja São Francisco", "R. Hermilio Alves, 276",
    "R. Antônio Rocha, 271", "Aureliano Pimentel", "Av. Leite de Castro, 250","Av. Leite de Castro, 708",
    "Av. Leite de Castro, 854", "Av. Leite de Castro, 1092", "Av. Leite de Castro, 1322", "Av. Leite de Castro, 1380",
    "Av. Leite de Castro, 2254", "Bar último Gole", "Posto Felipão", "Campus CTAN"],

    "BIQUINHA/CTAN - VIA LENHEIRO": ["R. José Rodrigues de Souza, 89", "R. José Rodrigues de Souza, 136", "R. Paulo Severino, 233", "R. Paulo Severino, 4", "R. Mario Mazzoni, 225",
    "R. Mario Mazzoni, 51", "R. Sao José Operario, 691", "R. Sao José Operario, 553", "R. Sao José Operario, 361", "R. Sao José Operario, 51", "Av. Gen. Osório, 717", "Av. Gen. Osório, 571",
    "R. Padre Rocha, 17", "Biquinha", "Igreja São Francisco", "Praça dos Expedicionários", "R. Hermilio Alves, 276", "R. Antônio Rocha, 271", "Aureliano Pimentel", "Av. Leite de Castro, 250",
    "Rodoviária", "R. Antônio Agostini, 133", "R. Dr. Kleber Vasques Filgueiras, 84", "Av. Josué de Queiros, 12", "Av. Josué de Queiros, 200", "Av. Josué de Queiros, 434", 
    "Av. Sete de Setembro, 293", "Av. Sete de Setembro, 75", "Av. Sete de Setembro, 311", "R. José Falconeri dos Santos, 117", "R. Antônio Agostini, 104", "R. Frei Cândido, 22", 
    "Av. Leite de Castro, 708", "Av. Leite de Castro, 854", "Av. Leite de Castro, 1092", "Av. Leite de Castro, 1322", "Av. Leite de Castro, 1380",
    "Av. Leite de Castro, 2254", "Bar último Gole", "Posto Felipão", "Campus CTAN"],

    "GIAROLA/COLINAS": ["R. Américo Longati, 1417", "R. Américo Longati, 1141", "R. Américo Longati, 511", "R. José Eugenio de Almeida, 305",
    "R. Américo Deodoro, 18", "R. Américo Deodoro, 950", "Av. Loredo Vianini, 31", "Mart Minas", "Aeroporto de SJDR", "Av. Loredo Vianini, 41",
    "R. Américo Deodoro, 950", "R. Américo Deodoro, 115", "R. Américo Deodoro, 619", "R. Américo Deodoro, 419", "R. Angelo Cipriano, 11", 
    "Av. Trinta e Um de Março, 2307", "Av. Trinta e Um de Março, 1721",  "Av. Trinta e Um de Março, 1467",  "Av. Trinta e Um de Março, 1003",
    "Av. Trinta e Um de Março, 709", "Av. Domingos Pinto Camarano, 130", "Av. Domingos Pinto Camarano, 377", "R. Tome Portes Del Rei, 185",
    "Av. Sete de Setembro, 400", "Av. Josué de Queiros, 417", "Av. Josué de Queiros, 189", "Igreja Senhor Bom Jesus", 
    "R. José Falconeri dos Santos, 117", "R. Antônio Agostini, 104", "R. Frei Cândido, 22", "Av. Leite de Castro, 571",  "Av. Leite de Castro, 125", 
    "Rua Paulo Freitas, 75", "Terminal Turístico", "Santa Casa", "Av. Tiradentes, 792", "Igreja São Francisco", "Praça dos Expedicionários",
    "Praça Duque de Caxias", "Av. Oito de Dezembro, 100", "Av. Oito de Dezembro, 600", "Av. Dr. José Caetano de Carvalho, 755",
    "R. Elpidio A. Ramalho, 15","R. Antonio Francisco Gonçalves, 180", "UNIPTAN"],

    "GIAROLA/COLINAS - VIA HOSPITAL": ["R. Américo Longati, 1417", "R. Américo Longati, 1141", "R. Américo Longati, 511", "R. José Eugenio de Almeida, 305",
    "R. Américo Deodoro, 18", "Mart Minas", "Aeroporto de SJDR", "Av. Loredo Vianini, 41", "R. Américo Deodoro, 115", "R. Américo Deodoro, 619", 
    "R. Américo Deodoro, 419", "R. Angelo Cipriano, 11", "Av. Trinta e Um de Março, 2307", "Av. Trinta e Um de Março, 1721",  
    "Av. Trinta e Um de Março, 1467",  "Av. Trinta e Um de Março, 1003", "Av. Trinta e Um de Março, 709", "Av. Domingos Pinto Camarano, 130", 
    "Av. Domingos Pinto Camarano, 377", "R. Tome Portes Del Rei, 185", "Av. Sete de Setembro, 400", "Av. Josué de Queiros, 417", "Av. Josué de Queiros, 189", 
    "Igreja Senhor Bom Jesus", "R. José Falconeri dos Santos, 117", "R. Antônio Agostini, 104", "R. Frei Cândido, 22", "Av. Leite de Castro, 571",  
    "Av. Leite de Castro, 125", "Rua Paulo Freitas, 75", "HOSPITAL", "R. Padre Rocha, 17", "Igreja São Francisco", "Praça dos Expedicionários",
    "Praça Duque de Caxias", "Av. Oito de Dezembro, 100", "Av. Oito de Dezembro, 600", "Av. Dr. José Caetano de Carvalho, 755",
    "R. Elpidio A. Ramalho, 15","R. Antonio Francisco Gonçalves, 180", "UNIPTAN" ],

    "CIDADE/UNIPTAN": ["Av. Maria Alves Barbosa, 1385", "Av. Maria Alves Barbosa, 1090", "Av. Maria Alves Barbosa, 880",
    "Av. Maria Alves Barbosa, 507", "Av. Maria Alves Barbosa, 325", "Iago Pimentel", "R. Sao João, 349", "R. Sao João, 124",
    "R. Sao João, 159", "R. Padre Rocha, 277", "R. Padre Rocha, 199", "R. Padre Rocha, 17",
    "Igreja São Francisco", "Praça dos Expedicionários", "R. Hermilio Alves, 276", "R. Antônio Rocha, 271", "Aureliano Pimentel",
    "Av. Leite de Castro, 250", "Rodoviária", "R. Antônio Agostini, 133", "R. Dr. Kleber Vasques Filgueiras, 84",
    "Av. Josué de Queiros, 12", "Av. Josué de Queiros, 200", "Av. Josué de Queiros, 434", "Av. Josué de Queiros, 699",
    "Av. Josué de Queiros, 870", "Av. Josué de Queiros, 1094", "Av. Josué de Queiros, 1396", "Av. Josué de Queiros, 2674",
    "Av. Josué de Queiros, 1958", "Av. Josué de Queiros, 3288", "Posto Jacaré, BR265", "UNIPTAN"],

    "UNIPTAN/CIDADE": ["UNIPTAN", "Posto Jacaré, BR265", "BAHAMAS MIX", "Av. Josué de Queiros, 2841", "Av. Josué de Queiros, 1381", "Av. Josué de Queiros, 1093",
    "Av. Josué de Queiros, 879", "Av. Josué de Queiros, 671", "Av. Josué de Queiros, 417", "Av. Josué de Queiros, 189",
    "Igreja Senhor Bom Jesus", "R. José Falconeri dos Santos, 117", "R. Antônio Agostini, 104", "R. Frei Cândido, 22",
    "Av. Leite de Castro, 571",  "Av. Leite de Castro, 125", "Rua Paulo Freitas, 75", "Santa Casa", "Av. Tiradentes, 792", "Biquinha", 
    "R. Padre Rocha, 104", "R. Sao João, 124", "R. Sao João, 354", "Iago Pimentel", "Av. Maria Alves Barbosa, 328", "Av. Maria Alves Barbosa, 325", 
    "Av. Maria Alves Barbosa, 736", "Av. Maria Alves Barbosa, 1074", "Av. Maria Alves Barbosa, 1090"],

    "SJDR/RIO DAS MORTES": ["Terminal Rodoviário", "Av. Leite de Castro, 571", "Av. Leite de Castro, 125", "Rua Paulo Freitas, 75", "Santa Casa", "Av. Tiradentes, 792", 
    "Biquinha", "R. Padre Rocha, 104", "R. Padre Rocha, 277", "R. Sao João, 124", "R. Sao João, 354", "Iago Pimentel", "Av. Maria Alves Barbosa, 507",
    "Av. Maria Alves Barbosa, 736", "Av. Maria Alves Barbosa, 1024", "Av. Maria Alves Barbosa, 1456", "Av. Maria Alves Barbosa, 350",
    "Clínica de Recuperação", "Acesso Tijuco, BR265", "Rod. Miguel Batista, BR265", "Ponto do Biligancho", "Ponto da Boate Charminas", "Ponto da Bozel",
    "Ponto Viveiro Esteio", "R. Min. Gabriel Passos, 189", "R. Vereador Ernesto Braga, 8", "R. Vereador Ernesto Braga, 112", "R. João Silvério da Silva, 1257",
    "R. João Silvério da Silva, 1033", "R. João Silvério da Silva, 615", "R. João Silvério da Silva, 555",
    "R. José Teodoro da Silva, 288", "R. Min. Gabriel Passos, 322", "Trevo Rio das Mortes", "R. Min. Gabriel Passos, 331", "Ponto Entrada do Largo da Cruz, BR265",
    "Ponto Goiabeira do Meio(Rio Das Mortes)", "Ponto da Nadir(Rio Das Mortes)", "Ponto da Cava(Rio Das Mortes)", "Ponto Povoado Canela(Rio Das Mortes)"],

    "RIO DAS MORTES/SJDR": ["Ponto Povoado Canela(Rio Das Mortes)", "Ponto da Cava(Rio Das Mortes)", "Ponto da Nadir(Rio Das Mortes)", "Ponto Goiabeira do Meio(Rio Das Mortes)",
    "Ponto Entrada do Largo da Cruz, BR265", "R. Min. Gabriel Passos, 322", "R. Maestro José Candido Neves, 342", "R. Vereador Ernesto Braga, 185",
    "R. José Teodoro da Silva, 288", "R. João Silvério da Silva, 555", "R. João Silvério da Silva, 615", "R. João Silvério da Silva, 1033", "R. Vereador Ernesto Braga, 30",
    "R. Vereador Ernesto Braga, 112", "R. Vereador Ernesto Braga, 8", "R. Min. Gabriel Passos, 189", "Ponto Viveiro Esteio", "Ponto Descida da Bozel",
    "Ponto da Boate Charminas", "Ponto Zé Maria Mendonça", "Ponto do Biligancho", "Rod. Miguel Batista, BR265", "Acesso Tijuco, BR265",
    "Av. Maria Alves Barbosa, 350",  "Av. Maria Alves Barbosa, 1456",  "Av. Maria Alves Barbosa, 1385",  "Av. Maria Alves Barbosa, 1090",
    "Av. Maria Alves Barbosa, 880",  "Av. Maria Alves Barbosa, 328", "Iago Pimentel", "R. Sao João, 349", "R. Sao João, 159", "R. Padre Rocha, 199",
    "Biquinha", "Praça dos Expedicionários", "R. Hermilio Alves, 276", "R. Antônio Rocha, 271", "Aureliano Pimentel", "Terminal Rodoviário"],

    "ESTAÇÃO/SOLAR DA SERRA": ["R. Hermilio Alves, 276", "R. Antônio Rocha, 271", "Aureliano Pimentel", "Av. Leite de Castro, 250",
    "Rodoviária", "Av. Leite de Castro, 708", "Av. Leite de Castro, 854", "Av. Leite de Castro, 1092", "Av. Leite de Castro, 1322", "Av. Leite de Castro, 1380",
    "Av. Leite de Castro, 2254", "Posto Ale",  "Av. Trinta e Um de Março, 472", "Av. Trinta e Um de Março, 742", "Av. Trinta e Um de Março, 1000",
    "Av. Trinta e Um de Março, 1470", "Av. Trinta e Um de Março, 1715", "Av. Trinta e Um de Março, 2322", "R. Angelo Cipriano, 30", "R. Angelo Cipriano, 110",
    "R. Américo Deodoro, 601", "R. Américo Deodoro, 950", "Av. Loredo Vianini, 31", "R. Santo Agostinho, 49", 
    "R. Santo Agostinho, 210", "R. Santo Agostinho, 88", "Av. Antonina De Almeida Neves, 95", "Av. Antonina De Almeida Neves, 515", "Av. Antonina De Almeida Neves, 590", "Av. Antonina De Almeida Neves, 777", 
    "Av. Antonina De Almeida Neves, 941", "R. José Luis Vieira, 79"],

    "SOLAR DA SERRA/ESTAÇÃO": ["R. José Luis Vieira, 79", "Av. Antonina De Almeida Neves, 890", "Av. Antonina De Almeida Neves, 741", "Av. Antonina De Almeida Neves, 592",
    "Av. Antonina De Almeida Neves, 410", "Av. Antonina De Almeida Neves, 236", "Av. Antonina De Almeida Neves, 30", "R. Santo Agostinho, 88",
    "R. Santo Agostinho, 210", "R. Santo Agostinho, 49", "Av. Loredo Vianini, 41", "R. Américo Deodoro, 950", "R. Américo Deodoro, 115",
    "R. Américo Deodoro, 619", "R. Américo Deodoro, 419", "R. Angelo Cipriano, 11",  "Av. Trinta e Um de Março, 2307",  "Av. Trinta e Um de Março, 1721",
    "Av. Trinta e Um de Março, 1467",  "Av. Trinta e Um de Março, 1003",  "Av. Trinta e Um de Março, 709", "Av. Leite de Castro, 1195",
    "Av. Leite de Castro, 1495",  "E.E. Garcia de Lima", "João dos Santos", "Av. Leite de Castro, 571", "Av. Leite de Castro, 125", "Rua Paulo Freitas, 75", "Terminal Turístico", "R. Hermilio Alves, 276" ],

    "GIAROLA/UNIPTAN": ["R. Américo Longati, 1417", "R. Américo Longati, 1141", "R. Américo Longati, 511", "R. Américo Longati, 3", "R. José Eugenio de Almeida, 305",
    "R. José Eugenio de Almeida, 465", "Mart Minas", "Av. Loredo Vianini, 41", "R. Américo Deodoro, 950", "R. Américo Deodoro, 115", "R. Américo Deodoro, 619", 
    "R. Américo Deodoro, 419", "R. Angelo Cipriano, 11", "Av. Trinta e Um de Março, 2307", "Av. Trinta e Um de Março, 1721",  "Av. Trinta e Um de Março, 1467", 
    "Av. Trinta e Um de Março, 1003", "Av. Trinta e Um de Março, 709", "Av. Trinta e Um de Março, 472", "Av. Leite de Castro, 1195",  "Av. Leite de Castro, 1495", 
    "E.E. Garcia de Lima", "João dos Santos", "Av. Leite de Castro, 571", "Av. Leite de Castro, 125", "Rua Paulo Freitas, 75", "Santa Casa", "Av. Tiradentes, 792", 
    "Igreja São Francisco", "Praça dos Expedicionários", "Praça Duque de Caxias", "Av. Oito de Dezembro, 100", "Av. Oito de Dezembro, 600", "Av. Dr. José Caetano de Carvalho, 755", "UNIPTAN"],

    "COLINAS/ROD. CIRCULAR": ["Rodoviária", "Av. Leite de Castro, 571",
    "Av. Leite de Castro, 125", "Rua Paulo Freitas, 75", "Terminal Turístico", "Av. Tiradentes, 792", "Igreja São Francisco", "Praça dos Expedicionários",
    "Praça Duque de Caxias", "Av. Oito de Dezembro, 100", "Av. Oito de Dezembro, 600", "R. Antonio Francisco Gonçalves, 180",
    "UNIPTAN", "R. Elpidio A. Ramalho, 15", "Av. Pref. Lourival Gonçalves de Andrade, 5", "R. Dez, 482", "R. Profa. Margarida Moreira Neves, 263",
    "R. Henrique Benfenati, 123", "Praça Duque de Caxias", "R. Hermilio Alves, 276", "R. Antônio Rocha, 271", "Aureliano Pimentel",
    "Av. Leite de Castro, 250",],

    "SOLAR DA SERRA/GUARDA-MOR": ["R. José Luis Vieira, 79", "Av. Antonina De Almeida Neves, 890", "Av. Antonina De Almeida Neves, 741", "Av. Antonina De Almeida Neves, 592", 
    "Av. Antonina De Almeida Neves, 410", "Av. Antonina De Almeida Neves, 236", "Av. Antonina De Almeida Neves, 30", "Av. Luis Giarola, 100", "Av. Luis Giarola, 385",
    "Av. Vicente Rosa, 92", "Av. do Contorno, 745", "Av. do Contorno, 41", "Av. do Contorno, 9", "C. Independente", "R. Tome Portes Del Rei, 185", "Av. Sete de Setembro, 75",
    "Av. Sete de Setembro, 311", "R. José Falconeri dos Santos, 117", "R. Antônio Agostini, 104", "R. Frei Cândido, 22",
    "Av. Leite de Castro, 571",  "Av. Leite de Castro, 125", "Rua Paulo Freitas, 75", "Terminal Turístico",
    "Santa Casa", "Av. Tiradentes, 792", "Biquinha", "R. Padre Rocha, 104", "R. Gustavo Alves Braga, 97", "R. Ver. Vicente Cantelmo, 210",
    "R. Ver. Vicente Cantelmo, 380", "R. Ver. Vicente Cantelmo, 775", "R. Ver. Vicente Cantelmo, 995", "R. Delegado José Lima, 760"],

    "GUARDA-MOR/SOLAR DA SERRA": ["R. Delegado José Lima, 760", "R. Ana de Oliveira Silva, 123", "R. Padre Rocha, 31", "Biquinha", "Igreja São Francisco", 
    "Praça dos Expedicionários", "R. Hermilio Alves, 276", "R. Antônio Rocha, 271", "Aureliano Pimentel", "Av. Leite de Castro, 250", "Rodoviária", 
    "R. Antônio Agostini, 133", "R. Dr. Kleber Vasques Filgueiras, 84", "Igreja Senhor Bom Jesus", "Av. Sete de Setembro, 128", "Ponto INOOCOP", "C. Independente",
    "Av. do Contorno, 1033", "Av. do Contorno, 745", "Av. Vicente Rosa, 92", "Av. Luis Giarola, 530", "Av. Luis Giarola, 100", "Av. Antonina De Almeida Neves, 515",
    "Av. Antonina De Almeida Neves, 590", "Av. Antonina De Almeida Neves, 777", "Av. Antonina De Almeida Neves, 941", "R. José Luis Vieira, 79"], 

}

# ROBUSTNESS METRICS - GLOBAL EFFICIENCY
# RANDOM AND TARGETED DISRUPTIONS - DEGREE CENTRALITY, BETWEENNESS CENTRALITY, CLOSENESS CENTRALITY

# ----------------------- MODELAGEM DA REDE ----------------------- #

REDE = nx.MultiDiGraph()

for nome_linha, paradas in linhas.items():

    for parada in paradas:
       
        REDE.add_node(parada)

    for i in range(len(paradas) - 1):

        origem = paradas[i]
        destino = paradas[i + 1]

        REDE.add_edge(
            origem,
            destino,
            linha = nome_linha
        )

# ----------------------- GLOBAL EFFICIENCY - PRE-DISRUPTION ----------------------- #

global_efficiency_original = global_efficiency(REDE)


# ----------------------- RANDOM DISRUPTION ----------------------- #

numero_simulacoes = 50
N_original = len(REDE.nodes())

# Guardar as eficiências de cada simulação
simulacoes_random = []
simulacoes_random_fixa = []

# Guardar a quantidade de componentes e o tamanho da maior componente
simulacoes_componentes_random = []
simulacoes_maior_componente_random = []

for i in range(numero_simulacoes):

    REDE_RANDOM = REDE.copy()

    vertices_removidos_random = []
    eficiencias_random = []
    eficiencias_random_fixa = []
    impacto_vertices = []

    componentes_random = []
    maior_componente_random = []

    eficiencias_random.append(global_efficiency_original)
    eficiencias_random_fixa.append(
        global_efficiency_referencia_original(REDE, N_original)
    )

    # Valores iniciais das componentes
    componentes_random.append(numero_componentes(REDE_RANDOM))
    maior_componente_random.append(tamanho_maior_componente(REDE_RANDOM))

    eficiencia_anterior = global_efficiency_original

    while REDE_RANDOM.number_of_nodes() > 0:

        vertice_escolhido = random.choice(list(REDE_RANDOM.nodes()))
        REDE_RANDOM.remove_node(vertice_escolhido)
        vertices_removidos_random.append(vertice_escolhido)

        nova_eficiencia = global_efficiency(REDE_RANDOM)
        eficiencias_random.append(nova_eficiencia)

        nova_eficiencia_fixa = global_efficiency_referencia_original(REDE_RANDOM, N_original)
        eficiencias_random_fixa.append(nova_eficiencia_fixa)

        impacto = eficiencia_anterior - nova_eficiencia
        impacto_vertices.append(impacto)
        eficiencia_anterior = nova_eficiencia

        componentes_random.append(numero_componentes(REDE_RANDOM))
        maior_componente_random.append(tamanho_maior_componente(REDE_RANDOM))

    
    simulacoes_random.append(eficiencias_random)
    simulacoes_random_fixa.append(eficiencias_random_fixa)
    simulacoes_componentes_random.append(componentes_random)
    simulacoes_maior_componente_random.append(maior_componente_random)



eficiencias_random = [sum(valores) / numero_simulacoes for valores in zip(*simulacoes_random)]
eficiencias_random_fixa = [sum(valores) / numero_simulacoes for valores in zip(*simulacoes_random_fixa)]
componentes_random = [sum(valores) / numero_simulacoes for valores in zip(*simulacoes_componentes_random)]
maior_componente_random = [sum(valores) / numero_simulacoes for valores in zip(*simulacoes_maior_componente_random)]

ranking_impacto = sorted(zip(vertices_removidos_random, impacto_vertices), key=lambda item: item[1], reverse=True)

for vertice, impacto in ranking_impacto[:10]:

    print(f"● Ponto: {vertice} / Impacto: {impacto}") 

print("\n")


# ----------------------- TARGETED DISRUPTION ----------------------- #
        
ordem_degree = degree_centrality(REDE)
ordem_betwenness = betwenness_centrality(REDE)
ordem_closeness = closeness_centrality(REDE)  

REDE_DEGREE = REDE.copy()
eficiencias_degree = []
componentes_conexo_degree = []
vertices_removidos_degree = []
impacto_vertices_degree = []
eficiencias_degree.append(global_efficiency_original)
componentes_conexo_degree.append(tamanho_maior_componente(REDE_DEGREE))

eficiencia_anterior = global_efficiency_original
ordem_d = ordem_degree.copy()

while ordem_degree:

    vertice_degree = ordem_degree.pop(0)
    REDE_DEGREE.remove_node(vertice_degree)
    vertices_removidos_degree.append(vertice_degree)

    nova_eficiencia = global_efficiency(REDE_DEGREE)
    eficiencias_degree.append(nova_eficiencia)
    
    impacto = eficiencia_anterior - nova_eficiencia
    impacto_vertices_degree.append(impacto)
    eficiencia_anterior = nova_eficiencia

    maior_componente = tamanho_maior_componente(REDE_DEGREE)
    componentes_conexo_degree.append(maior_componente)

ranking_impacto_degree = sorted(zip(vertices_removidos_degree, impacto_vertices_degree), key=lambda item: item[1], reverse=True)

print ("# ----------------------- TARGETED - DEGREE CENTRALITY ----------------------- #")

for vertice, impacto in ranking_impacto_degree[:10]:

    print(f"● Ponto: {vertice} / Impacto: {impacto}")

print("\n")

REDE_BETWENNESS = REDE.copy()
eficiencias_bet = []
componentes_conexo_bet = []
vertices_removidos_bet = []
impacto_vertices_bet = []
eficiencias_bet.append(global_efficiency_original)
componentes_conexo_bet.append(tamanho_maior_componente(REDE_BETWENNESS))

ordem_b = ordem_betwenness.copy()
eficiencia_anterior = global_efficiency_original

while ordem_betwenness:

    vertice_bet = ordem_betwenness.pop(0)
    REDE_BETWENNESS.remove_node(vertice_bet)
    vertices_removidos_bet.append(vertice_bet)

    nova_eficiencia = global_efficiency(REDE_BETWENNESS)
    eficiencias_bet.append(nova_eficiencia)
    
    impacto = eficiencia_anterior - nova_eficiencia
    impacto_vertices_bet.append(impacto)
    eficiencia_anterior = nova_eficiencia

    maior_componente = tamanho_maior_componente(REDE_BETWENNESS)
    componentes_conexo_bet.append(maior_componente)

ranking_impacto_bet = sorted(zip(vertices_removidos_bet, impacto_vertices_bet), key=lambda item: item[1], reverse=True)

print ("# ----------------------- TARGETED - BETWENNESS CENTRALITY ----------------------- #")

for vertice, impacto in ranking_impacto_bet[:10]:

    print(f"● Ponto: {vertice} / Impacto: {impacto}")

print("\n")

REDE_CLOSENESS = REDE.copy()
eficiencias_close = []
componentes_conexo_close = []
vertices_removidos_close = []
impacto_vertices_close = []
eficiencias_close.append(global_efficiency_original)
componentes_conexo_close.append(tamanho_maior_componente(REDE_CLOSENESS))

ordem_c = ordem_closeness.copy()
eficiencia_anterior = global_efficiency_original

while ordem_closeness:

    vertice_close = ordem_closeness.pop(0)
    REDE_CLOSENESS.remove_node(vertice_close)
    vertices_removidos_close.append(vertice_close)

    nova_eficiencia = global_efficiency(REDE_CLOSENESS)
    eficiencias_close.append(nova_eficiencia)
    
    impacto = eficiencia_anterior - nova_eficiencia
    impacto_vertices_close.append(impacto)
    eficiencia_anterior = nova_eficiencia

    maior_componente = tamanho_maior_componente(REDE_CLOSENESS)
    componentes_conexo_close.append(maior_componente)

ranking_impacto_close = sorted(zip(vertices_removidos_close, impacto_vertices_close), key=lambda item: item[1], reverse=True)

print ("# ----------------------- TARGETED - CLOSENESS CENTRALITY ----------------------- #")

for vertice, impacto in ranking_impacto_close[:10]:

    print(f"● Ponto: {vertice} / Impacto: {impacto}")



# ----------------------- PLOTAGEM ----------------------- #


plt.figure(figsize=(12, 7))

plt.plot(eficiencias_degree, label="Degree")
plt.plot(eficiencias_bet, label="Betweenness")
plt.plot(eficiencias_close, label="Closeness")
plt.plot(eficiencias_random, label="Aleatório")

plt.title("Eficiência global variável - Remoção de vértices")
plt.xlabel("Número de vértices removidos")
plt.ylabel("Eficiência global")
plt.legend()
plt.grid(True)
plt.tight_layout()

plt.show()

REDE_ATAQUE = REDE.copy()
N_original = len(REDE.nodes())

eficiencias_degree_fixa = []

eficiencias_degree_fixa.append(global_efficiency_referencia_original(REDE_ATAQUE, N_original))
componentes_degree = [numero_componentes(REDE_ATAQUE)]

for vertice in ordem_d:

    REDE_ATAQUE.remove_node(vertice)

    eficiencias_degree_fixa.append(global_efficiency_referencia_original(REDE_ATAQUE, N_original))
    componentes_degree.append(numero_componentes(REDE_ATAQUE))


REDE_ATAQUE = REDE.copy()

eficiencias_betwenness_fixa = []

componentes_betwenness = [numero_componentes(REDE_ATAQUE)]
eficiencias_betwenness_fixa.append(global_efficiency_referencia_original(REDE_ATAQUE, N_original))

for vertice in ordem_b:

    REDE_ATAQUE.remove_node(vertice)

    eficiencias_betwenness_fixa.append(global_efficiency_referencia_original(REDE_ATAQUE, N_original))
    componentes_betwenness.append(numero_componentes(REDE_ATAQUE))
    

REDE_ATAQUE = REDE.copy()

eficiencias_closeness_fixa = []

eficiencias_closeness_fixa.append(global_efficiency_referencia_original(REDE_ATAQUE, N_original))
componentes_closeness = [numero_componentes(REDE_ATAQUE)]

for vertice in ordem_c:

    REDE_ATAQUE.remove_node(vertice)

    eficiencias_closeness_fixa.append(global_efficiency_referencia_original(REDE_ATAQUE, N_original))
    componentes_closeness.append(numero_componentes(REDE_ATAQUE))


plt.figure(figsize=(12, 7))
plt.plot(eficiencias_degree_fixa, label="Degree")
plt.plot(eficiencias_betwenness_fixa, label="Betweenness")
plt.plot(eficiencias_closeness_fixa, label="Closeness")
plt.plot(eficiencias_random_fixa, label="Random")
plt.title("Eficiência - Referência fixa")
plt.xlabel("Número de vértices removidos")
plt.ylabel("Eficiência")
plt.legend()
plt.grid(True)
plt.tight_layout()
plt.show()
plt.figure(figsize=(12, 7))

plt.plot(componentes_conexo_degree, label="Degree")
plt.plot(componentes_conexo_bet, label="Betweenness")
plt.plot(componentes_conexo_close, label="Closeness")
plt.plot(maior_componente_random, label="Aleatório")
plt.title("Evolução da maior componente fortemente conexa")
plt.xlabel("Número de vértices removidos")
plt.ylabel("Número de vértices na maior componente")
plt.legend()
plt.grid(True)
plt.tight_layout()
plt.show()

plt.figure(figsize=(12, 7))

plt.plot(componentes_degree, label="Degree")
plt.plot(componentes_betwenness, label="Betweenness")
plt.plot(componentes_closeness, label="Closeness")
plt.plot(componentes_random, label="Aleatório")
plt.title("Evolução do número de componentes fortemente conexas")
plt.xlabel("Número de vértices removidos")
plt.ylabel("Quantidade de componentes")
plt.legend()
plt.grid(True)
plt.tight_layout()
plt.show()


area_random  = np.trapezoid(eficiencias_random_fixa)
area_degree = np.trapezoid(eficiencias_degree_fixa)
area_betwenness = np.trapezoid(eficiencias_betwenness_fixa)
area_closeness = np.trapezoid(eficiencias_closeness_fixa)

area_r  = np.trapezoid(eficiencias_random)
area_d = np.trapezoid(eficiencias_degree)
area_b = np.trapezoid(eficiencias_bet)
area_c = np.trapezoid(eficiencias_close)

print("Área - Random:", area_random)
print("Área - Degree:", area_degree)
print("Área - Betweenness:", area_betwenness)
print("Área - Closeness:", area_closeness)

area_media_random = area_random / (len(eficiencias_random_fixa) - 1)
area_media_degree = area_degree / (len(eficiencias_degree_fixa) - 1)
area_media_betwenness = (area_betwenness / (len(eficiencias_betwenness_fixa) - 1))
area_media_closeness = (area_closeness / (len(eficiencias_closeness_fixa) - 1))

area_ra = area_r / (len(eficiencias_random) - 1)
area_de = area_d / (len(eficiencias_degree) - 1)
area_betwe = (area_b / (len(eficiencias_bet) - 1))
area_cl = (area_c / (len(eficiencias_close) - 1))


print("Eficiência média V- Random:", area_ra)
print("Eficiência média V- Degree:", area_de)
print("Eficiência média V- Betweenness:", area_betwe)
print("Eficiência média V- Closeness:", area_cl)
print("Eficiência média E- Random:", area_media_random)
print("Eficiência média E- Degree:", area_media_degree)
print("Eficiência média E- Betweenness:", area_media_betwenness)
print("Eficiência média E- Closeness:", area_media_closeness)