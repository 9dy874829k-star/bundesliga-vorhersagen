import datetime as dt
from betrieb import warten
from modell.daten import BERLIN

J = dt.datetime(2027, 1, 9, 14, 0, tzinfo=BERLIN)
s = lambda i, m, beendet=False: {"id": i, "liga": "bl1", "anstoss": (J + dt.timedelta(minutes=m)).isoformat(), "beendet": beendet}


def test_wartet_auf_das_naechste_fenster():
    assert warten.sekunden(J, [s(1, 90), s(2, 270)], {}) == 60 * (90 - 32)      # im Fenster von 35 Minuten, mit etwas Abstand


def test_wartet_nicht_zu_lange_und_nicht_auf_fertiges():
    assert warten.sekunden(J, [s(1, 180)], {}) is None and warten.sekunden(J, [s(1, 60, True)], {}) is None
    assert warten.sekunden(J, [s(1, 60)], {"final": {"1": {"anstoss": s(1, 60)["anstoss"]}}}) is None


def test_im_fenster_sofort():
    assert warten.sekunden(J, [s(1, 20)], {}) == 0 and warten.sekunden(J, [s(1, -5)], {}) is None
