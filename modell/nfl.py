"""NFL: Teamstärken aus den Punktabständen früherer Spiele, jüngere zählen mehr."""
import datetime as dt, math
from dataclasses import dataclass
import numpy as np


@dataclass(frozen=True)
class Spiel:
    tag: dt.date
    heim: str
    gast: str
    abstand: float      # Punkte Heim minus Auswärts
    neutral: bool


# halbwertszeit in Tagen, kappa = Dämpfung zum Ligadurchschnitt, streuung in Punkten, heim = Startwert Heimvorteil in Punkten
WERTE = {"halbwertszeit": 150, "kappa": 3., "streuung": 13., "heim": 2., "kappa_heim": 100., "tage": 900}   # eingestellt an 2012 bis 2022


def lies(zeilen):
    aus = []
    for z in zeilen:
        if z["result"] not in ("", "NA", None):
            aus.append(Spiel(dt.date.fromisoformat(z["gameday"]), z["home_team"], z["away_team"], float(z["result"]), z["location"] == "Neutral"))
    return sorted(aus, key=lambda s: (s.tag, s.heim))


def staerken(spiele, stichtag, W, vielfach=None):
    v = [(i, s) for i, s in enumerate(spiele) if 0 < (stichtag - s.tag).days <= W["tage"]]
    teams = {t: i for i, t in enumerate(sorted({t for _, s in v for t in (s.heim, s.gast)}))}
    n = len(teams)
    if not v:
        return {}, W["heim"]
    X = np.zeros((len(v), n + 1)); r = np.arange(len(v))
    X[r, [teams[s.heim] for _, s in v]] = 1; X[r, [teams[s.gast] for _, s in v]] = -1; X[:, n] = [0 if s.neutral else 1 for _, s in v]
    w = np.array([.5 ** ((stichtag - s.tag).days / W["halbwertszeit"]) for _, s in v])
    if vielfach is not None:
        w = w * vielfach[[i for i, _ in v]]
    d = np.r_[np.full(n, W["kappa"]), W["kappa_heim"]]; ziel = np.zeros(n + 1); ziel[n] = W["heim"]
    b = np.linalg.solve((X * w[:, None]).T @ X + np.diag(d), X.T @ (w * np.array([s.abstand for _, s in v])) + d * ziel)
    return {t: float(b[i]) for t, i in teams.items()}, float(b[n])


def _phi(x):
    return .5 * (1 + math.erf(x / math.sqrt(2)))


def prognose(spiele, begegnungen, stichtag, W, vielfach=None):
    """Wahrscheinlichkeit eines Heimsiegs je (heim, gast, neutral)."""
    st, h = staerken(spiele, stichtag, W, vielfach)
    return np.array([_phi((st.get(a, 0.) - st.get(b, 0.) + (0 if neutral else h)) / W["streuung"]) for a, b, neutral in begegnungen])


def schwankung(spiele, begegnungen, stichtag, W, n=200, seed=1):
    """Standardabweichung in Punkten bei n Neuziehungen der Spiele."""
    r = np.random.default_rng(seed); k = len(spiele)
    if not k:
        return np.full(len(begegnungen), 99.)
    return 100 * np.std([prognose(spiele, begegnungen, stichtag, W, np.bincount(r.integers(k, size=k), minlength=k).astype(float)) for _ in range(n)], axis=0)
