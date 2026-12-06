"""
Database & GIS Data Access Layer for Speedway GIS API
=====================================================
Zapewnia dostęp do danych geoprzestrzennych z wykorzystaniem pamięci podręcznej
@lru_cache(maxsize=1) dla:
  1. Warstwy torów żużlowych (data/speedway.sqlite, layer='tracks')
  2. Granic administracyjnych województw (data/raw/wojewodztwa.geojson)
Obsługuje bezpieczną ścieżkę bazową BASE_DIR.
"""

from functools import lru_cache
import logging
from pathlib import Path
import geopandas as gpd

logger = logging.getLogger("Speedway_Database")

# Bezpieczna ścieżka bazowa projektu
BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BASE_DIR / "data" / "speedway.sqlite"
VOIVODESHIPS_PATH = BASE_DIR / "data" / "raw" / "wojewodztwa.geojson"
RAW_TRACKS_PATH = BASE_DIR / "data" / "raw" / "speedway_tracks.json"


@lru_cache(maxsize=1)
def get_tracks_gdf() -> gpd.GeoDataFrame:
    """
    Wczytuje i buforuje w pamięci podręcznej warstwę 'tracks' z bazy SQLite/GeoPackage.
    Jeżeli plik bazy nie istnieje, automatycznie uruchamia procedurę importu danych.
    Zwraca współdzielony (buforowany) GeoDataFrame w układzie EPSG:4326 z polskimi nazwami atrybutów.
    """
    if not DB_PATH.exists():
        logger.warning(f"Baza danych {DB_PATH} nie istnieje. Uruchamianie importu danych...")
        from scripts.import_data import import_speedway_tracks
        import_speedway_tracks(
            raw_json_path=RAW_TRACKS_PATH,
            output_db_path=DB_PATH,
            layer_name="tracks"
        )

    logger.info(f"Wczytywanie warstwy 'tracks' z: {DB_PATH}")
    gdf = gpd.read_file(DB_PATH, layer="tracks", engine="pyogrio")

    # Upewnienie się, że układ współrzędnych to EPSG:4326
    if gdf.crs is None:
        gdf.set_crs("EPSG:4326", inplace=True)
    elif gdf.crs.to_epsg() != 4326:
        gdf = gdf.to_crs(epsg=4326)

    logger.info(f"Pomyślnie załadowano {len(gdf)} torów żużlowych do pamięci podręcznej.")
    return gdf


@lru_cache(maxsize=1)
def get_voivodeships_gdf() -> gpd.GeoDataFrame:
    """
    Wczytuje i buforuje w pamięci podręcznej poligony województw z pliku GeoJSON.
    Zapewnia obecność znormalizowanych kolumn 'kod_teryt' oraz 'nazwa'
    (kompatybilność zarówno z PRG/GUGiK jak i uproszczonym GeoJSON).
    """
    if not VOIVODESHIPS_PATH.exists():
        err_msg = f"Plik granic województw nie istnieje: {VOIVODESHIPS_PATH}"
        logger.error(err_msg)
        raise FileNotFoundError(err_msg)

    logger.info(f"Wczytywanie granic województw z: {VOIVODESHIPS_PATH}")
    gdf = gpd.read_file(VOIVODESHIPS_PATH, engine="pyogrio")

    if gdf.crs is None:
        gdf.set_crs("EPSG:4326", inplace=True)
    elif gdf.crs.to_epsg() != 4326:
        gdf = gdf.to_crs(epsg=4326)

    # Normalizacja nazw kolumn TERYT i nazwy województwa
    if "kod_teryt" not in gdf.columns:
        if "JPT_KOD_JE" in gdf.columns:
            gdf["kod_teryt"] = gdf["JPT_KOD_JE"].astype(str)
        elif "TERYT" in gdf.columns:
            gdf["kod_teryt"] = gdf["TERYT"].astype(str)
        else:
            gdf["kod_teryt"] = [str(i + 1).zfill(2) for i in range(len(gdf))]

    if "nazwa" not in gdf.columns:
        if "JPT_NAZWA_" in gdf.columns:
            gdf["nazwa"] = gdf["JPT_NAZWA_"].astype(str).str.title()
        elif "NAZWA" in gdf.columns:
            gdf["nazwa"] = gdf["NAZWA"].astype(str).str.title()
        elif "name" in gdf.columns:
            gdf["nazwa"] = gdf["name"].astype(str).str.title()
        else:
            gdf["nazwa"] = [f"Województwo {i + 1}" for i in range(len(gdf))]

    # Naprawa geometrii (w danych PRG opolskie i śląskie mają samoprzecięcie pierścienia)
    invalid = ~gdf.geometry.is_valid
    if invalid.any():
        logger.warning(f"Naprawiono niepoprawne geometrie: {list(gdf.loc[invalid, 'nazwa'])}")
        gdf["geometry"] = gdf.geometry.make_valid()

    logger.info(f"Pomyślnie załadowano {len(gdf)} województw do pamięci podręcznej.")
    return gdf


@lru_cache(maxsize=1)
def get_voivodeships_geojson() -> str:
    """
    Zwraca uproszczone granice województw (GeoJSON) z liczbą torów - na potrzeby mapy WWW.
    Uproszczenie (Douglas-Peucker, 300 m) wykonywane jest w metrycznym EPSG:2180.
    Analizy przestrzenne korzystają zawsze z granic pełnych, nieuproszczonych.
    """
    gdf = get_voivodeships_gdf()[["kod_teryt", "nazwa", "geometry"]]
    joined = gpd.sjoin(get_tracks_gdf(), gdf, how="inner", predicate="within")
    counts = joined["kod_teryt"].value_counts()
    light = gdf.to_crs(epsg=2180)
    light["geometry"] = light.geometry.simplify(300)
    light["liczba_torow"] = light["kod_teryt"].map(counts).fillna(0).astype(int)
    return light.to_crs(epsg=4326).to_json(drop_id=True)


def clear_cache() -> None:
    """Czyści pamięć podręczną lru_cache dla wszystkich warstw danych."""
    get_tracks_gdf.cache_clear()
    get_voivodeships_gdf.cache_clear()
    get_voivodeships_geojson.cache_clear()
    logger.info("Wyczyszczono pamięć podręczną bazy danych.")
