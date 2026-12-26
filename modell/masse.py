"""Maßstäbe für Wahrscheinlichkeiten. y: 0 Heimsieg, 1 Unentschieden, 2 Auswärtssieg."""
import numpy as np


def logloss(p, y):
    return -np.log(p[np.arange(len(y)), y])


def brier(p, y):
    return ((p - np.eye(3)[y]) ** 2).sum(1)


def differenz_intervall(d, gruppen, n=10000, seed=1):
    """Mittel und 95-%-Intervall; zieht ganze Gruppen (Spieltage), weil deren Spiele zusammenhängen."""
    _, g = np.unique(gruppen, return_inverse=True)
    s, c = np.bincount(g, d), np.bincount(g)
    z = np.random.default_rng(seed).integers(len(s), size=(n, len(s)))
    m = s[z].sum(1) / c[z].sum(1)
    return float(np.mean(d)), *map(float, np.percentile(m, [2.5, 97.5]))


def kalibrierung(p, y, breite=.1):
    q, e = p.ravel(), np.eye(3)[y].ravel()
    b = np.minimum((q / breite + 1e-9).astype(int), round(1 / breite) - 1)
    return [{"von": round(k * breite, 2), "n": int((b == k).sum()), "vorhergesagt": float(q[b == k].mean()),
             "eingetreten": float(e[b == k].mean())} for k in np.unique(b)]
