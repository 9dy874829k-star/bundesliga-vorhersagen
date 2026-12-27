"""Betrieb der weiteren Ligen nach demselben Prinzip: Markt ohne Marge, daneben das eigene Modell, wo es geprüfte Daten gibt.
Getrennt von der Bundesliga: eigener Zustand, eigene Dateien. Fällt eine Liga aus, laufen die anderen weiter."""
import copy, datetime as dt, json
from pathlib import Path
from zoneinfo import ZoneInfo
import numpy as np
from modell import f1, nfl
from modell.daten import BERLIN, DatenFehler
from modell.fussball import spiele_aus_fd
from modell.markt import marktwahrscheinlichkeit
from modell.masse import differenz_intervall
from modell.mischung import sicherheit
from modell.prognose import anzeige, prognose, schwankung
from modell.tormodell import Parameter, ausgang
from .ablage import _schreibe
from .ablauf import _iso, _r, saison, teamwerte
from . import ufc
from .ligen import LIGEN, credits_erlaubt, quoten_noetig
from .planung import zeit
from .quellen import BOERSEN, FRISCH, QuellenFehler, _zeit
from .ursache import mit_grund, neue_formen, schlagzeilen
from .teams import daten_name, kurz
from .texte import de

HIER = Path(__file__).parent.parent
OSTKUESTE = ZoneInfo("America/New_York")
TAGE = dt.timedelta(days=21)
LAEUFT = dt.timedelta(hours=12)
EIGENES_MODELL = {k for k, l in LIGEN.items() if l.get("fd")} | {"nfl"}


def werte():
    return json.loads((HIER / "ergebnisse/werte.json").read_text()), json.loads((HIER / "ergebnisse/weitere.json").read_text())


# ---------- Quoten und Termine ----------

def lies_termine(liga, roh, jetzt):
    t = [{"id": f"{liga}-{e['id'][:12]}", "anstoss": _iso(_zeit(e["commence_time"])), "heim": e["home_team"], "gast": e["away_team"]}
         for e in roh if jetzt < _zeit(e["commence_time"]) <= jetzt + TAGE]
    return sorted(t, key=lambda x: (x["anstoss"], x["id"]))


def _ufc_termine(z, quellen, jetzt, fehler):
    """Kampfkarten von Wikipedia, Termine der Quotenquelle. Fällt eine der beiden aus, gilt ihr letzter Stand weiter."""
    events, odds = z.get("events") or [], None
    try:
        events = quellen.ufc_events()
    except QuellenFehler as f:
        fehler.append(str(f))
    try:
        odds = quellen.termine("ufc")
    except QuellenFehler as f:
        fehler.append(str(f))
    z["events"], z["termine"] = ufc.bauen(events, odds, [t for t in z["termine"] if "quote" in t], z["paare"], jetzt)
    for t in z["termine"]: t["anstoss"] = _iso(zeit(t["anstoss"]))


def lies_quoten(liga, roh, jetzt):
    aus, remis = {}, LIGEN[liga]["remis"]
    for e in roh:
        namen = (e["home_team"], "Draw", e["away_team"]) if remis else (e["home_team"], e["away_team"])
        liste, staende = [], []
        for b in e["bookmakers"]:
            for m in b["markets"]:
                stand = _zeit(m.get("last_update") or b["last_update"])
                if b["key"] in BOERSEN or m["key"] != "h2h" or jetzt - stand > FRISCH:
                    continue
                preis = {o["name"]: float(o["price"]) for o in m["outcomes"]}
                q = tuple(preis.get(n) for n in namen)
                if all(x and x > 1 for x in q) and len(preis) == len(namen):
                    liste.append(q); staende.append(stand)
        p = marktwahrscheinlichkeit(liste)
        if p is not None:
            aus[f"{liga}-{e['id'][:12]}"] = {"p": _r(p), "quote": [round(sum(q[k] for q in liste) / len(liste), 2) for k in range(len(namen))],
                                             "anbieter": len(liste), "stand": _iso(min(staende)), "quelle": "The Odds API"}
    return aus


# ---------- Eigene Modelle ----------

