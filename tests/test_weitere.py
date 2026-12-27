import copy, datetime as dt, json
import pytest
from betrieb import ligen, weitere
from betrieb.quellen import QuellenFehler
from betrieb.teams import EPL, LALIGA, NFL, daten_name, kurz
from modell.daten import BERLIN

J = dt.datetime(2026, 12, 27, 18, 0, tzinfo=BERLIN)
iso = lambda t: t.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def ereignis(h, g, in_tagen, preise, n=4, remis=None, nr="1", key="h2h", alter=1):
    st = iso(J - dt.timedelta(hours=alter))
    o = [{"name": h, "price": preise[0]}, {"name": g, "price": preise[1]}] + ([{"name": "Draw", "price": remis}] if remis else [])
    return {"id": nr * 16, "commence_time": iso(J + dt.timedelta(days=in_tagen)), "home_team": h, "away_team": g,
            "bookmakers": [{"key": f"b{i}", "last_update": st, "markets": [{"key": key, "last_update": st, "outcomes": o}]} for i in range(n)]}


class Q:
    hat_schluessel = True
    def __init__(self, daten, fehler=()): self.daten, self.fehler, self.abrufe, self.rest = daten, set(fehler), [], 400
    def _hol(self, art, liga):
        self.abrufe.append((art, liga))
        if art in self.fehler: raise QuellenFehler("kaputt")
        return self.daten.get(liga, [])
    def termine(self, liga): return self._hol("termine", liga)
    def quoten_roh(self, liga): self.rest -= 1; return self._hol("quoten", liga), self.rest
    def fussball(self, liga, jahr): self.abrufe.append(("fussball", liga)); raise QuellenFehler("keine Statistik")
    def nfl(self): raise QuellenFehler("keine Statistik")
    def f1(self): raise QuellenFehler("keine Daten")


def test_faellig_einmal_je_slot():
    assert set(ligen.faellig(J, {})) == set(ligen.LIGEN)
    z = {k: {"letzte": J.isoformat()} for k in ligen.LIGEN}
    assert ligen.faellig(J + dt.timedelta(hours=1), z) == []
    assert set(ligen.faellig(J + dt.timedelta(hours=18), z)) == {"epl", "laliga", "elc", "laliga2"}


def test_quotenabruf_ist_sparsam():
    t = lambda d: [{"anstoss": (J + dt.timedelta(days=d)).isoformat()}]
    alt = lambda h: (J - dt.timedelta(hours=h)).isoformat()
    assert ligen.quoten_noetig("epl", t(1), alt(24), J) and not ligen.quoten_noetig("epl", t(10), alt(24), J)
    assert ligen.quoten_noetig("epl", t(10), alt(72), J) and not ligen.quoten_noetig("epl", t(30), None, J)
    assert ligen.credits_erlaubt(None, 100) and not ligen.credits_erlaubt(130, 100)


def test_zwei_ausgaenge_ohne_marge():
    z, neu = weitere.laufen({}, J, Q({"nba": [ereignis("Houston Rockets", "Utah Jazz", .2, (1.5, 2.6))]}), ["nba"], None, 0)
    p, = neu
    assert len(p["p"]) == 2 and abs(sum(p["p"]) - 1) < 1e-4 and .6 < p["p"][0] < .67 and p["modell"] is None
    assert z["nba"]["termine"][0]["heim"] == "Houston Rockets" and z["nba"]["credits"]["rest"] == 399


def test_drei_ausgaenge_brauchen_das_unentschieden():
    a = ereignis("Real Madrid", "LASK", 3, (1.2, 12), remis=7); b = ereignis("Como", "Lille", 3, (2, 3), nr="2")
    _, neu = weitere.laufen({}, J, Q({"ucl": [a, b]}), ["ucl"], None, 0)
    assert [len(p["p"]) for p in neu] == [3]


def test_ohne_quoten_und_modell_keine_erfundene_zahl():
    for e in (ereignis("A", "B", 1, (1.5, 2.6), n=2), ereignis("A", "B", 1, (1.5, 2.6), key="h2h_lay"), ereignis("A", "B", 1, (1.5, 2.6), alter=30)):
        z, neu = weitere.laufen({}, J, Q({"nba": [e]}), ["nba"], None, 0)
        assert neu == [] and len(z["nba"]["termine"]) == 1


