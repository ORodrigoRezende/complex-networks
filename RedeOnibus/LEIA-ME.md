# Grafo de ônibus de São João del-Rei

## Como executar

Na pasta principal do projeto, execute:

```bash
python3 unir_grafos.py
```

Esse é o ponto de entrada do projeto. Ele prepara os dados, posiciona as paradas, une as linhas ao grafo viário e gera o relatório, a planilha de revisão e os mapas.

Para usar somente a Google Geocoding API, defina `GOOGLE_MAPS_KEY` e execute `python3 unir_grafos.py --somente-google`. Também é possível fornecer a chave com `--chave-google SUA_CHAVE`. Sem uma chave, o fluxo para com uma mensagem de erro e não troca para outro geocodificador. Para escolher outros modos, use `--geocodificador`: `automatico`, `google`, `nominatim` ou `offline`.

## Organização

- `dados/entrada/`: dados originais, como `linhas.txt` e o grafo viário GraphML.
- `dados/revisao/`: correções manuais, planilha de revisão, linhas excluídas e paradas descartadas.
- `dados/processados/`: dados normalizados e cache de geocodificação, que podem ser regenerados.
- `scripts/`: etapas internas do fluxo e caminhos compartilhados. Execute o projeto pelo arquivo principal na raiz.
- `resultados/`: grafo unido, relatório e imagens geradas.
- `unir_grafos.py`: comando principal para executar o fluxo.

## Correções manuais

`dados/revisao/correcoes.csv` guarda as coordenadas manuais usadas pelo processamento. Para importar alterações feitas na planilha, execute:

```bash
python3 unir_grafos.py --importar-revisao
```

Essa importação atualiza `correcoes.csv` e `paradas_descartadas.txt` a partir de `correcoes_modelo.csv`. Sem essa opção, as correções manuais existentes são preservadas e usadas como estão.

A planilha de revisão existente também é preservada por padrão. Use `--atualizar-planilha` para substituí-la pela planilha recém-gerada a partir do relatório atual.

## Alternativas do posicionamento

As escolhas abaixo podem ser combinadas com a execução normal:

```bash
python3 unir_grafos.py --geocodificador offline
python3 unir_grafos.py --geocodificador nominatim --sem-numero
python3 unir_grafos.py --sem-rota
python3 unir_grafos.py --sem-centro-rua
python3 unir_grafos.py --sem-vizinhanca
python3 unir_grafos.py --sem-vizinhanca-unica
```

Por padrão, o processo usa correções manuais, consulta um geocodificador disponível, tenta posicionar paradas de forma coerente com as linhas e usa estimativas de centro da rua ou vizinhança como recursos quando necessário. As opções `--sem-*` desativam cada recurso correspondente. `--sem-numero` retira o número do endereço da seleção de candidatos.

Também é possível pular etapas ou personalizar os mapas; consulte:

```bash
python3 unir_grafos.py --help
```

## Gerar mapas das linhas

O fluxo completo gera o mapa geral. Para incluir os trajetos de todas as linhas nesse mapa:

```bash
python3 unir_grafos.py --somente-google --todas-linhas
```

Depois que `resultados/sjdr_com_paradas.graphml` existir, cada linha pode ser desenhada separadamente sem refazer o processamento ou consultar a API. O formato é:

```bash
python3 unir_grafos.py --somente-mapas --linha "NOME DA LINHA"
```

Exemplos:

```bash
python3 unir_grafos.py --somente-mapas --linha "CIDADE/TREVO"
python3 unir_grafos.py --somente-mapas --linha "TREVO/CIDADE"
python3 unir_grafos.py --somente-mapas --linha "CTAN/BIQUINHA - VIA MATOSINHOS"
```

Comandos individuais para as linhas mantidas no recorte atual:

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

Cada imagem fica em `resultados/`. O nome do arquivo é formado a partir do nome da linha, por exemplo `resultados/mapa_CIDADE_TREVO.png`.
