import numpy as np
from modell.masse import logloss, brier, differenz_intervall, kalibrierung


def test_gleichverteilung_hat_logloss_1_0986():
    assert round(logloss(np.full((4, 3), 1 / 3), np.array([0, 1, 2, 0])).mean(), 4) == 1.0986


def test_brier_perfekt_null_und_ganz_falsch_zwei():
    assert list(brier(np.array([[1, 0, 0], [0, 0, 1.]]), np.array([0, 0]))) == [0, 2]


def test_intervall_schliesst_null_aus_bei_klarem_und_ein_bei_keinem_unterschied():
    r = np.random.default_rng(0); g = np.repeat(np.arange(100), 5)
    _, u, o = differenz_intervall(r.normal(.5, 1, 500), g); assert u > 0
    _, u, o = differenz_intervall(r.normal(0, 1, 500) - 0, g); assert u < 0 < o


def test_intervall_beruecksichtigt_abhaengige_spiele_eines_spieltags():
    r = np.random.default_rng(0); d = np.repeat(r.normal(0, 1, 50), 10)
    _, u1, o1 = differenz_intervall(d, np.repeat(np.arange(50), 10)); _, u2, o2 = differenz_intervall(d, np.arange(500))
    assert o1 - u1 > 2 * (o2 - u2)


def test_kalibrierung_vergleicht_vorhersage_mit_eintritt():
    p = np.tile([.6, .25, .15], (100, 1)); y = np.array([0] * 60 + [1] * 25 + [2] * 15)
    k = {round(z["vorhergesagt"], 2): z for z in kalibrierung(p, y)}
    assert abs(k[.6]["eingetreten"] - .6) < 1e-9 and k[.6]["n"] == 100
