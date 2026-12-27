import datetime as dt
from betrieb import bilanz

J = dt.datetime(2026, 12, 27, 18, 0, tzinfo=bilanz.BERLIN)
iso = lambda h: (J + dt.timedelta(hours=h)).isoformat(timespec="minutes")


def k(nr="nfl-1", p=(.75, .25), in_h=2, zeit_h=-1, stufe="hoch", markt=True):
    return {"id": nr, "liga": "nfl", "heim": "Vikings", "gast": "Commanders", "anstoss": iso(in_h), "zeit": iso(zeit_h), "p": list(p), "stufe": stufe, "markt": markt}


def test_alle_ereignisse_ab_65_prozent_unabhaengig_von_der_sicherheit():
    z = bilanz.erfasse({}, [k("a"), k("b", (.649, .351)), k("c", (.65, .35), stufe="niedrig"), k("d", markt=False), k("e", (.05, .1, .85)), k("f", (.1, .7, .2))], J)
    assert set(z["offen"]) == {"a", "c", "d", "e"} and z["offen"]["a"]["tipp"] == 0 and z["offen"]["e"]["tipp"] == 2 and z["seit"] == "2026-12-27"


def test_letzter_stand_vor_beginn_zaehlt_und_wird_danach_nicht_mehr_geaendert():
    z = bilanz.erfasse({}, [k(p=(.75, .25))], J); z = bilanz.erfasse(z, [k(p=(.8, .2))], J)
    assert z["offen"]["nfl-1"]["p"] == .8
    spaeter = J + dt.timedelta(hours=3)
    assert bilanz.erfasse(z, [k(p=(.1, .9))], spaeter)["offen"]["nfl-1"]["p"] == .8
    assert bilanz.erfasse(z, [k(p=(.6, .4))], J)["offen"] == {}      # vor Beginn unter 65 % gefallen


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
    assert s["quote"] == 80 and s["erwartet"] == 80 and s["spanne"][0] < 80 < s["spanne"][1] and s["stufen"][2] == {"von": 80, "bis": 90, "gewertet": 40, "richtig": 32} and s["ligen"] == [{"liga": "nfl", "gewertet": 40, "richtig": 32}]
    assert s["letzte"][0]["anstoss"] > s["letzte"][-1]["anstoss"]


def test_live_endstaende_zaehlen_sofort_laufende_nie():
    live = {"spiele": {"nba-1": {"p": [100, 122], "ende": True}, "nba-2": {"p": [9, 3], "ende": False}, "epl-3": {"p": [1, 1], "ende": True}, "nfl-4": {"p": [20, 20], "ende": True}}}
    assert bilanz.aus_staenden(live["spiele"]) == {"nba-1": (1, [100, 122]), "epl-3": (1, [1, 1]), "nfl-4": (None, [20, 20])}
    assert bilanz.aus_staenden({"epl-5": {"p": [0, 2], "ende": True}}) == {"epl-5": (2, [0, 2])}
    z = bilanz.auswerten(bilanz.erfasse({}, [k("nfl-4", in_h=-4, zeit_h=-5)], J), bilanz.aus_staenden(live["spiele"]), J)
    assert z["fertig"][0]["richtig"] is False      # Remis in der NFL: kein Sieg


class Q:
    def __init__(self, seiten=None): self.abrufe, self.seiten = [], seiten or {}
    def spielstaende(self, liga):
        self.abrufe.append(liga); return [{"id": "a" * 16, "home_team": "H", "away_team": "G", "completed": True, "last_update": "x", "scores": [{"name": "H", "score": "99"}, {"name": "G", "score": "90"}]}], 300
    def wikiseiten(self, titel): self.abrufe.append(tuple(titel)); return self.seiten


def offen(i, stunden, **mehr):
    return {i: {"id": i, "liga": i.split("-")[0], "heim": "H", "gast": "G", "anstoss": iso(-stunden), "zeit": iso(-stunden - 1), "tipp": 0, "p": .7, **mehr}}


def test_nba_endstand_wird_sparsam_nachgefragt():
    i = "nba-" + "a" * 12; q = Q()
    assert bilanz.nachfragen({"offen": offen(i, 10)}, q, J, True) == {} and q.abrufe == []           # kommt meist noch kostenlos aus den Live-Ständen
    assert bilanz.nachfragen({"offen": offen(i, 45)}, q, J, False) == {} and q.abrufe == []          # Kontingent hat Vorrang
    z = {"offen": offen(i, 45)}
    assert bilanz.nachfragen(z, q, J, True) == {i: (0, [99, 90])} and bilanz.nachfragen(z, q, J, True) == {} and q.abrufe == ["nba"]
    assert bilanz.nachfragen({"offen": offen(i, 80)}, q, J, True) == {} and bilanz.nachfragen({"offen": offen("epl-1", 45)}, q, J, True) == {} and q.abrufe == ["nba"]


def test_ufc_sieger_kommt_aus_der_kampfkarte():
    seite = "{{MMAevent card|Main card}}\n{{MMAevent bout|Lightweight|[[Benoît Saint Denis]]|def.|Quillan Salkilld|KO|2|1:11|}}\n{{MMAevent bout|Lightweight|A B|vs.|C D|Draw|3|5:00|}}"
    z = {"offen": offen("ufc-1", 12, seite="UFC 330", namen=["Quillan Salkilld", "Benoît Saint Denis"]) | offen("ufc-2", 12, seite="UFC 330", namen=["A B", "C D"])}
    q = Q({"UFC 330": seite})
    assert bilanz.nachfragen(z, q, J, False) == {"ufc-1": (1, None)} and q.abrufe == [("UFC 330",)]
    assert bilanz.nachfragen(z, q, J, False) == {} and len(q.abrufe) == 1      # höchstens einmal am Tag


def test_faellig_sobald_ein_offenes_spiel_vorbei_sein_kann_hoechstens_stuendlich():
    f = bilanz.faellig
    assert not f(J, {}) and not f(J, {"offen": offen("nfl-1", 1)}) and f(J, {"offen": offen("nfl-1", 4)})
    assert not f(J, {"offen": offen("nfl-1", 4), "geprueft": iso(-.5)}) and f(J, {"offen": offen("nfl-1", 4), "geprueft": iso(-1.1)})
    assert not f(J, {"offen": offen("nfl-1", 60), "geprueft": iso(-3)}) and f(J, {"offen": offen("nfl-1", 60), "geprueft": iso(-9)})      # alte nur noch dreimal am Tag
