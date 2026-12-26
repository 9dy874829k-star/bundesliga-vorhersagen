import datetime as dt
from modell.daten import BERLIN
from betrieb.planung import auftrag, quoten_erlaubt, offene_endwerte


def t(s):
    return dt.datetime.fromisoformat(s).replace(tzinfo=BERLIN)


def spiel(id=1, anstoss="2027-01-09T15:30", liga="bl1", beendet=False):
    return {"id": id, "liga": liga, "anstoss": t(anstoss).isoformat(), "beendet": beendet}


def z(taeglich="2027-01-08T17:50", bl1=None, final=None):
    return {"letzte": {"taeglich": t(taeglich).isoformat(), "stuendlich": {"bl1": t(bl1).isoformat()} if bl1 else {}}, "final": final or {}}


def test_taeglicher_lauf_ab_17_47_und_zweiter_versuch_nur_wenn_der_erste_fehlt():
    assert not auftrag(t("2027-01-07T17:46"), [], z("2027-01-06T17:50")).taeglich
    assert auftrag(t("2027-01-07T17:47"), [], z("2027-01-06T17:50")).taeglich
    assert not auftrag(t("2027-01-07T18:12"), [], z("2027-01-07T17:49")).taeglich
    assert auftrag(t("2027-01-07T18:12"), [], z("2027-01-06T17:50")).taeglich


def test_erster_start_ohne_zustand_ist_ein_tageslauf():
    assert auftrag(t("2027-01-07T09:00"), [], {}).taeglich


def test_stuendlich_nur_fuer_ligen_die_heute_spielen_und_bis_zum_letzten_anpfiff():
    s = [spiel(), spiel(2, "2027-01-15T18:30", "bl2")]
    assert auftrag(t("2027-01-09T10:06"), s, z()).ligen == set()
    assert auftrag(t("2027-01-09T10:07"), s, z()).ligen == {"bl1"}
    assert auftrag(t("2027-01-09T10:40"), s, z(bl1="2027-01-09T10:08")).ligen == set()
    assert auftrag(t("2027-01-09T11:07"), s, z(bl1="2027-01-09T10:08")).ligen == {"bl1"}
    assert auftrag(t("2027-01-09T15:31"), s, z(bl1="2027-01-09T10:08")).ligen == set()


def test_endwert_ab_35_minuten_vorher_genau_einmal():
    s = [spiel()]
    assert auftrag(t("2027-01-09T14:54"), s, z()).final == set()
    assert auftrag(t("2027-01-09T14:55"), s, z()).final == {1}
    assert auftrag(t("2027-01-09T15:20"), s, z(final={"1": {"anstoss": s[0]["anstoss"]}})).final == set()
    assert auftrag(t("2027-01-09T15:30"), s, z()).final == set()


def test_nach_verlegung_wird_ein_neuer_endwert_berechnet():
    alt = {"1": {"anstoss": t("2027-01-02T15:30").isoformat()}}
    assert auftrag(t("2027-01-09T15:00"), [spiel()], z(final=alt)).final == {1}


def test_endwert_am_tag_der_zeitumstellung():
    # Umstellung auf Sommerzeit am 28.03.2027: 13:30 Uhr Ortszeit = 11:30 UTC
    s = [spiel(anstoss="2027-03-28T13:30")]
    utc = lambda h, m: dt.datetime(2027, 3, 28, h, m, tzinfo=dt.timezone.utc)
    assert auftrag(utc(10, 54), s, z()).final == set() and auftrag(utc(10, 56), s, z()).final == {1}
    assert auftrag(utc(15, 46), s, z("2027-03-27T17:50")).taeglich is False
    assert auftrag(utc(15, 47), s, z("2027-03-27T17:50")).taeglich is True


def test_quotenbudget():
    j = t("2027-01-09T12:00"); vor1h, vor2h = (j - dt.timedelta(hours=h) for h in (1, 2))
    assert quoten_erlaubt(None, False, vor1h, j, 10)
    assert quoten_erlaubt(200, False, vor1h, j, 10)
    assert not quoten_erlaubt(79, False, vor1h, j, 10)
    assert quoten_erlaubt(79, False, vor2h, j, 10)
    assert not quoten_erlaubt(10, False, vor2h, j, 10)     # Rest ist fuer Endwerte reserviert
    assert quoten_erlaubt(1, True, vor1h, j, 10) and not quoten_erlaubt(0, True, vor1h, j, 10)


def test_offene_endwerte_zaehlt_je_liga_und_anstoss_im_laufenden_monat():
    s = [spiel(1), spiel(2), spiel(3, "2027-01-09T18:30"), spiel(4, liga="bl2"), spiel(5, "2027-02-01T15:30"), spiel(6, "2027-01-08T20:30")]
    assert offene_endwerte(s, t("2027-01-09T12:00")) == 3
