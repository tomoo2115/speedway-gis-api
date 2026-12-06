"""
Main FastAPI Application for Speedway GIS API
=============================================
REST API dla zarządzania i analizy przestrzennej torów żużlowych w Polsce.
Wszystkie atrybuty obiektów bazują na polskim schemacie danych:
  - id, nazwa_stadionu, klub, liga, miasto, dlugosc_m, pojemnosc, lat, lon, status

Kolejność tras (rozwiązanie problemu routingu 422):
  1. GET /
  2. GET /tracks
  3. GET /tracks/nearest  (zadeklarowany PRZED /tracks/{track_id}!)
  4. GET /tracks/{track_id}
  5. GET /stats
  6. GET /stats/voivodeships
  7. GET /voivodeships    (granice województw dla mapy WWW)
  8. GET /mapa            (interaktywna mapa i wykresy)
"""

import json
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, HTTPException, Query, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response
import geopandas as gpd
from shapely.geometry import Point

from src.database import get_tracks_gdf, get_voivodeships_gdf, get_voivodeships_geojson
from src.schemas import (
    GeoJSONFeature,
    GeoJSONFeatureCollection,
    NearestTrackResponse,
    StatsResponse,
    TrackProperties,
    VoivodeshipsResponse,
)

STATIC_DIR = Path(__file__).resolve().parent / "static"

logger = logging.getLogger("Speedway_API")
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)

app = FastAPI(
    title="Speedway GIS API",
    description="Geoprzestrzenne API do zarządzania i analizy torów żużlowych w Polsce.",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


def track_properties(row: Any) -> Dict[str, Any]:
    """Zamienia wiersz GeoDataFrame na słownik atrybutów zgodny ze schematem TrackProperties."""
    return TrackProperties(**{k: row[k] for k in TrackProperties.model_fields}).model_dump()


# =====================================================================
# 1. GET / - Informacja powitalna i spis endpointów
# =====================================================================
@app.get(
    "/",
    summary="Informacja powitalna",
    tags=["Informacje Ogólne"]
)
def root() -> Dict[str, Any]:
    """Zwraca metadane projektu, status serwisu oraz spis dostępnych endpointów."""
    return {
        "title": "Speedway GIS API",
        "description": "Geoprzestrzenne API do zarządzania i analizy stadionów żużlowych w Polsce",
        "version": "1.0.0",
        "status": "online",
        "map": "/mapa",
        "documentation": {
            "swagger_ui": "/docs",
            "redoc": "/redoc",
            "openapi": "/openapi.json"
        },
        "endpoints": {
            "GET /": "Informacja powitalna",
            "GET /tracks": "Pobieranie torów jako GeoJSON z filtrowaniem (league, status, min_capacity)",
            "GET /tracks/nearest": "Wyszukiwanie najbliższego toru wg metrycznego układu EPSG:2180 (PUWG 1992)",
            "GET /tracks/{track_id}": "Pobieranie pojedynczego stadionu wg identyfikatora ID",
            "GET /stats": "Statystyki techniczne i organizacyjne torów",
            "GET /stats/voivodeships": "Złączenie przestrzenne (spatial join) punktów torów z województwami",
            "GET /voivodeships": "Uproszczone granice województw z liczbą torów (GeoJSON)",
            "GET /mapa": "Interaktywna mapa i wykresy"
        }
    }


# =====================================================================
# 2. GET /tracks - Pobieranie wszystkich torów w formacie GeoJSON
# =====================================================================
@app.get(
    "/tracks",
    summary="Pobieranie torów w formacie GeoJSON",
    tags=["Tory Żużlowe"],
    response_model=GeoJSONFeatureCollection
)
def get_tracks(
    league: Optional[str] = Query(
        None,
        description="Filtrowanie wg ligi (np. 'PGE Ekstraliga', '1. Liga Żużlowa')"
    ),
    status: Optional[str] = Query(
        None,
        description="Filtrowanie wg statusu stadionu (np. 'czynny', 'nieczynny', 'historyczny')"
    ),
    min_capacity: Optional[int] = Query(
        None,
        ge=0,
        description="Minimalna pojemność stadionu"
    )
) -> JSONResponse:
    """
    Pobiera obiekty torów żużlowych w standardzie RFC 7946 GeoJSON FeatureCollection.
    Obsługuje filtry query:
      - league (wartość kolumny 'liga', case-insensitive)
      - status (wartość kolumny 'status', case-insensitive)
      - min_capacity (wartość kolumny 'pojemnosc' >= min_capacity)
    """
    gdf = get_tracks_gdf().copy()

    # Filtrowanie po lidze
    if isinstance(league, str) and league.strip():
        norm_league = league.strip().lower()
        gdf = gdf[gdf["liga"].astype(str).str.lower() == norm_league]

    # Filtrowanie po statusie
    if isinstance(status, str) and status.strip():
        norm_status = status.strip().lower()
        gdf = gdf[gdf["status"].astype(str).str.lower() == norm_status]

    # Filtrowanie po minimalnej pojemności
    if isinstance(min_capacity, (int, float)):
        gdf = gdf[gdf["pojemnosc"] >= int(min_capacity)]

    # Serializacja do standardu GeoJSON
    # Identyfikator obiektu GeoJSON = atrybut 'id' (a nie numer wiersza)
    geojson_dict = json.loads(gdf.to_json())
    for feature in geojson_dict["features"]:
        feature["id"] = feature["properties"]["id"]
    return JSONResponse(content=geojson_dict)


# =====================================================================
# 3. GET /tracks/nearest - Wyszukiwanie najbliższego stadionu (EPSG:2180)
# WAŻNE: Zadeklarowane PRZED trasą dynamiczną /tracks/{track_id}!
# =====================================================================
@app.get(
    "/tracks/nearest",
    summary="Wyszukiwanie najbliższych torów żużlowych",
    tags=["Analizy Przestrzenne"],
    response_model=NearestTrackResponse
)
def get_nearest_track(
    lat: float = Query(..., ge=-90.0, le=90.0, description="Szerokość geograficzna (WGS84, stopnie)"),
    lon: float = Query(..., ge=-180.0, le=180.0, description="Długość geograficzna (WGS84, stopnie)"),
    only_active: bool = Query(False, description="Czy uwzględniać wyłącznie obiekty o statusie 'czynny'"),
    limit: int = Query(1, ge=1, le=10, description="Liczba najbliższych torów do zwrócenia")
) -> Dict[str, Any]:
    """
    Wyszukuje stadion żużlowy położony najbliżej podanego punktu odniesienia (lat, lon).
    Oblicza precyzyjną odległość w kilometrach w państwowym metrycznym układzie
    EPSG:2180 (PUWG 1992).
    """
    gdf = get_tracks_gdf().copy()

    if only_active:
        gdf = gdf[gdf["status"].astype(str).str.lower() == "czynny"]

    if gdf.empty:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Brak torów żużlowych spełniających kryteria wyszukiwania."
        )

    # 1. Punkt zapytania w WGS84 (EPSG:4326)
    user_gdf = gpd.GeoDataFrame(
        geometry=[Point(lon, lat)],
        crs="EPSG:4326"
    )

    # 2. Transformacja współrzędnych do metrycznego układu EPSG:2180 (PUWG 1992)
    user_point_2180 = user_gdf.to_crs(epsg=2180).geometry.iloc[0]
    tracks_2180 = gdf.to_crs(epsg=2180)

    # 3. Obliczenie odległości euklidesowych w metrach
    distances_m = tracks_2180.geometry.distance(user_point_2180)
    nearest = distances_m.nsmallest(limit)
    distance_m = float(nearest.iloc[0])

    nearest_tracks = [
        {**track_properties(gdf.loc[idx]), "distance_km": round(float(dist) / 1000.0, 2)}
        for idx, dist in nearest.items()
    ]

    return {
        "query_point": {
            "lat": lat,
            "lon": lon,
            "crs": "EPSG:4326"
        },
        "nearest_track": track_properties(gdf.loc[nearest.index[0]]),
        "nearest_tracks": nearest_tracks,
        "distance_km": round(distance_m / 1000.0, 2),
        "distance_meters": round(distance_m, 2),
        "projected_crs": "EPSG:2180 (PUWG 1992)"
    }


