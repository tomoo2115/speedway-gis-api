# Speedway GIS API 🏍️📍

[![Python Version](https://img.shields.io/badge/python-3.11%20%7C%203.12-blue.svg)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115.0-009688.svg?logo=fastapi)](https://fastapi.tiangolo.com)
[![GeoPandas](https://img.shields.io/badge/GeoPandas-1.0.1-green.svg)](https://geopandas.org/)
[![Docker](https://img.shields.io/badge/Docker-Enabled-2496ED.svg?logo=docker)](https://www.docker.com/)
[![CI](https://img.shields.io/badge/CI-GitHub%20Actions-brightgreen.svg?logo=githubactions)](https://github.com)
[![License](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

Kompletny, akademicki projekt geoprzestrzenny REST API służący do zarządzania danymi, zaawansowanej analizy przestrzennej oraz udostępniania lokalizacji i parametrów technicznych stadionów żużlowych w Polsce.

---

## Spis Treści
1. [Opis Projektu](#-opis-projektu)
2. [Główne Możliwości GIS](#-główne-możliwości-gis)
3. [Architektura i Stos Technologiczny](#-architektura-i-stos-technologiczny)
4. [Struktura Repozytorium](#-struktura-repozytorium)
5. [Role w Zespole Projektowym](#-role-w-zespole-projektowym)
6. [Harmonogram Realizacji (Wykres Gantta)](#-harmonogram-realizacji-wykres-gantta)
7. [Instrukcja Uruchomienia](#-instrukcja-uruchomienia)
   - [Wymagania wstępne](#wymagania-wstępne)
   - [Uruchomienie Lokalne (Python venv)](#opcja-a-uruchomienie-lokalne-python-venv)
   - [Uruchomienie Kontenerowe (Docker & Docker Compose)](#opcja-b-uruchomienie-kontenerowe-docker--docker-compose)
   - [Uruchomienie Testów](#uruchomienie-testów-automatycznych)
8. [Dokumentacja Endpointów REST API](#-dokumentacja-endpointów-rest-api)
9. [Integracja z Oprogramowaniem GIS (QGIS)](#-integracja-z-oprogramowaniem-gis-qgis)
10. [Licencja](#-licencja)

---

## 🎯 Opis Projektu

Sport żużlowy (speedway) to jedna z najpopularniejszych dyscyplin motorowych w Polsce, skupiająca co tydzień dziesiątki tysięcy kibiców na stadionach. **Speedway GIS API** stanowi profesjonalne narzędzie inżynierii danych geoprzestrzennych, które:
- Agreguje zweryfikowane współrzędne geograficzne i parametry techniczne (pojemność, długość toru, rodzaj nawierzchni, rok otwarcia) stadionów żużlowych w Polsce.
- Udostępnia dane w międzynarodowym formacie **RFC 7946 GeoJSON FeatureCollection**.
- Przeprowadza precyzyjne obliczenia odległości geodezyjnych przy użyciu państwowego metrycznego układu projekcyjnego **EPSG:2180 (PUWG 1992)**.
- Realizuje przestrzenne złączenia relacyjne (*Spatial Join: point-in-polygon*) z granicami administracyjnymi 16 polskich województw.

---

## 🛰️ Główne Możliwości GIS

1. **Układy Odniesienia i Projekcje Kartograficzne:**
   - **EPSG:4326 (WGS 84):** Globalny układ elipsoidalny stosowany do reprezentacji geometrii wejściowych, wyjściowych GeoJSON oraz integracji z bibliotekami webowymi (Leaflet, MapLibre, OpenLayers).
   - **EPSG:2180 (Państwowy Układ Współrzędnych Geodezyjnych 1992 / PUWG 1992):** Metryczny układ konforemny stosowany w Polsce, bazujący na elipsoidzie GRS80 z południkiem osiowym $19^\circ\text{E}$ (skala $m_0 = 0.9993$). Wykorzystywany do obliczeń odległości w metrach bez zniekształceń skali typowych dla elipsoidy WGS84.

2. **Pipeline ETL (Extract - Transform - Load):**
   - Skrypt `scripts/import_data.py` transformuje surowy zbiór JSON na sformatowaną bazę SQLite / GeoPackage z indeksowaniem przestrzennym.

3. **Optymalizacja Wydajności (Spatial In-Memory Cache):**
   - Warstwy wektorowe są buforowane w pamięci RAM serwera z mechanizmem *copy-on-read*, co eliminuje konieczność ciągłego narzutu I/O na dysk przy zapytaniach HTTP.

4. **Relacje Topologiczne:**
   - Wykorzystanie algorytmów GEOS (*Dimensionally Extended 9-Intersection Model* - DE-9IM) za pośrednictwem Shapely do operacji przestrzennych `within` oraz `distance`.

---

## 🛠️ Architektura i Stos Technologiczny

- **Język programowania:** Python 3.11 / 3.12
- **Framework API:** [FastAPI 0.115.0](https://fastapi.tiangolo.com) z serwerem asynchronicznym [Uvicorn 0.30.6](https://www.uvicorn.org/)
- **Przetwarzanie Geoprzestrzenne:**
  - [GeoPandas 1.0.1](https://geopandas.org/) – struktury `GeoDataFrame` i operacje wektorowe
  - [Shapely 2.0.6](https://shapely.readthedocs.io/) – model geometrii przestrzennych 2D
  - [PyOGRIO 0.9.0](https://pyogrio.readthedocs.io/) – szybki silnik OGR/GDAL do odczytu i zapisu wektorów
  - [Pandas 2.2.3](https://pandas.pydata.org/) – manipulacja i agregacje danych tabelarycznych
- **Baza Danych:** SQLite / GeoPackage (`data/speedway.sqlite`)
- **Testy i Jakość Kodu:** [Pytest 8.3.3](https://docs.pytest.org/), [HTTPX 0.27.2](https://www.python-httpx.org/), FastAPI TestClient
- **Konteneryzacja:** Docker (`python:3.11-slim`) & Docker Compose
- **Ciągła Integracja:** GitHub Actions CI (`.github/workflows/ci.yml`)

---

## 📂 Struktura Repozytorium

```text
speedway-gis/
├── .github/
│   └── workflows/
│       └── ci.yml               # Pipeline GitHub Actions (budowanie, ETL, testy)
├── data/
│   ├── raw/
│   │   ├── speedway_tracks.json # Surowe dane stadionów żużlowych (24 obiekty)
│   │   └── wojewodztwa.geojson  # Poligony granic 16 polskich województw (EPSG:4326)
│   └── speedway.sqlite          # Przestrzenna baza SQLite / warstwa 'tracks'
├── scripts/
│   ├── __init__.py
│   └── import_data.py           # Skrypt ETL (JSON -> Point -> SQLite)
├── src/
│   ├── __init__.py
│   ├── database.py              # Dostęp do danych i caching w pamięci podręcznej
│   └── main.py                  # Aplikacja FastAPI ze wszystkimi endpointami
├── tests/
│   ├── __init__.py
│   └── test_api.py              # Testy integracyjne i jednostkowe (pytest + TestClient)
├── .dockerignore                 # Reguły wykluczeń dla kontekstu Dockera
├── .gitignore                    # Reguły ignorowania plików tymczasowych i venv
├── docker-compose.yaml           # Definicja wielousługowa Docker Compose
├── Dockerfile                    # Kontener produkcyjny (python:3.11-slim)
├── README.md                     # Pełna dokumentacja projektu
└── requirements.txt              # Precyzyjnie zdefiniowane wersje bibliotek
```

---

## 👥 Role w Zespole Projektowym

Projekt został zrealizowany w modelu interdyscyplinarnego zespołu GIS & Software Engineering:

1. **Inżynier Danych Geoprzestrzennych / ETL (GIS Data Engineer):**
   - Pozyskanie, weryfikacja i standaryzacja współrzędnych stadionów żużlowych.
   - Opracowanie geometrii referencyjnych 16 województw Polski.
   - Implementacja potoku ETL (`scripts/import_data.py`) z walidacją typów i konwersją do SQLite/GeoPackage.

2. **Programista Backend & GIS API (Geospatial Backend Developer):**
   - Zaprojektowanie architektury REST API w oparciu o FastAPI.
   - Implementacja zapytań przestrzennych w EPSG:2180 oraz złączeń przestrzennych (*Spatial Join*).
   - Opracowanie warstwy buforowania pamięci podręcznej (`src/database.py`).

3. **Analityk Danych Przestrzennych & Kartograf (Spatial Analyst / Cartographer):**
   - Dobór optymalnych układów współrzędnych (EPSG:4326 vs. EPSG:2180) pod kątem zniekształceń odległości.
   - Walidacja topologiczna geometrii poligonowych (brak luk, brak nakładania się granic).
   - Opracowanie schematu GeoJSON zgodnego z RFC 7946 dla interoperacyjności z QGIS.

4. **Inżynier Jakości & DevOps (DevOps & QA Engineer):**
   - Opracowanie zestawu testów integracyjnych i asercji geoprzestrzennych w `pytest`.
   - Konfiguracja środowiska kontenerowego (Dockerfile, docker-compose.yaml).
   - Przygotowanie automatycznego potoku Continuous Integration w GitHub Actions.

---

## 📅 Harmonogram Realizacji (Wykres Gantta)

Poniższy diagram ilustruje sekwencję i fazy realizacji projektu:

```mermaid
gantt
    title Harmonogram Prac Projektowych - Speedway GIS API
    dateFormat  YYYY-MM-DD
    section Faza 1 - Analiza i Dane GIS
    Identyfikacja wymogów i specyfikacja API        :done, des1, 2026-10-01, 2026-10-05
    Pozyskanie współrzędnych torów żużlowych        :done, dat1, 2026-10-06, 2026-10-10
    Przygotowanie geometrii województw (GeoJSON)    :done, dat2, 2026-10-11, 2026-10-14
    section Faza 2 - Architektura i ETL
    Projekt struktury bazy SQLite / GeoPackage      :done, arc1, 2026-10-15, 2026-10-18
    Implementacja potoku ETL (scripts/import_data.py):done, arc2, 2026-10-19, 2026-10-23
    Warstwa dostępu do danych i cache (database.py) :done, arc3, 2026-10-24, 2026-10-27
    section Faza 3 - REST API & Analizy GIS
    Endpoint powitalny i lista torów (GeoJSON)      :done, api1, 2026-10-28, 2026-10-31
    Endpoint statystyk ogólnych (/stats)            :done, api2, 2026-11-01, 2026-11-03
    Wyszukiwanie najbliższego toru (EPSG:2180)      :done, api3, 2026-11-04, 2026-11-07
    Złączenie przestrzenne (/stats/voivodeships)    :done, api4, 2026-11-08, 2026-11-10
    section Faza 4 - Testy, DevOps & Dokumentacja
    Pakiet testów integracyjnych (tests/test_api.py):done, qa1,  2026-11-11, 2026-11-14
    Konteneryzacja Docker & docker-compose          :done, dev1, 2026-11-15, 2026-11-17
    Konfiguracja GitHub Actions CI                  :done, dev2, 2026-11-18, 2026-11-20
    Dokumentacja techniczna i instrukcja wdrożenia  :done, doc1, 2026-11-21, 2026-11-24
```

---

## 🚀 Instrukcja Uruchomienia

### Wymagania wstępne
- **Python:** Wersja 3.11 lub nowsza (lub zainstalowany **Docker Desktop**)
- **Git**

---

### Opcja A: Uruchomienie Lokalne (Python venv)

1. **Klonowanie repozytorium:**
   ```bash
   git clone https://github.com/twoj-login/speedway-gis.git
   cd speedway-gis
   ```

2. **Utworzenie i aktywacja wirtualnego środowiska:**
   ```bash
   # Linux / macOS
   python3 -m venv .venv
   source .venv/bin/activate

   # Windows (PowerShell)
   python -m venv .venv
   .venv\Scripts\Activate.ps1
   ```

3. **Instalacja wymaganych zależności:**
   ```bash
   pip install --upgrade pip
   pip install -r requirements.txt
   ```

4. **Wykonanie importu danych ETL do bazy SQLite:**
   ```bash
   python scripts/import_data.py
   ```
   *Wynik: wygenerowany plik `data/speedway.sqlite` z warstwą 'tracks'.*

5. **Uruchomienie serwera deweloperskiego:**
   ```bash
   uvicorn src.main:app --reload --host 0.0.0.0 --port 8000
   ```

6. **Dostęp do API:**
   - Interaktywny Swagger UI: [http://localhost:8000/docs](http://localhost:8000/docs)
   - Dokumentacja ReDoc: [http://localhost:8000/redoc](http://localhost:8000/redoc)
   - Informacje główne: [http://localhost:8000/](http://localhost:8000/)

---

### Opcja B: Uruchomienie Kontenerowe (Docker & Docker Compose)

Uruchomienie za pomocą kontenera Docker jest najprostszą metodą gwarantującą 100% powtarzalności środowiska:

1. **Zbudowanie i uruchomienie usługi w tle:**
   ```bash
   docker compose up --build -d
   ```

2. **Podgląd logów aplikacji:**
   ```bash
   docker compose logs -f
   ```

3. **Zatrzymanie kontenera:**
   ```bash
   docker compose down
   ```

Aplikacja będzie natychmiast dostępna pod adresem: **http://localhost:8000**. Folder `data/` jest podłączony jako wolumen, dzięki czemu modyfikacje bazy danych są trwałe.

---

### Uruchomienie Testów Automatycznych

Aby wykonać pełny zestaw testów jednostkowych i integracyjnych:

```bash
pytest -v tests/
```

Przykładowy wynik testów:
```text
tests/test_api.py::test_root_endpoint PASSED
tests/test_api.py::test_get_tracks_all PASSED
tests/test_api.py::test_get_tracks_filter_league PASSED
tests/test_api.py::test_get_tracks_filter_status PASSED
tests/test_api.py::test_get_tracks_combined_filter PASSED
tests/test_api.py::test_get_stats PASSED
tests/test_api.py::test_get_nearest_track_exact_hit PASSED
tests/test_api.py::test_get_nearest_track_from_warsaw_center PASSED
tests/test_api.py::test_get_nearest_track_validation_errors PASSED
tests/test_api.py::test_get_voivodeships_stats PASSED
tests/test_api.py::test_database_layer PASSED

======================== 11 passed in 1.45s ========================
```

---

## 📡 Dokumentacja Endpointów REST API

| Metoda | Endpoint | Opis | Przykładowe parametry |
| :--- | :--- | :--- | :--- |
| **GET** | `/` | Informacje powitalne, wersja API i lista endpointów | Brak |
| **GET** | `/tracks` | Kolekcja stadionów w standardzie RFC 7946 GeoJSON | `?league=PGE Ekstraliga&status=czynny` |
| **GET** | `/stats` | Zbiorcze statystyki techniczne i organizacyjne | Brak |
| **GET** | `/tracks/nearest` | Wyszukiwanie najbliższego stadionu wg EPSG:2180 | `?lat=52.2319&lon=21.0067` |
| **GET** | `/stats/voivodeships`| Złączenie przestrzenne i zliczenie torów w województwach | Brak |

---

### Przykłady Zapytań i Odpowiedzi

#### 1. Pobieranie torów z ligi PGE Ekstraliga (`GET /tracks?league=PGE Ekstraliga`)

```bash
curl -X GET "http://localhost:8000/tracks?league=PGE%20Ekstraliga" -H "accept: application/json"
```

**Fragment odpowiedzi GeoJSON:**
```json
{
  "type": "FeatureCollection",
  "features": [
    {
      "type": "Feature",
      "id": 1,
      "geometry": {
        "type": "Point",
        "coordinates": [17.0989, 51.1167]
      },
      "properties": {
        "id": 1,
        "name": "Stadion Olimpijski we Wrocławiu",
        "city": "Wrocław",
        "club": "Betard Sparta Wrocław",
        "league": "PGE Ekstraliga",
        "status": "czynny",
        "capacity": 13000,
        "track_length": 352,
        "surface": "granit",
        "year_opened": 1928
      }
    }
  ]
}
```

---

#### 2. Ogólne statystyki techniczne (`GET /stats`)

```bash
curl -X GET "http://localhost:8000/stats"
```

**Odpowiedź JSON:**
```json
{
  "total_tracks": 24,
  "average_capacity": 10339.67,
  "average_track_length": 355.71,
  "min_capacity": 4500,
  "max_capacity": 16850,
  "min_track_length": 318,
  "max_track_length": 396,
  "by_league": {
    "PGE Ekstraliga": 8,
    "Metalkas 2. Ekstraliga": 8,
    "Krajowa Liga Żużlowa": 6,
    "Nieaktywny": 2
  },
  "by_status": {
    "czynny": 20,
    "nieczynny": 2,
    "remont": 2
  }
}
```

---

#### 3. Wyszukiwanie najbliższego stadionu (`GET /tracks/nearest?lat=53.0138&lon=18.5984`)

Wyszukiwanie dla współrzędnych Motoareny Toruń:

```bash
curl -X GET "http://localhost:8000/tracks/nearest?lat=53.0138&lon=18.5984"
```

**Odpowiedź JSON:**
```json
{
  "query_point": {
    "latitude": 53.0138,
    "longitude": 18.5984,
    "crs": "EPSG:4326"
  },
  "nearest_track": {
    "id": 2,
    "name": "Motoarena Toruń im. Mariana Rosego",
    "city": "Toruń",
    "club": "KS Apator Toruń",
    "league": "PGE Ekstraliga",
    "status": "czynny",
    "capacity": 15500,
    "track_length": 318,
    "latitude": 53.0138,
    "longitude": 18.5984,
    "surface": "granit",
    "year_opened": 2009
  },
  "distance": {
    "meters": 0.0,
    "kilometers": 0.0,
    "projected_crs": "EPSG:2180 (PUWG 1992)"
  }
}
```

---

#### 4. Rozkład stadionów w województwach (`GET /stats/voivodeships`)

```bash
curl -X GET "http://localhost:8000/stats/voivodeships"
```

**Fragment odpowiedzi JSON:**
```json
{
  "total_voivodeships": 16,
  "voivodeships_with_tracks": 11,
  "total_assigned_tracks": 24,
  "data": [
    {
      "kod_teryt": "30",
      "voivodeship": "Wielkopolskie",
      "capital": "Poznań",
      "track_count": 6,
      "tracks": [
        {
          "id": 9,
          "name": "Stadion im. Alfreda Smoczyka",
          "city": "Leszno",
          "league": "Metalkas 2. Ekstraliga",
          "status": "czynny",
          "capacity": 16700,
          "track_length": 330
        },
        {
          "id": 11,
          "name": "Stadion Miejski w Ostrowie Wielkopolskim",
          "city": "Ostrów Wielkopolski",
          "league": "Metalkas 2. Ekstraliga",
          "status": "czynny",
          "capacity": 12000,
          "track_length": 372
        }
      ]
    },
    {
      "kod_teryt": "04",
      "voivodeship": "Kujawsko-Pomorskie",
      "capital": "Bydgoszcz / Toruń",
      "track_count": 3,
      "tracks": [...]
    }
  ]
}
```

---

## 🗺️ Integracja z Oprogramowaniem GIS (QGIS)

Projekt umożliwia bezpośrednią wizualizację i analizę danych w środowisku Desktop GIS:

1. **Warstwa bazodanowa SQLite / GeoPackage:**
   - W oknie QGIS wybierz: `Warstwa -> Dodaj warstwę -> Dodaj warstwę wektorową...`
   - Wskaż plik: `data/speedway.sqlite`
   - Wybierz warstwę: `tracks` (automatycznie rozpozna geometrię Point w EPSG:4326).

2. **Warstwa na żywo z REST API (GeoJSON):**
   - Wybierz: `Warstwa -> Dodaj warstwę -> Dodaj warstwę wektorową...`
   - Źródło: `Protokół (HTTP, HTTPS, FTP)`
   - URL: `http://localhost:8000/tracks?league=PGE%20Ekstraliga`
   - Format: `GeoJSON`

---

## 📜 Licencja

Projekt jest udostępniony na licencji **MIT License**. Szczegółowe postanowienia znajdują się w pliku licencyjnym.

