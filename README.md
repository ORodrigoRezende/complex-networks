# Redes Complexas: São João del-Rei (MG)

Trabalho de análise da rede viária urbana e do transporte coletivo por ônibus de São João del-Rei (MG) usando grafos complexos. Os dados das ruas vêm do OpenStreetMap (OSM) recortados pela mancha urbana do IBGE (2022), e os itinerários das linhas de ônibus foram montados a partir das tabelas da cidade.

A parte de vulnerabilidade da malha viária segue a ideia de remoção progressiva de nós com base em medidas de centralidade (inspirada em Ficara et al., *Applied Network Science*, 2025), adaptada aqui para um grafo dirigido ponderado pelo comprimento das vias em metros, e depois cruzada com o trajeto das linhas de ônibus.

## Organização das pastas

```text
.
├── comum.py                       # Caminhos e funções compartilhadas pelos scripts da raiz
├── grafo_sao_joao_del_rei.py      # Baixa e recorta o grafo viário dirigido (OSM + IBGE 2022)
├── analise_robustez.py            # Simula remoção de nós (centralidades e aleatória)
├── mapas_robustez.py              # Gera mapas dos nós, arestas e primeiro 1% removido
├── grafico_robustez_percentual.py # Curvas de eficiência relativas (%) com zoom inicial de 0% a 25%
├── analise_impacto_onibus.py      # Cruza os 34 nós mais críticos (1%) com as linhas de ônibus
├── REDE_onibus.py                 # Análise de robustez na rede direta de paradas de ônibus
├── requirements.txt
├── dados/
│   ├── sao_joao_del_rei.graphml   # Grafo viário base (3.395 nós, 8.703 arestas)
│   ├── mancha_urbana_ibge_2022.geojson
│   └── areas_complementares.geojson
├── figuras/
│   └── sao_joao_del_rei.png       # Mapa da malha viária e das áreas do recorte
├── resultados/
│   ├── results_20inte_1porcent/   # Experimento principal (20 repetições aleatórias, passo de 1%)
│   ├── results_20inte_5porcent/   # Experimento inicial (20 repetições, passo de 5%)
│   └── impacto_onibus_1_porcento/ # Tabelas e figura do cruzamento com as linhas de ônibus
├── RedeOnibus/
│   ├── unir_grafos.py             # Ponto de entrada do pipeline de ônibus
│   ├── LEIA-ME.md                 # Detalhes de uso, revisão manual e mapas por linha
│   ├── scripts/                   # Normalização, posicionamento das paradas e geração de mapas
│   ├── dados/                     # Itinerários (entrada/), dados normalizados/cache e revisão manual
│   └── resultados/                # Grafo unido (sjdr_com_paradas.graphml), relatório e mapas
```

## Ambiente e dependências

Recomenda-se criar um ambiente virtual antes de instalar os pacotes:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Os arquivos gerados já estão salvos em `dados/`, `resultados/` e `RedeOnibus/resultados/`, então não é obrigatório rodar as etapas demoradas de novo apenas para consultar os gráficos ou rodar as análises finais.

## 1. Montagem do grafo viário (`grafo_sao_joao_del_rei.py`)

O grafo base representa as interseções como nós e os trechos de rua como arestas dirigidas com o atributo `length` (comprimento em metros). Para o recorte espacial da cidade, o script junta:

1. O maior núcleo contínuo da classe "Área urbanizada" do IBGE (base *Áreas Urbanizadas do Brasil 2022*), agrupando polígonos a menos de 100 m entre si para deixar distritos isolados de fora.
2. Uma faixa de 100 m ao redor dessa mancha para não perder pontes e acessos na borda.
3. Três áreas fora do polígono principal que fazem parte da circulação urbana e das linhas de ônibus: o campus CTAN e seu acesso pela BR-494, o trecho da BR-265 entre o Trevo do Tijuco e o Bahamas Mix, e a ligação do Trevo do Tijuco até o bairro Tijuco.

