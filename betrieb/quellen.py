"""Abruf und Einlesen der Quellen. Rohdaten bleiben im Arbeitsspeicher und werden nie gespeichert."""
import csv, datetime as dt, email.utils, io, json, os, time, urllib.error, urllib.parse, urllib.request, zipfile
from modell.daten import BERLIN, LIGEN, VEREINE, _aus_fd, _aus_ol, _quoten, anstosszeit
from modell.markt import marktwahrscheinlichkeit
from .fehler import QuellenFehler
from .ligen import LIGEN as WEITERE
from .namen import verein_aus_quoten

BOERSEN = {"betfair_ex_eu", "betfair_ex_uk", "betfair_ex_au", "matchbook", "smarkets"}
SPORT = {"bl1": "soccer_germany_bundesliga", "bl2": "soccer_germany_bundesliga2"}
FRISCH = dt.timedelta(hours=24)


def _zeit(s):
    return dt.datetime.fromisoformat(s.replace("Z", "+00:00"))


def _markt(anbieter, stand, quelle):
    p = marktwahrscheinlichkeit(anbieter)
    if p is None:
        return None
    mittel = [round(sum(q[k] for q in anbieter) / len(anbieter), 2) for k in range(3)]
    return {"p": [round(float(x), 5) for x in p], "quote": mittel, "anbieter": len(anbieter),
            "stand": stand.astimezone(BERLIN).isoformat(timespec="minutes"), "quelle": quelle}


def lies_quoten(ereignisse, jetzt):
    aus = {}
    for e in ereignisse:
        heim, gast = verein_aus_quoten(e["home_team"]), verein_aus_quoten(e["away_team"])
        if _zeit(e["commence_time"]) <= jetzt:
            continue
        liste, staende = [], []
        for b in e["bookmakers"]:
            for m in b["markets"]:
                stand = _zeit(m.get("last_update") or b["last_update"])
                if b["key"] in BOERSEN or m["key"] != "h2h" or jetzt - stand > FRISCH:
                    continue
                preis = {o["name"]: float(o["price"]) for o in m["outcomes"]}
                q = tuple(preis.get(n) for n in (e["home_team"], "Draw", e["away_team"]))
                if all(x and x > 1 for x in q):
                    liste.append(q); staende.append(stand)
        w = _markt(liste, min(staende), "The Odds API") if staende else None
        if w:
            aus[heim, gast] = w
    return aus


def lies_ersatzquoten(zeilen, stand, jetzt):
    if jetzt - stand > FRISCH:
        return {}
    aus = {}
    for z in zeilen:
        if z.get("Div") in LIGEN.values():
            w = _markt(_quoten(z, False), stand, "Football-Data.co.uk")
            if w:
                aus[_aus_fd(z["HomeTeam"]), _aus_fd(z["AwayTeam"])] = w
    return aus


def lies_spielplan(ol, liga):
    aus = []
    for m in ol:
        end = [r for r in m["matchResults"] if r["resultTypeID"] == 2]
        fertig = bool(m["matchIsFinished"])
        aus.append({"id": m["matchID"], "liga": liga, "spieltag": m["group"]["groupOrderID"], "anstoss": anstosszeit(m).isoformat(),
                    "heim": _aus_ol(m["team1"]["teamName"]), "gast": _aus_ol(m["team2"]["teamName"]), "beendet": fertig,
                    "ergebnis": [end[0]["pointsTeam1"], end[0]["pointsTeam2"]] if fertig and end else None})
    return aus