def test_ausfall_einer_liga_betrifft_die_anderen_nicht_und_behaelt_alte_werte():
    d = {"nba": [ereignis("A B", "C D", 1, (1.5, 2.6))], "ucl": [ereignis("Lille", "Como", 2, (2, 3.5), remis=3.4)]}
    z, _ = weitere.laufen({}, J, Q(d), ["nba", "ucl"], None, 0)
    class K(Q):
        def termine(self, liga):
            if liga == "nba": raise QuellenFehler("weg")
            return super().termine(liga)
        quoten_roh = lambda self, liga: (_ for _ in ()).throw(QuellenFehler("weg"))
    z2, neu = weitere.laufen(z, J + dt.timedelta(hours=1), K(d), ["nba", "ucl"], None, 0)
    assert z2["nba"]["fehler"] == "weg" and z2["nba"]["letzter"] == z["nba"]["letzter"]


def test_kontingent_schuetzt_die_bundesliga():
    q = Q({"nba": [ereignis("A B", "C D", 1, (1.5, 2.6))]})
    weitere.laufen({}, J, q, ["nba"], 60, 30)
    assert ("quoten", "nba") not in q.abrufe


def test_eingabe_bleibt_unveraendert():
    z = {"nba": {"letzte": (J - dt.timedelta(days=2)).isoformat()}}; k = copy.deepcopy(z)
    weitere.laufen(z, J, Q({}), ["nba"], None, 0); assert z == k


def test_speichern_schreibt_nur_eigene_werte(tmp_path):
    z, neu = weitere.laufen({}, J, Q({"nba": [ereignis("Houston Rockets", "Utah Jazz", .2, (1.5, 2.6))]}), ["nba"], None, 0)
    weitere.speichern(tmp_path, z, neu, J)
    d = json.loads((tmp_path / "site/daten/ligen/nba.json").read_text()); s, = d["spiele"]
    assert s["heim"]["kurz"] == "Rockets" and len(s["vorhersage"]["prozent"]) == 2 and round(sum(s["vorhersage"]["prozent"]), 1) == 100
    v = json.loads((tmp_path / f"site/daten/ligen/nba/{s['id']}.json").read_text()); assert len(v["punkte"]) == 1
    assert "bookmakers" not in "".join(f.read_text() for f in tmp_path.rglob("*.json*"))
    assert json.loads((tmp_path / "site/daten/ligen/f1.json").read_text())["naechstes"] is None


def test_namen_sind_vollstaendig():
    assert len(EPL) == len(LALIGA) == 20 and len(NFL) == 32
    assert kurz("nba", "Portland Trail Blazers") == "Trail Blazers" and daten_name("nfl", "Los Angeles Rams") == "LA" and daten_name("epl", "Neuling") is None


def test_naechster_termin_nach_21_tagen_wird_genannt(tmp_path):
    q = Q({"ucl": [ereignis("Lille", "Como", 23, (2, 3.5), remis=3.4), ereignis("Porto", "Slavia Praha", 24, (2, 3.5), remis=3.4, nr="2")]})
    z, neu = weitere.laufen({}, J, q, ["ucl"], None, 0); weitere.speichern(tmp_path, z, neu, J)
    d = json.loads((tmp_path / "site/daten/ligen/ucl.json").read_text())
    assert d["spiele"] == [] and d["spaeter"][:10] == "2027-01-19" and ("quoten", "ucl") not in q.abrufe


def test_laufendes_spiel_bleibt_mit_unveraenderter_vorhersage_sichtbar(tmp_path):
    d = {"nba": [ereignis("Houston Rockets", "Utah Jazz", .1, (1.5, 2.6))]}
    z, neu = weitere.laufen({}, J, Q(d), ["nba"], None, 0); spaeter = J + dt.timedelta(hours=4)
    d["nba"][0]["bookmakers"][0]["markets"][0]["outcomes"][0]["price"] = 9.0
    z2, neu2 = weitere.laufen(z, spaeter, Q(d), ["nba"], None, 0)
    assert neu2 == [] and [t["id"] for t in z2["nba"]["termine"]] == [neu[0]["id"]] and z2["nba"]["letzter"][neu[0]["id"]]["p"] == neu[0]["p"]
    z3, _ = weitere.laufen(z2, J + dt.timedelta(hours=20), Q({}), ["nba"], None, 0)
    assert z3["nba"]["termine"] == []


def test_auswertung_enthaelt_den_endstand():
    t = J - dt.timedelta(hours=5); z = {"paare": {"nfl-1": ["Minnesota Vikings", "Washington Commanders"]}, "letzter": {"nfl-1": {"anstoss": t.isoformat(), "p": [.7, .3], "modell": None, "markt": [.7, .3]}}, "auswertung": []}
    weitere._auswerten("nfl", z, {("MIN", "WAS", str(t.astimezone(weitere.OSTKUESTE).date())): (1, [10, 17])}, J)
    assert z["auswertung"][0]["y"] == 1 and z["auswertung"][0]["tore"] == [10, 17]
