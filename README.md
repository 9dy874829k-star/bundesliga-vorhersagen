# Bundesliga-Vorhersagen

Wahrscheinlichkeiten für Heimsieg, Unentschieden und Auswärtssieg in der 1. und 2. Bundesliga. Python berechnet, GitHub Actions startet, Cloudflare zeigt an.

## Einrichten

Das Repository bleibt privat. Die Website liegt bei Cloudflare hinter einer Anmeldung per E-Mail-Code.

1. Kostenloses Konto bei cloudflare.com anlegen, Zero Trust im Tarif „Free“ einschalten.
2. **Vor der ersten Veröffentlichung:** *Workers & Pages, Protect all Workers, Enable Access*, „All traffic“ wählen und nur die erlaubten E-Mail-Adressen eintragen.
3. *Account API Tokens*: Token mit der Vorlage „Edit Cloudflare Workers“ erstellen.
4. GitHub, *Settings, Secrets and variables, Actions, Secrets*: `CLOUDFLARE_API_TOKEN`, `CLOUDFLARE_ACCOUNT_ID` und `ODDS_API_KEY` (kostenlos bei the-odds-api.com). Schlüssel nie in eine Datei schreiben.
5. Gleiche Stelle, *Variables*: `SEITE` mit `bundesliga.DEIN-KONTO.workers.dev`. Das schaltet die automatischen Läufe ein.
6. *Actions, Vorhersagen aktualisieren, Run workflow* einmal starten.

Vor und nach jedem Hochladen prüft der Lauf, ob die Adresse ohne Anmeldung gesperrt ist. Ist sie offen, geht nur eine leere Seite online und der Lauf wird rot.
Scheitert ein Lauf, bleibt die letzte Version online. Der Grund steht unter *Actions* im roten Schritt.

Kosten: Die Läufe verbrauchen rund 5 der 12 US-Dollar, die GitHub im kostenlosen Tarif monatlich für private Repositories enthält (geschätzt). Ohne hinterlegte Zahlungsart stoppt GitHub danach, statt zu berechnen.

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
