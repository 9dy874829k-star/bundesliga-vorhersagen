"""Ein Lauf: Quellen abrufen, prüfen, rechnen. Ändert den übergebenen Zustand nicht und schreibt nichts."""
import copy, datetime as dt
from dataclasses import dataclass
import numpy as np
from modell.daten import BERLIN, LIGEN, abgleichen
from modell.mischung import mischen, sicherheit
from modell.prognose import prognose, schwankung
from modell.tormodell import Parameter, ausfall_faktoren, ausgang
from .planung import auftrag, endwerte, offene_endwerte, quoten_erlaubt, zeit
from .quellen import FRISCH, QuellenFehler, lies_spielplan
from .texte import de

LUECKE = dt.timedelta(days=5)


@dataclass
class Ergebnis:
    zustand: dict
    punkte: list


def saison(tag):
    return tag.year if tag.month >= 7 else tag.year - 1


def _r(x, n=5):
    return [round(float(v), n) for v in x]


def _iso(t):
    return t.astimezone(BERLIN).isoformat(timespec="minutes")


def teamwerte(spiele):
    """Eigene Durchschnittswerte je Team."""
    aus = {}
    for t in {t for s in spiele for t in (s.heim, s.gast)}:
        e = [(s, s.heim == t) for s in spiele if t in (s.heim, s.gast)]
        tore = lambda l, h=None: [(s.tore_h, s.tore_a) if x else (s.tore_a, s.tore_h) for s, x in l if h is None or x == h]
        mittel = lambda v: round(float(np.mean(v)), 2) if len(v) else None
        xg = [(s.xg_h, s.xg_a) if x else (s.xg_a, s.xg_h) for s, x in e if s.xg_h is not None and s.xg_a is not None]
        ecken = [(a - b) * (1 if x else -1) for s, x in e for a, b in [s.statistik["ecken"]] if a is not None and b is not None]
        alle, heim, ausw = tore(e), tore(e, True), tore(e, False)
        aus[t] = {"spiele": len(e), "tore": mittel([a for a, _ in alle]), "gegentore": mittel([b for _, b in alle]),
                  "tore_heim": mittel([a for a, _ in heim]), "gegentore_heim": mittel([b for _, b in heim]),
                  "tore_ausw": mittel([a for a, _ in ausw]), "gegentore_ausw": mittel([b for _, b in ausw]),
                  "xg": mittel([a for a, _ in xg]), "xg_gegen": mittel([b for _, b in xg]), "ecken": mittel(ecken),
                  "form": ["S" if a > b else "U" if a == b else "N" for a, b in alle[-5:]]}
    return aus


def _modell(z, jetzt, quellen, ol, V):
    """Schätzt die Teamstärken neu und legt je Spiel nur das Ergebnis ab."""
    heute = jetzt.astimezone(BERLIN).date()
    neu, teams, meldungen, geprueft = {}, {}, [], {}
    for liga in LIGEN:
        plan = [s for s in z["spielplan"] if s["liga"] == liga]
        if liga not in ol:
            raise QuellenFehler("Ergebnisprüfung ohne OpenLigaDB nicht möglich")
        spiele, m = abgleichen(quellen.football_data(liga, saison(heute)), ol[liga])
        # Frisch beendete Spiele fehlen bei Football-Data noch und sind kein Befund.
        jung = {f"{s['heim']} - {s['gast']}" for s in plan if jetzt - zeit(s["anstoss"]) < LUECKE}
        meldungen += [x for x in m if x.split(":")[0] not in jung or "nur in" not in x]
        teams[liga] = teamwerte(spiele)
        nummer = {(s["heim"], s["gast"]): s["id"] for s in plan}
        geprueft |= {nummer[s.heim, s.gast]: s for s in spiele if (s.heim, s.gast) in nummer}
        kommend = [s for s in plan if not s["beendet"] and zeit(s["anstoss"]) > jetzt and (zeit(s["anstoss"]).date() - heute).days <= 23]
        if not kommend:
            continue
        L = V["liga"][liga]; P = Parameter(V["halbwertszeit"], V["kappa"], V["kappa_heim"], V["rho"], L["mu0"], L["h0"])
        a = (spiele, [(s["heim"], s["gast"]) for s in kommend], heute, P, V["gamma_ecken"], V["xg_anteil"])
        for s, lam, sd in zip(kommend, prognose(*a), schwankung(*a)):
            fehlt = [f"{s2['heim']} - {s2['gast']}" for s2 in plan if s2["beendet"] and s2["id"] not in geprueft and {s2["heim"], s2["gast"]} & {s["heim"], s["gast"]}
                     and jetzt - zeit(s2["anstoss"]) > LUECKE]
            neu[str(s["id"])] = {"lam": _r(lam, 4), "schwankung": round(min(float(sd), 99.), 2),
                                 "spiele": min(teams[liga].get(t, {"spiele": 0})["spiele"] for t in (s["heim"], s["gast"])), "fehlt": fehlt}
    z["modell"], z["teams"], z["meldungen"] = neu, teams, meldungen
    return geprueft


