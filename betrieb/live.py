"""Laufende Spielstände aus The Odds API für alle Ligen außer der Bundesliga. OpenLigaDB führt sie nicht oder erst Stunden später. Ohne Zusatzpakete.

  python3 -m betrieb.live ORDNER    läuft, solange gespielt wird, und schreibt ORDNER/live.json

ORDNER ist eine Arbeitskopie des Zweigs `live`. Dort liegt immer nur der neueste Stand, damit `main` nicht alle paar Minuten einen Eintrag bekommt.
Eine Abfrage kostet einen Credit je Sportart. Der Takt richtet sich nach dem, was die Vorhersagen im Monat übrig lassen."""
import calendar, datetime as dt, json, math, os, subprocess, sys, time
from pathlib import Path
from .fehler import QuellenFehler
from .ligen import BERLIN, LIGEN, RESERVE

HIER = Path(__file__).parent.parent
UTC = dt.timezone.utc
LAENGE = {"nfl": 200, "nba": 155, "elc": 120, "laliga": 120, "laliga2": 120, "epl": 120, "ucl": 120}      # übliche Dauer in Minuten
NACHSPIEL = 75        # so lange danach wird noch auf das Ende gewartet
TAEGLICH = 6          # Credits je Tag für die Quoten der weiteren Ligen
MINDEST, HOECHST = 5, 60
VORRANG, VORRANG_MINDEST, VORRANG_ANTEIL = ("epl",), 3, .7      # Wunsch: Premier League öfter, höchstens 70 % der freien Abrufe
UEBLICH = 420         # Spielminuten der übrigen Ligen an einem gewöhnlichen Tag
VORAUS = 70           # Minuten, GitHub startet geplante Läufe oft nur alle 30 bis 65 Minuten
SCHLUSS = 320         # Minuten, danach übernimmt der nächste geplante Lauf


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
    return min(RESERVE, 3 * tage) + tage * TAEGLICH + sum(len(v) + max(v).hour - 9 for v in termine.values()) + 2 * tage


def minuten(termine, spiele, jetzt, ligen=LAENGE, tage=1):
    """Spielminuten bis Mitternacht UTC, auch über mehrere Tage. Gleichzeitige Spiele einer Liga kommen in derselben Abfrage."""
    ende_tag, summe = jetzt.replace(hour=0, minute=0, second=0, microsecond=0) + dt.timedelta(days=tage), 0
    for l in ligen:
        bis = jetzt
        for t in sorted((t for t in termine if liga_von(t["id"]) == l and not spiele.get(t["id"], {}).get("ende")), key=lambda t: zeit(t["anstoss"])):
            a = max(zeit(t["anstoss"]), bis); e = min(zeit(t["anstoss"]) + dt.timedelta(minutes=LAENGE[l]), ende_tag)
            if e > a: summe += (e - a).total_seconds() / 60; bis = e
    return round(summe)


def takt(minuten, budget, mindest=MINDEST):
    """Abstand zwischen zwei Abfragen in Minuten. None: Das Kontingent reicht heute nicht."""
    if budget < 1:
        return None
    n = max(mindest, math.ceil(minuten / budget))
    return n if n <= HOECHST else None


def takte(termine, spiele, jetzt, rest, bedarf):
    """Beide Takte gelten gleichmäßig bis Monatsende. Die Premier League kommt zuerst, die anderen Ligen teilen sich das Übrige."""
    tage = calendar.monthrange(jetzt.year, jetzt.month)[1] - jetzt.day + 1; m = minuten(termine, spiele, jetzt, VORRANG, tage)
    v = takt(m, VORRANG_ANTEIL * (rest - bedarf), VORRANG_MINDEST)
    heute = minuten(termine, spiele, jetzt, [l for l in LAENGE if l not in VORRANG])      # spätere Tage sind noch nicht alle bekannt
    return {"epl": v, "sonst": takt(heute + UEBLICH * (tage - 1), rest - bedarf - (m / v if v else 0))}


# ---------- Ablauf ----------

