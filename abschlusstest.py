"""Zurückgehaltene Saison 2025/26, genau einmal ausgewertet. Mit --probe JAHR nur Probelauf auf einer Einstellsaison."""
import json, sys
from einstellen import *
from modell.masse import brier, kalibrierung
from modell.rueckblick import einmalig_schreiben
from modell.tormodell import ausgang
from modell.zusatz import merkmale, anwenden

ZIEL = HIER / "ergebnisse/abschlusstest_2025_26.json"

if __name__ == "__main__":
    probe = len(sys.argv) == 3 and sys.argv[1] == "--probe"
    jahr = int(sys.argv[2]) if probe else 2025
    assert not probe or jahr in JAHRE, "Probelauf nur auf Einstellsaisons"
    if not probe and ZIEL.exists():
        sys.exit("Der Abschlusstest wurde bereits ausgewertet: " + str(ZIEL))
    V = json.loads((HIER / "ergebnisse/werte.json").read_text())
    D = lade([jahr]); keys = list(D); y = np.concatenate([ausgaenge(D[k][0]) for k in keys])
    liga = np.concatenate([[k[0]] * len(D[k][0]) for k in keys])
    haeuf = np.concatenate([np.tile(np.bincount(np.concatenate([ausgaenge(daten.lade_saison(HIER / "rohdaten", k[0], j)[0])
                            for j in range(2019, jahr)]), minlength=3) / 1., (len(D[k][0]), 1)) for k in keys])
    haeuf /= haeuf.sum(1, keepdims=True)
    aus = {"saison": f"{jahr}/{(jahr + 1) % 100}", "werte": V, "staende": {}}
    for stand in ("frueh", "schluss"):
        e = [rechne((*D[k], (V["halbwertszeit"], V["kappa"], V["kappa_heim"]), stand)) for k in keys]
        lam = np.concatenate([anwenden(r.lam, merkmale(D[k][0], stand)["ecken"], V["gamma_ecken"]) for k, r in zip(keys, e)])
        grp = np.concatenate([r.stand + 1e7 * i for i, r in enumerate(e)])
        m = ausgang(*lam.T, V["rho"]); q = np.concatenate([markt(D[k][0], stand) for k in keys]); ok = ~np.isnan(q).any(1)
        end = np.where(ok[:, None], mischen(m, np.where(ok[:, None], q, 1 / 3), V["modellgewicht"]), m)
        S = {"gleichverteilung": np.full((len(y), 3), 1 / 3), "ligahaeufigkeit": haeuf, "nur_markt": q,
             "endvorhersage": end, "nur_modell": m, "mischung_w_0.2": mischen(m, np.where(ok[:, None], q, 1 / 3), .2)}
        z = {"spiele": int(ok.sum()), "ohne_marktvergleich": int((~ok).sum()), "varianten": {}}
        lq = logloss(q[ok], y[ok])
        for n, p in S.items():
            l = logloss(p[ok], y[ok])
            z["varianten"][n] = {"logloss": float(l.mean()), "brier": float(brier(p[ok], y[ok]).mean()),
                "minus_markt": differenz_intervall(l - lq, grp[ok]),
                **{g: float(l[liga[ok] == g].mean()) for g in daten.LIGEN}}
        z["kalibrierung_endvorhersage"] = kalibrierung(end, y); z["kalibrierung_modell"] = kalibrierung(m, y)
        aus["staende"][stand] = z
    if not probe:
        einmalig_schreiben(ZIEL, aus)
    for st, z in aus["staende"].items():
        print("==", aus["saison"], st, z["spiele"], "ohne Markt", z["ohne_marktvergleich"])
        for n, v in z["varianten"].items():
            print("  %-17s LL %.4f Brier %.4f bl1 %.4f bl2 %.4f  minus Markt %+.4f [%+.4f, %+.4f]" % (n, v["logloss"], v["brier"], v["bl1"], v["bl2"], *v["minus_markt"]))
        for k in ("endvorhersage", "modell"):
            print("  Kalibrierung", k, " ".join("%.0f%%->%.0f%%(%d)" % (100 * c["vorhergesagt"], 100 * c["eingetreten"], c["n"]) for c in z["kalibrierung_" + k]))
