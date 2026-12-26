import numpy as np
from modell.markt import shin, marktwahrscheinlichkeit


def test_shin_ergibt_100_prozent():
    assert abs(shin((1.5, 4.2, 6.5)).sum() - 1) < 1e-9


def test_shin_ohne_marge_aendert_nichts():
    np.testing.assert_allclose(shin((2.0, 4.0, 4.0)), [.5, .25, .25], atol=1e-9)


def test_shin_nimmt_aussenseitern_relativ_mehr_weg_als_proportional():
    q = np.array([1.3, 5.5, 10.0]); prop = (1 / q) / (1 / q).sum(); p = shin(q)
    assert p[0] > prop[0] and p[2] < prop[2]


def test_shin_kehrt_das_shin_modell_um():
    p, z = np.array([.6, .25, .15]), .03
    roh = np.sqrt(z * p + (1 - z) * p ** 2)
    pi = roh * roh.sum()          # Shin: pi_k = sqrt(z p_k + (1-z) p_k^2) * sqrt(Summe pi)
    np.testing.assert_allclose(shin(1 / pi), p, atol=1e-7)


def test_weniger_als_drei_anbieter_ist_nicht_verfuegbar():
    assert marktwahrscheinlichkeit([(2, 3.5, 4)] * 2) is None


def test_median_ist_robust_gegen_einen_ausreisser():
    p = marktwahrscheinlichkeit([(2, 3.5, 4)] * 4 + [(9, 3.5, 1.3)])
    np.testing.assert_allclose(p, shin((2, 3.5, 4)), atol=1e-9)
