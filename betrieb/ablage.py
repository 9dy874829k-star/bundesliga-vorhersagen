"""Schreibt Zustand, Archiv und die öffentlichen JSON-Dateien der Website."""
import datetime as dt, json, os
from pathlib import Path
import numpy as np
from modell.daten import BERLIN
from modell.masse import differenz_intervall, logloss
from modell.prognose import anzeige
from .ablauf import saison
from .namen import KURZ
from .planung import zeit
from .texte import gruende
from .ursache import meldungen_fussball, mit_grund, neue_ergebnisse, schlagzeilen

QUELLEN = {"openligadb": "Spielplan und Ergebnisse (OpenLigaDB)", "football_data": "Statistiken (Football-Data.co.uk)",
           "quoten": "Quoten (The Odds API)", "ersatz": "Ersatzquoten (Football-Data.co.uk)"}
NACHLAUF = dt.timedelta(hours=2, minutes=30)


def laden(wurzel):
    f = Path(wurzel) / "zustand/zustand.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}


def _schreibe(datei, inhalt, **k):
    datei.parent.mkdir(parents=True, exist_ok=True)
    neu = datei.with_suffix(".neu")
    neu.write_text(json.dumps(inhalt, ensure_ascii=False, **k), encoding="utf-8")
    os.replace(neu, datei)


def _archiv(wurzel, p):
    return wurzel / "archiv" / f"{(j := saison(zeit(p['anstoss']).date()))}-{(j + 1) % 100:02d}" / f"{p['id']}.jsonl"


def _tage(p):
    return (zeit(p["anstoss"]).date() - zeit(p["zeit"]).date()).days


def _team(name):
    return {"name": name, "kurz": KURZ[name][0], "kuerzel": KURZ[name][1]}


def _spiel(s, p, z, V, ausfaelle, heute):
    tage, q = _tage(p), z["markt"].get(str(s["id"])) if p["markt"] else None
    werte = z["teams"].get(s["liga"], {}); h, g = werte.get(s["heim"]), werte.get(s["gast"])
    tag = zeit(s["anstoss"]).date()

    def ruhe(t):
        v = [zeit(x["anstoss"]).date() for x in z["spielplan"] if t in (x["heim"], x["gast"]) and zeit(x["anstoss"]) < zeit(s["anstoss"])]
        return (tag - max(v)).days if v else None
    a = [x for x in ausfaelle if x["team"] in (s["heim"], s["gast"]) and x.get("quelle") and 0 <= (heute - dt.date.fromisoformat(x["datum"])).days <= 7
         and not (x.get("rueckkehr") and dt.date.fromisoformat(x["rueckkehr"]) <= tag)]
    final = p["final"] and p["anstoss"] == s["anstoss"]
    return {"id": s["id"], "liga": s["liga"], "spieltag": s["spieltag"], "anstoss": s["anstoss"], "heim": _team(s["heim"]), "gast": _team(s["gast"]),
            "vorhersage": {**anzeige(np.array(p["p"]), tage), "berechnet": p["zeit"], "final": final,
                           "minuten_vor_anpfiff": round((zeit(s["anstoss"]) - zeit(p["zeit"])).total_seconds() / 60) if final else None},
            "sicherheit": {"stufe": p["stufe"], "gruende": p["stufe_gruende"]},
            "gruende": gruende(KURZ[s["heim"]][0], KURZ[s["gast"]][0], h, g, p, q, V, s["liga"]),
            "modell": anzeige(np.array(p["modell"]), tage)["prozent"] if p["modell"] else None,
            "markt": {"prozent": anzeige(np.array(p["markt"]), tage)["prozent"], **({k: q[k] for k in ("quote", "anbieter", "stand", "quelle")} if q else {})} if p["markt"] else None,
            "erwartete_tore": p["lam"], "teams": [h, g], "ruhetage": [ruhe(s["heim"]), ruhe(s["gast"])],
            "ausfaelle": [{k: x.get(k) for k in ("spieler", "team", "grund", "quelle", "datum", "rueckkehr")} for x in a]}


