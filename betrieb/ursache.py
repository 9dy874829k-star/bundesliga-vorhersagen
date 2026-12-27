"""Warum hat sich eine Vorhersage geändert? Nennt nur, was sich in den eigenen Daten nachweisen lässt."""
import datetime as dt, re

MERKLICH = .003         # ab 0,3 Prozentpunkten gilt ein Wert als geändert
SPIELDAUER = dt.timedelta(hours=1, minutes=45)
_zeit = dt.datetime.fromisoformat


def _anders(a, b):
    return bool(a and b) and max(abs(x - y) for x, y in zip(a, b)) >= MERKLICH


def _richtung(a, b, namen):
    d = [y - x for x, y in zip(a, b)]; i = d.index(max(d))
    if len(d) == 3 and i == 1:
        return "Wettanbieter rechnen eher mit einem Unentschieden"
    return f"Wettanbieter trauen {namen[0 if i == 0 else 1]} mehr zu"


def ursache(alt, neu, namen, ereignisse=(), meldungen=()):
    if alt is None:
        return {"titel": "Erste Berechnung", "text": ["Grundlage sind die Quoten der Wettanbieter." if neu["markt"] else "Die Prozente stammen nur aus dem eigenen Modell, Quoten gab es noch nicht."]}
    if neu["markt"] and not alt["markt"]:
        return {"titel": "Erstmals Quoten der Wettanbieter", "text": ["Davor stammten die Prozente nur aus dem eigenen Modell.", *(f"{e}." for e in ereignisse)]}
    if alt["markt"] and not neu["markt"]:
        return {"titel": "Keine aktuellen Quoten mehr", "text": ["Die Prozente stammen jetzt nur aus dem eigenen Modell.", *(f"{e}." for e in ereignisse)]}
    if not _anders(alt["p"], neu["p"]):
        if ereignisse:
            return {"titel": "Nichts Neues mit Wirkung", "text": [f"{'. '.join(ereignisse)}. An den Prozenten hat das kaum etwas geändert."]}
        return {"titel": "Nichts Neues", "text": ["Quoten und Daten sind praktisch gleich geblieben."]}
    zusatz = [f"Zur selben Zeit gemeldet: „{m}“. Ob das der Grund war, ist offen." for m in meldungen[:1]]
    if not neu["markt"]:
        return {"titel": ereignisse[0], "text": [*(f"{e}." for e in ereignisse[1:]), "Das eigene Modell rechnet mit den neuen Spieldaten."]} if ereignisse else \
            {"titel": "Neue Spieldaten im eigenen Modell", "text": ["Quoten der Wettanbieter liegen nicht vor."]}
    r = _richtung(alt["markt"], neu["markt"], namen)
    if ereignisse:
        return {"titel": ereignisse[0], "text": [*(f"{e}." for e in ereignisse[1:]), f"Seitdem gilt: {r}.", *zusatz]}
    return {"titel": r, "text": ["Die Quoten haben sich bewegt. In unseren Daten steht dazu kein Ereignis.", *zusatz]}


def neue_ergebnisse(plan, vereine, von, bis, kurz):
    """Spiele der beiden Vereine, die zwischen zwei Berechnungen zu Ende gingen."""
    aus = []
    for v in vereine:
        for s in sorted(plan, key=lambda s: s["anstoss"]):
            if v in (s["heim"], s["gast"]) and s["beendet"] and s["ergebnis"] and _zeit(von) < _zeit(s["anstoss"]) + SPIELDAUER <= _zeit(bis):
                a, b = s["ergebnis"] if s["heim"] == v else s["ergebnis"][::-1]; g = s["gast"] if s["heim"] == v else s["heim"]
                t = f"{kurz(v)} hat {a}:{b} gegen {kurz(g)} {'gewonnen' if a > b else 'verloren' if a < b else 'gespielt'}"
                if g not in vereine or v == vereine[0]: aus.append(t)
    return aus


def neue_formen(alt, neu, namen):
    """Wie neue_ergebnisse, wenn nur die Bilanz der Teams vorliegt."""
    wort = {"S": "gewonnen", "N": "verloren", "U": "unentschieden gespielt"}
    if not alt or not neu:
        return []
    return [f"{n} hat das letzte Spiel {wort[b['form'][-1]]}" for n, a, b in zip(namen, alt, neu) if a and b and b["spiele"] > a["spiele"] and b.get("form")]


def schlagzeilen(meldungen, namen, von, bis):
    return [m["titel"] for m in meldungen if m.get("zeit") and _zeit(von) < _zeit(m["zeit"]) <= _zeit(bis) and any(re.search(rf"\b{re.escape(n)}\b", m["titel"]) for n in namen)]


def meldungen_fussball(wurzel):
    import json
    from pathlib import Path
    f = Path(wurzel) / "site/daten/transfers.json"
    s = json.loads(f.read_text(encoding="utf-8")).get("sport", {}).get("fussball", {}) if f.exists() else {}
    return s.get("geruechte", [])


def mit_grund(punkte, namen):
    """Ergänzt jeden Verlaufspunkt um seinen Grund. „anlass“ wurde beim Berechnen festgehalten."""
    return [{**p, "grund": ursache(a, p, namen, **p.get("anlass") or {})} for a, p in zip([None, *punkte], punkte)]
