# Grafo de ônibus de São João del-Rei

Este módulo lê os itinerários de ônibus da cidade, estima ou importa as coordenadas de cada ponto de parada e conecta tudo ao grafo viário de São João del-Rei respeitando o sentido das ruas.

## Como executar

Dentro da pasta `RedeOnibus/`, o ponto de entrada é `unir_grafos.py`:

```bash
python3 unir_grafos.py
```

Esse comando roda todas as etapas na ordem: normaliza os nomes das paradas, resolve a posição de cada ponto, une as paradas e as rotas ao grafo viário, gera a planilha de conferência (caso ainda não exista) e desenha o mapa geral em `resultados/mapa_paradas.png`.

Para rodar usando apenas o cache de geocodificação e as correções manuais já salvos, sem consultar APIs na internet:

```bash
python3 unir_grafos.py --geocodificador offline --todas-linhas
```

Se quiser consultar a Google Geocoding API para novas paradas, informe a chave pela variável de ambiente `GOOGLE_MAPS_KEY` ou por `--chave-google`:

```bash
export GOOGLE_MAPS_KEY="SUA_CHAVE"
python3 unir_grafos.py --somente-google
```

Os modos aceitos em `--geocodificador` são `automatico` (usa Google se houver chave, senão Nominatim), `google`, `nominatim` e `offline`. Para ver todas as opções disponíveis:

```bash
python3 unir_grafos.py --help
```

## Estrutura da pasta

- `unir_grafos.py`: comando principal que chama os scripts internos.
- `scripts/`:
  - `paths.py`: caminhos das pastas (lê o grafo viário de `../dados/sao_joao_del_rei.graphml`, ou de `dados/entrada/sao_joao_del_rei.graphml` se existir uma cópia local).
  - `normaliza.py`: padroniza abreviações e grafias de `dados/entrada/linhas.txt`, casa os nomes com as ruas do OSM (incluindo `ALIASES_RUA` e arestas com múltiplos nomes) e separa a Rodoviária em dois pontos conforme o sentido (`Rodoviária (volta Leite de Castro)` e `Rodoviária (sentido Matosinhos)`).
  - `paradas_no_grafo.py`: combina correções manuais, cache/geocodificador, alinhamento de rota via Viterbi, remoção em duas passagens de pistas que geram saltos, interpolação pela malha (`vizinhanca`) e escolha do nó da rua compatível com o sentido da linha em vias de pista dupla.
  - `gera_modelo_correcoes.py`: gera `dados/revisao/correcoes_modelo.csv` com links para o Google Maps para conferência manual.
  - `importa_revisao.py`: lê a planilha revisada e atualiza `correcoes.csv` e `paradas_descartadas.txt`.
  - `mostra_grafo.py`: gera as imagens em `resultados/`.
- `dados/entrada/`: arquivo `linhas.txt` com as sequências de paradas por linha.
- `dados/processados/`: `paradas.csv`, `linhas_normalizadas.json`, `mapa_paradas.json` e `geocache.csv`.
- `dados/revisao/`: correções manuais (`correcoes.csv`), planilha de conferência (`correcoes_modelo.csv`), linhas excluídas (`linhas_excluir.txt`) e paradas descartadas (`paradas_descartadas.txt`).
- `resultados/`: grafo unido (`sjdr_com_paradas.graphml`), relatório por parada (`relatorio_paradas.csv`) e os mapas em PNG.

## Estado atual dos dados

Com a configuração atual em `dados/revisao/`:

- 27 linhas urbanas foram mantidas e 4 linhas distritais (Rio das Mortes e Bengo) ficaram de fora por `linhas_excluir.txt`, além de 1 parada descartada em `paradas_descartadas.txt`.
- Das 271 paradas ativas, 243 saem como `ok`, 28 como `REVISAR` e 0 como `FALHOU` (`google`: 219, `manual`: 29, `rota_e_numero`: 16, `vizinhanca`: 7). A mediana da distância entre paradas consecutivas é de 253 m (apenas 3% dos pares ficam acima de 800 m).
- O grafo salvo em `resultados/sjdr_com_paradas.graphml` tem 3.666 nós (3.395 viários e 271 paradas) e 10.068 arestas (8.703 viárias, 542 de acesso e 823 de linhas), com 0 trechos ignorando mão única e 0 trechos sem caminho.

## Fluxo de revisão manual

