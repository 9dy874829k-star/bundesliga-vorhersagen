import numpy as np
from modell.tormodell import Parameter, anpassen, erwartete_tore, ausgang, ausfall_faktoren
import datetime as dt

P = Parameter(halbwertszeit=90, kappa=15, kappa_heim=200, rho=-.05, mu0=.25, h0=.2)


def saison(n_teams=6, runden=4, seed=0):
    r = np.random.default_rng(seed); staerke = np.linspace(-.5, .5, n_teams)
    h, a = map(np.array, zip(*[(i, j) for i in range(n_teams) for j in range(n_teams) if i != j] * runden))
    return h, a, r.poisson(np.exp(.25 + .2 + staerke[h] - staerke[a])), r.poisson(np.exp(.25 + staerke[a] - staerke[h]))


def test_ohne_spiele_sind_alle_teams_durchschnitt():
    leer = np.array([], int)
    m = anpassen(leer, leer, leer, leer, np.array([]), 18, P)
    lh, la = erwartete_tore(m, 0, 1)
    np.testing.assert_allclose([lh, la], [np.exp(.45), np.exp(.25)])


def test_modell_erkennt_die_reihenfolge_der_teamstaerken():
    h, a, th, ta = saison()
    m = anpassen(h, a, th, ta, np.zeros(len(h)), 6, P)
    assert list(np.argsort(m.angriff + m.abwehr)) == [0, 1, 2, 3, 4, 5]


def test_loesung_ist_ein_stationaerer_punkt():
    h, a, th, ta = saison()
    m = anpassen(h, a, th, ta, np.zeros(len(h)), 6, P)
    lh, la = erwartete_tore(m, h, a)
    g = np.array([(th - lh)[h == i].sum() + (ta - la)[a == i].sum() for i in range(6)]) - P.kappa * m.angriff
    np.testing.assert_allclose(g, 0, atol=1e-5)


def test_einzelner_kantersieg_wird_stark_gedaempft():
    e = lambda x: np.array([x])
    m = anpassen(e(0), e(1), e(8), e(0), e(0.), 4, P)
    assert 0 < m.angriff[0] < .5


def test_neuere_spiele_zaehlen_mehr_aber_alte_behalten_gewicht():
    h, a = np.array([0, 0]), np.array([1, 1])
    neu = anpassen(h, a, np.array([0, 4]), np.array([1, 1]), np.array([90., 0.]), 2, P)
    alt = anpassen(h, a, np.array([4, 0]), np.array([1, 1]), np.array([90., 0.]), 2, P)
    ohne = anpassen(h[1:], a[1:], np.array([0]), np.array([1]), np.array([0.]), 2, P)
    assert neu.angriff[0] > alt.angriff[0] > ohne.angriff[0]


def test_ausgang_ergibt_100_prozent_und_stimmt_ohne_korrektur_mit_simulation():
    p = ausgang(np.array([1.6]), np.array([1.1]), 0.)[0]
    r = np.random.default_rng(1); x, y = r.poisson(1.6, 400000), r.poisson(1.1, 400000)
    np.testing.assert_allclose(p, [(x > y).mean(), (x == y).mean(), (x < y).mean()], atol=.004)
    assert abs(p.sum() - 1) < 1e-12


def test_negative_korrektur_erhoeht_unentschieden():
    e = np.array([1.3])
    assert ausgang(e, e, -.1)[0, 1] > ausgang(e, e, 0.)[0, 1]


HEUTE = dt.date(2027, 1, 8)
def ausfall(**kw):
    return {"spieler": "X", "team": "A", "grund": "verletzt", "quelle": "https://verein.example", "datum": "2027-01-06",
            "rueckkehr": None, "tore_minus_prozent": 6, "gegentore_plus_prozent": 0, **kw}


def test_ausfaelle_werden_auf_zehn_prozent_begrenzt():
    assert ausfall_faktoren([ausfall(), ausfall(spieler="Y")], "A", HEUTE, HEUTE) == (.9, 1.0)


def test_ausfall_ohne_quelle_veraltet_oder_zurueck_zaehlt_nicht():
    for a in (ausfall(quelle=""), ausfall(datum="2026-12-31"), ausfall(rueckkehr="2027-01-08"), ausfall(team="B")):
        assert ausfall_faktoren([a], "A", HEUTE, HEUTE) == (1.0, 1.0)
