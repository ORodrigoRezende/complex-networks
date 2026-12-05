# Grafo viário da área urbanizada de São João del-Rei

O script representa as vias da área urbanizada de São João del-Rei, Minas
Gerais, como um grafo dirigido: interseções são nós e trechos de vias são
arestas. As vias vêm do OpenStreetMap pelo OSMnx; o recorte é a classe
“Área urbanizada” da base Áreas Urbanizadas do Brasil 2022, do IBGE.
Fonte: [base vetorial 2022 do IBGE](https://geoftp.ibge.gov.br/organizacao_do_territorio/tipologias_do_territorio/areas_urbanizadas_do_brasil/2022/Shapefile/AreasUrbanizadas2022_Brasil.zip).

Esse recorte é uma mancha de ocupação observada pelo IBGE, não o perímetro
urbano legal do município. O limite municipal obtido pelo OSM é usado apenas
para selecionar as manchas que pertencem a São João del-Rei. Para representar a sede da cidade, o script seleciona o maior núcleo: polígonos
separados por até 200 m são agrupados apenas para identificar esse núcleo. A
rede viária usa uma expansão ao redor da mancha para preservar conexões fora do
limite oficial. Ajuste `EXTENSAO_PERIMETRO_URBANO_METROS` no script: o valor é
em metros e expande o limite igualmente em todas as direções (`0` mantém o
limite sem expansão). Vias que cruzam o limite do recorte são mantidas para
evitar cortar conexões, como pontes.

O corredor fixo da ponte da Rua Tomé Portes del Rei foi substituído por essa
expansão geral. A ponte está a aproximadamente 12 m da mancha; com a expansão
padrão de 100 m, ela fica incluída. O ponto representativo de Santa Cruz de
Minas está a aproximadamente 735 m da mancha: uma expansão desse tamanho tende
a alcançá-lo, mas também inclui vias em todas as outras direções. Para incluir
todo o tecido urbano de Santa Cruz, confira o mapa e aumente o valor conforme
necessário.

Além da mancha expandida, são incluídos recortes complementares para o campus
CTAN e seu acesso pela BR-494, para o trecho da BR-265 entre o Trevo do Tijuco
e a região do Bahamas Mix, e para o acesso do Trevo do Tijuco ao bairro Tijuco
e à BR-265. Esses corredores são aproximações geográficas editáveis no script.
O filtro `drive_service` inclui vias públicas de serviço, úteis para
representar as ruas internas do campus; vias explicitamente privadas
continuam excluídas.

## Executar

```bash
python -m pip install -r requirements.txt
python grafo_sao_joao_del_rei.py
```

É necessário ter acesso à internet para consultar os dados do OpenStreetMap.
Na primeira execução, o script também baixa a base nacional do IBGE (cerca de
52 MB) e guarda o ZIP em `cache/` para reutilizá-lo.

O script salva o grafo em `dados/sao_joao_del_rei.graphml`, a mancha urbana
oficial em `dados/mancha_urbana_ibge_2022.geojson` e o mapa em
`figuras/sao_joao_del_rei.png`. No mapa, o limite IBGE aparece em vermelho e
o limite externo da expansão em cinza. Os recortes complementares ficam em
`dados/areas_complementares.geojson` e são mostrados no mapa em azul (CTAN),
laranja (BR-265) e roxo (acesso ao Tijuco). A legenda foi removida para não
cobrir as vias.

Para gerar, por exemplo, uma rede para caminhada ou bicicleta, altere
`TIPO_REDE` no script para `"walk"` ou `"bike"`.

## Analisar robustez da rede dirigida

Com o grafo GraphML já gerado, execute:

```bash
python3 analise_robustez.py
```

O script acompanha a eficiência global dirigida após remoções progressivas
de interseções: em ordem aleatória (20 repetições) e em ordem decrescente de
degree, betweenness e closeness. A distância padrão usa o comprimento `length`
das vias em metros. No início de `analise_robustez.py`, podem ser ajustados o
número de repetições aleatórias, a semente, a frequência dos pontos avaliados
e o atributo de distância (`None` considera cada trecho como uma unidade).
Os resultados são salvos em `resultados/robustez_direcionada.csv` e
`resultados/robustez_direcionada.png`. O arquivo
`resultados/tempos_execucao.csv` registra os tempos por estratégia e repetição;
o terminal também mostra a duração de cada etapa e o tempo total. No grafo dirigido, a closeness padrão
usa distâncias que chegam a cada nó; a eficiência global considera pares
ordenados e atribui contribuição zero a pares sem caminho dirigido.

Para visualizar as interseções coloridas pela ordem de importância das três
estratégias direcionadas, execute `python3 mapa_importancia_nos.py` após a análise.
O script salva um mapa por estratégia em `resultados/mapas_importancia/`.
Vermelho indica nós removidos primeiro (maior prioridade no critério) e azul
indica nós removidos mais tarde. A escala representa a posição no ranking,
não o valor numérico da centralidade.

Para colorir os trechos de rua segundo a importância dos nós em suas
extremidades, execute `python3 mapa_importancia_arestas.py`. Cada trecho herda
a prioridade do extremo que aparece primeiro no ranking. Os três mapas são
salvos em `resultados/mapas_importancia_arestas/`.

Para ver os nós do primeiro 1% destacados no grafo, execute
`python3 mapa_nos_primeiro_1_porcento.py`. São criados mapas para betweenness,
degree, closeness e para a primeira repetição aleatória em
`resultados/mapas_nos_1_porcento/`; a cor indica a posição entre os nós
selecionados.
