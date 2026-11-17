from pathlib import Path
from shutil import copyfileobj
from tempfile import NamedTemporaryFile
from urllib.request import urlopen

import geopandas as gpd
import matplotlib.pyplot as plt
import osmnx as ox
from shapely.geometry import LineString, box


LOCAL = Path(__file__).resolve().parent
LOCAL_CACHE = LOCAL / "cache"
LOCAL_DADOS = LOCAL / "dados"
LOCAL_FIGURAS = LOCAL / "figuras"
LOCALIDADE = "São João del-Rei, Minas Gerais, Brasil"
TIPO_REDE = "drive_service"
CRS_IBGE = "EPSG:4674"
CRS_GEOGRAFICO = "EPSG:4326"
CRS_METRICO = "EPSG:31983"
DISTANCIA_AGRUPAMENTO_METROS = 100
# Expande o limite da mancha urbana igualmente em todas as direções.
EXTENSAO_PERIMETRO_URBANO_METROS = 100
MARGEM_CTAN_METROS = 150
MARGEM_BR265_METROS = 350
MARGEM_TIJUCO_METROS = 250
LIMITES_CTAN = (-44.2530311, -21.1099761, -44.244827, -21.1015975)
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
# Traçado aproximado do trevo da BR-265, pelo acesso ao Tijuco.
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


def obter_manchas_urbanizadas() -> gpd.GeoSeries:
    LOCAL_CACHE.mkdir(exist_ok=True)
    arquivo_zip = LOCAL_CACHE / "areas_urbanizadas_ibge_2022.zip"

    if not arquivo_zip.exists():
        print("Baixando a base de Áreas Urbanizadas 2022 do IBGE...")
        with NamedTemporaryFile(
            dir=LOCAL_CACHE,
            suffix=".part",
            delete=False,
        ) as temporario:
            caminho_temporario = Path(temporario.name)
        try:
            with urlopen(URL_BASE_IBGE, timeout=60) as resposta:
                with caminho_temporario.open("wb") as destino:
                    copyfileobj(resposta, destino)
            caminho_temporario.replace(arquivo_zip)
        finally:
            caminho_temporario.unlink(missing_ok=True)

    limite = ox.geocode_to_gdf(LOCALIDADE).geometry.union_all()
    limite_ibge = gpd.GeoSeries([limite], crs=CRS_GEOGRAFICO).to_crs(CRS_IBGE).iloc[0]
    caminho_shapefile = ARQUIVO_SHAPEFILE_IBGE.format(
        arquivo_zip=arquivo_zip.resolve()
    )
    areas = gpd.read_file(caminho_shapefile, bbox=tuple(limite_ibge.bounds))
    areas_urbanizadas = areas.loc[areas["Tipo"].eq("Área urbanizada")]
    if areas_urbanizadas.empty:
        raise ValueError(f"Nenhuma área urbanizada do IBGE encontrada em {LOCALIDADE}.")

    limite_metrico = (
        gpd.GeoSeries([limite_ibge], crs=CRS_IBGE).to_crs(CRS_METRICO).iloc[0]
    )
    areas_urbanizadas = areas_urbanizadas.to_crs(CRS_METRICO)
    areas_urbanizadas = areas_urbanizadas.set_geometry(
        areas_urbanizadas.geometry.intersection(limite_metrico)
    )
    areas_urbanizadas = areas_urbanizadas.loc[~areas_urbanizadas.geometry.is_empty]
    if areas_urbanizadas.empty:
        raise ValueError(f"A mancha urbanizada do IBGE não intersecta {LOCALIDADE}.")

    nucleos = areas_urbanizadas.geometry.buffer(
        DISTANCIA_AGRUPAMENTO_METROS
    ).union_all()
    componentes = list(getattr(nucleos, "geoms", [nucleos]))
    nucleo_principal = max(componentes, key=lambda geometria: geometria.area)
    mancha_principal = areas_urbanizadas.loc[
        areas_urbanizadas.geometry.intersects(nucleo_principal)
    ].geometry.union_all()

    return gpd.GeoSeries([mancha_principal], crs=CRS_METRICO).to_crs(
        CRS_GEOGRAFICO
    )