As coordenadas confirmadas manualmente ficam em `dados/revisao/correcoes.csv`. Quando quiser conferir ou corrigir novos pontos:

1. Gere ou atualize a planilha de conferência com `python3 unir_grafos.py --atualizar-planilha` (por padrão, o script não sobrescreve uma planilha já existente).
2. Abra `dados/revisao/correcoes_modelo.csv` no LibreOffice Calc, Excel ou Google Planilhas, use a coluna `link_maps` para abrir a busca no Google Maps e cole a coordenada correta na coluna `coordenada`. Se a estimativa atual já estiver certa, basta mudar `status` para `OK`; para remover o ponto, use `DESCARTAR`.
3. Importe a planilha e reexecute a união:

```bash
python3 unir_grafos.py --geocodificador offline --importar-revisao
```

## Flags para testar variações no posicionamento

Caso queira verificar o efeito de cada etapa do posicionamento:

```bash
python3 unir_grafos.py --geocodificador offline
python3 unir_grafos.py --geocodificador nominatim --sem-numero
python3 unir_grafos.py --sem-rota
python3 unir_grafos.py --sem-centro-rua
python3 unir_grafos.py --sem-vizinhanca
python3 unir_grafos.py --sem-vizinhanca-unica
```

## Gerar mapas das linhas

Depois que `resultados/sjdr_com_paradas.graphml` existir, você pode gerar o mapa de uma linha específica sem refazer o restante do processamento:

```bash
python3 unir_grafos.py --somente-mapas --linha "CIDADE/TREVO"
python3 unir_grafos.py --somente-mapas --linha "TREVO/CIDADE"
python3 unir_grafos.py --somente-mapas --linha "RISOLETA NEVES II/COHAB"
python3 unir_grafos.py --somente-mapas --linha "COHAB/RISOLETA NEVES II"
python3 unir_grafos.py --somente-mapas --linha "TEJUCO/SOLAR DA SERRA"
python3 unir_grafos.py --somente-mapas --linha "SOLAR DA SERRA/TEJUCO"
python3 unir_grafos.py --somente-mapas --linha "BARRO PRETO/PIO XII"
python3 unir_grafos.py --somente-mapas --linha "PIO XII/BARRO PRETO"
python3 unir_grafos.py --somente-mapas --linha "BONFIM/SENHOR DOS MONTES"
python3 unir_grafos.py --somente-mapas --linha "SENHOR DOS MONTES/BONFIM"
python3 unir_grafos.py --somente-mapas --linha "CTAN/BIQUINHA - VIA MATOSINHOS"
python3 unir_grafos.py --somente-mapas --linha "CTAN/BIQUINHA - DIRETO"
python3 unir_grafos.py --somente-mapas --linha "CTAN/BONFIM"
python3 unir_grafos.py --somente-mapas --linha "BIQUINHA/CTAN - VIA MATOSINHOS"
python3 unir_grafos.py --somente-mapas --linha "BIQUINHA/CTAN - VIA IGREJA SAO FRANCISCO"
python3 unir_grafos.py --somente-mapas --linha "BIQUINHA/CTAN - DIRETO"
python3 unir_grafos.py --somente-mapas --linha "BIQUINHA/CTAN - VIA LENHEIRO"
python3 unir_grafos.py --somente-mapas --linha "GIAROLA/COLINAS"
python3 unir_grafos.py --somente-mapas --linha "GIAROLA/COLINAS - VIA HOSPITAL"
python3 unir_grafos.py --somente-mapas --linha "CIDADE/UNIPTAN"
python3 unir_grafos.py --somente-mapas --linha "UNIPTAN/CIDADE"
python3 unir_grafos.py --somente-mapas --linha "ESTAÇÃO/SOLAR DA SERRA"
python3 unir_grafos.py --somente-mapas --linha "SOLAR DA SERRA/ESTAÇÃO"
python3 unir_grafos.py --somente-mapas --linha "GIAROLA/UNIPTAN"
python3 unir_grafos.py --somente-mapas --linha "COLINAS/ROD. CIRCULAR"
python3 unir_grafos.py --somente-mapas --linha "SOLAR DA SERRA/GUARDA-MOR"
python3 unir_grafos.py --somente-mapas --linha "GUARDA-MOR/SOLAR DA SERRA"
```

Cada imagem é salva em `resultados/`, por exemplo `resultados/mapa_CIDADE_TREVO.png`.