def _auswerten(z, geprueft):
    """Vergleicht den letzten Stand vor Anpfiff mit dem geprüften Endstand."""
    for s in z["spielplan"]:
        k = str(s["id"]); p = z["letzter"].get(k)
        if p and s["beendet"] and s["id"] in geprueft and p["anstoss"] == s["anstoss"]:
            g = geprueft[s["id"]]
            minuten = round((zeit(s["anstoss"]) - zeit(p["zeit"])).total_seconds() / 60) if p["final"] else None
            z["auswertung"].append({"id": s["id"], "liga": s["liga"], "tag": s["anstoss"][:10], "y": 0 if g.tore_h > g.tore_a else 1 if g.tore_h == g.tore_a else 2,
                                    "p": p["p"], "modell": p["modell"], "markt": p["markt"], "minuten": minuten})
            del z["letzter"][k]; z["final"].pop(k, None)


def _punkt(s, z, jetzt, ausfaelle, V, final):
    k = str(s["id"]); m = z["modell"].get(k); q = z["markt"].get(k)
    if q and jetzt - zeit(q["stand"]) > FRISCH:
        q = None
    if not m and not q:
        return None
    modell, gruende = None, []
    if m:
        heute, tag = jetzt.astimezone(BERLIN).date(), zeit(s["anstoss"]).date()
        (th, gh), (ta, ga) = (ausfall_faktoren(ausfaelle, t, tag, heute) for t in (s["heim"], s["gast"]))
        lam = (m["lam"][0] * th * ga, m["lam"][1] * ta * gh)
        modell = ausgang(*lam, V["rho"])[0]
    markt = np.array(q["p"]) if q else None
    p = modell if q is None else markt if modell is None else mischen(modell, markt, V["modellgewicht"])
    sd = 0. if not m else m["schwankung"] * (1 if q is None else V["modellgewicht"])
    abstand = float(100 * np.abs(modell - markt).max()) if m and q else None
    ok = bool(m) and not m["fehlt"]
    stufe = sicherheit(sd, m["spiele"] if m else 0, abstand, ok)
    if not m:
        gruende.append("Das eigene Modell ist für dieses Spiel nicht verfügbar.")
    else:
        if m["spiele"] < 6: gruende.append("Wenig Daten: Mindestens ein Team hat unter 6 geprüfte Saisonspiele.")
        if m["fehlt"]: gruende.append("Geprüfte Spieldaten fehlen für " + ", ".join(m["fehlt"]) + ".")
        if q is None: gruende.append("Ohne Marktvergleich: Es liegen keine aktuellen Quoten von mindestens drei Anbietern vor.")
        if sd >= 5: gruende.append(f"Bei 500 Neuberechnungen mit zufällig gezogenen Spielen schwanken die Prozente um etwa ±{de(sd, 0)} Punkte.")
        if abstand is not None and abstand >= 5:
            gruende.append(f"Eigenes Modell und Markt liegen bis zu {de(abstand, 0)} Punkte auseinander." +
                           ((" Datenprüfung: Es fehlen Spiele." if m["fehlt"] else " Datenprüfung ohne Befund.") if abstand >= 10 else ""))
        if not gruende: gruende.append("Eigenes Modell und Markt liegen nah beieinander, die Daten sind vollständig.")
    st = z["quellen"]
    return {"id": s["id"], "zeit": _iso(jetzt), "anstoss": s["anstoss"], "p": _r(p), "modell": _r(modell) if m else None, "markt": q["p"] if q else None,
            "lam": _r(lam, 2) if m else None, "final": final, "stufe": stufe, "stufe_gruende": gruende, "version": V["version"],
            "datenstand": {"spielplan": st["openligadb"]["stand"], "statistik": st["football_data"]["stand"], "quoten": q["stand"] if q else None}}


