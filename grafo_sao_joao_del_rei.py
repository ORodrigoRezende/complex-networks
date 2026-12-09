"""Monta o grafo viário dirigido de São João del-Rei.

O recorte usa a mancha urbanizada do IBGE (2022), expandida em 100 m, mais
três áreas que ficam fora dela mas são importantes para a mobilidade da
cidade: o campus CTAN, um trecho da BR-265 e o acesso ao bairro Tijuco.
As vias vêm do OpenStreetMap via OSMnx.

Uso (na raiz do projeto):
    python3 grafo_sao_joao_del_rei.py

Na primeira execução precisa de internet (OSM e download do shapefile do
IBGE, que fica guardado em cache/).
"""

from pathlib import Path
from shutil import copyfileobj
from tempfile import NamedTemporaryFile
from urllib.request import urlopen

import geopandas as gpd
import matplotlib.pyplot as plt
import osmnx as ox
from shapely.geometry import LineString, box

from comum import ARQUIVO_GRAFO, PASTA_CACHE, PASTA_DADOS, PASTA_FIGURAS


LOCALIDADE = "São João del-Rei, Minas Gerais, Brasil"
# drive_service inclui vias de serviço públicas (ex.: as internas do CTAN)
TIPO_REDE = "drive_service"

CRS_IBGE = "EPSG:4674"       # SIRGAS 2000 geográfico, usado pelo IBGE
CRS_GEOGRAFICO = "EPSG:4326"
CRS_METRICO = "EPSG:31983"   # SIRGAS 2000 / UTM 23S, para buffers em metros

# Polígonos do IBGE a menos de 100 m um do outro contam como o mesmo núcleo
DISTANCIA_AGRUPAMENTO_METROS = 100
# Folga em volta da mancha urbana para não cortar pontes e vias de borda
EXTENSAO_PERIMETRO_URBANO_METROS = 100

MARGEM_CTAN_METROS = 150
MARGEM_BR265_METROS = 350
MARGEM_TIJUCO_METROS = 250

# (lon_min, lat_min, lon_max, lat_max) do campus CTAN
LIMITES_CTAN = (-44.2530311, -21.1099761, -44.244827, -21.1015975)

# BR-265 do Trevo do Tijuco até o Bahamas Mix (pontos tirados do mapa)
COORDENADAS_BR265 = (
    (-44.269, -21.159),
    (-44.2663, -21.1578),
    (-44.2577, -21.1511),
    (-44.2525, -21.1491),
    (-44.2476, -21.1496),
    (-44.2429, -21.1494),
    (-44.2386, -21.1487),
    (-44.2359, -21.1463),
    (-44.2342, -21.1458),
    (-44.2312, -21.1461),
    (-44.2273, -21.1454),
    (-44.2228, -21.1446),
    (-44.218, -21.144),
)

# Trevo da BR-265 até o bairro Tijuco
COORDENADAS_ACESSO_TIJUCO = (
    (-44.2806, -21.1670),
    (-44.28042, -21.150279),
    (-44.27853, -21.14542),
    (-44.27472, -21.14300),
    (-44.26919, -21.14040),
    (-44.26686, -21.13927),
)

URL_BASE_IBGE = (
    "https://geoftp.ibge.gov.br/organizacao_do_territorio/"
    "tipologias_do_territorio/areas_urbanizadas_do_brasil/2022/"
    "Shapefile/AreasUrbanizadas2022_Brasil.zip"
)
ARQUIVO_SHAPEFILE_IBGE = (
    "/vsizip/{arquivo_zip}/AreasUrbanizadas2022_Brasil/"
    "AU_2026_AreasUrbanizadas_2022_Brasil.shp"
)

ARQUIVO_MAPA = PASTA_FIGURAS / "sao_joao_del_rei.png"
ARQUIVO_MANCHA = PASTA_DADOS / "mancha_urbana_ibge_2022.geojson"
ARQUIVO_AREAS_COMPLEMENTARES = PASTA_DADOS / "areas_complementares.geojson"


