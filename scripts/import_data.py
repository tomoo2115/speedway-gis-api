#!/usr/bin/env python3
"""
ETL Data Import Script for Speedway GIS API
============================================
Wczytuje surowe dane torów żużlowych z pliku JSON (data/raw/speedway_tracks.json).
Wymaga wyłącznie polskich nazw atrybutów:
  - id (int)
  - nazwa_stadionu (str)
  - klub (str)
  - liga (str)
  - miasto (str)
  - dlugosc_m (float)
  - pojemnosc (int)
  - lat (float)
  - lon (float)
  - status (str)
  - zrodlo_lokalizacji (str, opcjonalne)
Tworzy geometrie punktowe Point(lon, lat) w układzie EPSG:4326
i zapisuje warstwę 'tracks' do bazy danych GeoPackage/SQLite pod ścieżką data/speedway.sqlite
za pomocą driver="GPKG".
"""

import sys
import json
import logging
import warnings
from pathlib import Path
import geopandas as gpd
import pandas as pd
from shapely.geometry import Point

# Wyciszenie ostrzeżenia pyogrio dotyczącego rozszerzenia .sqlite przy driver="GPKG"
warnings.filterwarnings("ignore", category=RuntimeWarning, module="pyogrio")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S"
)
logger = logging.getLogger("ETL_Speedway")

BASE_DIR = Path(__file__).resolve().parent.parent
DEFAULT_RAW_JSON = BASE_DIR / "data" / "raw" / "speedway_tracks.json"
DEFAULT_OUTPUT_DB = BASE_DIR / "data" / "speedway.sqlite"
DEFAULT_LAYER_NAME = "tracks"


def import_speedway_tracks(
    raw_json_path: Path = DEFAULT_RAW_JSON,
    output_db_path: Path = DEFAULT_OUTPUT_DB,
    layer_name: str = DEFAULT_LAYER_NAME
) -> gpd.GeoDataFrame:
    """
    Wykonuje pełny potok ETL z polskim schematem atrybutów:
    1. Extract: odczyt data/raw/speedway_tracks.json
    2. Transform: walidacja obecności polskich kluczy (lat, lon, nazwa_stadionu, miasto, liga)
                  i utworzenie geometrii Point(lon, lat) w EPSG:4326.
    3. Load: zapis do bazy danych data/speedway.sqlite (warstwa 'tracks', driver="GPKG").
    """
    logger.info("Rozpoczynanie procesu ETL Speedway GIS...")
    raw_json_path = Path(raw_json_path)
    output_db_path = Path(output_db_path)

    if not raw_json_path.exists():
        err_msg = f"Plik źródłowy nie istnieje: {raw_json_path}"
        logger.error(err_msg)
        raise FileNotFoundError(err_msg)

    logger.info(f"Wczytywanie surowych danych z: {raw_json_path}")
    with open(raw_json_path, mode="r", encoding="utf-8") as f:
        raw_data = json.load(f)

    if not isinstance(raw_data, list) or len(raw_data) == 0:
        err_msg = "Nieprawidłowy format danych: oczekiwano niepustej listy obiektów JSON."
        logger.error(err_msg)
        raise ValueError(err_msg)

    logger.info(f"Wczytano {len(raw_data)} rekordów z pliku JSON.")
    df = pd.DataFrame(raw_data)

    # Bezwzględna weryfikacja obecności kluczowych polskich atrybutów
    required_keys = {"lat", "lon", "nazwa_stadionu", "miasto", "liga"}
    missing_keys = required_keys - set(df.columns)
    if missing_keys:
        err_msg = f"Brak wymaganych polskich atrybutów w pliku danych: {missing_keys}"
        logger.error(err_msg)
        raise ValueError(err_msg)

    # Konwersja i normalizacja typów danych
    if "id" in df.columns:
        df["id"] = df["id"].astype(int)
    else:
        df["id"] = range(1, len(df) + 1)

    df["nazwa_stadionu"] = df["nazwa_stadionu"].astype(str)
    df["miasto"] = df["miasto"].astype(str)
    df["klub"] = df["klub"].astype(str) if "klub" in df.columns else ""
    df["liga"] = df["liga"].astype(str)
    df["status"] = df["status"].astype(str) if "status" in df.columns else "czynny"
    if "zrodlo_lokalizacji" not in df.columns:
        df["zrodlo_lokalizacji"] = ""

    if "dlugosc_m" in df.columns:
        df["dlugosc_m"] = pd.to_numeric(df["dlugosc_m"], errors="coerce").fillna(0.0).astype(float)
    else:
        df["dlugosc_m"] = 0.0

    if "pojemnosc" in df.columns:
        df["pojemnosc"] = pd.to_numeric(df["pojemnosc"], errors="coerce").fillna(0).astype(int)
    else:
        df["pojemnosc"] = 0

    df["lat"] = pd.to_numeric(df["lat"], errors="raise").astype(float)
    df["lon"] = pd.to_numeric(df["lon"], errors="raise").astype(float)

    # Utworzenie geometrii punktowej Point(lon, lat) w EPSG:4326 (WGS84)
    geometry = [Point(xy) for xy in zip(df["lon"], df["lat"])]
    gdf = gpd.GeoDataFrame(df, geometry=geometry, crs="EPSG:4326")

    # Zapis do pliku bazy SQLite/GeoPackage
    output_db_path.parent.mkdir(parents=True, exist_ok=True)
    if output_db_path.exists():
        try:
            output_db_path.unlink()
            logger.info(f"Usunięto dotychczasowy plik bazy: {output_db_path}")
        except Exception as e:
            logger.warning(f"Ostrzeżenie przy usuwaniu starego pliku bazy: {e}")

    logger.info(f"Zapisywanie warstwy '{layer_name}' do bazy: {output_db_path} (driver=GPKG)")
    gdf.to_file(
        output_db_path,
        layer=layer_name,
        driver="GPKG",
        engine="pyogrio"
    )

    # Weryfikacja poprawności zapisu
    verification_gdf = gpd.read_file(output_db_path, layer=layer_name, engine="pyogrio")
    logger.info(f"Weryfikacja zakończona sukcesem! Wczytano {len(verification_gdf)} rekordów z warstwy '{layer_name}'.")
    logger.info(f"Kolumny w bazie: {list(verification_gdf.columns)}")
    logger.info(f"Układ współrzędnych: {verification_gdf.crs}")

    return verification_gdf


if __name__ == "__main__":
    try:
        import_speedway_tracks()
        logger.info("Import danych zakończył się sukcesem!")
        sys.exit(0)
    except Exception as exc:
        logger.exception(f"Błąd podczas importu danych: {exc}")
        sys.exit(1)