def _modell_fussball(liga, termine, quellen, jetzt):
    V, W = werte(); heute = jetzt.astimezone(BERLIN).date(); L = W[liga]["start"]
    sp = spiele_aus_fd(quellen.fussball(liga, saison(heute)))
    ergebnis = {(s.heim, s.gast, str(s.anstoss.astimezone(BERLIN).date())): (0 if s.tore_h > s.tore_a else 1 if s.tore_h == s.tore_a else 2, [s.tore_h, s.tore_a]) for s in sp}
    t = [x for x in termine if daten_name(liga, x["heim"]) and daten_name(liga, x["gast"])]; aus = {}
    if t:
        P = Parameter(V["halbwertszeit"], V["kappa"], V["kappa_heim"], V["rho"], L["mu0"], L["h0"]); tw = teamwerte(sp)
        a = (sp, [(daten_name(liga, x["heim"]), daten_name(liga, x["gast"])) for x in t], heute, P, V["gamma_ecken"], V["xg_anteil"])
        for x, (h, g), lam, sd in zip(t, a[1], prognose(*a), schwankung(*a, n=200)):
            hw, gw = tw.get(h), tw.get(g)
            aus[x["id"]] = {"p": _r(ausgang(*lam, V["rho"])[0]), "sd": round(min(float(sd), 99.), 2), "spiele": min(w["spiele"] if w else 0 for w in (hw, gw)), "lam": _r(lam, 2), "teams": [hw, gw]}
    return aus, ergebnis


def _modell_nfl(termine, quellen, jetzt):
    heute = jetzt.astimezone(OSTKUESTE).date(); zeilen = [z for z in quellen.nfl() if int(z["season"]) >= heute.year - 3]; sp = nfl.lies(zeilen)
    punkte = {(z["home_team"], z["away_team"], z["gameday"]): [int(float(z["home_score"])), int(float(z["away_score"]))] for z in zeilen if (z.get("home_score") or "NA") != "NA" and (z.get("away_score") or "NA") != "NA"}
    ergebnis = {k: (0 if s.abstand > 0 else 1, punkte.get(k)) for s in sp if s.abstand and (k := (s.heim, s.gast, str(s.tag)))}
    neutral = {(z["home_team"], z["away_team"], z["gameday"]) for z in zeilen if z["location"] == "Neutral"}
    t = [x for x in termine if daten_name("nfl", x["heim"]) and daten_name("nfl", x["gast"])]; aus = {}
    if t:
        a = [(daten_name("nfl", x["heim"]), daten_name("nfl", x["gast"])) for x in t]
        a = [(h, g, (h, g, str(zeit(x["anstoss"]).astimezone(OSTKUESTE).date())) in neutral) for (h, g), x in zip(a, t)]
        s = saison(heute); laufend = [x for x in sp if saison(x.tag) == s and x.tag < heute]
        def team(n):
            e = [x.abstand if x.heim == n else -x.abstand for x in laufend if n in (x.heim, x.gast)]
            return {"spiele": len(e), "bilanz": [sum(v > 0 for v in e), sum(v < 0 for v in e), sum(v == 0 for v in e)], "abstand": round(float(np.mean(e)), 1) if e else None,
                    "form": ["S" if v > 0 else "N" if v < 0 else "U" for v in e[-5:]]}
        for x, b, p, sd in zip(t, a, nfl.prognose(sp, a, heute, nfl.WERTE), nfl.schwankung(sp, a, heute, nfl.WERTE)):
            hw, gw = team(b[0]), team(b[1])
            aus[x["id"]] = {"p": _r([p, 1 - p]), "sd": round(float(sd), 2), "spiele": min(hw["spiele"], gw["spiele"]), "lam": None, "teams": [hw, gw]}
    return aus, ergebnis


