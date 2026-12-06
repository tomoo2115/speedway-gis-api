"""
Pydantic Schemas for Speedway GIS API
=====================================
Modele danych Pydantic dla walidacji i dokumentacji OpenAPI / Swagger UI
oparte wyłącznie na polskim schemacie atrybutów:
  - id, nazwa_stadionu, klub, liga, miasto, dlugosc_m, pojemnosc, lat, lon, status
"""

from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class TrackProperties(BaseModel):
    id: int = Field(..., description="Unikalny identyfikator toru")
    nazwa_stadionu: str = Field(..., description="Oficjalna nazwa stadionu")
    klub: str = Field(..., description="Klub gospodarz")
    liga: str = Field(..., description="Liga żużlowa")
    miasto: str = Field(..., description="Miasto")
    dlugosc_m: float = Field(..., description="Długość toru w metrach")
    pojemnosc: int = Field(..., description="Pojemność trybun")
    lat: float = Field(..., description="Szerokość geograficzna (WGS84)")
    lon: float = Field(..., description="Długość geograficzna (WGS84)")
    status: str = Field(..., description="Status operacyjny obiektu")
    zrodlo_lokalizacji: str = Field("", description="Źródło współrzędnych lub 'przybliżona'")


class GeoJSONPointGeometry(BaseModel):
    type: str = Field("Point", description="Typ geometrii GeoJSON")
    coordinates: List[float] = Field(..., description="Współrzędne [długość, szerokość]")


class GeoJSONFeature(BaseModel):
    type: str = Field("Feature", description="Typ obiektu GeoJSON")
    id: Optional[int] = None
    geometry: GeoJSONPointGeometry
    properties: TrackProperties


class GeoJSONFeatureCollection(BaseModel):
    type: str = Field("FeatureCollection", description="Typ kolekcji GeoJSON")
    features: List[GeoJSONFeature]


class QueryPoint(BaseModel):
    lat: float
    lon: float
    crs: str = "EPSG:4326"


class TrackWithDistance(TrackProperties):
    distance_km: float = Field(..., description="Odległość od punktu zapytania w kilometrach")


class NearestTrackResponse(BaseModel):
    query_point: QueryPoint
    nearest_track: TrackProperties
    nearest_tracks: List[TrackWithDistance] = Field(..., description="Najbliższe tory, od najbliższego (długość listy: limit)")
    distance_km: float = Field(..., description="Odległość w kilometrach")
    distance_meters: float = Field(..., description="Odległość w metrach")
    projected_crs: str = Field("EPSG:2180 (PUWG 1992)", description="Układ odniesienia użyty do obliczeń")


class StatsResponse(BaseModel):
    total_tracks: int = Field(..., description="Całkowita liczba torów żużlowych")
    average_capacity: float = Field(..., description="Średnia pojemność stadionów")
    average_track_length: float = Field(..., description="Średnia długość toru w metrach")
    min_track_length: float = Field(..., description="Minimalna długość toru")
    max_track_length: float = Field(..., description="Maksymalna długość toru")
    min_capacity: int = Field(..., description="Minimalna pojemność stadionu")
    max_capacity: int = Field(..., description="Maksymalna pojemność stadionu")
    by_league: Dict[str, int] = Field(..., description="Rozkład liczby torów w podziale na ligi")
    by_status: Dict[str, int] = Field(..., description="Rozkład liczby torów w podziale na statusy")


class TrackSummary(BaseModel):
    id: int
    nazwa_stadionu: str
    miasto: str
    liga: str
    status: str
    pojemnosc: int
    dlugosc_m: float


class VoivodeshipStatsItem(BaseModel):
    kod_teryt: str
    voivodeship: str
    track_count: int
    tracks: List[TrackSummary]


class VoivodeshipsResponse(BaseModel):
    total_voivodeships: int
    voivodeships_with_tracks: int
    total_assigned_tracks: int
    data: List[VoivodeshipStatsItem]
