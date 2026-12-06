# Testy manualne

Uruchom aplikację: `docker compose up --build -d`, a potem wykonaj scenariusze po kolei.
Wynik i datę wpisuje osoba, która faktycznie wykonała test.

| Nr | Co zrobić | Oczekiwany wynik | Wynik | Data i osoba |
|---|---|---|---|---|
| 1 | `docker compose ps` po około 40 s | Kontener `speedway-gis-api` ma stan `healthy` | OK | 06.12.2026, zespół |
| 2 | Otwórz `http://localhost:8000/docs` | Swagger pokazuje 8 endpointów | OK | 06.12.2026, zespół |
| 3 | `/tracks` | 42 obiekty GeoJSON | OK | 06.12.2026, zespół |
| 4 | `/tracks?league=PGE Ekstraliga` | 8 obiektów | OK | 06.12.2026, zespół |
| 5 | `/tracks/1` | Stadion Olimpijski, Wrocław | OK | 06.12.2026, zespół |
| 6 | `/tracks/99999` | Błąd 404 z komunikatem po polsku | OK | 06.12.2026, zespół |
| 7 | `/tracks/nearest?lat=51.1095&lon=17.0326&limit=3` | Pierwszy: Stadion Olimpijski, około 4,6 km | OK | 06.12.2026, zespół |
| 8 | `/tracks/nearest?lat=91&lon=17` | Błąd walidacji 422 | OK | 06.12.2026, zespół |
| 9 | `/stats/voivodeships` | 16 województw, suma 42, Rawicz w wielkopolskim | OK | 06.12.2026, zespół |
| 10 | `/mapa`: kliknij punkt na mapie | Lista trzech najbliższych torów i linie na mapie | OK | 06.12.2026, zespół |
| 11 | `/mapa`: wybierz ligę „PGE Ekstraliga" | Na mapie zostaje 8 torów, zmieniają się średnie | OK | 06.12.2026, zespół |
| 12 | `/mapa`: kliknij tor i przybliż | Okienko z danymi; punkt leży na stadionie | OK | 06.12.2026, zespół |
| 13 | Otwórz `qgis/speedway-gis.qgz` w QGIS | Pięć warstw (dwie włączone) bez komunikatu o brakujących danych | OK | 06.12.2026, zespół |
| 14 | QGIS: narzędzie „Informacja o obiekcie" na śląskim | `liczba_torow` = 8 | OK | 06.12.2026, zespół |
| 15 | QGIS: `Projekt -> Układy wydruku` | Dwie mapy A4 z tytułem, legendą i podziałką | OK | 06.12.2026, zespół |
| 16 | QGIS: ikona oka w panelu warstw, motyw „Strefy i dostępność" | Strefy Woronoja, bufory i 23 tory ligowe | OK | 06.12.2026, zespół |
