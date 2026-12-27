"""Formel 1: Siegwahrscheinlichkeit aus den Ergebnissen und Startplätzen der letzten Rennen von Fahrer und Team."""
import datetime as dt
from dataclasses import dataclass
import numpy as np


@dataclass(frozen=True)
class Rennen:
    id: int
    tag: dt.date
    fahrer: list        # (Fahrer, Team, Zielplatz in der Wertung, Startplatz oder None)


# halbwert in Rennen; a = Gewichte für Fahrer-Ziel, Team-Ziel, Fahrer-Start, Team-Start; kappa = Dämpfung zum Mittelfeld
WERTE = {"halbwert": 6., "kappa": 1., "a": [.948, 1.431, 1.537, -.607]}   # eingestellt an 2014 bis 2023
MITTELFELD = float(np.log(12))


def lies(rennen, ergebnisse):
    aus = {}
    for z in ergebnisse:
        aus.setdefault(int(z["raceId"]), []).append((z["driverId"], z["constructorId"], int(z["positionDisplayOrder"]), int(z["gridPositionNumber"]) if z["gridPositionNumber"] else None))
    return sorted([Rennen(int(r["id"]), dt.date.fromisoformat(r["date"]), sorted(aus[int(r["id"])], key=lambda x: x[2])) for r in rennen if int(r["id"]) in aus], key=lambda r: r.tag)


def merkmale(rennen, feld, W):
    """Gewichtetes Mittel des logarithmierten Platzes. Kleiner ist besser. rennen: nur frühere, älteste zuerst."""
    s = np.zeros((len(feld), 4)); g = np.zeros((len(feld), 4))
    for alter, r in enumerate(reversed(rennen[-60:])):
        w = .5 ** (alter / W["halbwert"])
        for f, t, ziel, start in r.fahrer:
            for i, (ff, tt) in enumerate(feld):
                werte = (np.log(ziel), np.log(start or len(r.fahrer)))
                for k, gleich, x in ((0, f == ff, werte[0]), (1, t == tt, werte[0]), (2, f == ff, werte[1]), (3, t == tt, werte[1])):
                    if gleich:
                        s[i, k] += w * x; g[i, k] += w
    return (s + W["kappa"] * MITTELFELD) / (g + W["kappa"])


def softmax(x):
    e = np.exp(x - x.max()); return e / e.sum()


def prognose(rennen, feld, W):
    return softmax(-merkmale(rennen, feld, W) @ np.array(W["a"]))
