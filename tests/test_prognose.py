import datetime as dt
import numpy as np
from modell import daten, rueckblick
from modell.prognose import prognose, schwankung, anzeige
from modell.tormodell import Parameter
from modell.zusatz import merkmale, anwenden

P = Parameter(90, 15, 200, -.05, .25, .2)


def spiele(n=60):
    r = np.random.default_rng(3); aus = []
    for k in range(n):
        t = dt.datetime(2026, 8, 28, 15, 30, tzinfo=daten.BERLIN) + dt.timedelta(days=k // 3)
        i, j = r.choice(6, 2, replace=False)
        st = {s: tuple(map(float, r.poisson(5, 2))) for s in daten.STATISTIKEN}
        aus.append(daten.Spiel(f"T{i}", f"T{j}", t, t.date(), int(r.poisson(1.6)), int(r.poisson(1.2)), 1.5, 1.1, st, [], []))
    return aus


def test_prognose_rechnet_genau_wie_der_rueckblicktest():
    s = spiele(); z = s[-1]
    erwartet = anwenden(rueckblick.vorwaerts(s, P, "schluss", .7).lam, merkmale(s, "schluss")["ecken"], .06)[-1]
    lam = prognose(s, [(z.heim, z.gast)], z.anstoss.date(), P, .06, .7)
    np.testing.assert_allclose(lam[0], erwartet, rtol=1e-6)


def test_prognose_ignoriert_spiele_ab_dem_stichtag():
    s = spiele(); t = s[30].anstoss.date()
    np.testing.assert_allclose(prognose(s, [("T0", "T1")], t, P, .06, 0),
                               prognose([x for x in s if x.bekannt_ab < t], [("T0", "T1")], t, P, .06, 0))


def test_schwankung_ist_wiederholbar_und_entspricht_der_streuung_der_neuziehungen():
    s = spiele(); b, t = [("T0", "T1"), ("T2", "T3")], dt.date(2027, 1, 1)
    x = schwankung(s, b, t, P, .06, 0, n=100)
    np.testing.assert_array_equal(x, schwankung(s, b, t, P, .06, 0, n=100))
    assert np.all((x > .5) & (x < 20))


def test_schwankung_ohne_spiele_ist_unbegrenzt():
    assert np.isinf(schwankung([], [("T0", "T1")], dt.date(2027, 1, 1), P, .06, 0)[0])


def test_anzeige_nach_tagen_bis_zum_anpfiff():
    p = np.array([.523, .251, .226])
    assert anzeige(p, 7) == {"art": "genau", "prozent": [52.3, 25.1, 22.6]}
    assert anzeige(p, 8) == {"art": "ungefähr", "prozent": [50, 25, 25]}
    assert anzeige(p, 21)["art"] == "ungefähr" and anzeige(p, 22) is None