O download da malha via OSMnx usa `network_type="drive_service"` (inclui vias de serviço públicas, como as internas do CTAN, sem pegar vias privadas) e `truncate_by_edge=True` para preservar os trechos que cruzam o limite do recorte.

```bash
python3 grafo_sao_joao_del_rei.py
```

Na primeira execução é preciso acesso à internet para consultar o OSM e baixar o shapefile do IBGE (que fica guardado em `cache/`). O resultado tem **3.395 nós** e **8.703 arestas**, salvos em `dados/sao_joao_del_rei.graphml`, além dos GeoJSONs do recorte e da figura `figuras/sao_joao_del_rei.png`.

## 2. Análise de robustez e mapas (`analise_robustez.py`, `mapas_robustez.py`, `grafico_robustez_percentual.py`)

O script `analise_robustez.py` mede quanto a rede perde eficiência conforme os nós vão sendo removidos, usando a eficiência global dirigida ponderada pelo comprimento `length` (média de `1 / d(i, j)` sobre todos os pares ordenados de nós distintos). A ordem de remoção segue quatro critérios:

- `betweenness`: centralidade de intermediação dirigida, calculada uma vez no grafo inteiro.
- `degree`: grau total dos nós.
- `closeness`: centralidade de proximidade dirigida.
- `random`: 20 ordens aleatórias com semente fixa (`42`).

Para rodar a simulação e gerar os mapas e o gráfico percentual:

```bash
python3 analise_robustez.py
python3 mapas_robustez.py
python3 grafico_robustez_percentual.py
```

Observação: os parâmetros padrão em `comum.py` são `REPETICOES_ALEATORIAS = 20` e `INTERVALO_PERCENTUAL = 1`, que gravam em `resultados/results_20inte_1porcent/`. Como a eficiência global calcula caminhos mínimos entre todos os pares de nós a cada passo de 1%, o `analise_robustez.py` leva algumas horas para terminar. Os scripts `mapas_robustez.py` e `grafico_robustez_percentual.py` apenas leem os CSVs já gerados e terminam em poucos segundos.

A eficiência inicial da rede é `0,000385`. Os valores registrados no experimento de 1% ficam assim nos principais marcos:

| Estratégia | 1% (34 nós) | 5% (170 nós) | 10% (340 nós) | 20% (680 nós) |
| :--- | :---: | :---: | :---: | :---: |
| `betweenness` | 0,000293 (76,1%) | 0,000235 (61,1%) | 0,000136 (35,3%) | 0,000081 (21,2%) |
| `closeness` | 0,000361 (93,8%) | 0,000338 (87,8%) | 0,000335 (87,0%) | 0,000312 (81,2%) |
| `random` (média) | 0,000373 (97,0%) | 0,000321 (83,5%) | 0,000237 (61,7%) | 0,000095 (24,8%) |
| `degree` | 0,000379 (98,4%) | 0,000318 (82,7%) | 0,000274 (71,1%) | 0,000100 (26,1%) |

## 3. Análise da rede de paradas de ônibus (`REDE_onibus.py`)

Enquanto a análise anterior avalia a infraestrutura das ruas, o script `REDE_onibus.py` modela diretamente o sistema de transporte coletivo como um grafo dirigido de paradas (`nx.MultiDiGraph`). Cada ponto de parada das **31 linhas** (incluindo as linhas distritais) é um nó, e cada ligação entre paradas consecutivas nos itinerários gera uma aresta dirigida identificada pela linha. Esse grafo possui **307 nós** e **956 arestas**, sem depender da malha viária do OpenStreetMap.

O script compara a remoção aleatória (média de 50 simulações) com ataques direcionados por `degree`, `betweenness` e `closeness`, acompanhando ao longo da remoção:

- a eficiência global com denominador variável e a eficiência com referência fixa no número inicial de nós;
- a evolução do número de componentes fortemente conexas e do tamanho da maior componente fortemente conexa;
- os 10 pontos de parada com maior impacto individual em cada estratégia, além da área sob as curvas e da eficiência média.

```bash
python3 REDE_onibus.py
```