def _f1(quellen, jetzt):
    """Letztes Rennen mit nachträglich berechneter Prognose aus damaligem Wissen; nächstes Rennen, sobald Kalender und Fahrerfeld vorliegen."""
    d = quellen.f1(); R = f1.lies(d["rennen"], d["ergebnisse"]); heute = jetzt.astimezone(BERLIN).date()
    fahrer = {x["id"]: x["name"] for x in d["fahrer"]}; team = {x["id"]: x["name"] for x in d["teams"]}; gp = {x["id"]: x["name"] for x in d["grands_prix"]}
    zeile = lambda f, p: {"fahrer": fahrer.get(f[0], f[0]), "team": team.get(f[1], f[1]), "p": round(float(p), 5)}

    def liste(frueher, feld):
        p = f1.prognose(frueher, feld, f1.WERTE); return [zeile(feld[i], p[i]) for i in np.argsort(-p, kind="stable")]
    meta = {int(r["id"]): r for r in d["rennen"]}; l = R[-1]; m = meta[l.id]
    aus = {"letztes": {"name": "Großer Preis: " + gp.get(m["grandPrixId"], m["grandPrixId"]), "tag": m["date"], "sieger": fahrer.get(l.fahrer[0][0], l.fahrer[0][0]), "fahrer": liste(R[:-1], [(x[0], x[1]) for x in l.fahrer])}, "naechstes": None}
    offen = sorted((r for r in d["rennen"] if int(r["id"]) > l.id and dt.date.fromisoformat(r["date"]) >= heute), key=lambda r: r["date"])
    if offen:
        r = offen[0]; jahr = r["year"]; start = dt.datetime.fromisoformat(f"{r['date']}T{r['time'] or '00:00'}+00:00")
        feld = [(x[0], x[1]) for x in l.fahrer] if str(l.tag.year) == jahr else sorted({(x["driverId"], x["constructorId"]) for x in d["fahrerfeld"] if x["year"] == jahr and x["testDriver"] != "true"})
        nah = (dt.date.fromisoformat(r["date"]) - heute).days <= 21
        aus["naechstes"] = {"name": "Großer Preis: " + gp.get(r["grandPrixId"], r["grandPrixId"]), "anstoss": _iso(start) if r["time"] else None, "tag": r["date"], "fahrer": liste(R, feld) if nah and len(feld) >= 10 else None}
    return aus


# ---------- Vorhersage je Termin ----------

def _punkt(liga, t, q, m, jetzt):
    p = q["p"] if q else m["p"]
    sd = m["sd"] if m and not q else 0.
    abstand = 100 * max(abs(a - b) for a, b in zip(m["p"], q["p"])) if m and q else None
    warum, gr = [], []
    if m:
        stufe = sicherheit(sd, m["spiele"], abstand, True)
        if m["spiele"] < 6: warum.append("Wenig Daten: Mindestens ein Team hat unter 6 Saisonspiele.")
        if not q: warum.append("Ohne Marktvergleich: Es liegen keine aktuellen Quoten von mindestens drei Anbietern vor.")
        if abstand is not None and abstand >= 5: warum.append(f"Eigenes Modell und Markt liegen bis zu {de(abstand, 0)} Punkte auseinander.")
        if not warum: warum.append("Eigenes Modell und Markt liegen nah beieinander.")
    else:
        stufe = "mittel" if q["anbieter"] >= 5 else "niedrig"
        warum.append("Nur Markt: Für diese Begegnung gibt es kein eigenes Modell zum Vergleich." + ("" if stufe == "mittel" else " Außerdem liegen Quoten von weniger als fünf Anbietern vor."))
    gr.append(f"Die Prozente sind der mittlere Wert (Median) aus den Quoten von {q['anbieter']} Anbietern, ohne deren Marge." if q else "Es liegen keine aktuellen Quoten vor. Die Prozente stammen nur aus dem eigenen Modell.")
    h, g = kurz(liga, t["heim"]), kurz(liga, t["gast"])
    if m and all(m["teams"]):
        a, b = m["teams"]
        if liga == "nfl":
            for n, w in ((h, a), (g, b)):
                if w["abstand"] is not None:
                    s, v, u = w["bilanz"]
                    gr.append(f"{n}: {s} Siege, {v} Niederlagen" + (f", {u} Unentschieden" if u else "") + f" in dieser Saison, im Schnitt {'+' if w['abstand'] > 0 else ''}{de(w['abstand'])} Punkte pro Spiel.")
        elif a["xg"] is not None and b["xg"] is not None:
            gr += [f"{h} erspielt {de(a['xg'])} xG pro Spiel, {g} {de(b['xg'])}.", f"{h} lässt {de(a['xg_gegen'])} xG pro Spiel zu, {g} {de(b['xg_gegen'])}."]
    if liga == "ufc": gr.append("Ein Unentschieden ist selten und in den Quoten nicht enthalten.")
    return {"id": t["id"], "zeit": _iso(jetzt), "anstoss": t["anstoss"], "p": p, "modell": m["p"] if m else None, "markt": q["p"] if q else None, "stufe": stufe, "stufe_gruende": warum,
            "gruende": gr, "lam": m["lam"] if m else None, "teams": m["teams"] if m else None, "quoten": {k: q[k] for k in ("quote", "anbieter", "stand", "quelle")} if q else None}


