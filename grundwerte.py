"""Ergänzt ergebnisse/werte.json um Ligamittel früherer Saisons und die Zahlen des Abschlusstests."""
import json
import numpy as np
from einstellen import HIER, ausgaenge, daten, startwerte

f = HIER / "ergebnisse/werte.json"; V = json.loads(f.read_text()); V["liga"] = {}
for l in daten.LIGEN:
    mu0, h0 = startwerte(l, 2026)
    y = np.concatenate([ausgaenge(daten.lade_saison(HIER / "rohdaten", l, j)[0]) for j in range(2019, 2026)])
    V["liga"][l] = {"mu0": round(mu0, 5), "h0": round(h0, 5), "haeufigkeit": [round(float(x), 5) for x in np.bincount(y, minlength=3) / len(y)]}
t = json.loads((HIER / "ergebnisse/abschlusstest_2025_26.json").read_text())["staende"]["schluss"]
V["rueckblick"] = {"saison": "2025/26", "spiele": t["spiele"], "logloss": {n: round(v["logloss"], 4) for n, v in t["varianten"].items()},
                   "kalibrierung": [{k: round(c[k], 3) for k in ("n", "vorhergesagt", "eingetreten")} for c in t["kalibrierung_endvorhersage"]]}
f.write_text(json.dumps(V, ensure_ascii=False, indent=1)); print(json.dumps(V, indent=1)[:900])
