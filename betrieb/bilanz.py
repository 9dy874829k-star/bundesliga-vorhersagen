"""Trefferbilanz der wahrscheinlichsten Ereignisse: die Liste des Payout-Rechners ab 70 %. Ohne Zusatzpakete.
Es zählt der letzte Stand vor Beginn. Er wird danach nie mehr geändert, und jedes Ereignis zählt genau einmal."""
import copy, datetime as dt, json
from zoneinfo import ZoneInfo

BERLIN = ZoneInfo("Europe/Berlin")
AB, NOETIG = .70, 30
STUFEN = ((70, 80), (80, 90), (90, 101))
zeit = dt.datetime.fromisoformat


def erfasse(z, kandidaten, jetzt):
    z = copy.deepcopy(z)
    for k, leer in (("seit", jetzt.astimezone(BERLIN).date().isoformat()), ("offen", {}), ("fertig", []), ("ohne", [])): z.setdefault(k, leer)
    erledigt = {x["id"] for x in z["fertig"]} | set(z["ohne"])
    for k in kandidaten:
        i, begonnen = str(k["id"]), zeit(k["anstoss"]) <= jetzt
        if i in erledigt or zeit(k["zeit"]) >= zeit(k["anstoss"]) or begonnen and i in z["offen"]:
            continue
        p = max(k["p"]); tipp = k["p"].index(p)
        if k["stufe"] == "hoch" and k["markt"] and p >= AB and not (len(k["p"]) == 3 and tipp == 1):
            z["offen"][i] = {"id": i, **{n: k[n] for n in ("liga", "heim", "gast", "anstoss", "zeit")}, "tipp": tipp, "p": p}
        else:
            z["offen"].pop(i, None)
    return z


def auswerten(z, ergebnisse, jetzt):
    """ergebnisse: Kennung -> (Index des Ausgangs, Endstand oder None)"""
    z = copy.deepcopy(z)
    for i, x in list(z["offen"].items()):
        if i in ergebnisse:
            y, stand = ergebnisse[i]; z["fertig"].append({**x, "y": y, "richtig": y == x["tipp"], "stand": stand}); del z["offen"][i]
        elif jetzt - zeit(x["anstoss"]) > dt.timedelta(days=14):
            z["ohne"].append(i); del z["offen"][i]
    return z


def _spanne(r, n, z=1.96):
    """Wilson-Intervall in Prozent."""
    p = r / n; m = (p + z * z / 2 / n) / (1 + z * z / n); b = z * (p * (1 - p) / n + z * z / 4 / n / n) ** .5 / (1 + z * z / n)
    return [round(100 * (m - b)), round(100 * (m + b))]


def fuer_seite(z, jetzt):
    f = sorted(z["fertig"], key=lambda x: (zeit(x["anstoss"]), x["id"]), reverse=True); n, r = len(f), sum(x["richtig"] for x in f)
    genug = n >= NOETIG; zaehle = lambda l: {"gewertet": len(l), "richtig": sum(x["richtig"] for x in l)}
    return {"stand": jetzt.astimezone(BERLIN).isoformat(timespec="minutes"), "seit": z["seit"], "ab": round(100 * AB), "noetig": NOETIG, "gewertet": n, "richtig": r, "falsch": n - r, "ohne": len(z["ohne"]),
            "quote": round(100 * r / n) if genug else None, "erwartet": round(100 * sum(x["p"] for x in f) / n) if genug else None, "spanne": _spanne(r, n) if genug else None,
            "stufen": [{"von": a, "bis": min(b, 100), **zaehle([x for x in f if a <= round(100 * x["p"], 1) < b])} for a, b in STUFEN] if genug else None,
            "ligen": [{"liga": l, **zaehle([x for x in f if x["liga"] == l])} for l in sorted({x["liga"] for x in f})] if genug else None,
            "letzte": [_zeile(x) | {"richtig": x["richtig"], "ergebnis": x["stand"]} for x in f[:50]], "offen": [_zeile(x) for x in sorted(z["offen"].values(), key=lambda x: (zeit(x["anstoss"]), x["id"]))]}


def _zeile(x):
    return {**{k: x[k] for k in ("id", "liga", "heim", "gast", "anstoss", "tipp")}, "prozent": round(100 * x["p"], 1)}


def aktualisiere(wurzel, bundesliga, weitere, jetzt, kurz_bl, kurz):
    """Liest die letzten Vorhersagen und geprüften Ergebnisse aus den beiden Zuständen."""
    f = wurzel / "zustand/bilanz.json"; z = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
    plan = {str(s["id"]): s for s in bundesliga.get("spielplan", [])}; kand, erg = [], {}
    for i, p in bundesliga.get("letzter", {}).items():
        if (s := plan.get(i)) and p["anstoss"] == s["anstoss"]: kand.append({**p, "id": i, "liga": s["liga"], "heim": kurz_bl(s["heim"]), "gast": kurz_bl(s["gast"])})
    for a in bundesliga.get("auswertung", []): erg[str(a["id"])] = (a["y"], plan.get(str(a["id"]), {}).get("ergebnis"))
    for l, w in weitere.items():
        for i, p in w.get("letzter", {}).items():
            if i in w["paare"]: h, g = w["paare"][i]; kand.append({**p, "id": i, "liga": l, "heim": kurz(l, h), "gast": kurz(l, g)})
        for a in w.get("auswertung", []): erg[a["id"]] = (a["y"], a.get("tore"))
    z = auswerten(erfasse(z, kand, jetzt), erg, jetzt)
    f.write_text(json.dumps(z, ensure_ascii=False, indent=0) + "\n", encoding="utf-8")
    (wurzel / "site/daten/bilanz.json").write_text(json.dumps(fuer_seite(z, jetzt), ensure_ascii=False) + "\n", encoding="utf-8")
    return z
