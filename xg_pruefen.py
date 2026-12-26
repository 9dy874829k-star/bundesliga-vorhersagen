"""xG-Mischung: nur mit der laufenden Saison prüfbar, weil ältere Dateien kein xG enthalten."""
import json
from einstellen import *
from modell.tormodell import ausgang
from modell.zusatz import merkmale, anwenden

if __name__ == "__main__":
    V = json.loads((HIER / "ergebnisse/werte.json").read_text()); D = lade([2026]); keys = list(D)
    y = np.concatenate([ausgaenge(D[k][0]) for k in keys]); q = np.concatenate([markt(D[k][0], "schluss") for k in keys]); lq = logloss(q, y)
    L = {}
    for x in (0, .25, .5, .7, .85, 1.):
        e = [vorwaerts(D[k][0], Parameter(V["halbwertszeit"], V["kappa"], V["kappa_heim"], 0, *D[k][1]), "schluss", x) for k in keys]
        lam = np.concatenate([anwenden(r.lam, merkmale(D[k][0], "schluss")["ecken"], V["gamma_ecken"]) for k, r in zip(keys, e)])
        p = ausgang(*lam.T, V["rho"]); L[x] = logloss(p, y); grp = np.concatenate([r.stand + 1e7 * i for i, r in enumerate(e)])
        print("xG-Anteil %.2f LL %.4f  minus nur Tore %+.4f [%+.4f, %+.4f]  w0.2-Mischung %.4f" % (x, L[x].mean(), *differenz_intervall(L[x] - L[0], grp), logloss(mischen(p, q, .2), y).mean()))
    print("n", len(y), "Markt %.4f" % lq.mean(), "Modell(0,7) minus Markt %+.4f [%+.4f, %+.4f]" % differenz_intervall(L[.7] - lq, grp))
