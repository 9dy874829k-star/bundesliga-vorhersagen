"""Stellt die allgemeinen Werte auf den Saisons 2020/21 bis 2024/25 ein.
2019/20 liefert nur Startwerte. Die Saison 2025/26 wird hier weder geladen noch ausgewertet."""
import os
os.environ["OPENBLAS_NUM_THREADS"] = "1"
import itertools, json, sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import numpy as np
from modell import daten
from modell.markt import marktwahrscheinlichkeit
from modell.masse import logloss, differenz_intervall
from modell.mischung import mischen
from modell.rueckblick import vorwaerts
from modell.tormodell import Parameter

HIER = Path(__file__).parent
JAHRE = range(2020, 2025)
HWZ, KAPPA, KHEIM = (30, 60, 90, 180, 365, 10000), (6, 10, 15, 20, 30, 45), (40, 150, 1e6)
RHO = np.round(np.arange(-.16, .081, .02), 2)
W = np.round(np.arange(0, .501, .05), 2)


def startwerte(liga, vor_jahr):
    """Ligamittel und Heimvorteil aus allen früheren Saisons; daraus entsteht keine Teamstärke."""
    t = np.array([(s.tore_h, s.tore_a) for j in range(2019, vor_jahr) for s in daten.lade_saison(HIER / "rohdaten", liga, j)[0]])
    h, a = t.mean(0)
    return float(np.log(a)), float(np.log(h / a))


def lade(jahre):
    return {(l, j): (daten.lade_saison(HIER / "rohdaten", l, j)[0], startwerte(l, j)) for l in daten.LIGEN for j in jahre}


def ausgaenge(spiele):
    return np.array([0 if s.tore_h > s.tore_a else 1 if s.tore_h == s.tore_a else 2 for s in spiele])


def markt(spiele, stand):
    nan = np.full(3, np.nan)
    return np.array([p if (p := marktwahrscheinlichkeit(getattr(s, "quoten_" + stand))) is not None else nan for s in spiele])


def rechne(arg):
    spiele, (mu0, h0), (hwz, k, kh), stand = arg
    return vorwaerts(spiele, Parameter(hwz, k, kh, 0, mu0, h0), stand)


def alles(D, pool, werte, stand):
    return list(pool.map(rechne, [(sp, st, werte, stand) for sp, st in D.values()], chunksize=1))


if __name__ == "__main__":
    D = lade(JAHRE)
    keys = list(D); y = np.concatenate([ausgaenge(D[k][0]) for k in keys])
    gitter = list(itertools.product(HWZ, KAPPA, KHEIM))
    with ProcessPoolExecutor(4) as pool:
        jobs = [(*D[k], g, "schluss") for g in gitter for k in keys]
        E = list(pool.map(rechne, jobs, chunksize=20))
        tab = []
        for i, g in enumerate(gitter):
            teil = E[i * len(keys):(i + 1) * len(keys)]
            for r in RHO:
                tab.append((logloss(np.concatenate([e.p(r) for e in teil]), y).mean(), *g, float(r)))
        tab.sort()
        print("Beste Einstellungen (nur Modell):"); [print("  %.5f HWZ %s kappa %s kheim %s rho %s" % t) for t in tab[:8]]
        for name, sp in (("HWZ", 1), ("kappa", 2), ("kheim", 3), ("rho", 4)):
            print(name, {v: round(min(t[0] for t in tab if t[sp] == v), 5) for v in sorted({t[sp] for t in tab})})
        _, hwz, k, kh, rho = tab[0]
        aus = {"halbwertszeit": hwz, "kappa": k, "kappa_heim": kh, "rho": rho, "w": {}}
        for stand in ("frueh", "schluss"):
            e = alles(D, pool, (hwz, k, kh), stand)
            m = np.concatenate([x.p(rho) for x in e]); q = np.concatenate([markt(D[x][0], stand) for x in keys])
            grp = np.concatenate([x.stand + 1e7 * i for i, x in enumerate(e)]); ok = ~np.isnan(q).any(1)
            m, q, yy, grp = m[ok], q[ok], y[ok], grp[ok]
            ll = {float(w): float(logloss(mischen(m, q, w), yy).mean()) for w in W}
            best = min(ll, key=ll.get); aus["w"][stand] = best
            print(stand, "n", len(yy), "Modell %.5f Markt %.5f" % (logloss(m, yy).mean(), logloss(q, yy).mean()))
            print("   w:", {a: round(b, 5) for a, b in ll.items()}, "-> bestes", best)
            for w in sorted({best, .2} - {0.}):
                print("   w=%s minus Markt: %+.5f [%+.5f, %+.5f]" % (w, *differenz_intervall(logloss(mischen(m, q, w), yy) - logloss(q, yy), grp)))
            print("   Modell minus Markt: %+.5f [%+.5f, %+.5f]" % differenz_intervall(logloss(m, yy) - logloss(q, yy), grp))
    (HIER / "ergebnisse/zwischenstand").mkdir(exist_ok=True, parents=True)
    (HIER / "ergebnisse/zwischenstand/einstellung.json").write_text(json.dumps(aus, indent=1))
    print(aus)
