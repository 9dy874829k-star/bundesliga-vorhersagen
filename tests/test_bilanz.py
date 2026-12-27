import datetime as dt
from betrieb import bilanz

J = dt.datetime(2026, 12, 27, 18, 0, tzinfo=bilanz.BERLIN)
iso = lambda h: (J + dt.timedelta(hours=h)).isoformat(timespec="minutes")


def k(nr="nfl-1", p=(.75, .25), in_h=2, zeit_h=-1, stufe="hoch", markt=True):
    return {"id": nr, "liga": "nfl", "heim": "Vikings", "gast": "Commanders", "anstoss": iso(in_h), "zeit": iso(zeit_h), "p": list(p), "stufe": stufe, "markt": markt}


def test_nur_ereignisse_der_rechnerliste_ab_70_prozent():
    z = bilanz.erfasse({}, [k("a"), k("b", (.69, .31)), k("c", stufe="mittel"), k("d", markt=False), k("e", (.05, .1, .85))], J)
    assert set(z["offen"]) == {"a", "e"} and z["offen"]["a"]["tipp"] == 0 and z["offen"]["e"]["tipp"] == 2 and z["seit"] == "2026-12-27"


def test_letzter_stand_vor_beginn_zaehlt_und_wird_danach_nicht_mehr_geaendert():
    z = bilanz.erfasse({}, [k(p=(.75, .25))], J); z = bilanz.erfasse(z, [k(p=(.8, .2))], J)
    assert z["offen"]["nfl-1"]["p"] == .8
    spaeter = J + dt.timedelta(hours=3)
    assert bilanz.erfasse(z, [k(p=(.1, .9))], spaeter)["offen"]["nfl-1"]["p"] == .8
    assert bilanz.erfasse(z, [k(p=(.6, .4))], J)["offen"] == {}      # vor Beginn unter 70 % gefallen


def test_nach_beginn_berechnete_werte_zaehlen_nie():
    assert bilanz.erfasse({}, [k(in_h=-2, zeit_h=-1)], J)["offen"] == {} and set(bilanz.erfasse({}, [k(in_h=-2, zeit_h=-3)], J)["offen"]) == {"nfl-1"}


def test_auswerten_richtig_falsch_und_nie_doppelt():
    z = bilanz.erfasse({}, [k("a", in_h=-4, zeit_h=-5), k("b", in_h=-4, zeit_h=-5)], J)
    z = bilanz.auswerten(z, {"a": (0, [24, 17]), "b": (1, None)}, J)
    assert [(x["id"], x["richtig"], x["stand"]) for x in z["fertig"]] == [("a", True, [24, 17]), ("b", False, None)] and z["offen"] == {}
    z = bilanz.auswerten(bilanz.erfasse(z, [k("a", in_h=-4, zeit_h=-5)], J), {"a": (0, None)}, J)
    assert len(z["fertig"]) == 2 and z["offen"] == {}


def test_ohne_ergebnis_nach_14_tagen_nicht_gewertet():
    z = bilanz.erfasse({}, [k(in_h=-4, zeit_h=-5)], J)
    assert bilanz.auswerten(z, {}, J + dt.timedelta(days=5))["offen"] and (s := bilanz.auswerten(z, {}, J + dt.timedelta(days=20))) and not s["offen"] and s["ohne"] == ["nfl-1"]


def fertig(n, richtig, p=.8):
    return [{"id": str(i), "liga": "nfl", "heim": "A", "gast": "B", "anstoss": iso(-i), "tipp": 0, "p": p, "y": 0 if i < richtig else 1, "richtig": i < richtig, "stand": None} for i in range(n)]


def test_vor_30_ereignissen_keine_quote():
    s = bilanz.fuer_seite({"seit": "2026-12-27", "offen": {}, "fertig": fertig(29, 25), "ohne": []}, J)
    assert (s["gewertet"], s["richtig"], s["falsch"], s["noetig"]) == (29, 25, 4, 30) and s["quote"] is None and s["stufen"] is None


def test_ab_30_ereignissen_quote_mit_spanne_und_vergleich():
    s = bilanz.fuer_seite({"seit": "2026-12-27", "offen": {}, "fertig": fertig(40, 32), "ohne": []}, J)
    assert s["quote"] == 80 and s["erwartet"] == 80 and s["spanne"][0] < 80 < s["spanne"][1] and s["stufen"][1] == {"von": 80, "bis": 90, "gewertet": 40, "richtig": 32} and s["ligen"] == [{"liga": "nfl", "gewertet": 40, "richtig": 32}]
    assert s["letzte"][0]["anstoss"] > s["letzte"][-1]["anstoss"]