def _auswerten(liga, z, ergebnis, jetzt):
    paar = {k: (h, g) for k, (h, g) in z["paare"].items()}
    for k, p in list(z["letzter"].items()):
        t = zeit(p["anstoss"])
        if t > jetzt:
            continue
        h, g = (daten_name(liga, n) for n in paar.get(k, (None, None)))
        ort = t.astimezone(OSTKUESTE if liga == "nfl" else BERLIN).date()
        y, tore = ergebnis.get((h, g, str(ort)), (None, None))
        if y is not None and p["markt"]:
            z["auswertung"].append({"id": k, "tag": str(ort), "y": y, "p": p["p"], "modell": p["modell"], "markt": p["markt"], "tore": tore})
        if y is not None or jetzt - t > dt.timedelta(days=10):
            del z["letzter"][k]


def _eine_liga(liga, z, jetzt, quellen, rest, offen, meldungen=()):
    fehler = []
    try:
        if liga == "ufc":
            _ufc_termine(z, quellen, jetzt, fehler); roh = []
        else:
            roh = quellen.termine(liga); neue = lies_termine(liga, roh, jetzt); kennt = {t["id"] for t in neue}
            # Begonnene Spiele bleiben für den Live-Bereich stehen, ihre Vorhersage ändert sich nicht mehr.
            z["termine"] = [t for t in z["termine"] if t["id"] not in kennt and t["id"] in z["letzter"] and dt.timedelta(0) <= jetzt - zeit(t["anstoss"]) < LAEUFT] + neue
        z["spaeter"] = min((_iso(t) for e in roh if (t := _zeit(e["commence_time"])) > jetzt + TAGE), default=None)
    except QuellenFehler as f:
        fehler.append(str(f)); z["termine"] = [t for t in z["termine"] if zeit(t["anstoss"]) > jetzt - LAEUFT]
    z["paare"] |= {t["id"]: [t["heim"], t["gast"]] for t in z["termine"]}
    modell, kommend = {}, [t for t in z["termine"] if zeit(t["anstoss"]) > jetzt]
    if liga in EIGENES_MODELL:
        try:
            modell, ergebnis = _modell_nfl(kommend, quellen, jetzt) if liga == "nfl" else _modell_fussball(liga, kommend, quellen, jetzt)
            z["statistik"] = _iso(jetzt); _auswerten(liga, z, ergebnis, jetzt)
        except (QuellenFehler, DatenFehler, KeyError, ValueError) as f:
            fehler.append(str(f) if isinstance(f, QuellenFehler) else f"Statistik: unerwartetes Format ({type(f).__name__})")
    q = {}
    gelistet = [t for t in kommend if liga != "ufc" or t["quote"]]
    # Neu gelistete UFC-Kämpfe gleich abfragen, sonst stünden sie bis zu drei Tage ohne Werte da.
    neue = liga == "ufc" and {t["id"] for t in gelistet} - set(z.get("abgefragt", []))
    if quoten_noetig(liga, gelistet, None if neue else z["abruf"], jetzt):
        if not credits_erlaubt(rest, offen):
            fehler.append("Quotenabruf ausgelassen, um das Monatskontingent für die Bundesliga zu schonen")
        else:
            try:
                roh, neu = quellen.quoten_roh(liga); q = lies_quoten(liga, roh, jetzt); z["abruf"] = _iso(jetzt)
                if liga == "ufc": q = ufc.quoten_zuordnen(kommend, q); z["abgefragt"] = [t["id"] for t in gelistet]
                if neu is not None:
                    rest = neu; z["credits"] = {"rest": neu, "stand": jetzt.astimezone(dt.timezone.utc).isoformat(timespec="minutes")}
            except QuellenFehler as f:
                fehler.append(str(f))
    punkte = []
    for t in kommend:
        w, m, alt = q.get(t["id"]), modell.get(t["id"]), z["letzter"].get(t["id"])
        # Ohne neue Quoten bleibt ein früherer Marktwert stehen, mit seinem alten Zeitstempel.
        if (w or m) and not (alt and alt["markt"] and not w):
            p = _punkt(liga, t, w, m, jetzt); namen = (kurz(liga, t["heim"]), kurz(liga, t["gast"]))
            if alt:
                a = {"ereignisse": neue_formen(alt["teams"], p["teams"], namen), "meldungen": schlagzeilen(meldungen, namen, alt["zeit"], p["zeit"])[:1] if LIGEN[liga]["remis"] else []}
                if any(a.values()): p["anlass"] = a
            punkte.append(p); z["letzter"][t["id"]] = p
    z["paare"] = {k: v for k, v in z["paare"].items() if k in z["letzter"] or k in {t["id"] for t in z["termine"]}}
    if liga not in EIGENES_MODELL:
        z["letzter"] = {k: p for k, p in z["letzter"].items() if zeit(p["anstoss"]) > jetzt - dt.timedelta(days=1)}
    z["fehler"] = "; ".join(dict.fromkeys(fehler)) or None
    return punkte, rest


