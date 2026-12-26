import dataclasses, datetime as dt
import numpy as np
from modell import daten
from modell.zusatz import merkmale, anwenden

STAT = {k: (5., 5.) for k in daten.STATISTIKEN}
def sp(tag, h, a, **st):
    t = dt.datetime(2026, 9, tag, 15, 30, tzinfo=daten.BERLIN)
    return daten.Spiel(h, a, t, t.date(), 1, 1, None, None, {**STAT, **st}, [], [])


def test_schussstarkes_team_erhaelt_positives_merkmal():
    s = [sp(1, "A", "B", schuesse_aufs_tor=(9., 1.)), sp(5, "A", "B")]
    x = merkmale(s, "schluss")["schuesse_aufs_tor"]
    assert x[0] == 0 and x[1] > 0


def test_merkmal_kennt_das_eigene_und_spaetere_spiele_nicht():
    s = [sp(1, "A", "B", ecken=(9., 1.)), sp(5, "A", "B"), sp(9, "B", "A")]
    m = s[:1] + [dataclasses.replace(z, statistik={**STAT, "ecken": (20., 0.)}) for z in s[1:]]
    np.testing.assert_array_equal(merkmale(s, "schluss")["ecken"][:2], merkmale(m, "schluss")["ecken"][:2])


def test_ruhetage_differenz_ist_begrenzt_und_ohne_vorspiel_null():
    s = [sp(1, "A", "C"), sp(5, "B", "D"), sp(8, "A", "B"), sp(30, "A", "E"), ]
    x = merkmale(s, "schluss")["ruhetage"]
    assert x[0] == 0 and x[2] == 7 - 3 and x[3] == 0


def test_anwenden_verschiebt_beide_torerwartungen_gegenlaeufig():
    np.testing.assert_allclose(anwenden(np.array([[1.5, 1.2]]), np.array([2.]), .1), [[1.5 * np.exp(.2), 1.2 * np.exp(-.2)]])
