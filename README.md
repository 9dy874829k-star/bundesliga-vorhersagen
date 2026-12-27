# Bundesliga-Vorhersagen

Wahrscheinlichkeiten für Heimsieg, Unentschieden und Auswärtssieg in der 1. und 2. Bundesliga. Python berechnet, GitHub Actions startet, GitHub Pages zeigt an.

## Einrichten

1. *Settings, General, Danger Zone, Change visibility*: Repository öffentlich stellen. Solange es privat ist, laufen keine Vorhersagen.
2. *Settings, Pages, Source*: „Deploy from a branch“, Branch `main`, Ordner `/ (root)`. Die Startseite leitet nach `site/` weiter.
3. *Settings, Secrets and variables, Actions*: Secret `ODDS_API_KEY` anlegen (kostenlos bei the-odds-api.com). Schlüssel nie in eine Datei schreiben.
4. *Actions, Vorhersagen aktualisieren, Run workflow* einmal starten.

Die Website ist öffentlich. `noindex` hält nur Suchmaschinen fern.
Scheitert ein Lauf, bleibt die letzte Version online. Der Grund steht unter *Actions* im roten Schritt.

## Weitere Ligen

Premier League, Championship, La Liga, La Liga 2, Champions League, NFL, NBA, UFC und Formel 1 laufen getrennt von der Bundesliga (`betrieb/weitere.py`, Einstellungen in `betrieb/ligen.py`).

- Höchstens ein Quotenabruf je Liga und Tag, ohne nahe Termine nur alle drei Tage. Wird das Kontingent knapp, geht die Bundesliga vor.
- Vor jeder neuen Saison: Aufsteiger in `betrieb/teams.py` ergänzen, sonst fehlt für sie das eigene Modell.
- UFC (`betrieb/ufc.py`): Alle geplanten Veranstaltungen mit ihrer Main Card kommen aus der englischen Wikipedia (CC BY-SA 4.0, zwei Abrufe je Lauf), auch über 21 Tage hinaus. Steht die Main Card noch nicht fest, erscheinen die bisher angekündigten Kämpfe. The Odds API liefert nur die Prozente. Kämpfe, die auf keiner Karte stehen, werden nicht gezeigt.
- Formel 1: nur eigenes Modell, keine Quoten.
- Test: `weitere_testen.py`, Ergebnis in `ergebnisse/weitere.json`. Schon getestete Ligen werden nicht erneut getestet. Für `rohdaten/`: `E0_*.csv`, `E1_*.csv`, `SP1_*.csv` und `SP2_*.csv` von Football-Data.co.uk, `nfl.csv` von nflverse (games.csv), `f1db-*.csv` von f1db.

## Transfer-News und Payout-Rechner

- Transfer-News (`betrieb/transfers.py`): vier Sportarten, je mit Gerüchten und vollzogenen Wechseln. Überschrift, Zeit und Link aus den Feeds von FussballTransfers.com, Hoops Rumors, Pro Football Rumors und Motorsport-Total.com, tagsüber alle zwei Stunden, höchstens sieben Tage alt. Vollzogene Fußballwechsel: Archivseiten von FussballTransfers.com mit dem Kennzeichen „Offiziell“. NBA, NFL und Formel 1: einmal täglich ein Abruf der englischen Wikipedia (CC BY-SA 4.0). Motorsport-Total.com erlaubt das Anteasern mit direktem Link ausdrücklich, dort kein `nofollow` setzen. Von den anderen drei Seiten liegt keine ausdrückliche Erlaubnis vor. Fällt eine Quelle aus, bleiben ihre letzten Werte stehen.
- Prozente bei Gerüchten (`modell/wechsel.py`, Werte und Test in `ergebnisse/geruechte.json`): Trefferquote vergleichbarer Meldungen aus früheren Winterfenstern (Fußball, 1. Dezember bis 1. Februar) und bis zur Trade-Frist (NBA, 15. Dezember bis 5. Februar). Außerhalb dieser Zeit, für NFL und Formel 1 sowie bei nicht zuordenbaren Meldungen gibt es keine Zahl.
- Neue Saison: Alle Seitentitel bei Wikipedia werden aus dem Datum gebildet.
- Payout-Rechner (nur `site/app.js`): Ausgänge ab 50 % mit der Sicherheit hoch und vorhandener Quote. Gerechnet wird im Browser, nichts wird gespeichert, es gibt keine Links zu Wettanbietern.
- Nur Fälliges von Hand starten, ohne zusätzliche Quotenabrufe: bei „Run workflow“ den Haken „Alles neu berechnen“ entfernen.

