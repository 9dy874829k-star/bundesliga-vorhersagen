"""Einmaliger Test der weiteren Sportarten an Saisons, die nicht zum Einstellen dienten.
Schreibt ergebnisse/weitere.json: Startwerte und Testzahlen. Braucht die Dateien in rohdaten/ (siehe README)."""
import csv, datetime as dt, json, sys
from pathlib import Path
import numpy as np
from modell import f1, nfl
from modell.fussball import spiele_aus_fd
from modell.markt import marktwahrscheinlichkeit, shin
from modell.masse import differenz_intervall, kalibrierung, logloss
from modell.prognose import prognose
from modell.tormodell import Parameter, ausgang

HIER = Path(__file__).parent; ROH = HIER / "rohdaten"
V = json.loads((HIER / "ergebnisse/werte.json").read_text())
lies = lambda n: list(csv.DictReader(open(ROH / n, encoding="utf-8-sig", errors="replace")))
r4 = lambda x: round(float(x), 4)


def fussball(kuerzel):
    S = {j: spiele_aus_fd(lies(f"{kuerzel}_{j % 100}{j % 100 + 1}.csv")) for j in range(2022, 2026)}

    def start(jahre):
        t = np.array([(s.tore_h, s.tore_a) for j in jahre for s in S[j]]); y = np.where(t[:, 0] > t[:, 1], 0, np.where(t[:, 0] == t[:, 1], 1, 2))
        return {"mu0": round(float(np.log(t[:, 1].mean())), 5), "h0": round(float(np.log(t[:, 0].mean() / t[:, 1].mean())), 5), "haeufigkeit": [round(float(x), 5) for x in np.bincount(y, minlength=3) / len(y)]}
    L, sp = start(range(2022, 2025)), S[2025]; P = Parameter(V["halbwertszeit"], V["kappa"], V["kappa_heim"], V["rho"], L["mu0"], L["h0"])
    m, q, y, g = [], [], [], []
    for t in sorted({s.anstoss.date() for s in sp}):
        heute = [s for s in sp if s.anstoss.date() == t]; teams = {x for s in sp for x in (s.heim, s.gast)}
        lam = prognose(sp, [(s.heim, s.gast) for s in heute], t, P, V["gamma_ecken"], V["xg_anteil"] if any(s.xg_h for s in sp) else 0.)
        for s, p in zip(heute, ausgang(*lam.T, V["rho"])):
            w = marktwahrscheinlichkeit(s.quoten_schluss)
            if w is not None:
                m.append(p); q.append(w); g.append(str(t)); y.append(0 if s.tore_h > s.tore_a else 1 if s.tore_h == s.tore_a else 2)
    m, q, y = map(np.array, (m, q, y)); a, b = logloss(m, y), logloss(q, y)
    return {"start": start(range(2022, 2026)), "test": {"saison": "2025/26", "spiele": len(y), "logloss": {"gleichverteilung": r4(np.log(3)), "ligahaeufigkeit": r4(logloss(np.tile(L["haeufigkeit"], (len(y), 1)), y).mean()),
            "modell": r4(a.mean()), "markt": r4(b.mean())}, "modell_minus_markt": [r4(x) for x in differenz_intervall(a - b, g)]}}


def football():
    z = [x for x in lies("nfl.csv") if int(x["season"]) >= 2020]; sp = nfl.lies(z)
    dez = lambda k: 1 + (k / 100 if k > 0 else 100 / -k)
    m, q, y, g = [], [], [], []
    for t in sorted({x["gameday"] for x in z if 2023 <= int(x["season"]) <= 2025}):
        heute = [x for x in z if x["gameday"] == t and x["result"] not in ("", "NA", "0") and x["home_moneyline"]]
        if heute:
            m += list(nfl.prognose(sp, [(x["home_team"], x["away_team"], x["location"] == "Neutral") for x in heute], dt.date.fromisoformat(t), nfl.WERTE))
            for x in heute:
                q.append(shin([dez(float(x["home_moneyline"])), dez(float(x["away_moneyline"]))])[0]); y.append(float(x["result"]) > 0); g.append(t[:4] + x["week"])
    m, q, y = map(np.array, (m, q, y)); l = lambda p: -np.log(np.where(y, p, 1 - p)); d = l(m) - l(q)
    h = np.mean([s.abstand > 0 for s in sp if s.tag < dt.date(2023, 8, 1)])
    return {"test": {"saison": "2023 bis 2025", "spiele": len(y), "logloss": {"gleichverteilung": r4(np.log(2)), "ligahaeufigkeit": r4(l(np.full(len(y), h)).mean()), "modell": r4(l(m).mean()), "markt": r4(l(q).mean())},
                     "modell_minus_markt": [r4(x) for x in differenz_intervall(d, g)]}}


def formel1():
    R = f1.lies([z for z in lies("f1db-races.csv") if int(z["year"]) >= 2020], [z for z in lies("f1db-races-race-results.csv") if int(z["year"]) >= 2020])
    ll, gl, fav, P, Y = [], [], [], [], []
    for i, r in enumerate(R):
        if r.tag.year >= 2024:
            p = f1.prognose(R[:i], [(x[0], x[1]) for x in r.fahrer], f1.WERTE); ll.append(-np.log(p[0])); gl.append(np.log(len(p))); fav.append(p.argmax() == 0); P += list(p); Y += [1] + [0] * (len(p) - 1)
    P, Y = np.array(P), np.array(Y); kal = []
    for a, b in ((0, .05), (.05, .15), (.15, .3), (.3, .5), (.5, 1.01)):
        f = (P >= a) & (P < b)
        if f.any(): kal.append({"vorhergesagt": round(float(P[f].mean()), 3), "eingetreten": round(float(Y[f].mean()), 3), "n": int(f.sum())})
    return {"test": {"saison": "2024 bis 2026", "spiele": len(ll), "logloss": {"gleichverteilung": r4(np.mean(gl)), "modell": r4(np.mean(ll))}, "favorit_gewann": round(float(np.mean(fav)), 3), "kalibrierung": kal}}


ALLE = {"epl": lambda: fussball("E0"), "laliga": lambda: fussball("SP1"), "elc": lambda: fussball("E1"), "laliga2": lambda: fussball("SP2"), "nfl": football, "f1": formel1}

if __name__ == "__main__":
    # Schon getestete Ligen bleiben, wie sie sind: Jede Testsaison wird nur einmal benutzt.
    datei = HIER / "ergebnisse/weitere.json"; alt = json.loads(datei.read_text(encoding="utf-8")) if datei.exists() else {}
    neu = {k: f() for k, f in ALLE.items() if k not in alt}
    if neu:
        datei.write_text(json.dumps(alt | neu, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(neu, ensure_ascii=False, indent=1))