def baixar_base_ibge() -> Path:
    """Baixa o zip do IBGE uma única vez e guarda em cache/."""
    PASTA_CACHE.mkdir(exist_ok=True)
    arquivo_zip = PASTA_CACHE / "areas_urbanizadas_ibge_2022.zip"
    if arquivo_zip.exists():
        return arquivo_zip

    print("Baixando a base de Áreas Urbanizadas 2022 do IBGE...")
    # baixa num arquivo temporário para não deixar um zip pela metade no cache
    with NamedTemporaryFile(dir=PASTA_CACHE, suffix=".part", delete=False) as tmp:
        caminho_temporario = Path(tmp.name)
    try:
        with urlopen(URL_BASE_IBGE, timeout=60) as resposta:
            with caminho_temporario.open("wb") as destino:
                copyfileobj(resposta, destino)
        caminho_temporario.replace(arquivo_zip)
    finally:
        caminho_temporario.unlink(missing_ok=True)
    return arquivo_zip


def obter_mancha_urbana() -> gpd.GeoSeries:
    """Retorna o maior núcleo urbanizado do IBGE dentro do município."""
    arquivo_zip = baixar_base_ibge()

    limite = ox.geocode_to_gdf(LOCALIDADE).geometry.union_all()
    limite_ibge = gpd.GeoSeries([limite], crs=CRS_GEOGRAFICO).to_crs(CRS_IBGE).iloc[0]
    caminho_shapefile = ARQUIVO_SHAPEFILE_IBGE.format(arquivo_zip=arquivo_zip.resolve())

    areas = gpd.read_file(caminho_shapefile, bbox=tuple(limite_ibge.bounds))
    areas_urbanizadas = areas.loc[areas["Tipo"].eq("Área urbanizada")]
    if areas_urbanizadas.empty:
        raise ValueError(f"Nenhuma área urbanizada do IBGE encontrada em {LOCALIDADE}.")

    # recorta pelo limite do município
    limite_metrico = gpd.GeoSeries([limite_ibge], crs=CRS_IBGE).to_crs(CRS_METRICO).iloc[0]
    areas_urbanizadas = areas_urbanizadas.to_crs(CRS_METRICO)
    areas_urbanizadas = areas_urbanizadas.set_geometry(
        areas_urbanizadas.geometry.intersection(limite_metrico)
    )
    areas_urbanizadas = areas_urbanizadas.loc[~areas_urbanizadas.geometry.is_empty]
    if areas_urbanizadas.empty:
        raise ValueError(f"A mancha urbanizada do IBGE não intersecta {LOCALIDADE}.")

    # agrupa polígonos próximos e fica só com o maior núcleo (a sede);
    # os distritos ficam de fora
    nucleos = areas_urbanizadas.geometry.buffer(DISTANCIA_AGRUPAMENTO_METROS).union_all()
    componentes = list(getattr(nucleos, "geoms", [nucleos]))
    nucleo_principal = max(componentes, key=lambda geometria: geometria.area)
    mancha_principal = areas_urbanizadas.loc[
        areas_urbanizadas.geometry.intersects(nucleo_principal)
    ].geometry.union_all()

    return gpd.GeoSeries([mancha_principal], crs=CRS_METRICO).to_crs(CRS_GEOGRAFICO)


def com_margem(geometria, margem_metros: float):
    """Aplica um buffer em metros numa geometria em coordenadas geográficas."""
    return (
        gpd.GeoSeries([geometria], crs=CRS_GEOGRAFICO)
        .to_crs(CRS_METRICO)
        .buffer(margem_metros)
        .to_crs(CRS_GEOGRAFICO)
        .iloc[0]
    )


def obter_areas_complementares() -> gpd.GeoDataFrame:
    ctan = com_margem(box(*LIMITES_CTAN), MARGEM_CTAN_METROS)
    corredor_br265 = com_margem(LineString(COORDENADAS_BR265), MARGEM_BR265_METROS)
    corredor_tijuco = com_margem(LineString(COORDENADAS_ACESSO_TIJUCO), MARGEM_TIJUCO_METROS)
    return gpd.GeoDataFrame(
        {
            "area": [
                "CTAN e acesso pela BR-494",
                "BR-265: Trevo do Tijuco ao Bahamas Mix",
                "Trevo do Tijuco, bairro Tijuco e ligação com a BR-265",
            ]
        },
        geometry=[ctan, corredor_br265, corredor_tijuco],
        crs=CRS_GEOGRAFICO,
    )


