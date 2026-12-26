import numpy as np
from modell.mischung import mischen, runden, sicherheit


def test_gewicht_null_ist_markt_und_eins_ist_modell():
    m, q = np.array([.5, .3, .2]), np.array([.4, .3, .3])
    np.testing.assert_allclose(mischen(m, q, 0), q); np.testing.assert_allclose(mischen(m, q, 1), m)


def test_mischung_folgt_der_formel():
    m, q = np.array([.5, .3, .2]), np.array([.4, .3, .3]); r = m ** .2 * q ** .8
    np.testing.assert_allclose(mischen(m, q, .2), r / r.sum())


def test_rundung_ergibt_immer_genau_100():
    r = np.random.default_rng(0)
    for p in r.dirichlet([2, 2, 2], 3000):
        assert round(sum(runden(p, .1)), 6) == 100 and sum(runden(p, 5)) == 100
        assert np.all(np.abs(np.array(runden(p, .1)) - 100 * p) < .1 + 1e-9)


def test_sicherheit_niedrig_bei_wenig_spielen_grossem_abstand_oder_datenluecke():
    gut = dict(schwankung=.5, spiele=15, abstand=3, daten_ok=True)
    assert sicherheit(**gut) == "hoch"
    assert sicherheit(**{**gut, "spiele": 5}) == "niedrig"
    assert sicherheit(**{**gut, "abstand": 10}) == "niedrig"
    assert sicherheit(**{**gut, "daten_ok": False}) == "niedrig"


def test_sicherheit_ohne_markt_nie_hoch():
    assert sicherheit(schwankung=.5, spiele=15, abstand=None, daten_ok=True) == "mittel"


def test_sicherheit_mittel_ab_fuenf_punkten_abstand_zum_markt():
    assert sicherheit(schwankung=0, spiele=15, abstand=5, daten_ok=True) == "mittel"
    assert sicherheit(schwankung=0, spiele=15, abstand=4.9, daten_ok=True) == "hoch"
