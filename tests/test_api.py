"""
Integration & Unit Test Suite for Speedway GIS API
===================================================
Testy w oparciu o framework pytest oraz TestClient (FastAPI).
Weryfikuje poprawność polskich atrybutów danych, mechanizmów
analiz przestrzennych (EPSG:2180, sjoin) oraz zachowanie routingu.
"""

import pytest
from fastapi.testclient import TestClient

from src.main import app
from src.database import get_tracks_gdf, get_voivodeships_gdf, clear_cache


@pytest.fixture(scope="module")
def client():
    """Tworzy instancję TestClient dla aplikacji FastAPI."""
    with TestClient(app) as test_client:
        yield test_client


# =====================================================================
# 1. Test endpointu GET /
# =====================================================================
def test_root_endpoint(client):
    """Weryfikacja odpowiedzi endpointu powitalnego GET /."""
    response = client.get("/")
    assert response.status_code == 200

    data = response.json()
    assert data["title"] == "Speedway GIS API"
    assert data["version"] == "1.0.0"
    assert data["status"] == "online"
    assert "endpoints" in data
    assert "GET /tracks" in data["endpoints"]
    assert "GET /tracks/nearest" in data["endpoints"]
    assert "GET /tracks/{track_id}" in data["endpoints"]
    assert "GET /stats" in data["endpoints"]
    assert "GET /stats/voivodeships" in data["endpoints"]


# =====================================================================
# 2. Test endpointu GET /tracks oraz filtrów
# =====================================================================
def test_get_tracks_all(client):
    """Weryfikacja zwracania wszystkich torów w formacie GeoJSON FeatureCollection."""
    response = client.get("/tracks")
    assert response.status_code == 200

    geojson = response.json()
    assert geojson.get("type") == "FeatureCollection"
    assert "features" in geojson
    features = geojson["features"]
    assert len(features) >= 40

    first_feat = features[0]
    assert first_feat.get("type") == "Feature"
    assert "geometry" in first_feat
    assert first_feat["geometry"]["type"] == "Point"
    assert len(first_feat["geometry"]["coordinates"]) == 2  # [lon, lat]

    # Weryfikacja obecności wyłącznie polskich nazw atrybutów
    props = first_feat["properties"]
    required_polish_keys = {
        "id", "nazwa_stadionu", "klub", "liga", "miasto",
        "dlugosc_m", "pojemnosc", "lat", "lon", "status"
    }
    for key in required_polish_keys:
        assert key in props, f"Brak polskiego atrybutu '{key}' w obiekcie GeoJSON!"


def test_get_tracks_filter_league(client):
    """Weryfikacja filtrowania torów wg ligi (np. PGE Ekstraliga)."""
    response = client.get("/tracks?league=PGE Ekstraliga")
    assert response.status_code == 200

    features = response.json()["features"]
    assert len(features) == 8
    for f in features:
        assert f["properties"]["liga"].lower() == "pge ekstraliga"


def test_get_tracks_filter_status_and_capacity(client):
    """Weryfikacja filtrowania po statusie oraz minimalnej pojemności."""
    response = client.get("/tracks?status=czynny&min_capacity=10000")
    assert response.status_code == 200

    features = response.json()["features"]
    assert len(features) > 0
    for f in features:
        assert f["properties"]["status"] == "czynny"
        assert f["properties"]["pojemnosc"] >= 10000


# =====================================================================
# 3. Test endpointu GET /tracks/nearest (EPSG:2180)
# =====================================================================
def test_get_nearest_track(client):
    """
    Weryfikacja wyszukiwania najbliższego stadionu dla współrzędnych
    Rynku we Wrocławiu (lat=51.1095, lon=17.0326).
    Najbliższym stadionem powinien być Stadion Olimpijski (odległość ~4.77 km).
    """
    response = client.get("/tracks/nearest?lat=51.1095&lon=17.0326")
    assert response.status_code == 200

    data = response.json()
    assert "nearest_track" in data
    assert "distance_km" in data
    assert "distance_meters" in data

    nearest = data["nearest_track"]
    assert nearest["id"] == 1
    assert "Stadion Olimpijski" in nearest["nazwa_stadionu"]
    assert nearest["miasto"] == "Wrocław"

    # Odległość geodezyjna powinna wynosić poniżej 6 km
    assert 4.0 < data["distance_km"] < 6.0
    assert data["projected_crs"] == "EPSG:2180 (PUWG 1992)"


def test_get_nearest_track_only_active(client):
    """Weryfikacja parametru only_active przy wyszukiwaniu najbliższego toru."""
    response = client.get("/tracks/nearest?lat=52.2297&lon=21.0122&only_active=true")
    assert response.status_code == 200

    data = response.json()
    nearest = data["nearest_track"]
    assert nearest["status"] == "czynny"


# =====================================================================
# 4. Test endpointu GET /tracks/{track_id}
# =====================================================================
def test_get_track_by_id_success(client):
    """Pobranie pojedynczego stadionu o id=1."""
    response = client.get("/tracks/1")
    assert response.status_code == 200

    data = response.json()
    assert data["type"] == "Feature"
    assert data["id"] == 1
    props = data["properties"]
    assert props["id"] == 1
    assert props["nazwa_stadionu"] == "Stadion Olimpijski"
    assert props["miasto"] == "Wrocław"


def test_get_track_by_id_not_found(client):
    """Weryfikacja błędu 404 dla nieistniejącego stadionu (np. id=99999)."""
    response = client.get("/tracks/99999")
    assert response.status_code == 404
    assert "nie został odnaleziony" in response.json()["detail"]


# =====================================================================
# 5. Test endpointu GET /stats
# =====================================================================
def test_get_stats(client):
    """Weryfikacja zbiorczych statystyk torów żużlowych."""
    response = client.get("/stats")
    assert response.status_code == 200

    data = response.json()
    assert data["total_tracks"] >= 40
    assert data["average_capacity"] > 5000
    assert data["average_track_length"] > 250
    assert data["min_track_length"] > 0
    assert data["max_track_length"] >= data["min_track_length"]
    assert data["max_capacity"] >= data["min_capacity"]

    assert "by_league" in data
    assert isinstance(data["by_league"], dict)
    assert "PGE Ekstraliga" in data["by_league"]

    assert "by_status" in data
    assert isinstance(data["by_status"], dict)
    assert "czynny" in data["by_status"]


# =====================================================================
# 6. Test endpointu GET /stats/voivodeships
# =====================================================================
def test_get_voivodeships_stats(client):
    """Weryfikacja złączenia przestrzennego punktów stadionów z województwami."""
    response = client.get("/stats/voivodeships")
    assert response.status_code == 200

    data = response.json()
    assert data["total_voivodeships"] == 16
    assert data["voivodeships_with_tracks"] > 10
    assert data["total_assigned_tracks"] >= 40

    voiv_list = data["data"]
    assert len(voiv_list) == 16

    # Sprawdzenie, czy lista jest posortowana malejąco po track_count
    counts = [item["track_count"] for item in voiv_list]
    assert counts == sorted(counts, reverse=True)

    # Weryfikacja struktury pierwszego województwa
    first_voiv = voiv_list[0]
    assert "kod_teryt" in first_voiv
    assert "voivodeship" in first_voiv
    assert "track_count" in first_voiv
    assert "tracks" in first_voiv
    assert first_voiv["track_count"] > 0
