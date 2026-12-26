"""Probelauf: Vorhersagen für alle Spiele der nächsten 21 Tage, noch ohne aktuelle Quoten."""
import datetime as dt, json, sys
from einstellen import *
from modell.mischung import sicherheit
from modell.prognose import prognose, schwankung, anzeige
from modell.tormodell import ausgang

if __name__ == "__main__":
    jetzt = dt.datetime.fromisoformat(sys.argv[1]).replace(tzinfo=daten.BERLIN) if len(sys.argv) > 1 else dt.datetime.now(daten.BERLIN)
    V = json.loads((HIER / "ergebnisse/werte.json").read_text()); aus = []
    for l in daten.LIGEN:
        sp, meld, ol = daten.lade_saison(HIER / "rohdaten", l, 2026); P = Parameter(V["halbwertszeit"], V["kappa"], V["kappa_heim"], V["rho"], *startwerte(l, 2026))
        kom = sorted((m for m in ol if not m["matchIsFinished"] and jetzt < daten.anstosszeit(m) and (daten.anstosszeit(m).date() - jetzt.date()).days <= 21), key=daten.anstosszeit)
        b = [(m["team1"]["teamName"].strip(), m["team2"]["teamName"].strip()) for m in kom]
        if not b: continue
        a = (jetzt.date(), P, V["gamma_ecken"], V["xg_anteil"]); lam = prognose(sp, b, *a); sd = schwankung(sp, b, *a)
        n = {t: sum(t in (s.heim, s.gast) for s in sp) for x in b for t in x}
        for m, x, la, p, s in zip(kom, b, lam, ausgang(*lam.T, V["rho"]), sd):
            t = daten.anstosszeit(m)
            aus.append({"liga": l, "anstoss": t.isoformat(), "heim": x[0], "gast": x[1], **anzeige(p, (t.date() - jetzt.date()).days),
                        "erwartete_tore": [round(float(k), 2) for k in la], "sicherheit": sicherheit(s, min(n[x[0]], n[x[1]]), None, True),
                        "schwankung": round(float(s), 1), "hinweis": "ohne Marktvergleich", "berechnet": jetzt.isoformat(timespec="minutes"), "version": V["version"]})
    (HIER / "ergebnisse/probe_vorhersagen.json").write_text(json.dumps(aus, ensure_ascii=False, indent=1))
    print(len(aus), "Spiele, Summen", {sum(a["prozent"]) for a in aus})
    for a in aus: print(a["liga"], a["anstoss"][:16], a["heim"], "-", a["gast"], a["prozent"], a["erwartete_tore"], a["sicherheit"], a["schwankung"])