def obter_areas_complementares() -> gpd.GeoDataFrame:
    ctan = (
        gpd.GeoSeries([box(*LIMITES_CTAN)], crs=CRS_GEOGRAFICO)
        .to_crs(CRS_METRICO)
        .buffer(MARGEM_CTAN_METROS)
        .to_crs(CRS_GEOGRAFICO)
        .iloc[0]
    )
    corredor_br265 = (
        gpd.GeoSeries(
            [LineString(COORDENADAS_BR265)],
            crs=CRS_GEOGRAFICO,
        )
        .to_crs(CRS_METRICO)
        .buffer(MARGEM_BR265_METROS)
        .to_crs(CRS_GEOGRAFICO)
        .iloc[0]
    )
    corredor_tijuco = (
        gpd.GeoSeries(
            [LineString(COORDENADAS_ACESSO_TIJUCO)],
            crs=CRS_GEOGRAFICO,
        )
        .to_crs(CRS_METRICO)
        .buffer(MARGEM_TIJUCO_METROS)
        .to_crs(CRS_GEOGRAFICO)
        .iloc[0]
    )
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


def main() -> None:
    LOCAL_DADOS.mkdir(exist_ok=True)
    LOCAL_FIGURAS.mkdir(exist_ok=True)

    if EXTENSAO_PERIMETRO_URBANO_METROS < 0:
        raise ValueError("A extensão do perímetro urbano não pode ser negativa.")

    mancha_urbana = obter_manchas_urbanizadas()
    area_urbana_expandida = (
        mancha_urbana.to_crs(CRS_METRICO)
        .buffer(EXTENSAO_PERIMETRO_URBANO_METROS)
        .to_crs(CRS_GEOGRAFICO)
    )
    areas_complementares = obter_areas_complementares()
    area_rede = gpd.GeoSeries(
        [
            area_urbana_expandida.iloc[0],
            *areas_complementares.geometry.tolist(),
        ],
        crs=CRS_GEOGRAFICO,
    ).union_all()
    grafo = ox.graph_from_polygon(
        area_rede,
        network_type=TIPO_REDE,
        simplify=True,
        retain_all=True,
        truncate_by_edge=True,
    )
    if grafo.number_of_nodes() == 0:
        raise ValueError("O OSMnx não encontrou vias dentro da mancha urbanizada.")

    arquivo_grafo = LOCAL_DADOS / "sao_joao_del_rei.graphml"
    arquivo_mapa = LOCAL_FIGURAS / "sao_joao_del_rei.png"
    arquivo_mancha = LOCAL_DADOS / "mancha_urbana_ibge_2022.geojson"
    arquivo_areas_complementares = LOCAL_DADOS / "areas_complementares.geojson"
    ox.save_graphml(grafo, filepath=arquivo_grafo)
    gpd.GeoDataFrame(
        {"fonte": ["IBGE"], "ano": [2022]},
        geometry=mancha_urbana,
        crs=CRS_GEOGRAFICO,
    ).to_file(arquivo_mancha, driver="GeoJSON")
    areas_complementares.to_file(arquivo_areas_complementares, driver="GeoJSON")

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
        area_urbana_expandida.boundary.plot(
            ax=eixo,
            color="#6c757d",
            linewidth=0.5,
        )
        cores_areas = ("#247ba0", "#f4a261", "#8e44ad")
        for (_, area), cor in zip(areas_complementares.iterrows(), cores_areas):
            gpd.GeoSeries([area.geometry], crs=CRS_GEOGRAFICO).boundary.plot(
                ax=eixo,
                color=cor,
                linewidth=0.8,
            )
        figura.savefig(arquivo_mapa, dpi=300, bbox_inches="tight", facecolor="white")
    finally:
        plt.close(figura)

    print(f"Localidade: {LOCALIDADE}")
    print(f"Tipo de rede: {TIPO_REDE}")
    print(
        "Recorte: mancha IBGE expandida, CTAN, BR-265 "
        "e acesso ao Tijuco"
    )
    print(f"Nós (interseções): {grafo.number_of_nodes()}")
    print(f"Arestas (trechos de vias): {grafo.number_of_edges()}")
    area_km2 = mancha_urbana.to_crs(CRS_METRICO).area.iloc[0] / 1_000_000
    print(f"Área urbanizada aproximada: {area_km2:.1f} km²")
    print(f"Expansão do perímetro urbano: {EXTENSAO_PERIMETRO_URBANO_METROS} m")
    print(
        "Margens dos recortes: "
        f"CTAN {MARGEM_CTAN_METROS} m, "
        f"BR-265 {MARGEM_BR265_METROS} m, "
        f"Tijuco {MARGEM_TIJUCO_METROS} m"
    )
    print(f"Grafo salvo em: {arquivo_grafo}")
    print(f"Mapa salvo em: {arquivo_mapa}")
    print(f"Mancha IBGE salva em: {arquivo_mancha}")
    print(f"Áreas complementares salvas em: {arquivo_areas_complementares}")


if __name__ == "__main__":
    main()
