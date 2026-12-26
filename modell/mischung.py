"""Modell und Markt verbinden, runden, Sicherheitsstufe bestimmen."""
import numpy as np


def mischen(modell, markt, w):
    r = np.asarray(modell) ** w * np.asarray(markt) ** (1 - w)
    return r / r.sum(-1, keepdims=True)


def runden(p, schritt):
    """Rundet auf ein Vielfaches von schritt (in %), Summe genau 100."""
    teile = round(100 / schritt)
    x = np.asarray(p) / np.sum(p) * teile
    ganz = np.floor(x).astype(int)
    for i in np.argsort(ganz - x, kind="stable")[:teile - ganz.sum()]:
        ganz[i] += 1
    return [round(int(g) * schritt, 1) for g in ganz]


def sicherheit(schwankung, spiele, abstand, daten_ok, grenzen=(2., 5.)):
    """schwankung = größte Standardabweichung der drei angezeigten Prozente in Punkten (500 Neuziehungen).
    abstand = größter Unterschied Modell/Markt in Punkten, None ohne Markt."""
    if spiele < 6 or not daten_ok or (abstand is not None and abstand >= 10) or schwankung >= grenzen[1]:
        return "niedrig"
    return "hoch" if schwankung < grenzen[0] and abstand is not None and abstand < 5 else "mittel"