def laufen(zustand, jetzt, quellen, ligen, rest, offen, meldungen=()):
    """rest = verbleibende Credits, offen = für Bundesliga-Endwerte reservierte Abrufe."""
    alles, neu = copy.deepcopy(zustand), []
    for liga in ligen:
        z = alles.setdefault(liga, {})
        for k, leer in (("letzte", None), ("abruf", None), ("termine", []), ("letzter", {}), ("paare", {}), ("auswertung", []), ("fehler", None), ("statistik", None)):
            z.setdefault(k, leer)
        if liga == "f1":
            try:
                if not z.get("f1") or z["fehler"] or jetzt - zeit(z["abruf"]) >= dt.timedelta(days=2, hours=20):
                    z["f1"] = _f1(quellen, jetzt); z["abruf"] = _iso(jetzt); z["fehler"] = None
            except (QuellenFehler, KeyError, ValueError, IndexError) as f:
                z["fehler"] = str(f) if isinstance(f, QuellenFehler) else f"f1db: unerwartetes Format ({type(f).__name__})"
        else:
            p, rest = _eine_liga(liga, z, jetzt, quellen, rest, offen, meldungen); neu += p
        z["letzte"] = _iso(jetzt)
    return alles, neu


# ---------- Speichern ----------

def laden(wurzel):
    f = Path(wurzel) / "zustand/weitere.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}


def _live(z):
    a = z["auswertung"]
    if len(a) < 50:
        return {"spiele": len(a)}
    l = lambda n: np.array([-np.log(max(x[n][x["y"]], 1e-9)) for x in a if x["modell"]])
    return {"spiele": len(a), "p": round(float(l("p").mean()), 4), "modell": round(float(l("modell").mean()), 4), "markt": round(float(l("markt").mean()), 4),
            "modell_minus_markt": [round(v, 4) for v in differenz_intervall(l("modell") - l("markt"), [x["tag"] for x in a if x["modell"]])]}


def _prozente(p, tag, bezug, liga=None):
    tage = (tag - bezug).days
    return anzeige(np.array(p), min(tage, TAGE.days) if liga == "ufc" else tage)      # nur bei UFC auch weiter entfernte Termine