## 4. Integração das linhas de ônibus ao grafo viário (`RedeOnibus/`)

O módulo `RedeOnibus/` pega as sequências de paradas em `RedeOnibus/dados/entrada/linhas.txt`, posiciona cada parada na cidade e liga paradas consecutivas seguindo o sentido das ruas do grafo viário. O passo a passo detalhado, as flags de linha de comando e o fluxo de revisão manual em planilha estão descritos em [RedeOnibus/LEIA-ME.md](RedeOnibus/LEIA-ME.md).

Em resumo, o pipeline faz quatro coisas:

1. Normaliza os nomes das ruas (`normaliza.py`), expandindo abreviações, lendo todos os nomes quando uma aresta do OSM tem mais de um nome e separando a Rodoviária por sentido (`Rodoviária (volta Leite de Castro)` e `Rodoviária (sentido Matosinhos)`).
2. Carrega correções manuais (`dados/revisao/correcoes.csv`) e pistas de geocodificação (`dados/processados/geocache.csv`, Google Geocoding API ou Nominatim).
3. Decide a posição de cada parada usando um algoritmo de Viterbi ao longo da sequência de cada linha, mantendo pontos de alta precisão, descartando pistas que causam saltos grandes na rota e estimando por interpolação na malha viária (`vizinhanca`) o que ainda ficou sem coordenada.
4. Escolhe o nó de encaixe na rua respeitando mão única (importante em avenidas de pista dupla como Leite de Castro e 31 de Março) e gera as arestas de acesso e de linha.

No recorte atual, 4 linhas distritais (Rio das Mortes e Bengo) e 1 parada foram excluídas via arquivos em `dados/revisao/`, restando **27 linhas urbanas** e **271 paradas** (243 `ok`, 28 `REVISAR`, 0 `FALHOU`, sendo 219 do Google, 29 manuais, 16 por rota e número e 7 por vizinhança; mediana de 253 m entre paradas consecutivas). O grafo unido em `RedeOnibus/resultados/sjdr_com_paradas.graphml` tem **3.666 nós** e **10.068 arestas**, sem nenhum trecho ignorando mão única ou sem caminho.

Para reexecutar tudo usando apenas o cache salvo e as correções manuais:

```bash
cd RedeOnibus
python3 unir_grafos.py --geocodificador offline --todas-linhas
```

## 5. Impacto dos nós críticos nas linhas de ônibus (`analise_impacto_onibus.py`) 

Depois de rodar as etapas anteriores (ou usando os arquivos já salvos em `resultados/results_20inte_1porcent/` e `RedeOnibus/resultados/`), execute na raiz:

```bash
python3 analise_impacto_onibus.py
```

O script cruza o primeiro 1% dos nós removidos (34 interseções) com os trajetos das 27 linhas no grafo unido e grava os resultados em `resultados/impacto_onibus_1_porcento/`. Além de contar quantas linhas passam por algum nó removido (linhas interceptadas), ele verifica se o trecho entre duas paradas consecutivas ainda tem algum desvio possível na malha dirigida sem aqueles 34 nós (linhas rompidas sem desvio).

Principais números dessa análise:

- As 27 linhas passam por 838 dos 3.395 nós viários (24,7%), e 28 dos 34 nós (82,4%) do primeiro 1% de `betweenness` ficam diretamente em corredores de ônibus.
- Ao remover os 34 nós por `betweenness` ou `closeness`, todas as 27 linhas (100%) perdem ligação em pelo menos um trecho sem opção de desvio. Na remoção por `degree`, 17 linhas (63,0%) são interceptadas e 15 (55,6%) ficam rompidas; na média aleatória, 22,25 (82,4%) são interceptadas e 10,6 (39,3%) rompem.
- Cruzamentos centrais com grande concentração de ônibus, como `Rua Eduardo Magalhães / Rua Hermílio Alves / Rua Maria Teresa` (por onde passam 24 das 27 linhas), não entram no primeiro 1% de `betweenness` da malha pura porque existem pontes paralelas próximas que dividem o fluxo de caminhos mínimos topológicos.
