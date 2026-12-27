import datetime as dt
from betrieb import live

U = dt.timezone.utc
J = dt.datetime(2026, 12, 27, 20, 0, tzinfo=U)
vor = lambda m: (J - dt.timedelta(minutes=m)).isoformat()


def roh(nr, h, g, stand=None, ende=False):
    return {"id": nr * 16, "home_team": h, "away_team": g, "completed": ende, "last_update": "2026-12-27T19:59:00Z" if stand else None,
            "scores": [{"name": g, "score": str(stand[1])}, {"name": h, "score": str(stand[0])}] if stand else None}


class Q:
    def __init__(self, *antworten): self.antworten, self.abrufe = list(antworten), []
    def spielstaende(self, liga, tage=None):
        self.abrufe.append((liga, tage)); a = self.antworten.pop(0)
        if isinstance(a, Exception): raise a
        return a


def test_punkte_werden_nach_namen_zugeordnet_nicht_nach_reihenfolge():
    s = live.lies("nba", [roh("a", "Clippers", "Grizzlies", (17, 28)), roh("b", "X", "Y")])
    assert s == {"nba-" + "a" * 12: {"p": [17, 28], "ende": False, "stand": "2026-12-27T19:59:00Z"}}


def test_laufend_nur_begonnene_nicht_beendete_spiele():
    t = [{"id": "nba-1", "anstoss": vor(30)}, {"id": "nba-2", "anstoss": vor(-30)}, {"id": "nba-3", "anstoss": vor(600)}, {"id": "nfl-4", "anstoss": vor(100)}, {"id": "epl-5", "anstoss": vor(10)}]
    assert live.laufend(t, {"nfl-4": {"ende": True}}, J) == {"nba": ["nba-1"], "epl": ["epl-5"]}      # OpenLigaDB trägt die Premier League oft erst am nächsten Tag ein


def test_takt_verteilt_das_tagesbudget_auf_die_spielminuten():
    assert live.takt(600, 60) == 10 and live.takt(60, 60) == 5 and live.takt(601, 60) == 11
    assert live.takt(600, 0) is None and live.takt(600, -3) is None and live.takt(600, 5) is None      # seltener als stündlich lohnt nicht


def test_tagesbudget_schont_die_vorhersagen():
    assert live.tagesbudget(rest=450, bedarf=100, heute=0, jetzt=J) == 70          # 350 auf 5 Tage
    assert live.tagesbudget(rest=420, bedarf=100, heute=30, jetzt=J) == 40         # 30 davon heute schon genutzt
    assert live.tagesbudget(rest=80, bedarf=100, heute=0, jetzt=J) < 0


def test_minuten_zaehlen_gleichzeitige_spiele_einer_liga_nur_einmal():
    t = [{"id": "nfl-1", "anstoss": J.isoformat()}, {"id": "nfl-2", "anstoss": J.isoformat()}, {"id": "nba-3", "anstoss": (J + dt.timedelta(hours=3)).isoformat()}]
    assert live.minuten(t, {}, J) == live.LAENGE["nfl"] + 60      # NBA nur bis Mitternacht UTC


def test_schritt_merkt_stand_und_verbrauch():
    t = [{"id": "nba-" + "a" * 12, "anstoss": vor(30)}]
    z = live.schritt({}, t, Q(([roh("a", "H", "G", (3, 2))], 440)), J)
    assert z["spiele"]["nba-" + "a" * 12]["p"] == [3, 2] and z["rest"] == 440 and z["verbraucht"] == 1 and z["tag"] == "2026-12-27" and not z["fehler"]


def test_verschwundenes_spiel_wird_einmal_mit_ergebnissen_nachgefragt():
    i = "nba-" + "a" * 12; t = [{"id": i, "anstoss": vor(150)}]
    q = Q(([roh("a", "H", "G", (99, 90))], 440), ([], 439), ([roh("a", "H", "G", (101, 99), True)], 437))
    z = live.schritt({}, t, q, J); z = live.schritt(z, t, q, J); assert z["spiele"][i]["p"] == [99, 90]
    z = live.schritt(z, t, q, J)
    assert q.abrufe == [("nba", None), ("nba", None), ("nba", 1)] and z["spiele"][i] == {"p": [101, 99], "ende": True, "stand": "2026-12-27T19:59:00Z"} and z["verbraucht"] == 4


