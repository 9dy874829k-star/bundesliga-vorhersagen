"""Zusatzstatistiken als mögliche Korrektur der erwarteten Tore (Schritt 3)."""
import numpy as np
from .rueckblick import felder, stichtag

NUR_EIGENE = {"gelbe", "rote"}   # Karten: eigene Karten; sonst eigene minus zugelassene


def merkmale(spiele, stand, daempfung=6):
    """Je Statistik: gedämpfter Saisonschnitt Heimteam minus Auswärtsteam, nur aus früheren Spielen."""
    teams, h, a, _, _, bekannt = felder(spiele)
    st = np.array([stichtag(s, stand) for s in spiele])
    tag = np.array([s.anstoss.date().toordinal() for s in spiele])
    aus = {}
    for name in spiele[0].statistik:
        v = np.nan_to_num(np.array([s.statistik[name] for s in spiele], float))
        wh, wa = (v[:, 0], v[:, 1]) if name in NUR_EIGENE else (v[:, 0] - v[:, 1], v[:, 1] - v[:, 0])
        x = np.zeros(len(spiele))
        for t in np.unique(st):
            f, z = bekannt < t, st == t
            if f.any():
                hh = np.r_[h[f], a[f]]; w = np.r_[wh[f], wa[f]]
                n = np.bincount(hh, minlength=len(teams)); mittel = w.mean()
                r = (np.bincount(hh, w, len(teams)) + daempfung * mittel) / (n + daempfung)
                x[z] = r[h[z]] - r[a[z]]
        aus[name] = x
    ruhe = np.zeros(len(spiele))
    for i in range(len(spiele)):
        letzte = [tag[(tag < tag[i]) & ((h == t) | (a == t))] for t in (h[i], a[i])]
        if all(len(q) for q in letzte):
            d = [min(tag[i] - q.max(), 14) for q in letzte]
            ruhe[i] = d[0] - d[1]
    aus["ruhetage"] = ruhe
    return aus


def anwenden(lam, x, gamma):
    return lam * np.exp(np.outer(x * gamma, [1, -1]))
