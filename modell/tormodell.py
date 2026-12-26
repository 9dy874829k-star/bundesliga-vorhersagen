"""Dixon-Coles-Tormodell mit Zeitgewichtung und Dämpfung zum Ligadurchschnitt."""
import datetime as dt
from dataclasses import dataclass
import numpy as np


@dataclass(frozen=True)
class Parameter:
    halbwertszeit: float    # Tage
    kappa: float            # Dämpfung von Angriff und Abwehr
    kappa_heim: float       # Dämpfung der Heimabweichung je Team
    rho: float              # Dixon-Coles-Korrektur für 0:0, 1:0, 0:1, 1:1
    mu0: float              # allgemeiner Startwert Ligamittel (log)
    h0: float               # allgemeiner Startwert Heimvorteil (log)
    kappa_liga: float = 50  # wie fest die beiden Startwerte gelten


@dataclass(frozen=True)
class Staerken:
    mu: float
    h: float
    angriff: np.ndarray
    abwehr: np.ndarray
    heim: np.ndarray


def anpassen(heim, gast, wert_h, wert_a, alter, n_teams, P, vielfach=1.):
    """Schätzt die Teamstärken. wert_* sind Tore oder eine Mischung aus Toren und xG."""
    n, k = len(heim), 2 + 3 * n_teams
    d = np.r_[P.kappa_liga, P.kappa_liga, np.full(2 * n_teams, P.kappa), np.full(n_teams, P.kappa_heim)]
    ziel = np.zeros(k); ziel[:2] = P.mu0, P.h0
    b = ziel.copy()
    if n:
        X = np.zeros((2 * n, k)); r = np.arange(n)
        X[:, 0] = 1; X[:n, 1] = 1
        X[r, 2 + heim] = 1; X[r, 2 + n_teams + gast] = -1; X[r, 2 + 2 * n_teams + heim] = 1
        X[n + r, 2 + gast] = 1; X[n + r, 2 + n_teams + heim] = -1
        y = np.r_[wert_h, wert_a].astype(float)
        w = np.tile(.5 ** (np.asarray(alter, float) / P.halbwertszeit) * vielfach, 2)
        for _ in range(30):
            lam = np.exp(X @ b)
            g = X.T @ (w * (y - lam)) - d * (b - ziel)
            schritt = np.linalg.solve((X * (w * lam)[:, None]).T @ X + np.diag(d), g)
            b = b + schritt * min(1, 1 / np.abs(schritt).max()) if np.abs(schritt).max() > 0 else b
            if np.abs(schritt).max() < 1e-7:
                break
    return Staerken(b[0], b[1], b[2:2 + n_teams], b[2 + n_teams:2 + 2 * n_teams], b[2 + 2 * n_teams:])


def erwartete_tore(m, i, j):
    return (np.exp(m.mu + m.h + m.heim[i] + m.angriff[i] - m.abwehr[j]),
            np.exp(m.mu + m.angriff[j] - m.abwehr[i]))


_K = np.arange(11)
_LOGFAK = np.cumsum(np.r_[0, np.log(_K[1:])])


def ausgang(lh, la, rho):
    """Heimsieg, Unentschieden, Auswärtssieg aus der Matrix 0:0 bis 10:10."""
    lh, la = np.atleast_1d(lh)[:, None], np.atleast_1d(la)[:, None]
    M = np.exp(_K * np.log(lh) - lh - _LOGFAK)[:, :, None] * np.exp(_K * np.log(la) - la - _LOGFAK)[:, None, :]
    lh, la = lh[:, 0], la[:, 0]
    M[:, 0, 0] *= 1 - lh * la * rho; M[:, 0, 1] *= 1 + lh * rho
    M[:, 1, 0] *= 1 + la * rho; M[:, 1, 1] *= 1 - rho
    p = np.stack([np.tril(M, -1).sum((1, 2)), np.trace(M, axis1=1, axis2=2), np.triu(M, 1).sum((1, 2))], 1)
    return p / p.sum(1, keepdims=True)


def ausfall_faktoren(ausfaelle, team, spieltag, heute, grenze=10, max_alter=7):
    """(Faktor eigene Tore, Faktor Gegentore), höchstens ±10 % je Team. Nur belegte, frische Meldungen."""
    minus = plus = 0
    for a in ausfaelle:
        alt = (heute - dt.date.fromisoformat(a["datum"])).days
        zurueck = a.get("rueckkehr") and dt.date.fromisoformat(a["rueckkehr"]) <= spieltag
        if a["team"] != team or not a.get("quelle") or not 0 <= alt <= max_alter or zurueck:
            continue
        minus += a.get("tore_minus_prozent", 0); plus += a.get("gegentore_plus_prozent", 0)
    return 1 - min(minus, grenze) / 100, 1 + min(plus, grenze) / 100