def desenhar_mapa(grafo, mancha_urbana, area_urbana_expandida, areas_complementares) -> None:
    figura, eixo = ox.plot_graph(
        grafo,
        show=False,
        close=False,
        node_size=0,
        edge_color="#333333",
        edge_linewidth=0.6,
        bgcolor="white",
    )
    try:
        mancha_urbana.boundary.plot(ax=eixo, color="#d1495b", linewidth=1)
        area_urbana_expandida.boundary.plot(ax=eixo, color="#6c757d", linewidth=0.5)
        cores_areas = ("#247ba0", "#f4a261", "#8e44ad")
        for (_, area), cor in zip(areas_complementares.iterrows(), cores_areas):
            gpd.GeoSeries([area.geometry], crs=CRS_GEOGRAFICO).boundary.plot(
                ax=eixo, color=cor, linewidth=0.8
            )
        figura.savefig(ARQUIVO_MAPA, dpi=300, bbox_inches="tight", facecolor="white")
    finally:
        plt.close(figura)


def main() -> None:
    PASTA_DADOS.mkdir(exist_ok=True)
    PASTA_FIGURAS.mkdir(exist_ok=True)

    if EXTENSAO_PERIMETRO_URBANO_METROS < 0:
        raise ValueError("A extensão do perímetro urbano não pode ser negativa.")

    mancha_urbana = obter_mancha_urbana()
    area_urbana_expandida = (
        mancha_urbana.to_crs(CRS_METRICO)
        .buffer(EXTENSAO_PERIMETRO_URBANO_METROS)
        .to_crs(CRS_GEOGRAFICO)
    )
    areas_complementares = obter_areas_complementares()
    area_rede = gpd.GeoSeries(
        [area_urbana_expandida.iloc[0], *areas_complementares.geometry.tolist()],
        crs=CRS_GEOGRAFICO,
    ).union_all()

    # truncate_by_edge mantém vias que cruzam a borda do polígono
    grafo = ox.graph_from_polygon(
        area_rede,
        network_type=TIPO_REDE,
        simplify=True,
        retain_all=True,
        truncate_by_edge=True,
    )
    if grafo.number_of_nodes() == 0:
        raise ValueError("O OSMnx não encontrou vias dentro da mancha urbanizada.")

    ox.save_graphml(grafo, filepath=ARQUIVO_GRAFO)
    gpd.GeoDataFrame(
        {"fonte": ["IBGE"], "ano": [2022]},
        geometry=mancha_urbana,
        crs=CRS_GEOGRAFICO,
    ).to_file(ARQUIVO_MANCHA, driver="GeoJSON")
    areas_complementares.to_file(ARQUIVO_AREAS_COMPLEMENTARES, driver="GeoJSON")
    desenhar_mapa(grafo, mancha_urbana, area_urbana_expandida, areas_complementares)

    area_km2 = mancha_urbana.to_crs(CRS_METRICO).area.iloc[0] / 1_000_000
    print(f"Localidade: {LOCALIDADE}")
    print(f"Tipo de rede: {TIPO_REDE}")
    print("Recorte: mancha IBGE expandida, CTAN, BR-265 e acesso ao Tijuco")
    print(f"Nós (interseções): {grafo.number_of_nodes()}")
    print(f"Arestas (trechos de vias): {grafo.number_of_edges()}")
    print(f"Área urbanizada aproximada: {area_km2:.1f} km²")
    print(f"Expansão do perímetro urbano: {EXTENSAO_PERIMETRO_URBANO_METROS} m")
    print(
        f"Margens dos recortes: CTAN {MARGEM_CTAN_METROS} m, "
        f"BR-265 {MARGEM_BR265_METROS} m, Tijuco {MARGEM_TIJUCO_METROS} m"
    )
    print(f"Grafo salvo em: {ARQUIVO_GRAFO}")
    print(f"Mapa salvo em: {ARQUIVO_MAPA}")
    print(f"Mancha IBGE salva em: {ARQUIVO_MANCHA}")
    print(f"Áreas complementares salvas em: {ARQUIVO_AREAS_COMPLEMENTARES}")


if __name__ == "__main__":
    main()
