# Speedway GIS API 🏍️📍

[![Python Version](https://img.shields.io/badge/python-3.11%20%7C%203.12-blue.svg)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115.0-009688.svg?logo=fastapi)](https://fastapi.tiangolo.com)
[![GeoPandas](https://img.shields.io/badge/GeoPandas-1.0.1-green.svg)](https://geopandas.org/)
[![Docker](https://img.shields.io/badge/Docker-Enabled-2496ED.svg?logo=docker)](https://www.docker.com/)
[![CI](https://github.com/tomoo2115/speedway-gis-api/actions/workflows/ci.yml/badge.svg)](https://github.com/tomoo2115/speedway-gis-api/actions/workflows/ci.yml)
[![License](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

Baza danych, REST API i mapa 42 torów żużlowych w Polsce: czynnych, okazjonalnych i historycznych.

![Mapa torów żużlowych w Polsce wykonana w QGIS](qgis/mapa_torow.png)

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

Sport żużlowy (speedway) to jedna z najpopularniejszych dyscyplin motorowych w Polsce, skupiająca co tydzień dziesiątki tysięcy kibiców na stadionach. **Speedway GIS API**:
- Gromadzi współrzędne i parametry torów (klub, liga, status, pojemność, długość toru). Źródło każdej lokalizacji zapisano w atrybucie `zrodlo_lokalizacji`; 5 obiektów bez potwierdzonego źródła ma wartość `przybliżona`. Porównanie ze źródłami: [docs/weryfikacja_danych.csv](docs/weryfikacja_danych.csv).
- Udostępnia dane w międzynarodowym formacie **RFC 7946 GeoJSON FeatureCollection**.
- Oblicza odległości w linii prostej przy użyciu państwowego metrycznego układu projekcyjnego **EPSG:2180 (PUWG 1992)**.
- Realizuje przestrzenne złączenia relacyjne (*Spatial Join: point-in-polygon*) z granicami administracyjnymi 16 polskich województw.
- Pokazuje dane na interaktywnej mapie z wykresami (`/mapa`) oraz w projekcie QGIS (`qgis/speedway-gis.qgz`).

---

## 🛰️ Główne Możliwości GIS

1. **Układy Odniesienia i Projekcje Kartograficzne:**
   - **EPSG:4326 (WGS 84):** Globalny układ elipsoidalny stosowany do reprezentacji geometrii wejściowych, wyjściowych GeoJSON oraz integracji z bibliotekami webowymi (Leaflet, MapLibre, OpenLayers).
   - **EPSG:2180 (Państwowy Układ Współrzędnych Geodezyjnych 1992 / PUWG 1992):** Metryczny układ konforemny stosowany w Polsce, bazujący na elipsoidzie GRS80 z południkiem osiowym $19^\circ\text{E}$ (skala $m_0 = 0.9993$). Pozwala liczyć odległości bezpośrednio w metrach. Zniekształcenie długości w granicach Polski wynosi od około -70 cm/km do +90 cm/km, co przy wyszukiwaniu najbliższego toru jest pomijalne. Dla punktów daleko poza Polską wynik jest tylko orientacyjny.

2. **Pipeline ETL (Extract - Transform - Load):**
   - Skrypt `scripts/import_data.py` transformuje surowy zbiór JSON na bazę GeoPackage (format OGC oparty na SQLite) z indeksem przestrzennym R-tree.

3. **Optymalizacja Wydajności (Spatial In-Memory Cache):**
   - Warstwy wektorowe są wczytywane z dysku raz i buforowane w pamięci (`lru_cache`). Po ponownym imporcie danych trzeba zrestartować serwer.

4. **Relacje Topologiczne:**
   - Wykorzystanie algorytmów GEOS (*Dimensionally Extended 9-Intersection Model* - DE-9IM) za pośrednictwem Shapely do operacji przestrzennych `within` oraz `distance`.
   - Strefy Woronoja i bufory odległości wokół torów ligowych (`scripts/spatial_analysis.py`).
   - Automatyczna naprawa geometrii (`make_valid`): w danych PRG województwa opolskie i śląskie mają samoprzecięcie pierścienia.

---

## 📍 Dostępność torów ligowych

![Strefy Woronoja i bufory 25 i 50 km wokół torów ligowych](qgis/strefy_dostepnosci.png)

Analiza obejmuje 23 czynne tory ligowe, bez miniżużla:

- W odległości do 25 km od toru leży **13,9%** powierzchni Polski, a do 50 km **42,5%**.
- Największą strefę Woronoja ma **Lublin** (około 54,9 tys. km²), bo na wschodzie kraju torów jest mało. Najmniejszą mają **Świętochłowice** (około 4,1 tys. km²).
- Strefa Woronoja to obszar, z którego do danego toru jest najbliżej w linii prostej. Analiza nie uwzględnia dróg, liczby ludności ani torów za granicą.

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
speedway-gis-api/
├── .github/
│   └── workflows/
│       └── ci.yml               # Pipeline GitHub Actions (budowanie, ETL, testy)
├── data/
│   ├── raw/
│   │   ├── speedway_tracks.json # Surowe dane stadionów żużlowych (42 obiekty)
│   │   └── wojewodztwa.geojson  # Poligony granic 16 polskich województw (EPSG:4326)
│   ├── analizy.gpkg             # Strefy Woronoja i bufory (EPSG:2180)
│   └── speedway.sqlite          # Przestrzenna baza SQLite / warstwa 'tracks'
├── docs/
│   ├── swagger.png, mapa_www.png # Zrzuty ekranu
│   ├── testy_manualne.md        # Scenariusze testów manualnych
│   └── weryfikacja_danych.csv   # Porównanie danych ze źródłami
├── qgis/
│   ├── speedway-gis.qgz         # Projekt QGIS (mapy i układy wydruku A4)
│   ├── mapa_torow.png / .pdf    # Wydruk: tory i województwa
│   └── strefy_dostepnosci.png / .pdf # Wydruk: strefy i bufory
├── scripts/
│   ├── __init__.py
│   ├── build_qgis_project.py    # Skrypt PyQGIS budujący projekt i wydruk
│   ├── import_data.py           # Skrypt ETL (JSON -> Point -> SQLite)
│   └── spatial_analysis.py      # Strefy Woronoja i bufory odległości
├── src/
│   ├── __init__.py
│   ├── database.py              # Dostęp do danych i caching w pamięci podręcznej
│   ├── main.py                  # Aplikacja FastAPI ze wszystkimi endpointami
│   ├── schemas.py               # Modele odpowiedzi (Pydantic)
│   └── static/mapa.html         # Mapa i wykresy (Leaflet)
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
   git clone https://github.com/tomoo2115/speedway-gis-api.git
   cd speedway-gis-api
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

   Opcjonalnie przelicz analizy przestrzenne (wynik jest już w repozytorium):
   ```bash
   python scripts/spatial_analysis.py
   ```

5. **Uruchomienie serwera deweloperskiego:**
   ```bash
   uvicorn src.main:app --reload --host 0.0.0.0 --port 8000
   ```

6. **Dostęp do API:**
   - Interaktywny Swagger UI: [http://localhost:8000/docs](http://localhost:8000/docs)
   - Dokumentacja ReDoc: [http://localhost:8000/redoc](http://localhost:8000/redoc)
   - Mapa i wykresy: [http://localhost:8000/mapa](http://localhost:8000/mapa)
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
python -m pytest -v tests/
```

Zestaw obejmuje 28 testów: endpointy, filtry, walidację parametrów (422), poprawność geometrii oraz kontrolę, czy miasta trafiają do właściwych województw.

Te same testy uruchamia GitHub Actions po każdym `push` i `pull request`. Scenariusze testów manualnych: [docs/testy_manualne.md](docs/testy_manualne.md).

---

## 📡 Dokumentacja Endpointów REST API

| Metoda | Endpoint | Opis | Przykładowe parametry |
| :--- | :--- | :--- | :--- |
| **GET** | `/` | Informacje powitalne, wersja API i lista endpointów | Brak |
| **GET** | `/tracks` | Kolekcja stadionów w standardzie RFC 7946 GeoJSON | `?league=PGE Ekstraliga&status=czynny&min_capacity=10000` |
| **GET** | `/tracks/{track_id}` | Pojedynczy stadion lub błąd 404 | `/tracks/1` |
| **GET** | `/stats` | Zbiorcze statystyki techniczne i organizacyjne | Brak |
| **GET** | `/tracks/nearest` | Wyszukiwanie najbliższych stadionów wg EPSG:2180 | `?lat=52.2319&lon=21.0067&limit=3&only_active=true` |
| **GET** | `/stats/voivodeships`| Złączenie przestrzenne i zliczenie torów w województwach | Brak |
| **GET** | `/voivodeships` | Uproszczone granice województw z liczbą torów (GeoJSON) | Brak |
| **GET** | `/mapa` | Interaktywna mapa i wykresy | Brak |

---

### Zrzuty ekranu

Dokumentacja Swagger (`/docs`):

![Lista endpointów w Swagger UI](docs/swagger.png)

Mapa i wykresy (`/mapa`):

![Interaktywna mapa torów z wykresem liczby torów w województwach](docs/mapa_www.png)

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
      "id": 1,
      "type": "Feature",
      "properties": {
        "id": 1,
        "nazwa_stadionu": "Stadion Olimpijski",
        "klub": "Betard Sparta Wrocław",
        "liga": "PGE Ekstraliga",
        "miasto": "Wrocław",
        "dlugosc_m": 352.0,
        "pojemnosc": 13675,
        "lat": 51.119444,
        "lon": 17.096389,
        "status": "czynny",
        "zrodlo_lokalizacji": "Wikipedia (pl)"
      },
      "geometry": {
        "type": "Point",
        "coordinates": [
          17.096389,
          51.119444
        ]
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
  "total_tracks": 42,
  "average_capacity": 10277.6,
  "average_track_length": 302.6,
  "min_track_length": 70.0,
  "max_track_length": 352.0,
  "min_capacity": 300,
  "max_capacity": 58000,
  "by_league": {
    "1. Liga Żużlowa": 9,
    "PGE Ekstraliga": 8,
    "historyczny": 8,
    "2. Liga Żużlowa": 6,
    "rozwiązany": 5,
    "miniżużel": 4,
    "obiekty okazjonalne (SGP, SEC)": 1,
    "obiekty historyczne (SEC, SGP)": 1
  },
  "by_status": {
    "czynny": 27,
    "historyczny": 10,
    "nieistniejący": 4,
    "okazjonalny": 1
  }
}
```

---

#### 3. Wyszukiwanie najbliższego stadionu (`GET /tracks/nearest?lat=51.1095&lon=17.0326`)

Wyszukiwanie dla wrocławskiego Rynku:

```bash
curl -X GET "http://localhost:8000/tracks/nearest?lat=51.1095&lon=17.0326"
```

**Odpowiedź JSON:**
```json
{
  "query_point": {
    "lat": 51.1095,
    "lon": 17.0326,
    "crs": "EPSG:4326"
  },
  "nearest_track": {
    "id": 1,
    "nazwa_stadionu": "Stadion Olimpijski",
    "klub": "Betard Sparta Wrocław",
    "liga": "PGE Ekstraliga",
    "miasto": "Wrocław",
    "dlugosc_m": 352.0,
    "pojemnosc": 13675,
    "lat": 51.119444,
    "lon": 17.096389,
    "status": "czynny",
    "zrodlo_lokalizacji": "Wikipedia (pl)"
  },
  "nearest_tracks": [
    {
      "id": 1,
      "nazwa_stadionu": "Stadion Olimpijski",
      "klub": "Betard Sparta Wrocław",
      "liga": "PGE Ekstraliga",
      "miasto": "Wrocław",
      "dlugosc_m": 352.0,
      "pojemnosc": 13675,
      "lat": 51.119444,
      "lon": 17.096389,
      "status": "czynny",
      "zrodlo_lokalizacji": "Wikipedia (pl)",
      "distance_km": 4.6
    }
  ],
  "distance_km": 4.6,
  "distance_meters": 4599.58,
  "projected_crs": "EPSG:2180 (PUWG 1992)"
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
  "voivodeships_with_tracks": 13,
  "total_assigned_tracks": 42,
  "data": [
    {
      "kod_teryt": "24",
      "voivodeship": "Śląskie",
      "track_count": 8,
      "tracks": [
        {
          "id": 4,
          "nazwa_stadionu": "Arena Częstochowa",
          "miasto": "Częstochowa",
          "liga": "PGE Ekstraliga",
          "status": "czynny",
          "pojemnosc": 16350,
          "dlugosc_m": 333.0
        },
        {
          "id": 13,
          "nazwa_stadionu": "Stadion Miejski w Rybniku",
          "miasto": "Rybnik",
          "liga": "1. Liga Żużlowa",
          "status": "czynny",
          "pojemnosc": 10304,
          "dlugosc_m": 325.0
        }
      ]
    }
  ]
}
```

---

## 🗺️ Integracja z Oprogramowaniem GIS (QGIS)

**Gotowy projekt:** otwórz `qgis/speedway-gis.qgz`. Zawiera warstwę torów (symbol według statusu), kartogram województw z liczbą torów liczoną wyrażeniem `overlay_contains` a także tory ligowe ze stylem według ligi, strefy Woronoja i bufory. Zestawy warstw przełącza się ikoną oka w panelu warstw (motywy „Tory i województwa" oraz „Strefy i dostępność"). Dwa układy wydruku A4 są w `Projekt -> Układy wydruku`.

Dane można też wczytać ręcznie:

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