def schritt(z, termine, quelle, jetzt, nur=None):
    tag = jetzt.astimezone(UTC).date().isoformat()
    z = {**z, "tag": tag, "verbraucht": z.get("verbraucht", 0) if z.get("tag") == tag else 0, "stand": jetzt.isoformat(timespec="seconds"), "fehler": None,
         "spiele": {k: v for k, v in z.get("spiele", {}).items() if jetzt - zeit(v["stand"].replace("Z", "+00:00")) < dt.timedelta(hours=18)}, "weg": list(z.get("weg", [])), "aus": [i for i in z.get("aus", []) if any(t["id"] == i for t in termine)]}
    alt = {t["id"] for t in termine if jetzt - zeit(t["anstoss"]) > dt.timedelta(minutes=90)}
    for liga, ids in laufend(termine, z["spiele"], jetzt, z["aus"]).items():
        if nur is not None and liga not in nur:
            continue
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


def neu_beendet(alt, neu):
    return sorted(i for i, s in neu.items() if s["ende"] and not alt.get(i, {}).get("ende"))


def stosse_bilanz_an():
    """Startet den Vorhersagelauf nur für die Trefferbilanz. Klappt das nicht, holt es der nächste geplante Lauf nach."""
    import urllib.request
    repo, schluessel = os.environ.get("GITHUB_REPOSITORY"), os.environ.get("GITHUB_TOKEN")
    if not (repo and schluessel):
        return
    a = urllib.request.Request(f"https://api.github.com/repos/{repo}/actions/workflows/vorhersagen.yml/dispatches", method="POST", data=json.dumps({"ref": "main", "inputs": {"alles": "false", "bilanz": "true"}}).encode(),
                               headers={"Authorization": f"Bearer {schluessel}", "Accept": "application/vnd.github+json", "User-Agent": "SportForecast/1.0"})
    try:
        urllib.request.urlopen(a, timeout=30).close(); print("Trefferbilanz angestoßen", flush=True)
    except OSError as f:
        print("Hinweis: Trefferbilanz nicht angestoßen:", getattr(f, "code", type(f).__name__), flush=True)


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
    q, zuletzt = Quelle(os.environ["ODDS_API_KEY"]), {}
    while (jetzt := dt.datetime.now(UTC)) - beginn < dt.timedelta(minutes=SCHLUSS):
        if not laufend(termine, z.get("spiele", {}), jetzt, z.get("aus", ())):
            kommt = min((zeit(t["anstoss"]) for t in termine if liga_von(t["id"]) in LAENGE and zeit(t["anstoss"]) > jetzt), default=None)
            if kommt is None or kommt - jetzt > dt.timedelta(minutes=VORAUS):
                print(f"Kein Spiel in den nächsten {VORAUS} Minuten"); break
            time.sleep((kommt - jetzt).total_seconds() + 60); continue
        dran = laufend(termine, z.get("spiele", {}), jetzt, z.get("aus", ()))
        t = takte(termine, z.get("spiele", {}), jetzt, restcredits(z, jetzt), bedarf(plan, jetzt))
        abstand = {l: a for l in dran if (a := t["epl" if l in VORRANG else "sonst"])}
        kopf = {"pause": not abstand, "takt": t["sonst"], "takt_epl": t["epl"]}
        if not abstand:
            if not z.get("pause"): z = {**z, "stand": jetzt.isoformat(timespec="seconds"), **kopf}; z.setdefault("spiele", {}); veroeffentliche(ordner, z)
            print("Das Monatskontingent lässt heute keine Spielstände zu, Restcredits", restcredits(z, jetzt)); break
        faellig = {l for l, a in abstand.items() if l not in zuletzt or jetzt - zuletzt[l] >= dt.timedelta(minutes=a, seconds=-5)}
        if faellig:
            vorher = z.get("spiele", {}); z = {**schritt(z, termine, q, jetzt, faellig), **kopf}; zuletzt |= {l: jetzt for l in faellig}; veroeffentliche(ordner, z)
            if neu_beendet(vorher, z["spiele"]): stosse_bilanz_an()
            print(jetzt.strftime("%H:%M"), "abgefragt:", ", ".join(sorted(faellig)), "Restcredits", z.get("rest"), "Takt", abstand, z["fehler"] or "", flush=True)
        warte = min((zuletzt[l] + dt.timedelta(minutes=a) - dt.datetime.now(UTC)).total_seconds() for l, a in abstand.items() if l in zuletzt)
        time.sleep(max(5, min(warte, 180)))      # spätestens nach drei Minuten schauen, ob ein weiteres Spiel begonnen hat
    return 0


if __name__ == "__main__":
    sys.exit(main())
