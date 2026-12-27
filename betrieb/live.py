"""Laufende Spielstände aus The Odds API für alle Ligen außer der Bundesliga. OpenLigaDB führt sie nicht oder erst Stunden später. Ohne Zusatzpakete.

  python3 -m betrieb.live ORDNER    läuft, solange gespielt wird, und schreibt ORDNER/live.json

ORDNER ist eine Arbeitskopie des Zweigs `live`. Dort liegt immer nur der neueste Stand, damit `main` nicht alle paar Minuten einen Eintrag bekommt.
Eine Abfrage kostet einen Credit je Sportart. Der Takt richtet sich nach dem, was die Vorhersagen im Monat übrig lassen."""
import calendar, datetime as dt, json, math, os, subprocess, sys, time
from pathlib import Path
from .ligen import BERLIN, LIGEN, RESERVE

HIER = Path(__file__).parent.parent
UTC = dt.timezone.utc
LAENGE = {"nfl": 200, "nba": 155, "elc": 120, "laliga": 120, "laliga2": 120, "epl": 120, "ucl": 120}      # übliche Dauer in Minuten
NACHSPIEL = 75        # so lange danach wird noch auf das Ende gewartet
TAEGLICH = 6          # Credits je Tag für die Quoten der weiteren Ligen
MINDEST, HOECHST = 5, 60
VORAUS = 70           # Minuten, GitHub startet geplante Läufe oft nur alle 30 bis 65 Minuten
SCHLUSS = 320         # Minuten, danach übernimmt der nächste geplante Lauf


class QuellenFehler(Exception):
    pass


zeit = dt.datetime.fromisoformat
liga_von = lambda i: i.rsplit("-", 1)[0]


def lies(liga, roh):
    aus = {}
    for e in roh:
        p = {s["name"]: s["score"] for s in e.get("scores") or []}
        if e["home_team"] in p and e["away_team"] in p:
            aus[f"{liga}-{e['id'][:12]}"] = {"p": [int(p[e["home_team"]]), int(p[e["away_team"]])], "ende": bool(e["completed"]), "stand": e["last_update"]}
    return aus


def laufend(termine, spiele, jetzt, aus_=()):
    aus = {}
    for t in termine:
        l = liga_von(t["id"])
        if l in LAENGE and 0 <= (jetzt - zeit(t["anstoss"])).total_seconds() / 60 < LAENGE[l] + NACHSPIEL and not spiele.get(t["id"], {}).get("ende") and t["id"] not in aus_:
            aus.setdefault(l, []).append(t["id"])
    return aus


# ---------- Kontingent ----------

def bedarf(spielplan, jetzt):
    """Credits, die bis Monatsende (UTC) für Vorhersagen gebraucht werden: Endwerte, stündliche Läufe an Spieltagen, tägliche Läufe."""
    letzter = calendar.monthrange(jetzt.year, jetzt.month)[1]; tage = letzter - jetzt.day + 1; termine = {}
    for s in spielplan:
        t = zeit(s["anstoss"])
        if t > jetzt and (t.astimezone(UTC).year, t.astimezone(UTC).month) == (jetzt.year, jetzt.month):
            termine.setdefault((s["liga"], t.astimezone(BERLIN).date()), set()).add(t.astimezone(BERLIN))
    return RESERVE + tage * TAEGLICH + sum(len(v) + max(v).hour - 9 for v in termine.values()) + 2 * tage


def tagesbudget(rest, bedarf, heute, jetzt):
    tage = calendar.monthrange(jetzt.year, jetzt.month)[1] - jetzt.day + 1
    return (rest + heute - bedarf) / tage - heute


def minuten(termine, spiele, jetzt):
    """Spielminuten bis Mitternacht UTC. Gleichzeitige Spiele einer Liga kommen in derselben Abfrage."""
    ende_tag, summe = jetzt.replace(hour=0, minute=0, second=0, microsecond=0) + dt.timedelta(days=1), 0
    for l in LAENGE:
        bis = jetzt
        for t in sorted((t for t in termine if liga_von(t["id"]) == l and not spiele.get(t["id"], {}).get("ende")), key=lambda t: zeit(t["anstoss"])):
            a = max(zeit(t["anstoss"]), bis); e = min(zeit(t["anstoss"]) + dt.timedelta(minutes=LAENGE[l]), ende_tag)
            if e > a: summe += (e - a).total_seconds() / 60; bis = e
    return round(summe)


def takt(minuten, budget):
    """Abstand zwischen zwei Abfragen in Minuten. None: Das Kontingent reicht heute nicht."""
    if budget < 1:
        return None
    n = max(MINDEST, math.ceil(minuten / budget))
    return n if n <= HOECHST else None


# ---------- Ablauf ----------

