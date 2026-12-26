"""Vorhersage kommender Spiele mit denselben Bausteinen wie im Rückblicktest."""
import numpy as np
from .mischung import runden
from .rueckblick import felder, leistungswerte
from .tormodell import anpassen, ausgang, erwartete_tore
from .zusatz import anwenden


def _schaetzer(spiele, begegnungen, stichtag, P, gamma_ecken, xg_anteil, daempfung=6):
    """Gibt eine Funktion zurück, die für gegebene Spielgewichte die erwarteten Tore schätzt."""
    spiele = [s for s in spiele if s.bekannt_ab < stichtag]
    teams = {t: i for i, t in enumerate(sorted({t for s in spiele for t in (s.heim, s.gast)} | {t for b in begegnungen for t in b}))}
    i, j = np.array([[teams[t] for t in b] for b in begegnungen]).T
    if not spiele:
        leer = np.array([], int)
        return 0, lambda v: np.stack(erwartete_tore(anpassen(leer, leer, leer, leer, leer, len(teams), P), i, j), 1)
    _, _, _, tore, xg, bekannt = felder(spiele)
    h, a = (np.array([teams[getattr(s, k)] for s in spiele]) for k in ("heim", "gast"))
    w = leistungswerte(tore, xg, xg_anteil) if xg_anteil else tore
    e = np.array([s.statistik["ecken"] for s in spiele]); e = np.nan_to_num(e.astype(float))
    alter, hh, diff = stichtag.toordinal() - bekannt, np.r_[h, a], np.r_[e[:, 0] - e[:, 1], e[:, 1] - e[:, 0]]

    def schaetze(v):
        m = anpassen(h, a, w[:, 0], w[:, 1], alter, len(teams), P, v)
        vv = np.r_[v, v]
        r = np.bincount(hh, vv * diff, len(teams)) / (np.bincount(hh, vv, len(teams)) + daempfung)
        return anwenden(np.stack(erwartete_tore(m, i, j), 1), r[i] - r[j], gamma_ecken)
    return len(spiele), schaetze


def prognose(spiele, begegnungen, stichtag, P, gamma_ecken, xg_anteil):
    n, f = _schaetzer(spiele, begegnungen, stichtag, P, gamma_ecken, xg_anteil)
    return f(np.ones(n))


def schwankung(spiele, begegnungen, stichtag, P, gamma_ecken, xg_anteil, n=500, seed=1):
    """Größte Standardabweichung der drei Prozente (in Punkten) bei n Neuziehungen der Saisonspiele."""
    k, f = _schaetzer(spiele, begegnungen, stichtag, P, gamma_ecken, xg_anteil)
    if not k:
        return np.full(len(begegnungen), np.inf)
    r = np.random.default_rng(seed)
    z = np.array([ausgang(*f(np.bincount(r.integers(k, size=k), minlength=k).astype(float)).T, P.rho) for _ in range(n)])
    return 100 * z.std(0).max(1)


def anzeige(p, tage):
    if tage > 21:
        return None
    return {"art": "genau", "prozent": runden(p, .1)} if tage <= 7 else {"art": "ungefähr", "prozent": [int(x) for x in runden(p, 5)]}
