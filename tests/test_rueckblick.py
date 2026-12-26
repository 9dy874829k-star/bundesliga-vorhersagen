import datetime as dt, dataclasses
import numpy as np, pytest
from modell import daten, rueckblick
from modell.tormodell import Parameter

P = Parameter(90, 15, 200, -.05, .25, .2)


def spiele(n=60):
    r = np.random.default_rng(3); aus = []
    for k in range(n):
        t = dt.datetime(2026, 8, 28, 15, 30, tzinfo=daten.BERLIN) + dt.timedelta(days=k // 3 * 1)
        i, j = r.choice(6, 2, replace=False)
        aus.append(daten.Spiel(f"T{i}", f"T{j}", t, t.date(), int(r.poisson(1.6)), int(r.poisson(1.2)), 1.5, 1.1, {}, [], []))
    return aus


@pytest.mark.parametrize("stand", ["schluss", "frueh"])
def test_vorhersage_aendert_sich_nicht_wenn_spaetere_ergebnisse_geaendert_werden(stand):
    s = spiele(); vorher = rueckblick.vorwaerts(s, P, stand)
    for k in (20, 40):
        tag = s[k].anstoss.date()
        manip = [dataclasses.replace(x, tore_h=9, tore_a=0) if x.anstoss.date() >= tag else x for x in s]
        nachher = rueckblick.vorwaerts(manip, P, stand)
        bis = [i for i, x in enumerate(s) if x.anstoss.date() <= tag]
        np.testing.assert_array_equal(vorher.lam[bis], nachher.lam[bis])


def test_frueher_stand_kennt_keine_spiele_nach_der_quotensammlung():
    s = spiele(); fr = dt.date(2026, 9, 11)   # Freitag
    manip = [dataclasses.replace(x, tore_h=9) if x.anstoss.date() >= fr else x for x in s]
    a, b = (rueckblick.vorwaerts(x, P, "frueh").lam for x in (s, manip))
    we = [i for i, x in enumerate(s) if fr <= x.anstoss.date() <= fr + dt.timedelta(3)]
    np.testing.assert_array_equal(a[we], b[we])


def test_fruehere_ergebnisse_wirken_sich_aus():
    s = spiele(); manip = [dataclasses.replace(s[0], tore_h=9)] + s[1:]
    assert not np.allclose(rueckblick.vorwaerts(s, P, "schluss").lam[-1], rueckblick.vorwaerts(manip, P, "schluss").lam[-1])


def test_abschlusstest_laesst_sich_nur_einmal_ausfuehren(tmp_path):
    f = tmp_path / "x.json"; rueckblick.einmalig_schreiben(f, {"a": 1})
    with pytest.raises(FileExistsError):
        rueckblick.einmalig_schreiben(f, {"a": 2})