def _live(z, V):
    """Trefferqualität im Betrieb, nur zusammengefasst."""
    a = [x for x in z["auswertung"] if x["markt"]]
    aus = {"spiele": len(z["auswertung"]), "mit_markt": len(a)}
    if len(a) >= 50:
        y = np.array([x["y"] for x in a]); l = {n: logloss(np.array([x[n] or x["markt"] for x in a]), y) for n in ("p", "modell", "markt")}
        l["ligahaeufigkeit"] = logloss(np.array([V["liga"][x["liga"]]["haeufigkeit"] for x in a]), y)
        aus |= {n: round(float(v.mean()), 4) for n, v in l.items()}
        aus["minus_markt"] = [round(v, 4) for v in differenz_intervall(l["p"] - l["markt"], [x["liga"] + x["tag"] for x in a])]
    m = [x["minuten"] for x in z["auswertung"]]
    return aus | {"endwerte": {"spiele": len(m), "rechtzeitig": sum(x is not None for x in m),
                               "minuten_im_mittel": round(float(np.mean([x for x in m if x is not None])), 0) if any(x is not None for x in m) else None}}


def _anlass(f, p, z, ausfaelle, meldungen):
    """Was seit der vorigen Berechnung geschehen ist. Wird mitgespeichert, weil es später nicht mehr feststellbar wäre."""
    s = next((s for s in z["spielplan"] if s["id"] == p["id"]), None)
    if not s or not f.exists():
        return None
    von = json.loads(f.read_text(encoding="utf-8").splitlines()[-1])["zeit"]; v = (s["heim"], s["gast"]); kurz = lambda n: KURZ[n][0]
    fehlt = [f"{x['spieler']} ({kurz(x['team'])}) fällt aus: {x['grund']}" for x in ausfaelle if x["team"] in v and von[:10] < x["datum"] <= p["zeit"][:10]]
    a = {"ereignisse": neue_ergebnisse(z["spielplan"], v, von, p["zeit"], kurz) + fehlt, "meldungen": schlagzeilen(meldungen, [kurz(n) for n in v], von, p["zeit"])[:1]}
    return a if any(a.values()) else None


def speichern(wurzel, e, jetzt, V, ausfaelle):
    wurzel, z = Path(wurzel), e.zustand; meldungen = meldungen_fussball(wurzel)
    for p in e.punkte:
        f = _archiv(wurzel, p); f.parent.mkdir(parents=True, exist_ok=True)
        if a := _anlass(f, p, z, ausfaelle, meldungen): p = p | {"anlass": a}
        with open(f, "a", encoding="utf-8") as d:      # nur anhängen, nie ändern
            d.write(json.dumps(p, ensure_ascii=False) + "\n")
    heute, spiele = jetzt.astimezone(BERLIN).date(), []
    for s in z["spielplan"]:
        p = z["letzter"].get(str(s["id"])); t = zeit(s["anstoss"])
        if p and not s["beendet"] and t + NACHLAUF > jetzt and (t.date() - heute).days <= 21 and _tage(p) <= 21:
            spiele.append(_spiel(s, p, z, V, ausfaelle, heute))
    daten = wurzel / "site/daten"
    for x in spiele:
        punkte = [json.loads(r) for r in _archiv(wurzel, z["letzter"][str(x["id"])]).read_text(encoding="utf-8").splitlines()]
        _schreibe(daten / "verlauf" / f"{x['id']}.json", {"id": x["id"], "punkte": [
            {"zeit": p["zeit"], **a, "final": p["final"] and p["anstoss"] == x["anstoss"], "grund": p["grund"]} for p in mit_grund(punkte, (x["heim"]["kurz"], x["gast"]["kurz"])) if (a := anzeige(np.array(p["p"]), _tage(p)))]})
    behalten = {f"{x['id']}.json" for x in spiele}
    for f in (daten / "verlauf").glob("*.json"):
        if f.name not in behalten:
            f.unlink()
    stand = jetzt.astimezone(BERLIN).isoformat(timespec="minutes")
    _schreibe(daten / "spiele.json", {"stand": stand, "spiele": spiele})
    _schreibe(daten / "info.json", {"stand": stand, "quellen": [{"name": n, **{k: z["quellen"][s].get(k) for k in ("stand", "fehler")}} for s, n in QUELLEN.items()],
                                    "meldungen": z["meldungen"], "live": _live(z, V), "rueckblick": V.get("rueckblick"),
                                    "werte": {k: V[k] for k in ("version", "modellgewicht", "xg_anteil", "halbwertszeit")}})
    _schreibe(wurzel / "zustand/zustand.json", z, indent=0)