def test_ausfall_behaelt_den_letzten_stand():
    t = [{"id": "nba-" + "a" * 12, "anstoss": vor(30)}]; q = Q(([roh("a", "H", "G", (3, 2))], 440), live.QuellenFehler("weg"))
    z = live.schritt(live.schritt({}, t, q, J), t, q, J)
    assert z["spiele"]["nba-" + "a" * 12]["p"] == [3, 2] and z["fehler"] == "weg"


def test_verbrauch_beginnt_am_neuen_tag_bei_null_und_alte_spiele_fallen_weg():
    t = [{"id": "nba-" + "a" * 12, "anstoss": vor(30)}]
    alt = {"tag": "2026-12-26", "verbraucht": 50, "rest": 460, "spiele": {"nba-alt": {"p": [1, 2], "ende": True, "stand": vor(3000)}}}
    z = live.schritt(alt, t, Q(([roh("a", "H", "G", (3, 2))], 440)), J)
    assert z["verbraucht"] == 1 and list(z["spiele"]) == ["nba-" + "a" * 12]


def test_bedarf_rechnet_bis_monatsende():
    plan = [{"liga": "bl1", "anstoss": "2027-01-09T15:30:00+01:00", "beendet": False}]
    dez, jan = live.bedarf(plan, J), live.bedarf(plan, dt.datetime(2027, 1, 1, tzinfo=U))
    assert 40 < dez < 100 and jan > 200


def test_nie_gesehenes_altes_spiel_wird_einmal_nachgefragt_und_dann_aufgegeben():
    t = [{"id": "nfl-" + "a" * 12, "anstoss": vor(180)}]; q = Q(([], 440), ([], 438))
    z = live.schritt({}, t, q, J); assert live.laufend(t, z["spiele"], J, z["aus"]) == {"nfl": ["nfl-" + "a" * 12]}
    z = live.schritt(z, t, q, J)
    assert q.abrufe == [("nfl", None), ("nfl", 1)] and live.laufend(t, z["spiele"], J, z["aus"]) == {}


def test_gerade_begonnenes_spiel_ohne_stand_kostet_keine_nachfrage():
    t = [{"id": "nba-" + "a" * 12, "anstoss": vor(5)}]; q = Q(([], 440), ([], 439)); z = live.schritt(live.schritt({}, t, q, J), t, q, J)
    assert q.abrufe == [("nba", None)] * 2 and z["aus"] == []


def test_premier_league_hat_vorrang_und_der_rest_teilt_sich_das_uebrige():
    epl = [{"id": f"epl-{i}", "anstoss": (J + dt.timedelta(days=i)).isoformat()} for i in range(3)]; nfl = [{"id": "nfl-1", "anstoss": J.isoformat()}]
    t = live.takte(epl + nfl, {}, J, rest=388, bedarf=80, heute_sonst=0)
    assert t["epl"] == live.VORRANG_MINDEST and t["epl"] < t["sonst"]          # 360 Spielminuten bis Monatsende
    knapp = live.takte(epl + nfl, {}, J, rest=130, bedarf=80, heute_sonst=0)
    assert knapp == {"epl": 11, "sonst": 58}
    assert live.takte(epl + nfl, {}, J, rest=80, bedarf=100, heute_sonst=0) == {"epl": None, "sonst": None}


def test_schritt_fragt_nur_die_faelligen_ligen_ab():
    t = [{"id": "nba-" + "a" * 12, "anstoss": vor(30)}, {"id": "epl-" + "a" * 12, "anstoss": vor(30)}]; q = Q(([roh("a", "H", "G", (0, 1))], 440))
    z = live.schritt({}, t, q, J, {"epl"})
    assert q.abrufe == [("epl", None)] and z["verbraucht"] == 1 and z["vorrang"] == 1