## Startseite, Live, Startelf und Gründe

- Bereiche: `site/` ohne Parameter zeigt die Startseite, `?liga=` öffnet einen Bereich oder eine Liga. Neu laden klappt alles ein und springt nach oben.
- Seitentausch (`dreh` in `site/app.js`): Das wahrscheinlichere Team steht links. Die Dateien in `site/daten` bleiben in der Reihenfolge Heim, Remis, Auswärts.
- Live (`site/live.js`): Der Browser fragt OpenLigaDB etwa jede Minute ab, nur auf der Startseite und bei den Live-Spielen und nur, wenn dort ein Spiel fällig ist.
- Gründe im Verlauf (`betrieb/ursache.py`): vergleicht zwei Berechnungen und schreibt `grund` je Punkt.
- Spielstände außerhalb der Bundesliga (`betrieb/live.py`, `.github/workflows/live.yml`): Ein eigener Lauf fragt The Odds API ab, solange gespielt wird (1 Credit je Sportart), und legt den neuesten Stand als `live.json` im Zweig `live` ab. Der Takt (Premier League ab 3, sonst 5 bis 60 Minuten) ergibt sich aus dem, was die Vorhersagen bis Monatsende übrig lassen. Reicht es nicht, pausiert der Lauf.
- Endwerte (`betrieb/warten.py`): GitHub startet geplante Läufe oft nur alle 30 bis 65 Minuten. Steht innerhalb von 100 Minuten ein Bundesliga-Anpfiff an, bleibt der Lauf aktiv und berechnet den Endwert 32 Minuten vorher selbst.
- Trefferbilanz (`betrieb/bilanz.py`): Spiele und Kämpfe mit einer Seite ab 65 %, letzter Stand vor Beginn. Endstände: Live-Stände, geprüfte Ergebnisse der Ligen, für NBA und Champions League notfalls The Odds API (2 Credits), für die UFC die Kampfkarte bei Wikipedia. Einzelne Ereignisse in `zustand/bilanz.json`, Trefferquote erst ab 30 gewerteten. Endet ein Spiel, stößt der Live-Lauf die Auswertung sofort an.
- Startelf (`betrieb/aufstellung.py`): einmal täglich aus der englischen Wikipedia, geprüft auf 11 Startplätze je Spiel. Stände in `zustand/aufstellungen.json`.
- Vereinsfarben: `site/farben.js`. Stadionbilder: `site/stadion/`, Urheber in `site/bilder.html`.

## Logos

Dateien liegen in `site/logos/<gruppe>/<name>.webp` (Gruppen `fussball`, `nfl`, `nba`, `f1`, `ufc`), der Name ist der angezeigte Kurzname klein, ohne Akzente und mit Bindestrichen (`Union Berlin` wird `union-berlin`). Fehlt eine Datei, steht dort nur der Name. Nach dem Hinzufügen oder Löschen `python3 versionen.py` aufrufen.

Kämpferfotos (`ufc`): nur frei lizenzierte Bilder, voller Name als Dateiname, Urheber und Lizenz in `site/bilder.html` eintragen. Ohne Datei erscheint `umriss.webp`.

Die Logos sind Marken Dritter. Eine Erlaubnis der Inhaber liegt nicht vor. Um Teamlogos zu entfernen, die Ordner `fussball`, `nfl`, `nba` und `f1` löschen und `python3 versionen.py` aufrufen.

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

Nach jeder Änderung an `site/*.js` oder `site/stil.css`: `python3 versionen.py` aufrufen, sonst zeigen Browser zeitweise alte Dateien.