def laufen(zustand, jetzt, quellen, ausfaelle, V, alles=False):
    z = copy.deepcopy(zustand)
    for k, leer in (("spielplan", []), ("quellen", {}), ("letzte", {}), ("final", {}), ("modell", {}), ("teams", {}), ("markt", {}), ("letzter", {}),
                    ("auswertung", []), ("meldungen", [])):
        z.setdefault(k, leer)
    z["letzte"].setdefault("stuendlich", {})
    for n in ("openligadb", "football_data", "quoten", "ersatz"):
        z["quellen"].setdefault(n, {"stand": None, "fehler": None})
    a = auftrag(jetzt, z["spielplan"], zustand)
    a.taeglich |= alles
    if not a:
        return None
    Q, heute = z["quellen"], jetzt.astimezone(BERLIN).date()

    # 1. Spielplan, immer zuerst: Verlegungen müssen vor dem Endwert bekannt sein
    ligen = set(LIGEN) if a.taeglich else a.ligen | {s["liga"] for s in z["spielplan"] if s["id"] in a.final}
    ol = {}
    try:
        for liga in sorted(ligen):
            ol[liga] = quellen.openligadb(liga, saison(heute))
        plan = [s for liga in ol for s in lies_spielplan(ol[liga], liga)]
        z["spielplan"] = sorted([s for s in z["spielplan"] if s["liga"] not in ol] + plan, key=lambda s: (s["anstoss"], s["id"]))
        Q["openligadb"] = {"stand": _iso(jetzt), "fehler": None}
    except QuellenFehler as f:
        Q["openligadb"]["fehler"] = str(f)
        if not z["spielplan"]:
            raise
    a.final = endwerte(jetzt, z["spielplan"], z)

    # 2. Statistiken und Teamstärken, nur einmal am Tag
    if a.taeglich:
        try:
            geprueft = _modell(z, jetzt, quellen, ol, V)
            Q["football_data"] = {"stand": _iso(jetzt), "fehler": None}
            _auswerten(z, geprueft)
        except QuellenFehler as f:
            Q["football_data"]["fehler"] = str(f)

    # 3. Quoten
    offen = [s for s in z["spielplan"] if not s["beendet"] and zeit(s["anstoss"]) > jetzt]
    frisch, rest = set(), z.get("credits", {}).get("rest")
    if z.get("credits", {}).get("stand", "")[:7] != jetzt.astimezone(dt.timezone.utc).strftime("%Y-%m"):
        rest = None
    nummer = {(s["heim"], s["gast"]): str(s["id"]) for s in offen}
    letzter = zeit(Q["quoten"]["stand"]) if Q["quoten"]["stand"] else None
    for liga in sorted(ligen):
        final = any(s["id"] in a.final and s["liga"] == liga for s in offen)
        if not any(s["liga"] == liga and (zeit(s["anstoss"]).date() - heute).days <= 21 for s in offen):
            continue
        if not quoten_erlaubt(rest, final, letzter, jetzt, offene_endwerte(z["spielplan"], jetzt)):
            Q["quoten"]["fehler"] = "Abruf ausgelassen, um das Monatskontingent für Endwerte zu schonen"
            continue
        try:
            werte, rest = quellen.quoten(liga, jetzt)
            z["credits"] = {"rest": rest, "stand": jetzt.astimezone(dt.timezone.utc).isoformat(timespec="minutes")}
            z["markt"] |= {nummer[k]: w for k, w in werte.items() if k in nummer}
            Q["quoten"] = {"stand": _iso(jetzt), "fehler": None}; frisch.add(liga)
        except QuellenFehler as f:
            Q["quoten"]["fehler"] = str(f)
    ersatz_stand = Q["ersatz"].get("versuch")
    if ligen - frisch and Q["quoten"]["fehler"] and (a.taeglich or a.ligen) and (not ersatz_stand or jetzt - zeit(ersatz_stand) > dt.timedelta(hours=6)):
        Q["ersatz"]["versuch"] = _iso(jetzt)
        try:
            for k, w in quellen.ersatzquoten(jetzt).items():
                alt = z["markt"].get(nummer.get(k))
                if k in nummer and (not alt or zeit(alt["stand"]) < zeit(w["stand"])):
                    z["markt"][nummer[k]] = w
            Q["ersatz"] |= {"stand": _iso(jetzt), "fehler": None}
        except QuellenFehler as f:
            Q["ersatz"]["fehler"] = str(f)

    # 4. Vorhersagen
    ohne_schluessel = not getattr(quellen, "hat_schluessel", True)
    punkte = []
    for s in offen:
        tage = (zeit(s["anstoss"]).date() - heute).days
        fertig = z["final"].get(str(s["id"]), {}).get("anstoss") == s["anstoss"]
        final = s["id"] in a.final and (s["liga"] in frisch or ohne_schluessel)
        faellig = final or (a.taeglich and tage <= 21) or (s["liga"] in a.ligen and tage <= 7)
        if fertig or not faellig:
            continue
        p = _punkt(s, z, jetzt, ausfaelle, V, final)
        if p:
            punkte.append(p); z["letzter"][str(s["id"])] = p
            if final:
                z["final"][str(s["id"])] = {"anstoss": s["anstoss"], "zeit": p["zeit"]}
    if a.taeglich:
        z["letzte"]["taeglich"] = _iso(jetzt)
    for liga in a.ligen | (set(LIGEN) if a.taeglich else set()):
        z["letzte"]["stuendlich"][liga] = _iso(jetzt)
    lebend = {str(s["id"]) for s in z["spielplan"] if not s["beendet"]}
    z["markt"] = {k: v for k, v in z["markt"].items() if k in lebend}
    alt = _iso(jetzt - dt.timedelta(days=60))[:10]
    z["letzter"] = {k: v for k, v in z["letzter"].items() if v["anstoss"][:10] > alt}
    return Ergebnis(z, punkte)