# =====================================================================
# 4. GET /tracks/{track_id} - Pobieranie pojedynczego toru wg ID
# =====================================================================
@app.get(
    "/tracks/{track_id}",
    summary="Pobieranie pojedynczego toru wg identyfikatora",
    tags=["Tory Żużlowe"],
    response_model=GeoJSONFeature
)
def get_track_by_id(track_id: int) -> Dict[str, Any]:
    """Pobiera pojedynczy stadion żużlowy na podstawie jego identyfikatora ID lub zwraca 404."""
    gdf = get_tracks_gdf()
    matched = gdf[gdf["id"] == track_id]

    if matched.empty:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Stadion o id={track_id} nie został odnaleziony."
        )

    row = matched.iloc[0]
    return {
        "type": "Feature",
        "id": int(row["id"]),
        "geometry": {
            "type": "Point",
            "coordinates": [float(row["lon"]), float(row["lat"])]
        },
        "properties": track_properties(row)
    }


# =====================================================================
# 5. GET /stats - Ogólne statystyki techniczne i organizacyjne
# =====================================================================
@app.get(
    "/stats",
    summary="Statystyki ogólne torów żużlowych",
    tags=["Statystyki"],
    response_model=StatsResponse
)
def get_stats() -> Dict[str, Any]:
    """
    Zwraca statystyki zbiorcze:
      - liczba obiektów (total_tracks)
      - średnia pojemność (average_capacity)
      - średnia, minimalna i maksymalna długość toru (average_track_length, min/max)
      - podział na ligi (by_league)
      - podział na statusy (by_status)
    """
    gdf = get_tracks_gdf()
    total_tracks = int(len(gdf))

    if total_tracks == 0:
        return {
            "total_tracks": 0,
            "average_capacity": 0.0,
            "average_track_length": 0.0,
            "min_track_length": 0.0,
            "max_track_length": 0.0,
            "min_capacity": 0,
            "max_capacity": 0,
            "by_league": {},
            "by_status": {}
        }

    capacities = gdf["pojemnosc"].astype(float)
    lengths = gdf["dlugosc_m"].astype(float)

    # Obliczenie minimalnej długości toru (uwzględniając wyłącznie tory z podaną długością > 0)
    valid_lengths = lengths[lengths > 0]
    min_len = float(valid_lengths.min()) if not valid_lengths.empty else 0.0

    by_league = gdf["liga"].value_counts().to_dict()
    by_status = gdf["status"].value_counts().to_dict()

    return {
        "total_tracks": total_tracks,
        "average_capacity": round(float(capacities.mean()), 2),
        "average_track_length": round(float(valid_lengths.mean()), 2) if not valid_lengths.empty else 0.0,
        "min_track_length": min_len,
        "max_track_length": float(lengths.max()),
        "min_capacity": int(capacities.min()),
        "max_capacity": int(capacities.max()),
        "by_league": {str(k): int(v) for k, v in by_league.items()},
        "by_status": {str(k): int(v) for k, v in by_status.items()}
    }


