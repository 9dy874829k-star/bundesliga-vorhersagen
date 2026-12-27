"""Betrieb der Website. Wird vom Zeitplan aufgerufen und erledigt nur, was gerade fällig ist.

  python3 lauf.py                  fällige Aufgaben
  python3 lauf.py --alles          kompletter Tageslauf sofort
  python3 lauf.py --pruefe-quoten  zeigt, ob alle Vereinsnamen der Quoten erkannt werden (kostet 2 Credits)
"""
import argparse, datetime as dt, json, os, sys
from pathlib import Path
from betrieb import aufstellung, bilanz, ligen, live, transfers, weitere
from betrieb.ablage import laden, speichern
from betrieb.ablauf import laufen
from betrieb.namen import KURZ
from betrieb.planung import offene_endwerte
from betrieb.quellen import Quellen, QuellenFehler
from betrieb.ursache import meldungen_fussball
from modell.daten import BERLIN, DatenFehler, LIGEN, VEREINE

HIER = Path(__file__).parent


def lies_ausfaelle(datei):
    a = json.loads(datei.read_text(encoding="utf-8")) if datei.exists() else []
    for x in a:
        for k in ("spieler", "team", "grund", "quelle", "datum"):
            if not x.get(k):
                raise DatenFehler(f"ausfaelle.json: Feld {k!r} fehlt bei {x.get('spieler', '?')}")
        if x["team"] not in VEREINE.values():
            raise DatenFehler(f"ausfaelle.json: unbekannter Verein {x['team']!r}")
        for k in ("datum", "rueckkehr"):
            if x.get(k):
                dt.date.fromisoformat(x[k])
        if not str(x["quelle"]).startswith("https://"):
            raise DatenFehler(f"ausfaelle.json: Quelle von {x['spieler']} muss mit https:// beginnen")
    return a


def weitere_ligen(q, jetzt, alles):
    """Nach der Bundesliga. Ein Fehler hier lässt deren neue Werte unberührt."""
    z = weitere.laden(HIER); dran = list(ligen.LIGEN) if alles else ligen.faellig(jetzt, z)
    if not dran:
        return False
    bl = laden(HIER); monat = jetzt.astimezone(dt.timezone.utc).strftime("%Y-%m")
    c = [x["credits"] for x in (bl, *z.values()) if x.get("credits", {}).get("stand", "")[:7] == monat and x["credits"]["rest"] is not None]
    neu, punkte = weitere.laufen(z, jetzt, q, dran, max(c, key=lambda x: x["stand"])["rest"] if c else None, offene_endwerte(bl.get("spielplan", []), jetzt), meldungen_fussball(HIER))
    weitere.speichern(HIER, neu, punkte, jetzt)
    for l in dran:
        s = neu[l]
        print(f"{ligen.LIGEN[l]['name']}: {len(s['termine'])} Termine, {sum(p['id'].startswith(l + '-') for p in punkte)} neue Vorhersagen, davon {sum(p['id'].startswith(l + '-') and p['markt'] is not None for p in punkte)} mit Quoten" + (f". Hinweis: {s['fehler']}" if s["fehler"] else ""))
    print("Restcredits:", min((x["credits"]["rest"] for x in neu.values() if x.get("credits")), default="unbekannt"))
    return True


def startelf(q, jetzt, ausfaelle, alles):
    z = aufstellung.laden(HIER)
    if not (alles or aufstellung.faellig(jetzt, z)):
        return False
    z = aufstellung.laufen(z, jetzt, q); bl = laden(HIER); heute = jetzt.date().isoformat()
    gespielt = {KURZ[v][0]: t["spiele"] for l in bl.get("teams", {}).values() for v, t in l.items()}
    for l in ("epl", "elc", "laliga", "laliga2"):
        w = weitere.laden(HIER).get(l, {})
        for k, p in w.get("letzter", {}).items():
            gespielt |= {weitere.kurz(l, n): t["spiele"] for n, t in zip(w["paare"].get(k, ()), p["teams"] or ()) if t}
    fehlt = {}
    for x in ausfaelle:
        if not x.get("rueckkehr") or x["rueckkehr"] > heute: fehlt.setdefault(KURZ[x["team"]][0], []).append(x["spieler"])
    aufstellung.speichern(HIER, z, gespielt, fehlt)
    print(f"Startelf: {len(aufstellung.fuer_seite(z['staende'], gespielt))} Vereine" + (f". Hinweis: {z['fehler']}" if z["fehler"] else ""))
    return True


def main():
    p = argparse.ArgumentParser(); p.add_argument("--alles", action="store_true"); p.add_argument("--pruefe-quoten", action="store_true"); p.add_argument("--bilanz", action="store_true"); a = p.parse_args()
    q, jetzt = Quellen(), dt.datetime.now(BERLIN)
    try:
        if a.pruefe_quoten:
            for l in LIGEN:
                w, rest = q.quoten(l, jetzt)
                print(l, len(w), "Spiele mit mindestens 3 Anbietern, Restcredits", rest)
                for k, v in w.items(): print("  ", " - ".join(k), v["quote"], v["anbieter"], "Anbieter, Stand", v["stand"])
            return 0
        V, aus = json.loads((HIER / "ergebnisse/werte.json").read_text()), lies_ausfaelle(HIER / "ausfaelle.json")
        e = laufen(laden(HIER), jetzt, q, aus, V, alles=a.alles)
        if e:
            speichern(HIER, e, jetzt, V, aus)
        try:
            mehr = weitere_ligen(q, jetzt, a.alles)
        except Exception as f:      # darf die Bundesliga nie aufhalten
            mehr = False; print("Hinweis: Weitere Ligen nicht aktualisiert:", type(f).__name__, f, file=sys.stderr)
        try:
            t = transfers.laden(HIER)
            if a.alles or transfers.faellig(jetzt, t):
                t = transfers.laufen(t, jetzt, q); transfers.speichern(HIER, t); mehr = True
                print(transfers.kurzmeldung(t))
        except Exception as f:
            print("Hinweis: Transfer-News nicht aktualisiert:", type(f).__name__, f, file=sys.stderr)
        try:
            mehr |= startelf(q, jetzt, aus, a.alles)
        except Exception as f:
            print("Hinweis: Startelf nicht aktualisiert:", type(f).__name__, f, file=sys.stderr)
        try:
            f = HIER / "zustand/bilanz.json"
            if e or mehr or a.bilanz or not f.exists() or bilanz.faellig(jetzt, json.loads(f.read_text(encoding="utf-8"))):
                bl, w = laden(HIER), weitere.laden(HIER); rest = live.restcredits({}, jetzt)
                b = bilanz.aktualisiere(HIER, bl, w, jetzt, lambda n: KURZ[n][0], weitere.kurz, q, ligen.credits_erlaubt(rest, offene_endwerte(bl.get("spielplan", []), jetzt))); mehr = True
                print(f"Trefferbilanz: {len(b['fertig'])} gewertet, {len(b['offen'])} offen")
        except Exception as f:
            print("Hinweis: Trefferbilanz nicht aktualisiert:", type(f).__name__, f, file=sys.stderr)
    except (DatenFehler, QuellenFehler) as f:
        print("ABGEBROCHEN, die letzte Version bleibt online:", f, file=sys.stderr); return 1
    print("nichts fällig" if not e else f"{len(e.punkte)} Vorhersagen berechnet, davon {sum(x['final'] for x in e.punkte)} Endwerte")
    if e:
        for n, s in e.zustand["quellen"].items():
            if s.get("fehler"): print("Hinweis:", s["fehler"])
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a") as f: f.write(f"geaendert={'true' if e or mehr else 'false'}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
