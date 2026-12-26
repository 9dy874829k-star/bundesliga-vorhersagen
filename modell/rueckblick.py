"""Rückblicktest: Jede Vorhersage sieht nur Spiele, die damals schon beendet waren."""
import json
from dataclasses import dataclass
import numpy as np
from .daten import quotenstand
from .tormodell import anpassen, ausgang, erwartete_tore


@dataclass(frozen=True)
class Ergebnis:
    lam: np.ndarray       # erwartete Tore (n, 2)
    stand: np.ndarray     # Stichtag je Spiel (Ordinalzahl)
    anzahl: np.ndarray    # Zahl früherer Saisonspiele: das kleinere der beiden Teams

    def p(self, rho):
        return ausgang(self.lam[:, 0], self.lam[:, 1], rho)


def stichtag(spiel, stand):
    tag = spiel.anstoss.date()
    return (quotenstand(tag) if stand == "frueh" else tag).toordinal()


def leistungswerte(tore, xg, anteil, k=50):
    """Mischung aus xG und Toren. xG wird auf das Torniveau der Liga gebracht; ohne xG zählen nur Tore."""
    da = ~np.isnan(xg).any(1)
    c = (tore[da].sum() + k) / (xg[da].sum() + k)
    return np.where(da[:, None], anteil * c * np.nan_to_num(xg) + (1 - anteil) * tore, tore)


def felder(spiele):
    teams = {t: i for i, t in enumerate(sorted({s.heim for s in spiele} | {s.gast for s in spiele}))}
    nan = float("nan")
    return (teams, np.array([teams[s.heim] for s in spiele]), np.array([teams[s.gast] for s in spiele]),
            np.array([(s.tore_h, s.tore_a) for s in spiele], float),
            np.array([(s.xg_h if s.xg_h is not None else nan, s.xg_a if s.xg_a is not None else nan) for s in spiele]),
            np.array([s.bekannt_ab.toordinal() for s in spiele]))


def vorwaerts(spiele, P, stand, xg_anteil=0.):
    teams, h, a, tore, xg, bekannt = felder(spiele)
    st = np.array([stichtag(s, stand) for s in spiele])
    lam, anzahl = np.zeros((len(spiele), 2)), np.zeros(len(spiele), int)
    for t in np.unique(st):
        f, z = bekannt < t, st == t
        w = leistungswerte(tore[f], xg[f], xg_anteil) if xg_anteil else tore[f]
        m = anpassen(h[f], a[f], w[:, 0], w[:, 1], t - bekannt[f], len(teams), P)
        lam[z] = np.stack(erwartete_tore(m, h[z], a[z]), 1)
        n = np.bincount(np.r_[h[f], a[f]], minlength=len(teams))
        anzahl[z] = np.minimum(n[h[z]], n[a[z]])
    return Ergebnis(lam, st, anzahl)


def einmalig_schreiben(datei, inhalt):
    """Schlägt fehl, wenn die Datei schon existiert: Der Abschlusstest läuft nur einmal."""
    with open(datei, "x", encoding="utf-8") as f:
        json.dump(inhalt, f, ensure_ascii=False, indent=1)