class Quellen:
    def __init__(self, schluessel=None):
        self._schluessel = schluessel or os.environ.get("ODDS_API_KEY") or None
        self.hat_schluessel = bool(self._schluessel)

    def _hole(self, url, name, kopf=None, versuche=3):
        for n in range(versuche):
            try:
                with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; private-statistikseite)", **(kopf or {})}), timeout=30) as r:
                    return r.read(), r.headers
            except urllib.error.HTTPError as f:
                if f.code == 429 and n < versuche - 1 and (f.headers.get("Retry-After") or "").isdigit() and int(f.headers["Retry-After"]) <= 60:
                    time.sleep(int(f.headers["Retry-After"]) + 1); continue
                if f.code < 500 or n == versuche - 1:
                    raise QuellenFehler(f"{name}: HTTP {f.code}") from None
            except (urllib.error.URLError, TimeoutError, ConnectionError) as f:
                if n == versuche - 1:
                    raise QuellenFehler(f"{name}: keine Verbindung") from None
            time.sleep(3 * (n + 1))

    def _json(self, *a, **k):
        roh, kopf = self._hole(*a, **k)
        try:
            return json.loads(roh), kopf
        except ValueError:
            raise QuellenFehler(f"{a[1]}: unlesbare Antwort") from None

    def openligadb(self, liga, jahr):
        d, _ = self._json(f"https://api.openligadb.de/getmatchdata/{liga}/{jahr}", "OpenLigaDB")
        if not d:
            raise QuellenFehler(f"OpenLigaDB: kein Spielplan für {liga} {jahr}")
        return d

    def football_data(self, liga, jahr):
        s = f"{jahr % 100:02d}{(jahr + 1) % 100:02d}"
        roh, _ = self._hole(f"https://football-data.co.uk/mmz4281/{s}/{LIGEN[liga]}.csv", "Football-Data.co.uk")
        z = list(csv.DictReader(io.StringIO(roh.decode("utf-8-sig", "replace"))))
        if z and "HomeTeam" not in z[0]:
            raise QuellenFehler("Football-Data.co.uk: unerwartetes Format")
        return [x for x in z if x["HomeTeam"]]

    def quoten(self, liga, jetzt):
        if not self.hat_schluessel:
            raise QuellenFehler("The Odds API: kein Schlüssel hinterlegt")
        d, kopf = self._json(f"https://api.the-odds-api.com/v4/sports/{SPORT[liga]}/odds?regions=eu&markets=h2h&oddsFormat=decimal",
                             "The Odds API", {"x-api-key": self._schluessel})
        rest = kopf.get("x-requests-remaining")
        return lies_quoten(d, jetzt), int(float(rest)) if rest else None

    def ersatzquoten(self, jetzt):
        roh, kopf = self._hole("https://football-data.co.uk/fixtures.csv", "Football-Data.co.uk (kommende Spiele)")
        if not kopf.get("Last-Modified"):
            raise QuellenFehler("Football-Data.co.uk (kommende Spiele): Alter unbekannt")
        return lies_ersatzquoten(csv.DictReader(io.StringIO(roh.decode("utf-8-sig", "replace"))), email.utils.parsedate_to_datetime(kopf["Last-Modified"]), jetzt)

    # Weitere Ligen
    def _odds(self, pfad):
        if not self.hat_schluessel:
            raise QuellenFehler("The Odds API: kein Schlüssel hinterlegt")
        d, kopf = self._json(f"https://api.the-odds-api.com/v4/sports/{pfad}", "The Odds API", {"x-api-key": self._schluessel})
        rest = kopf.get("x-requests-remaining")
        return d, int(float(rest)) if rest else None

    def termine(self, liga):
        """Kostet keine Credits."""
        return self._odds(f"{WEITERE[liga]['sport']}/events")[0]

    def quoten_roh(self, liga):
        return self._odds(f"{WEITERE[liga]['sport']}/odds?regions=eu&markets=h2h&oddsFormat=decimal")

    def spielstaende(self, liga):
        """Endstände der letzten drei Tage, kostet zwei Credits."""
        return self._odds(f"{WEITERE[liga]['sport']}/scores?daysFrom=3")

    def live_staende(self):
        """Auf GitHub über die Schnittstelle, denn die einfache Datei hängt bis zu fünf Minuten nach."""
        repo, k = "9dy874829k-star/bundesliga-vorhersagen", os.environ.get("GITHUB_TOKEN")
        if k:
            try:
                return self._json(f"https://api.github.com/repos/{repo}/contents/live.json?ref=live", "Live-Stände", {"Authorization": f"Bearer {k}", "Accept": "application/vnd.github.raw+json"})[0].get("spiele", {})
            except QuellenFehler:
                pass
        return self._json(f"https://raw.githubusercontent.com/{repo}/live/live.json", "Live-Stände")[0].get("spiele", {})

    def _wikipedia(self, titel):
        """Inhalt mehrerer Seiten mit einem Abruf, als {angefragter Titel: Wikitext}."""
        d, _ = self._json("https://en.wikipedia.org/w/api.php?" + urllib.parse.urlencode({"format": "json", "formatversion": 2, "action": "query", "prop": "revisions", "rvprop": "content", "rvslots": "main", "redirects": 1, "titles": "|".join(titel)}),
                          "Wikipedia", {"User-Agent": "SportForecast/1.0 (low volume, one run per day)"})
        q = d.get("query") or {}
        inhalt = {p["title"]: p["revisions"][0]["slots"]["main"]["content"] for p in q.get("pages", []) if p.get("revisions")}
        weiter = {x["from"]: x["to"] for k in ("normalized", "redirects") for x in q.get(k, [])}
        ziel = lambda t: ziel(weiter[t]) if t in weiter else t
        return {t: inhalt[ziel(t)] for t in titel if ziel(t) in inhalt}

    def transferfeed(self):
        return self._hole("https://www.fussballtransfers.com/rss-feed", "FussballTransfers.com")[0]

    def transferarchiv(self, tag):
        return self._hole(f"https://www.fussballtransfers.com/archiv/{tag:%Y-%m-%d}", "FussballTransfers.com")[0]

    def newsfeed(self, sport):
        url, name = {"nba": ("https://www.hoopsrumors.com/feed", "Hoops Rumors"), "nfl": ("https://www.profootballrumors.com/feed", "Pro Football Rumors"),
                     "f1": ("https://www.motorsport-total.com/rss/rss_formel-1.xml", "Motorsport-Total.com")}[sport]
        return self._hole(url, name)[0]

    def wikiseiten(self, titel):
        return self._wikipedia(titel)

    def ufc_events(self):
        """Zwei Abrufe: die Liste der Veranstaltungen und ihre Seiten zusammen."""
        from .ufc import lies_events, seitentitel
        liste = self._wikipedia(["List of UFC events"]).get("List of UFC events", ""); titel = seitentitel(liste)[:50]
        return lies_events(liste, self._wikipedia(titel) if titel else {})

    def fussball(self, liga, jahr):
        roh, _ = self._hole(f"https://football-data.co.uk/mmz4281/{jahr % 100:02d}{(jahr + 1) % 100:02d}/{WEITERE[liga]['fd']}.csv", "Football-Data.co.uk")
        z = list(csv.DictReader(io.StringIO(roh.decode("utf-8-sig", "replace"))))
        if z and "HomeTeam" not in z[0]:
            raise QuellenFehler("Football-Data.co.uk: unerwartetes Format")
        return z

    def nfl(self):
        roh, _ = self._hole("https://raw.githubusercontent.com/nflverse/nfldata/master/data/games.csv", "nflverse")
        return list(csv.DictReader(io.StringIO(roh.decode("utf-8"))))

    def f1(self):
        roh, _ = self._hole("https://github.com/f1db/f1db/releases/latest/download/f1db-csv.zip", "f1db")
        try:
            with zipfile.ZipFile(io.BytesIO(roh)) as a:
                lies = lambda n: list(csv.DictReader(io.StringIO(a.read(f"f1db-{n}.csv").decode("utf-8"))))
                jung = lambda z: [x for x in z if int(x["year"]) >= dt.date.today().year - 5]
                return {"rennen": jung(lies("races")), "ergebnisse": jung(lies("races-race-results")), "fahrer": lies("drivers"), "teams": lies("constructors"),
                        "grands_prix": lies("grands-prix"), "fahrerfeld": jung(lies("seasons-entrants-drivers"))}
        except (zipfile.BadZipFile, KeyError):
            raise QuellenFehler("f1db: unerwartetes Format") from None
