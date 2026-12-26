# Bundesliga-Vorhersagen

Wahrscheinlichkeiten für Heimsieg, Unentschieden und Auswärtssieg in der 1. und 2. Bundesliga. Python berechnet, GitHub Actions startet, GitHub Pages zeigt an.

## Einrichten

1. *Settings, General, Danger Zone, Change visibility*: Repository auf öffentlich stellen. Solange es privat ist, startet kein Lauf.
2. *Settings, Pages*: bei *Source* „GitHub Actions“ wählen.
3. Schlüssel bei the-odds-api.com holen (kostenlos, 500 Credits im Monat). Unter *Settings, Secrets and variables, Actions* als `ODDS_API_KEY` eintragen. Nie in eine Datei schreiben.
4. *Actions, Vorhersagen aktualisieren, Run workflow* einmal starten.

Die Seite ist danach öffentlich. `noindex` bittet nur Suchmaschinen, sie nicht zu listen.
Scheitert ein Lauf, bleibt die letzte Version online und der Lauf erscheint unter *Actions* rot. Der Grund steht im Schritt „Fälliges berechnen“.

## Ausfälle eintragen (`ausfaelle.json`)

    [{"spieler": "Name", "team": "Borussia Dortmund", "grund": "Muskelverletzung", "quelle": "https://…",
      "datum": "2027-01-06", "rueckkehr": "2027-02-01", "tore_minus_prozent": 5, "gegentore_plus_prozent": 0}]

Vereinsnamen wie bei OpenLigaDB. Einträge gelten sieben Tage ab `datum` und wirken nur auf das eigene Modell, höchstens 10 % je Team. `rueckkehr` und die beiden Prozentwerte dürfen fehlen.

## Aufbau

- `modell/` Datenprüfung, Tormodell, Quoten ohne Marge, Maßstäbe
- `betrieb/` Zeitplanung, Quellen, Ablauf, Ablage
- `lauf.py` Startbefehl, `--alles` für einen vollen Lauf, `--pruefe-quoten` prüft Vereinsnamen und Anbieter
- `site/` Website, `site/daten/` erzeugte Dateien
- `archiv/` jede Vorhersage, wird nur verlängert
- `zustand/` Zwischenstand zwischen zwei Läufen
- `ergebnisse/` eingestellte Werte und Testbericht
- `einstellen.py`, `zusatz_*.py`, `abschlusstest.py`, `xg_pruefen.py`, `grundwerte.py` Modelltest (braucht `rohdaten/`)
- `wiederholung.py` spielt den Betrieb mit alten Daten nach (braucht `rohdaten/`)

`rohdaten/` darf nicht veröffentlicht werden. Zum Saisonwechsel: Aufsteiger aus der 3. Liga in `modell/daten.py` und `betrieb/namen.py` ergänzen, sonst bricht der Lauf mit einer Meldung ab.

Tests: `pip install -r requirements.txt pytest && python3 -m pytest`

## Quellen

OpenLigaDB (ODbL), Football-Data.co.uk, The Odds API. Schrift: Archivo (SIL OFL).