def schritt(z, termine, quelle, jetzt):
    tag = jetzt.astimezone(UTC).date().isoformat()
    z = {**z, "tag": tag, "verbraucht": z.get("verbraucht", 0) if z.get("tag") == tag else 0, "stand": jetzt.isoformat(timespec="seconds"), "fehler": None,
         "spiele": {k: v for k, v in z.get("spiele", {}).items() if jetzt - zeit(v["stand"].replace("Z", "+00:00")) < dt.timedelta(hours=18)}, "weg": list(z.get("weg", [])), "aus": [i for i in z.get("aus", []) if any(t["id"] == i for t in termine)]}
    alt = {t["id"] for t in termine if jetzt - zeit(t["anstoss"]) > dt.timedelta(minutes=90)}
    for liga, ids in laufend(termine, z["spiele"], jetzt, z["aus"]).items():
        nachfrage = bool(set(ids) & set(z["weg"]))      # beendete Spiele nennt die Quelle nur auf Nachfrage, das kostet zwei Credits
        try:
            roh, rest = quelle.spielstaende(liga, 1 if nachfrage else None)
        except QuellenFehler as f:
            z["fehler"] = str(f); continue
        neu = lies(liga, roh); z["verbraucht"] += 2 if nachfrage else 1
        if rest is not None: z["rest"] = rest
        fehlt = [i for i in ids if i not in neu and (i in z["spiele"] or i in alt)]
        if nachfrage: z["aus"] += [i for i in fehlt if i in z["weg"]]      # auch die Nachfrage kennt es nicht: nicht weiter bezahlen
        z["weg"] = [i for i in z["weg"] if i not in ids] + ([] if nachfrage else fehlt)
        z["spiele"] |= {i: neu[i] for i in ids if i in neu}
    return z


class Quelle:
    def __init__(self, schluessel): self.schluessel = schluessel

    def spielstaende(self, liga, tage=None):
        import urllib.request
        a = urllib.request.Request(f"https://api.the-odds-api.com/v4/sports/{LIGEN[liga]['sport']}/scores" + (f"?daysFrom={tage}" if tage else ""), headers={"x-api-key": self.schluessel, "User-Agent": "SportForecast/1.0"})
        try:
            with urllib.request.urlopen(a, timeout=30) as r:
                rest = r.headers.get("x-requests-remaining"); return json.load(r), int(float(rest)) if rest else None
        except (OSError, ValueError) as f:      # die Meldung nennt nie die Anfrage selbst
            raise QuellenFehler(f"Spielstände nicht erreichbar ({getattr(f, 'code', type(f).__name__)})") from None


def _json(f):
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}


def lies_termine():
    aus = {}
    for l, z in _json(HIER / "zustand/weitere.json").items():
        if l in LAENGE: aus |= {k: {"id": k, "anstoss": p["anstoss"]} for k, p in z.get("letzter", {}).items()}
    return list(aus.values())


def restcredits(z, jetzt):
    """Neuester bekannter Stand dieses Monats, sonst das volle Kontingent."""
    c = [(x["credits"]["stand"], x["credits"]["rest"]) for x in (_json(HIER / "zustand/zustand.json"), *_json(HIER / "zustand/weitere.json").values()) if x.get("credits")]
    if z.get("rest") is not None: c.append((zeit(z["stand"]).astimezone(UTC).isoformat(), z["rest"]))
    c = [x for x in c if x[0][:7] == jetzt.astimezone(UTC).strftime("%Y-%m") and x[1] is not None]
    return max(c)[1] if c else 500


def veroeffentliche(ordner, z):
    (ordner / "live.json").write_text(json.dumps(z, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    g = lambda *a: subprocess.run(["git", "-C", str(ordner), *a], check=True, capture_output=True)
    g("add", "live.json"); g("commit", "--quiet", "--amend", "--allow-empty", "-m", "Neuester Spielstand"); g("push", "--quiet", "--force", "origin", "HEAD:refs/heads/live")


def main():
    ordner, beginn, z = Path(sys.argv[1]), dt.datetime.now(UTC), _json(Path(sys.argv[1]) / "live.json")
    termine, plan = lies_termine(), _json(HIER / "zustand/zustand.json").get("spielplan", [])
    if not os.environ.get("ODDS_API_KEY"):
        print("Kein Schlüssel, keine Spielstände"); return 0
    q = Quelle(os.environ["ODDS_API_KEY"])
    while (jetzt := dt.datetime.now(UTC)) - beginn < dt.timedelta(minutes=SCHLUSS):
        if not laufend(termine, z.get("spiele", {}), jetzt, z.get("aus", ())):
            kommt = min((zeit(t["anstoss"]) for t in termine if liga_von(t["id"]) in LAENGE and zeit(t["anstoss"]) > jetzt), default=None)
            if kommt is None or kommt - jetzt > dt.timedelta(minutes=VORAUS):
                print(f"Kein Spiel in den nächsten {VORAUS} Minuten"); break
            time.sleep((kommt - jetzt).total_seconds() + 60); continue
        rest = restcredits(z, jetzt); heute = z.get("verbraucht", 0) if z.get("tag") == jetzt.date().isoformat() else 0
        abstand = takt(minuten(termine, z.get("spiele", {}), jetzt), tagesbudget(rest, bedarf(plan, jetzt), heute, jetzt))
        if abstand is None:
            if not z.get("pause"): z = {**z, "stand": jetzt.isoformat(timespec="seconds"), "pause": True, "takt": None}; z.setdefault("spiele", {}); veroeffentliche(ordner, z)
            print("Das Monatskontingent lässt heute keine Spielstände zu, Restcredits", rest); break
        z = {**schritt(z, termine, q, jetzt), "pause": False, "takt": abstand}; veroeffentliche(ordner, z)
        print(jetzt.strftime("%H:%M"), len(laufend(termine, z["spiele"], jetzt, z["aus"])), "Ligen laufen, Restcredits", z.get("rest"), "nächste Abfrage in", abstand, "Minuten", z["fehler"] or "", flush=True)
        time.sleep(abstand * 60)
    return 0


if __name__ == "__main__":
    sys.exit(main())