def _events(z):
    t = {x["id"]: x for x in z.get("termine", [])}
    return [{**{k: e[k] for k in ("name", "datum", "ort", "karte")}, "kaempfe": [{"id": k["id"], "heim": k["a"], "gast": k["b"], "gewicht": k["gewicht"], "titel": k["titel"], "haupt": k["haupt"],
                                                                                  "beginn": t[k["id"]]["anstoss"] if t[k["id"]]["uhrzeit"] else None} for k in e["kaempfe"]]} for e in z.get("events", [])]


def speichern(wurzel, alles, neu, jetzt):
    wurzel = Path(wurzel); daten = wurzel / "site/daten/ligen"; heute = jetzt.astimezone(BERLIN).date()
    for p in neu:
        f = wurzel / "archiv/weitere" / p["id"].split("-")[0] / f"{p['id']}.jsonl"; f.parent.mkdir(parents=True, exist_ok=True)
        with open(f, "a", encoding="utf-8") as d:      # nur anhängen, nie ändern
            d.write(json.dumps({k: p[k] for k in ("id", "zeit", "anstoss", "p", "modell", "markt", "stufe", "anlass") if k in p}, ensure_ascii=False) + "\n")
    test = werte()[1]
    for liga, l in LIGEN.items():
        z = alles.get(liga, {}); kopf = {"liga": liga, "name": l["name"], "stand": z.get("letzte"), "fehler": z.get("fehler"), "test": test.get(liga, {}).get("test")}
        if liga == "f1":
            r = z.get("f1") or {"naechstes": None, "letztes": None}
            _schreibe(daten / "f1.json", {**kopf, "datenstand": z.get("abruf"), **r}); continue
        spiele = []
        for t in z.get("termine", []):
            p = z["letzter"].get(t["id"]); tag = zeit(t["anstoss"]).date()
            if not p:
                continue
            bezug = zeit(p["zeit"]).date(); a = _prozente(p["p"], tag, bezug, liga)
            if not a:
                continue
            spiele.append({"id": t["id"], "liga": liga, "anstoss": t["anstoss"], **{s: {"name": t[s], "kurz": kurz(liga, t[s])} for s in ("heim", "gast")},
                           "vorhersage": {**a, "berechnet": p["zeit"], "final": False, "minuten_vor_anpfiff": None}, "sicherheit": {"stufe": p["stufe"], "gruende": p["stufe_gruende"]}, "gruende": p["gruende"],
                           "modell": _prozente(p["modell"], tag, bezug, liga)["prozent"] if p["modell"] else None,
                           "markt": {"prozent": _prozente(p["markt"], tag, bezug, liga)["prozent"], **p["quoten"]} if p["markt"] else None, "erwartete_tore": p["lam"], "teams": p["teams"]})
            v = [json.loads(x) for x in (wurzel / "archiv/weitere" / liga / f"{t['id']}.jsonl").read_text(encoding="utf-8").splitlines()]
            _schreibe(daten / liga / f"{t['id']}.json", {"id": t["id"], "punkte": [{"zeit": x["zeit"], **b, "final": False, "grund": x["grund"]} for x in mit_grund(v, (kurz(liga, t["heim"]), kurz(liga, t["gast"]))) if (b := _prozente(x["p"], zeit(x["anstoss"]).date(), zeit(x["zeit"]).date(), liga))]})
        behalten = {f"{s['id']}.json" for s in spiele}
        for f in (daten / liga).glob("*.json"):
            if f.name not in behalten: f.unlink()
        ohne = sum(1 for t in z.get("termine", []) if t["id"] not in z["letzter"] and zeit(t["anstoss"]) > jetzt)
        _schreibe(daten / f"{liga}.json", {**kopf, "quoten": z.get("abruf"), "statistik": z.get("statistik"), "ohne_werte": ohne, "spaeter": z.get("spaeter"), "live": _live(z) if z else None, "spiele": spiele,
                                           **({"events": _events(z)} if liga == "ufc" else {})})
    _schreibe(wurzel / "zustand/weitere.json", alles, indent=0)
