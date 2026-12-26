"""Prüft jede Zusatzstatistik einzeln: Stärke auf vier Saisons einstellen, auf der fünften messen."""
import json
import numpy as np
from einstellen import *
from modell.tormodell import ausgang
from modell.zusatz import merkmale, anwenden

if __name__ == "__main__":
    P = json.loads((HIER / "ergebnisse/zwischenstand/einstellung.json").read_text()); rho = P["rho"]
    D = lade(JAHRE); keys = list(D); y = np.concatenate([ausgaenge(D[k][0]) for k in keys])
    jahr = np.concatenate([[k[1]] * len(D[k][0]) for k in keys])
    with ProcessPoolExecutor(4) as pool:
        for stand in ("schluss",):
            e = alles(D, pool, (365, P["kappa"], P["kappa_heim"]), stand)
            lam = np.concatenate([q.lam for q in e]); grp = np.concatenate([q.stand + 1e7 * i for i, q in enumerate(e)])
            M = [merkmale(D[k][0], stand) for k in keys]; q = np.concatenate([markt(D[k][0], stand) for k in keys])
            p = lambda l: ausgang(l[:, 0], l[:, 1], rho)
            basis = logloss(p(lam), y); print("Basis HWZ 365: %.5f" % basis.mean())
            for name in M[0]:
                x = np.concatenate([m[name] for m in M]); s = x.std(); x = x / s
                G = np.round(np.arange(-.15, .1501, .01), 2)
                L = {g: logloss(p(anwenden(lam, x, g)), y) for g in G}
                neu, gs = np.zeros(len(y)), []
                for j in JAHRE:
                    t = jahr != j; g = min(G, key=lambda g: L[g][t].mean()); gs.append(float(g)); neu[~t] = L[g][~t]
                g = min(G, key=lambda g: L[g].mean()); pn = p(anwenden(lam, x, g))
                mix = {float(w): logloss(mischen(pn, q, w), y).mean() for w in W}; bw = min(mix, key=mix.get)
                print("%-18s Modell besser um %+.5f [%+.5f, %+.5f]  Staerken %s  bestes w %s (%.5f, Markt %.5f)" % (
                    name, *(-v for v in (lambda a: (a[0], a[2], a[1]))(differenz_intervall(neu - basis, grp))), gs, bw, mix[bw], mix[0.]), "Streuung %.3f" % s)
