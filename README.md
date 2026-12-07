# Redes Complexas — São João del-Rei (MG)

Estudo da **rede viária urbana** e da **rede de transporte coletivo por ônibus** de São João del-Rei (Minas Gerais) usando modelagem em grafos complexos a partir do OpenStreetMap (OSM) e do recorte de áreas urbanizadas do IBGE (2022). A análise de vulnerabilidade/robustez viária é inspirada na abordagem de análise espacial de redes urbanas de Ficara et al. (*Applied Network Science*, 2025), adaptada aqui para o grafo dirigido com eficiência global e integrada às linhas de ônibus da cidade.

## Estrutura do projeto

```text
.
├── grafo_sao_joao_del_rei.py      # Gera o grafo viário dirigido (OSM + IBGE 2022)
├── analise_robustez.py             # Simula remoção de nós (aleatória e por centralidades)
├── mapa_importancia_nos.py         # Mapas de prioridade dos nós por centralidade
├── mapa_importancia_arestas.py     # Mapas de prioridade herdada pelas arestas
├── mapa_nos_primeiro_1_porcento.py # Mapas destacando o primeiro 1% dos nós removidos
├── requirements.txt                # Dependências Python do projeto completo
├── dados/
│   ├── sao_joao_del_rei.graphml    # Grafo viário base (3.395 nós, 8.703 arestas)
│   ├── mancha_urbana_ibge_2022.geojson
│   └── areas_complementares.geojson
├── figuras/
│   └── sao_joao_del_rei.png        # Mapa da malha viária e recortes geográficos
├── resultados/
│   ├── results_20inte_1porcent/    # Experimento completo (20 repetições, passo de 1%)
│   └── results_20inte_5porcent/    # Experimento preliminar (20 repetições, passo de 5%)
└── RedeOnibus/                     # Integração das linhas de ônibus ao grafo viário
    ├── unir_grafos.py              # Ponto de entrada do pipeline de ônibus
    ├── LEIA-ME.md                  # Documentação detalhada da etapa de ônibus
    ├── scripts/                    # Normalização, posicionamento (Viterbi) e mapas
    ├── dados/
    │   ├── entrada/linhas.txt      # Sequência de paradas das linhas
    │   ├── processados/            # Cache de geocodificação e dados normalizados
    │   └── revisao/                # Correções manuais, exclusões e planilha de revisão
    └── resultados/                 # sjdr_com_paradas.graphml, relatório e mapas
```

## Instalação

```bash
python3 -m pip install -r requirements.txt
```

---

## Etapa 1 — Grafo viário (`grafo_sao_joao_del_rei.py`)

Representa as interseções como nós e os trechos de vias como arestas dirigidas com atributo `length` (em metros). O recorte combina:

- A mancha da classe **“Área urbanizada”** da base *Áreas Urbanizadas do Brasil 2022* (IBGE), filtrada para o maior núcleo urbano de São João del-Rei;
- Expansão uniforme de `100 m` (`EXTENSAO_PERIMETRO_URBANO_METROS`) para preservar conexões limítrofes (como pontes);
- Três recortes complementares: campus **CTAN e acesso pela BR-494**, trecho da **BR-265** (Trevo do Tijuco ao Bahamas Mix) e **acesso do Trevo do Tijuco ao bairro Tijuco**;
- Filtro `TIPO_REDE = "drive_service"` (inclui vias públicas de serviço, como as internas do CTAN, mantendo vias privadas excluídas) e `truncate_by_edge=True` para não romper vias na borda.

```bash
python3 grafo_sao_joao_del_rei.py
```

Na primeira execução, é necessário acesso à internet para consultar o OSM e baixar o shapefile do IBGE (salvo em `cache/`). O grafo resultante possui **3.395 nós** e **8.703 arestas**, salvo em `dados/sao_joao_del_rei.graphml` (fonte única usada também por `RedeOnibus/`), além do mapa em `figuras/sao_joao_del_rei.png`.

---

## Etapa 2 — Robustez e centralidades (`analise_robustez.py`)

Com o grafo base gerado, a análise de robustez avalia a **eficiência global dirigida** ponderada por `length` (metros) após remoções progressivas de nós em quatro estratégias:

- `betweenness` (centralidade de intermediação dirigida)
- `degree` (grau total dos nós)
- `closeness` (centralidade de proximidade dirigida)
- `random` (20 repetições aleatórias com semente fixa `42`)

```bash
python3 analise_robustez.py
python3 mapa_importancia_nos.py
python3 mapa_importancia_arestas.py
python3 mapa_nos_primeiro_1_porcento.py
```

Os arquivos de saída são gravados em `resultados/` (`robustez_direcionada.csv`, `robustez_direcionada.png`, `ordens_remocao.csv`, `tempos_execucao.csv` e mapas nas subpastas). Os experimentos já executados foram organizados em `resultados/results_20inte_1porcent/` (avaliação a cada 1%) e `resultados/results_20inte_5porcent/` (avaliação a cada 5%).

