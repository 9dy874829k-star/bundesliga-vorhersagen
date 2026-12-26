import datetime as dt
import pytest
from modell.daten import BERLIN, UnbekannterVerein, VEREINE
from betrieb.quellen import lies_quoten, lies_ersatzquoten, lies_spielplan
from betrieb.namen import KURZ, verein_aus_quoten

J = dt.datetime(2027, 1, 8, 12, tzinfo=BERLIN)


def anbieter(key, h=2.0, d=3.5, a=4.0, stand="2027-01-08T10:55:00Z", heim="Borussia Dortmund", gast="FSV Mainz 05"):
    return {"key": key, "last_update": stand, "markets": [{"key": "h2h", "last_update": stand, "outcomes": [
        {"name": gast, "price": a}, {"name": heim, "price": h}, {"name": "Draw", "price": d}]}]}


def ereignis(anb, start="2027-01-08T19:30:00Z", heim="Borussia Dortmund", gast="FSV Mainz 05"):
    return {"commence_time": start, "home_team": heim, "away_team": gast, "bookmakers": anb}


K = ("Borussia Dortmund", "1. FSV Mainz 05")


def test_quoten_werden_dem_richtigen_ausgang_zugeordnet():
    q = lies_quoten([ereignis([anbieter(k) for k in "abc"])], J)[K]
    assert q["anbieter"] == 3 and q["quote"] == [2.0, 3.5, 4.0] and q["p"][0] > q["p"][1] > q["p"][2]
    assert abs(sum(q["p"]) - 1) < 1e-6


def test_veraltete_quoten_und_wettboersen_zaehlen_nicht():
    alt = anbieter("c", stand="2027-01-07T10:00:00Z")
    assert K not in lies_quoten([ereignis([anbieter("a"), anbieter("b"), alt])], J)
    assert K not in lies_quoten([ereignis([anbieter("a"), anbieter("b"), anbieter("betfair_ex_eu")])], J)


def test_quoten_laufender_spiele_werden_ignoriert():
    assert lies_quoten([ereignis([anbieter(k) for k in "abc"], start="2027-01-08T10:59:00Z")], J) == {}


def test_unbekannter_verein_in_den_quoten_bricht_ab():
    with pytest.raises(UnbekannterVerein, match="Phantasia"):
        lies_quoten([ereignis([], heim="Phantasia 07")], J)


@pytest.mark.parametrize("name,soll", [("Bayern Munich", "FC Bayern München"), ("Borussia Monchengladbach", "Borussia Mönchengladbach"),
    ("Bayer Leverkusen", "Bayer 04 Leverkusen"), ("1. FC Köln", "1. FC Köln"), ("Hertha Berlin", "Hertha BSC"), ("Union Berlin", "1. FC Union Berlin"),
    ("SpVgg Greuther Fürth", "SpVgg Greuther Fürth"), ("FC St. Pauli", "FC St. Pauli"), ("Arminia Bielefeld", "DSC Arminia Bielefeld")])
def test_uebliche_schreibweisen(name, soll):
    assert verein_aus_quoten(name) == soll


def test_jeder_verein_hat_kurzname_und_eindeutiges_kuerzel():
    assert set(KURZ) == set(VEREINE.values()) and len({k for _, k in KURZ.values()}) == len(KURZ)


def test_ersatzquoten_nur_wenn_hoechstens_24_stunden_alt():
    z = {"Div": "D1", "HomeTeam": "Dortmund", "AwayTeam": "Mainz", **{b + k: q for b in ("B365", "BW", "PP") for k, q in zip("HDA", ("2", "3.5", "4"))}}
    assert lies_ersatzquoten([z, {**z, "Div": "E0", "HomeTeam": "Arsenal"}], J - dt.timedelta(hours=23), J)[K]["anbieter"] == 3
    assert lies_ersatzquoten([z], J - dt.timedelta(hours=25), J) == {}


def test_spielplan_enthaelt_nur_das_noetige():
    m = {"matchID": 5, "matchDateTimeUTC": "2027-01-08T19:30:00Z", "matchIsFinished": True, "group": {"groupOrderID": 15},
         "team1": {"teamName": K[0]}, "team2": {"teamName": K[1]}, "matchResults": [{"resultTypeID": 2, "pointsTeam1": 2, "pointsTeam2": 1}]}
    assert lies_spielplan([m], "bl1") == [{"id": 5, "liga": "bl1", "spieltag": 15, "anstoss": "2027-01-08T20:30:00+01:00",
                                          "heim": K[0], "gast": K[1], "beendet": True, "ergebnis": [2, 1]}]
