# Grafo de ônibus de São João del-Rei

## Como executar

Na pasta `RedeOnibus/`, execute:

```bash
python3 unir_grafos.py
```

Esse é o ponto de entrada do módulo. Ele normaliza os itinerários, posiciona as paradas (combinando correções manuais, cache/geocodificador, coerência de rota via Viterbi, detecção automática de saltos e interpolação na rede viária), realiza o encaixe direcionado nas pistas e gera o grafo unido, o relatório e os mapas.

Para rodar usando apenas o cache já salvo e as correções manuais (sem consultar APIs externas):

```bash
python3 unir_grafos.py --geocodificador offline --todas-linhas
```

Para usar somente a Google Geocoding API, defina `GOOGLE_MAPS_KEY` e execute `python3 unir_grafos.py --somente-google` (ou informe `--chave-google SUA_CHAVE`). Sem uma chave, o fluxo para com mensagem de erro e não troca de geocodificador. Outros modos em `--geocodificador`: `automatico`, `google`, `nominatim` ou `offline`.

## Organização

- `dados/entrada/`: `linhas.txt` com os itinerários das linhas (o grafo viário base `sao_joao_del_rei.graphml` é lido automaticamente de `../dados/sao_joao_del_rei.graphml`, podendo ser sobrescrito se existir uma cópia em `dados/entrada/`).
- `dados/revisao/`: correções manuais (`correcoes.csv`), planilha de revisão (`correcoes_modelo.csv`), linhas excluídas (`linhas_excluir.txt`) e paradas descartadas (`paradas_descartadas.txt`).
- `dados/processados/`: dados normalizados (`paradas.csv`, `linhas_normalizadas.json`, `mapa_paradas.json`) e cache de geocodificação (`geocache.csv`).
- `scripts/`: etapas internas (`normaliza.py`, `paradas_no_grafo.py`, `mostra_grafo.py`, `gera_modelo_correcoes.py`, `importa_revisao.py` e `paths.py`).
- `resultados/`: grafo unido (`sjdr_com_paradas.graphml`), relatório (`relatorio_paradas.csv`) e mapas (`mapa_paradas.png` e `mapa_*.png`).
- `unir_grafos.py`: comando principal para executar o fluxo.

## Resumo do processamento atual

- **Linhas:** `27` mantidas e `4` distritais removidas (`RIO DAS MORTES` e `BENGO`).
- **Paradas:** `271` mantidas — **243 `ok`**, **28 `REVISAR`**, **0 `FALHOU`** (`google: 219`, `manual: 29`, `rota_e_numero: 16`, `vizinhanca: 7`), com mediana de `253 m` entre paradas consecutivas.
- **Grafo unido (`resultados/sjdr_com_paradas.graphml`):** `3.666` nós, `10.068` arestas (`0` trechos ignorando mão única e `0` sem caminho).
- **Regras implementadas no fluxo:**
  - `normaliza.py`: indexação de arestas multi-nome do OSM, `ALIASES_RUA` explícitos para nomes divergentes, casamento aproximado sem falsos positivos em nomes curtos e separação da Rodoviária em `Rodoviária (volta Leite de Castro)` e `Rodoviária (sentido Matosinhos)`.
  - `paradas_no_grafo.py`: preservação de pontos `alta` diante de homônimos e blocos longos, remoção em 2 passagens de pistas `baixa` que geram saltos na rota, interpolação pela malha viária (`vizinhanca`) e encaixe direcionado em vias de pista dupla.

## Correções manuais

`dados/revisao/correcoes.csv` guarda as coordenadas manuais fixas. Para importar alterações feitas na planilha, execute:

```bash
python3 unir_grafos.py --importar-revisao
```

Essa importação atualiza `correcoes.csv` e `paradas_descartadas.txt` a partir de `correcoes_modelo.csv`. Sem essa opção, as correções manuais existentes são preservadas. A planilha existente também é preservada por padrão; use `--atualizar-planilha` para recriá-la a partir do relatório atual.

## Alternativas do posicionamento

```bash
python3 unir_grafos.py --geocodificador offline
python3 unir_grafos.py --geocodificador nominatim --sem-numero
python3 unir_grafos.py --sem-rota
python3 unir_grafos.py --sem-centro-rua
python3 unir_grafos.py --sem-vizinhanca
python3 unir_grafos.py --sem-vizinhanca-unica
```

Consulte todas as opções com `python3 unir_grafos.py --help`.

## Gerar mapas das linhas

Para incluir os trajetos de todas as linhas no mapa geral:

```bash
python3 unir_grafos.py --geocodificador offline --todas-linhas
```

Depois que `resultados/sjdr_com_paradas.graphml` existir, cada linha pode ser desenhada separadamente sem refazer o processamento:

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