# =====================================================================
# 6. GET /stats/voivodeships - Złączenie przestrzenne z województwami
# =====================================================================
@app.get(
    "/stats/voivodeships",
    summary="Zliczenie torów w podziale na województwa (Spatial Join)",
    tags=["Analizy Przestrzenne"],
    response_model=VoivodeshipsResponse
)
def get_voivodeships_stats() -> Dict[str, Any]:
    """
    Wykonuje złączenie przestrzenne (Spatial Join: point-in-polygon)
    punktów torów żużlowych z poligonami granic województw (EPSG:4326).
    Zwraca liczbę obiektów oraz listę stadionów dla każdego województwa w Polsce.
    """
    tracks_gdf = get_tracks_gdf()
    voivodeships_gdf = get_voivodeships_gdf()

    # Wykonanie złączenia przestrzennego punktów z poligonami
    joined = gpd.sjoin(
        tracks_gdf,
        voivodeships_gdf[["kod_teryt", "nazwa", "geometry"]],
        how="inner",
        predicate="within"
    )

    results: List[Dict[str, Any]] = []

    for _, v_row in voivodeships_gdf.iterrows():
        kod = str(v_row["kod_teryt"])
        nazwa = str(v_row["nazwa"])

        matching = joined[joined["kod_teryt"] == kod]
        tracks_list = []
        for _, t_row in matching.iterrows():
            tracks_list.append({
                "id": int(t_row["id"]),
                "nazwa_stadionu": str(t_row["nazwa_stadionu"]),
                "miasto": str(t_row["miasto"]),
                "liga": str(t_row["liga"]),
                "status": str(t_row["status"]),
                "pojemnosc": int(t_row["pojemnosc"]),
                "dlugosc_m": float(t_row["dlugosc_m"])
            })

        results.append({
            "kod_teryt": kod,
            "voivodeship": nazwa,
            "track_count": len(tracks_list),
            "tracks": tracks_list
        })

    # Sortowanie malejąco po liczbie torów, a potem alfabetycznie
    results.sort(key=lambda item: (-item["track_count"], item["voivodeship"]))

    voivodeships_with_tracks = sum(1 for item in results if item["track_count"] > 0)
    total_assigned_tracks = sum(item["track_count"] for item in results)

    return {
        "total_voivodeships": len(voivodeships_gdf),
        "voivodeships_with_tracks": voivodeships_with_tracks,
        "total_assigned_tracks": total_assigned_tracks,
        "data": results
    }


# =====================================================================
# 7. GET /voivodeships - Granice województw dla mapy WWW
# =====================================================================
@app.get(
    "/voivodeships",
    summary="Granice województw z liczbą torów (GeoJSON)",
    tags=["Analizy Przestrzenne"]
)
def get_voivodeships() -> Response:
    """Zwraca granice województw uproszczone do wyświetlania (300 m) z atrybutem 'liczba_torow'."""
    return Response(content=get_voivodeships_geojson(), media_type="application/geo+json")


# =====================================================================
# 8. GET /mapa - Interaktywna mapa i wykresy
# =====================================================================
@app.get("/mapa", summary="Interaktywna mapa i wykresy", tags=["Wizualizacja"])
def get_map() -> FileResponse:
    """Strona HTML (Leaflet), która pobiera wszystkie dane z endpointów tego API."""
    return FileResponse(STATIC_DIR / "mapa.html", media_type="text/html")