Resumo da degradação da eficiência global dirigida no experimento de **1%** (`resultados/results_20inte_1porcent/robustez_direcionada.csv`, eficiência inicial = `0,000385`):

| Estratégia | 1% (34 nós) | 5% (170 nós) | 10% (340 nós) | 20% (680 nós) |
| :--- | :---: | :---: | :---: | :---: |
| `betweenness` | 0,000293 (76,1%) | 0,000235 (61,1%) | 0,000136 (35,3%) | 0,000081 (21,2%) |
| `closeness` | 0,000361 (93,8%) | 0,000338 (87,8%) | 0,000335 (87,0%) | 0,000312 (81,2%) |
| `random` (média) | 0,000373 (97,0%) | 0,000321 (83,5%) | 0,000237 (61,7%) | 0,000095 (24,8%) |
| `degree` | 0,000379 (98,4%) | 0,000318 (82,7%) | 0,000274 (71,1%) | 0,000100 (26,1%) |

---

## Etapa 3 — Integração com a rede de ônibus (`RedeOnibus/`)

O módulo `RedeOnibus/` posiciona os pontos de parada descritos em `RedeOnibus/dados/entrada/linhas.txt` e os integra ao grafo viário de São João del-Rei respeitando a geometria e o sentido das ruas. Consulte [RedeOnibus/LEIA-ME.md](RedeOnibus/LEIA-ME.md) para a lista completa de opções e comandos por linha.

### Principais ajustes implementados

1. **Normalização segura de logradouros (`normaliza.py`):**
   - Indexação de **todos** os nomes em arestas multi-nome do OSM (em vez de ler apenas o primeiro).
   - Mapeamento explícito (`ALIASES_RUA`) para grafias divergentes entre itinerários e OSM (ex.: `R. Antonio Francisco Gonçalves` → `Rua Vereador Antônio F. Gonçalves`, `R. Antonio Floriano` → `Rua Antônio Floriano da Silva`, `R. Escrivao Farnese` → `Rua Escrivão Farense Silva`, `R. Jorn Beline dos Santos` → `Rua Jornalista José Beline dos Santos`, `R. Nina Barbosa Neves` → `Rua Nina Lobosque Neves`).
   - Casamento aproximado restrito ao corpo do nome (sem prefixo `Rua`/`Avenida` e tamanho mínimo de 6 caracteres), eliminando falsos positivos como `Rua AF` casando com `Rua F` do outro lado da cidade.
2. **Separação da Rodoviária por sentido (`normaliza.py` + `correcoes.csv`):**
   - `Rodoviária (volta Leite de Castro)` (`-21.126216, -44.246394`) para linhas que contornam a Rodoviária e retornam à Av. Leite de Castro;
   - `Rodoviária (sentido Matosinhos)` (`-21.126931, -44.247519`) para linhas que seguem sentido Matosinhos.
3. **Posicionamento robusto e detecção de saltos (`paradas_no_grafo.py`):**
   - Preservação de coordenadas de alta precisão (`ROOFTOP`/`RANGE_INTERPOLATED`) mesmo quando há homônimos distantes (ex.: `Rua Dez, 482`) ou quarteirões longos entre interseções (`tol = 400 m`).
   - Detecção automática de saltos inconsistentes com a rota em 2 passagens: pistas `baixa`/aproximadas que geram desvios grandes são descartadas e reestimadas ao longo da malha viária (`vizinhanca`), sem contaminar paradas vizinhas no Viterbi.
   - **Encaixe direcionado em pistas duplas:** a ligação de cada parada ao nó viário (`no_rua`) escolhe a pista coerente com o sentido dirigido da linha (evitando retornos artificiais na Av. Leite de Castro e na Av. 31 de Março).

### Estado atual da rede integrada

- **Recorte:** `27` linhas urbanas mantidas (`4` linhas distritais de Rio das Mortes e Bengo removidas via `linhas_excluir.txt`; `1` parada descartada via `paradas_descartadas.txt`).
- **Paradas:** `271` mantidas — **243 `ok`**, **28 `REVISAR`**, **0 `FALHOU`** (`google: 219`, `manual: 29`, `rota_e_numero: 16`, `vizinhanca: 7`).
- **Espaçamento:** mediana de **253 m** entre paradas consecutivas (apenas `3%` dos pares acima de `800 m`).
- **Grafo unido (`RedeOnibus/resultados/sjdr_com_paradas.graphml`):** **3.666 nós** (`3.395` viários + `271` paradas) e **10.068 arestas** (`8.703` viárias + `542` de acesso + `823` de linhas), com **0** trechos ignorando mão única e **0** trechos sem caminho.

### Como reexecutar o fluxo offline (usando cache e correções salvas)

```bash
cd RedeOnibus
python3 unir_grafos.py --geocodificador offline --todas-linhas
```
