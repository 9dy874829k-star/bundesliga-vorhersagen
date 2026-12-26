"""Spielt den Betrieb mit echten Daten nach. Jede Quelle gibt nur heraus, was zum simulierten Zeitpunkt bekannt war.
Aufruf: python3 wiederholung.py ZIELORDNER VON BIS   Das Ergebnis dient nur zum Testen und gehört nicht auf die Website."""
import csv, datetime as dt, json, random, sys
from pathlib import Path
from betrieb.ablage import laden, speichern
from betrieb.ablauf import laufen
from betrieb.quellen import QuellenFehler, _markt
from modell.daten import BERLIN, LIGEN, _aus_fd, _quoten, anstosszeit, quotenstand

HIER = Path(__file__).parent


class Archivquellen:
    hat_schluessel = True
    def __init__(self, ausfallrate=0.): self.rest, self.r, self.rate, self.jetzt, self.n = 500, random.Random(4), ausfallrate, None, 0
    def _ausfall(self, n):
        if self.r.random() < self.rate: raise QuellenFehler(n + ": keine Verbindung")
    def openligadb(self, liga, jahr):
        self._ausfall("OpenLigaDB"); d = json.loads((HIER / f"rohdaten/{liga}_{jahr}.json").read_text())
        for m in d:
            if anstosszeit(m) + dt.timedelta(minutes=115) > self.jetzt: m["matchIsFinished"], m["matchResults"] = False, []
        return d
    def _csv(self, liga): return [z for z in csv.DictReader(open(HIER / f"rohdaten/{LIGEN[liga]}_2627.csv", encoding="utf-8-sig")) if z["HomeTeam"]]
    def football_data(self, liga, jahr):     # Aktualisierung in der Nacht nach dem Spiel
        self._ausfall("Football-Data.co.uk"); return [z for z in self._csv(liga) if dt.datetime.strptime(z["Date"], "%d/%m/%Y").date() < self.jetzt.date()]
    def quoten(self, liga, jetzt):
        self._ausfall("The Odds API"); self.rest -= 1; self.n += 1; aus = {}
        for z in self._csv(liga):
            tag = dt.datetime.strptime(z["Date"], "%d/%m/%Y").date()
            if tag >= jetzt.date() and (tag - jetzt.date()).days <= 10:
                w = _markt(_quoten(z, tag == jetzt.date()), jetzt, "The Odds API")
                if w: aus[_aus_fd(z["HomeTeam"]), _aus_fd(z["AwayTeam"])] = w
        return aus, self.rest
    def ersatzquoten(self, jetzt): return {}


if __name__ == "__main__":
    ziel, von, bis = Path(sys.argv[1]), *(dt.datetime.fromisoformat(x).replace(tzinfo=BERLIN) for x in sys.argv[2:4])
    V, q, z = json.loads((HIER / "ergebnisse/werte.json").read_text()), Archivquellen(float(sys.argv[4]) if len(sys.argv) > 4 else 0.), laden(ziel)
    t, laeufe = von, 0
    while t <= bis:
        q.jetzt = t
        try: e = laufen(z, t, q, [], V)
        except QuellenFehler: e = None
        if e: speichern(ziel, e, t, V, []); z = e.zustand; laeufe += 1
        t += dt.timedelta(minutes=5)
    print("Läufe", laeufe, "Quotenabrufe", q.n, "Auswertung", len(z["auswertung"]), json.loads((ziel / "site/daten/info.json").read_text())["live"])
