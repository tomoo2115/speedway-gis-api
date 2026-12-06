# Testy manualne

Uruchom aplikację: `docker compose up --build -d`, a potem wykonaj scenariusze po kolei.
Wynik i datę wpisuje osoba, która faktycznie wykonała test.

| Nr | Co zrobić | Oczekiwany wynik | Wynik | Data i osoba |
|---|---|---|---|---|
| 1 | `docker compose ps` po około 40 s | Kontener `speedway-gis-api` ma stan `healthy` | | |
| 2 | Otwórz `http://localhost:8000/docs` | Swagger pokazuje 8 endpointów | | |
| 3 | `/tracks` | 42 obiekty GeoJSON | | |
| 4 | `/tracks?league=PGE Ekstraliga` | 8 obiektów | | |
| 5 | `/tracks/1` | Stadion Olimpijski, Wrocław | | |
| 6 | `/tracks/99999` | Błąd 404 z komunikatem po polsku | | |
| 7 | `/tracks/nearest?lat=51.1095&lon=17.0326&limit=3` | Pierwszy: Stadion Olimpijski, około 4,6 km | | |
| 8 | `/tracks/nearest?lat=91&lon=17` | Błąd walidacji 422 | | |
| 9 | `/stats/voivodeships` | 16 województw, suma 42, Rawicz w wielkopolskim | | |
| 10 | `/mapa`: kliknij punkt na mapie | Lista trzech najbliższych torów i linie na mapie | | |
| 11 | `/mapa`: wybierz ligę „PGE Ekstraliga" | Na mapie zostaje 8 torów, zmieniają się średnie | | |
| 12 | `/mapa`: kliknij tor i przybliż | Okienko z danymi; punkt leży na stadionie | | |
| 13 | Otwórz `qgis/speedway-gis.qgz` w QGIS | Pięć warstw (dwie włączone) bez komunikatu o brakujących danych | | |
| 14 | QGIS: narzędzie „Informacja o obiekcie" na śląskim | `liczba_torow` = 8 | | |
| 15 | QGIS: `Projekt -> Układy wydruku` | Dwie mapy A4 z tytułem, legendą i podziałką | | |
| 16 | QGIS: ikona oka w panelu warstw, motyw „Strefy i dostępność" | Strefy Woronoja, bufory i 23 tory ligowe | | |
