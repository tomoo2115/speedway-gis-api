#!/usr/bin/env python3
"""
Analizy przestrzenne torów ligowych
===================================
Tworzy plik data/analizy.gpkg z dwiema warstwami (EPSG:2180):
  - strefy_woronoja: obszar, z którego do danego toru jest najbliżej w linii prostej
  - bufory:          obszar do 25 km i do 50 km od najbliższego toru

Uwzględnia tory o statusie 'czynny', bez miniżużla. Wyniki przycięto do granic Polski.
Uruchomienie: python scripts/spatial_analysis.py (po scripts/import_data.py)
"""

from pathlib import Path
import sys

import geopandas as gpd

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from src.database import get_tracks_gdf, get_voivodeships_gdf  # noqa: E402

OUTPUT_PATH = BASE_DIR / "data" / "analizy.gpkg"
RADII_KM = (25, 50)


def league_tracks() -> gpd.GeoDataFrame:
    """Czynne tory ligowe (bez miniżużla) w układzie metrycznym EPSG:2180."""
    tracks = get_tracks_gdf()
    selected = tracks[(tracks["status"] == "czynny") & (tracks["liga"] != "miniżużel")]
    return selected.to_crs(epsg=2180).reset_index(drop=True)


def poland():
    """Obszar Polski jako suma województw (EPSG:2180)."""
    return get_voivodeships_gdf().to_crs(epsg=2180).geometry.make_valid().union_all()


def voronoi_zones(tracks: gpd.GeoDataFrame, area) -> gpd.GeoDataFrame:
    """Poligony Woronoja przycięte do obszaru, z atrybutami toru i powierzchnią."""
    cells = gpd.GeoDataFrame(geometry=tracks.geometry.voronoi_polygons(extend_to=area), crs=tracks.crs)
    zones = cells.sjoin(
        tracks[["id", "nazwa_stadionu", "miasto", "klub", "liga", "geometry"]], predicate="contains"
    ).drop(columns="index_right")
    zones["geometry"] = zones.geometry.intersection(area)
    zones["pow_km2"] = (zones.area / 1e6).round(1)
    return zones.sort_values("id").reset_index(drop=True)


def access_buffers(tracks: gpd.GeoDataFrame, area, radii_km=RADII_KM) -> gpd.GeoDataFrame:
    """Połączone bufory wokół torów z udziałem w powierzchni obszaru."""
    shapes = [tracks.buffer(r * 1000, resolution=32).union_all().intersection(area) for r in radii_km]
    buffers = gpd.GeoDataFrame({"promien_km": list(radii_km)}, geometry=shapes, crs=tracks.crs)
    buffers["pow_km2"] = (buffers.area / 1e6).round(1)
    buffers["procent_polski"] = (100 * buffers.area / area.area).round(1)
    return buffers


def main() -> None:
    tracks, area = league_tracks(), poland()
    zones, buffers = voronoi_zones(tracks, area), access_buffers(tracks, area)

    OUTPUT_PATH.unlink(missing_ok=True)
    zones.to_file(OUTPUT_PATH, layer="strefy_woronoja", driver="GPKG", engine="pyogrio")
    buffers.to_file(OUTPUT_PATH, layer="bufory", driver="GPKG", engine="pyogrio")

    print(f"Tory ligowe: {len(tracks)}, strefy: {len(zones)}")
    print(zones.sort_values("pow_km2", ascending=False)[["miasto", "pow_km2"]].to_string(index=False))
    print(buffers.drop(columns="geometry").to_string(index=False))
    print(f"Zapisano: {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
