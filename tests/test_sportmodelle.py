import datetime as dt
import numpy as np
from modell import nfl, f1
from modell.fussball import spiele_aus_fd

T = dt.date


def test_nfl_besseres_team_ist_favorit_und_zukunft_bleibt_unsichtbar():
    sp = [nfl.Spiel(T(2026, 9, 10) + dt.timedelta(7 * i), "A", "B", 14, False) for i in range(6)]
    p = nfl.prognose(sp, [("A", "B", False), ("B", "A", False)], T(2026, 12, 1), nfl.WERTE)
    assert p[0] > .7 and p[1] < .5
    spaeter = sp + [nfl.Spiel(T(2026, 12, 1), "B", "A", 50, False)]
    assert np.allclose(nfl.prognose(spaeter, [("A", "B", False)], T(2026, 12, 1), nfl.WERTE), p[:1])


def test_nfl_ohne_daten_entscheidet_nur_der_heimvorteil():
    p = nfl.prognose([], [("A", "B", False), ("A", "B", True)], T(2026, 12, 1), nfl.WERTE)
    assert .5 < p[0] < .65 and abs(p[1] - .5) < 1e-9


def test_f1_sieger_der_letzten_rennen_ist_favorit():
    r = [f1.Rennen(i, T(2026, 1, 1) + dt.timedelta(14 * i), [("a", "x", 1, 1), ("b", "y", 2, 2), ("c", "y", 3, 3)]) for i in range(8)]
    p = f1.prognose(r, [("a", "x"), ("b", "y"), ("c", "y")], f1.WERTE)
    assert abs(p.sum() - 1) < 1e-9 and p[0] > p[1] > p[2]


def test_f1_unbekannter_fahrer_bekommt_vorsichtigen_wert():
    r = [f1.Rennen(i, T(2026, 1, 1) + dt.timedelta(14 * i), [("a", "x", 1, 1), ("b", "y", 2, 2)]) for i in range(8)]
    p = f1.prognose(r, [("a", "x"), ("neu", "neues-team")], f1.WERTE)
    assert 0 < p[1] < p[0]


def test_fussball_aus_einer_quelle():
    z = {"Date": "21/12/2026", "Time": "20:00", "HomeTeam": "Chelsea", "AwayTeam": "Arsenal", "FTHG": "1", "FTAG": "2", "HxG": "1.1", "AxG": "", "HC": "8", "AC": "3",
         "B365H": "2", "B365D": "3.5", "B365A": "4"}
    s, = spiele_aus_fd([z, {**z, "FTHG": ""}])
    assert (s.heim, s.tore_a, s.xg_a, s.statistik["ecken"], s.quoten_frueh) == ("Chelsea", 2, None, (8., 3.), [(2., 3.5, 4.)])
