"""Bringen Schüsse zusätzlich zu Ecken etwas? Danach werden alle Werte eingefroren."""
import json
from einstellen import *
from modell.tormodell import ausgang
from modell.zusatz import merkmale, anwenden

if __name__ == "__main__":
    P = json.loads((HIER / "ergebnisse/zwischenstand/einstellung.json").read_text()); rho = P["rho"]
    D = lade(JAHRE); keys = list(D); y = np.concatenate([ausgaenge(D[k][0]) for k in keys])
    jahr = np.concatenate([[k[1]] * len(D[k][0]) for k in keys])
    with ProcessPoolExecutor(4) as pool:
        e = alles(D, pool, (365, P["kappa"], P["kappa_heim"]), "schluss")
    lam = np.concatenate([q.lam for q in e]); grp = np.concatenate([q.stand + 1e7 * i for i, q in enumerate(e)])
    M = [merkmale(D[k][0], "schluss") for k in keys]; X = {n: np.concatenate([m[n] for m in M]) for n in M[0]}
    ll = lambda g, n=None, g2=0: logloss(ausgang(*anwenden(anwenden(lam, X["ecken"], g), X[n or "ecken"], g2).T, rho), y)
    G = np.round(np.arange(0, .121, .01), 3); LE = {g: ll(g) for g in G}
    ge = min(G, key=lambda g: LE[g].mean()); print("Ecken je Ecke Differenz", {float(g): round(v.mean(), 5) for g, v in LE.items()}, "->", ge)
    for n, G2 in (("schuesse", np.arange(-.03, .031, .005)), ("schuesse_aufs_tor", np.arange(-.05, .051, .01))):
        L = {(g, g2): ll(g, n, g2) for g in G for g2 in G2}; a, b = np.zeros(len(y)), np.zeros(len(y))
        for j in JAHRE:
            t = jahr != j
            a[~t] = LE[min(G, key=lambda g: LE[g][t].mean())][~t]; b[~t] = L[min(L, key=lambda k: L[k][t].mean())][~t]
        d = differenz_intervall(b - a, grp); print(f"{n} zusaetzlich zu Ecken: besser um {-d[0]:+.5f} [{-d[2]:+.5f}, {-d[1]:+.5f}]")
    pm = ausgang(*anwenden(lam, X["ecken"], ge).T, rho); q = np.concatenate([markt(D[k][0], "schluss") for k in keys])
    print("Modell mit Ecken %.5f, Markt %.5f" % (logloss(pm, y).mean(), logloss(q, y).mean()))
    print("Abstand Modell/Markt >= 10 Punkte:", round(float((np.abs(pm - q).max(1) >= .1).mean()), 3))
    werte = {"version": "1.0", "halbwertszeit": 365, "kappa": P["kappa"], "kappa_heim": P["kappa_heim"], "rho": rho,
             "gamma_ecken": float(ge), "modellgewicht": 0.0, "xg_anteil": 0.7}
    (HIER / "ergebnisse/werte.json").write_text(json.dumps(werte, indent=1)); print("eingefroren", werte)
