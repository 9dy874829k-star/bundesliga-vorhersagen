"""Marktwahrscheinlichkeiten aus Quoten, ohne Marge."""
import numpy as np


def shin(quoten):
    """Entfernt die Marge nach Shin (1993); z ist der Anteil gut informierter Wetter."""
    pi = 1 / np.asarray(quoten, float)
    summe = pi.sum()
    if summe <= 1 + 1e-12:
        return pi / summe
    p = lambda z: (np.sqrt(z * z + 4 * (1 - z) * pi * pi / summe) - z) / (2 * (1 - z))
    lo, hi = 0., .5
    for _ in range(60):
        z = (lo + hi) / 2
        lo, hi = (z, hi) if p(z).sum() > 1 else (lo, z)
    return p(lo) / p(lo).sum()


def marktwahrscheinlichkeit(anbieter, mindestens=3):
    """Median über alle Anbieter; None, wenn zu wenige vorliegen."""
    if len(anbieter) < mindestens:
        return None
    m = np.median([shin(q) for q in anbieter], axis=0)
    return m / m.sum()
