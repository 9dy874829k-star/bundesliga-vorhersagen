import datetime as dt
import pytest
from modell import daten


def fd(heim="Dortmund", gast="Mainz", tore=("2", "1"), datum="08/01/2027", **kw):
    return {"Date": datum, "HomeTeam": heim, "AwayTeam": gast, "FTHG": tore[0], "FTAG": tore[1],
            "HS": "10", "AS": "8", "HST": "5", "AST": "3", "HC": "6", "AC": "2",
            "HY": "1", "AY": "2", "HR": "0", "AR": "1", **kw}


def ol(heim="Borussia Dortmund", gast="1. FSV Mainz 05", tore=(2, 1), utc="2027-01-08T19:30:00Z", fertig=True, id=1):
    erg = [{"resultTypeID": 2, "pointsTeam1": tore[0], "pointsTeam2": tore[1]}] if fertig else []
    return {"matchID": id, "matchDateTimeUTC": utc, "matchIsFinished": fertig,
            "team1": {"teamName": heim}, "team2": {"teamName": gast}, "matchResults": erg}


def test_unbekannter_verein_bricht_ab():
    with pytest.raises(daten.UnbekannterVerein, match="FC Unbekannt"):
        daten.abgleichen([fd(heim="FC Unbekannt")], [ol()])


def test_uebereinstimmendes_spiel_wird_verwendet():
    spiele, meldungen = daten.abgleichen([fd(HxG="1.8", AxG="0.9")], [ol()])
    s, = spiele
    assert (s.heim, s.gast, s.tore_h, s.tore_a, s.xg_h) == ("Borussia Dortmund", "1. FSV Mainz 05", 2, 1, 1.8)
    assert meldungen == []


def test_fehlendes_xg_ist_none():
    assert daten.abgleichen([fd(HxG="", AxG="")], [ol()])[0][0].xg_h is None


def test_widerspruch_beim_ergebnis_schliesst_spiel_aus():
    spiele, meldungen = daten.abgleichen([fd(tore=("1", "1"))], [ol(tore=(0, 2))])
    assert spiele == []
    assert "Widerspruch" in meldungen[0]


def test_spiel_nur_in_einer_quelle_wird_gemeldet_und_nicht_verwendet():
    spiele, meldungen = daten.abgleichen([fd()], [ol(fertig=False)])
    assert spiele == [] and "nur in Football-Data" in meldungen[0]
    spiele, meldungen = daten.abgleichen([], [ol()])
    assert spiele == [] and "nur in OpenLigaDB" in meldungen[0]


def test_doppeltes_spiel_bricht_ab():
    with pytest.raises(daten.DatenFehler, match="doppelt"):
        daten.abgleichen([fd(), fd()], [ol()])


def test_anstoss_in_deutscher_zeit_im_winter_und_sommer():
    w = daten.abgleichen([fd()], [ol()])[0][0]
    s = daten.abgleichen([fd(datum="08/05/2027")], [ol(utc="2027-05-08T18:30:00Z")])[0][0]
    assert w.anstoss.hour == 20 and s.anstoss.hour == 20


def test_abweichendes_datum_zaehlt_erst_ab_dem_spaeteren():
    spiele, meldungen = daten.abgleichen([fd(datum="10/01/2027")], [ol()])
    assert spiele[0].bekannt_ab == dt.date(2027, 1, 10)
    assert "Datum" in meldungen[0]


def test_anbieterquoten_getrennt_nach_frueh_und_schluss_ohne_sammelspalten():
    z = fd(B365H="2.0", B365D="3.5", B365A="4.0", B365CH="1.9", B365CD="3.6", B365CA="4.2",
           MaxH="2.1", MaxD="3.7", MaxA="4.3", AvgCH="2", AvgCD="3", AvgCA="4", BFEH="2", BFED="3", BFEA="4",
           BWH="", BWD="", BWA="")
    s = daten.abgleichen([z], [ol()])[0][0]
    assert s.quoten_frueh == [(2.0, 3.5, 4.0)]
    assert s.quoten_schluss == [(1.9, 3.6, 4.2)]


def test_quotenstand_freitag_fuers_wochenende_dienstag_unter_der_woche():
    # Fr 08.01.2027 bis Mo 11.01. -> Freitag; Di 12.01. bis Do 14.01. -> Dienstag
    f, d = dt.date(2027, 1, 8), dt.date(2027, 1, 12)
    assert [daten.quotenstand(f + dt.timedelta(n)) for n in range(7)] == [f] * 4 + [d] * 3


def test_am_gruenen_tisch_gewertetes_spiel_wird_ausgeschlossen():
    z = fd(heim="Union Berlin", gast="Bochum", tore=("0", "2"), datum="14/12/2024")
    m = ol(heim="1. FC Union Berlin", gast="VfL Bochum", tore=(0, 2), utc="2024-12-14T14:30:00Z")
    spiele, meldungen = daten.abgleichen([z], [m])
    assert spiele == [] and "grünen Tisch" in meldungen[0]


def test_endstand_ohne_jede_spielstatistik_wird_als_verdaechtig_ausgeschlossen():
    z = fd(**{k: "" for k in ("HS", "AS", "HST", "AST", "HC", "AC", "HY", "AY", "HR", "AR")})
    spiele, meldungen = daten.abgleichen([z], [ol()])
    assert spiele == [] and "ohne Spielstatistik" in meldungen[0]
