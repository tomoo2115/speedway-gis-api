"""
Integration & Unit Test Suite for Speedway GIS API
===================================================
Testy w oparciu o framework pytest oraz TestClient (FastAPI).
Weryfikuje poprawność polskich atrybutów danych, mechanizmów
analiz przestrzennych (EPSG:2180, sjoin) oraz zachowanie routingu.
"""

import pytest
from fastapi.testclient import TestClient

from scripts.spatial_analysis import access_buffers, league_tracks, poland, voronoi_zones
from src.main import app
from src.database import get_tracks_gdf, get_voivodeships_gdf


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
    Najbliższym stadionem powinien być Stadion Olimpijski (odległość ~4.6 km).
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

    # Odległość w EPSG:2180 powinna wynosić poniżej 6 km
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


# =====================================================================
# 7. Testy jakości danych i nowych funkcji
# =====================================================================
def test_geojson_feature_id_matches_property(client):
    """Identyfikator obiektu GeoJSON musi być równy atrybutowi 'id' (także po filtrowaniu)."""
    for f in client.get("/tracks?status=historyczny").json()["features"]:
        assert f["id"] == f["properties"]["id"]


@pytest.mark.parametrize("miasto, wojewodztwo", [
    ("Rawicz", "Wielkopolskie"),
    ("Gniezno", "Wielkopolskie"),
    ("Rybnik", "Śląskie"),
    ("Wrocław", "Dolnośląskie"),
    ("Toruń", "Kujawsko-Pomorskie"),
])
def test_city_in_correct_voivodeship(client, miasto, wojewodztwo):
    """Złączenie przestrzenne musi przypisać miasto do właściwego województwa."""
    data = client.get("/stats/voivodeships").json()["data"]
    found = {v["voivodeship"] for v in data for t in v["tracks"] if t["miasto"] == miasto}
    assert found == {wojewodztwo}


def test_nearest_limit_sorted(client):
    """Parametr limit zwraca N torów posortowanych rosnąco po odległości."""
    data = client.get("/tracks/nearest?lat=51.1095&lon=17.0326&limit=3").json()
    distances = [t["distance_km"] for t in data["nearest_tracks"]]
    assert len(distances) == 3
    assert distances == sorted(distances)
    assert data["nearest_tracks"][0]["id"] == data["nearest_track"]["id"]


@pytest.mark.parametrize("url", [
    "/tracks/nearest",
    "/tracks/nearest?lat=91&lon=17",
    "/tracks/nearest?lat=51&lon=17&limit=0",
    "/tracks?min_capacity=-1",
    "/tracks/abc",
])
def test_invalid_parameters_return_422(client, url):
    """Błędne parametry muszą dawać czytelny błąd walidacji 422."""
    assert client.get(url).status_code == 422


def test_voivodeship_geometries_valid():
    """Wszystkie geometrie województw muszą być poprawne topologicznie."""
    assert get_voivodeships_gdf().geometry.is_valid.all()


def test_voivodeships_geojson_counts(client):
    """Suma torów na kartogramie musi być równa liczbie torów w bazie."""
    features = client.get("/voivodeships").json()["features"]
    assert len(features) == 16
    assert sum(f["properties"]["liczba_torow"] for f in features) == len(get_tracks_gdf())


def test_map_page(client):
    """Strona z mapą jest serwowana jako HTML."""
    response = client.get("/mapa")
    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]


# =====================================================================
# 8. Testy analiz przestrzennych (strefy Woronoja i bufory)
# =====================================================================
@pytest.fixture(scope="module")
def analysis():
    """Tory ligowe i obszar Polski w EPSG:2180."""
    return league_tracks(), poland()


def test_voronoi_covers_poland_without_overlaps(analysis):
    """Strefy są poprawne, po jednej na tor, a suma ich powierzchni równa się powierzchni Polski."""
    tracks, area = analysis
    zones = voronoi_zones(tracks, area)
    assert sorted(zones["id"]) == sorted(tracks["id"])
    assert zones.geometry.is_valid.all()
    assert zones.area.sum() == pytest.approx(area.area, rel=1e-6)


def test_voronoi_agrees_with_nearest_endpoint(client, analysis):
    """Punkt wewnątrz strefy musi mieć najbliżej do toru tej strefy (porównanie z API)."""
    zones = voronoi_zones(*analysis)
    inside = zones.geometry.representative_point().to_crs(epsg=4326)
    active = {t["id"] for t in zones[["id"]].to_dict("records")}
    for zone_id, point in zip(zones["id"], inside):
        data = client.get(f"/tracks/nearest?lat={point.y}&lon={point.x}&only_active=true&limit=10").json()
        # API uwzględnia także miniżużel, dlatego bierzemy pierwszy tor ligowy
        nearest = next(t["id"] for t in data["nearest_tracks"] if t["id"] in active)
        assert nearest == zone_id


def test_buffers_are_nested(analysis):
    """Bufor 25 km zawiera się w buforze 50 km, a udziały są sensowne."""
    buffers = access_buffers(*analysis)
    small, large = buffers.geometry
    assert small.difference(large).area < 1
    assert 0 < buffers["procent_polski"].iloc[0] < buffers["procent_polski"].iloc[1] < 100
