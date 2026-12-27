import copy, datetime as dt, json
import pytest
from modell.daten import BERLIN, UnbekannterVerein
from betrieb.ablauf import laufen, QuellenFehler
from betrieb import ablage

T = ["Borussia Dortmund", "1. FSV Mainz 05", "VfB Stuttgart", "FC Augsburg"]
FD = dict(zip(T, ["Dortmund", "Mainz", "Stuttgart", "Augsburg"]))
V = {"version": "1.0", "halbwertszeit": 365, "kappa": 20, "kappa_heim": 150, "rho": -.1, "gamma_ecken": .06, "modellgewicht": 0., "xg_anteil": .7,
     "liga": {l: {"mu0": .2, "h0": .2, "haeufigkeit": [.44, .25, .31]} for l in ("bl1", "bl2")}}


def t(s):
    return dt.datetime.fromisoformat(s).replace(tzinfo=BERLIN)


class Quellen:
    """Eigene kleine Welt: vier Teams, sieben beendete Runden, zwei kommende Spiele."""
    def __init__(self):
        self.aus = set(); self.rest = 400; self.abrufe = []; self.quote = {k: (2.0, 3.5, 4.0) for k in ((T[0], T[1]), (T[2], T[3]))}
        self.spiele = []; n = 0
        for r in range(4):
            for i, h in enumerate(T):
                for a in T[i + 1:]:
                    if (h, a) in self.quote or len(self.spiele) >= 10: continue
        paare = [(h, a) for h in T for a in T if h != a and (h, a) not in self.quote]
        for n, (h, a) in enumerate(paare):
            self.spiele.append([100 + n, h, a, t("2026-11-07T15:30") + dt.timedelta(days=3 * n), (2, 1)])
        self.spiele += [[1, T[0], T[1], t("2027-01-08T20:30"), None], [2, T[2], T[3], t("2027-01-16T15:30"), None]]

    def _pruefe(self, name):
        self.abrufe.append(name)
        if name in self.aus: raise QuellenFehler(name + " antwortet nicht")

    def openligadb(self, liga, jahr):
        self._pruefe("openligadb")
        if liga == "bl2": return []
        return [{"matchID": i, "matchDateTimeUTC": z.astimezone(dt.timezone.utc).isoformat(), "matchIsFinished": e is not None, "group": {"groupOrderID": 1},
                 "team1": {"teamName": h}, "team2": {"teamName": a}, "matchResults": [{"resultTypeID": 2, "pointsTeam1": e[0], "pointsTeam2": e[1]}] if e else []}
                for i, h, a, z, e in self.spiele]

    def football_data(self, liga, jahr):
        self._pruefe("football_data")
        return [] if liga == "bl2" else [{"Date": z.strftime("%d/%m/%Y"), "HomeTeam": FD[h], "AwayTeam": FD[a], "FTHG": str(e[0]), "FTAG": str(e[1]), "HxG": "1.9", "AxG": "0.8",
                 **{k: "5" for k in ("HS", "AS", "HST", "AST", "HC", "AC", "HY", "AY", "HR", "AR")}} for i, h, a, z, e in self.spiele if e]

    def quoten(self, liga, jetzt):
        self._pruefe("quoten"); self.rest -= 1
        from modell.markt import marktwahrscheinlichkeit
        if liga == "bl2": return {}, self.rest
        return {k: {"p": [float(x) for x in marktwahrscheinlichkeit([q] * 3)], "quote": list(q), "anbieter": 3, "stand": jetzt.isoformat(), "quelle": "The Odds API"}
                for k, q in self.quote.items()}, self.rest

    def ersatzquoten(self, jetzt):
        self._pruefe("ersatz"); return {}


def tageslauf(q=None, zeit="2027-01-07T17:47", z=None, ausfaelle=()):
    q = q or Quellen(); return q, laufen(z or {}, t(zeit), q, list(ausfaelle), V)


def punkt(e, id): return [p for p in e.punkte if p["id"] == id][0]


def test_tageslauf_berechnet_alle_spiele_der_naechsten_21_tage():
    _, e = tageslauf(); assert {p["id"] for p in e.punkte} == {1, 2}
    assert all(abs(sum(p["p"]) - 1) < 1e-6 for p in e.punkte)
    assert tageslauf(zeit="2026-12-25T18:00")[1].punkte[-1]["id"] == 1          # Spiel 2 ist 22 Tage entfernt
    assert {p["id"] for p in tageslauf(zeit="2026-12-25T18:00")[1].punkte} == {1}


def test_ohne_faelligkeit_passiert_nichts():
    q, e = tageslauf(); n = len(q.abrufe)
    assert laufen(e.zustand, t("2027-01-07T18:12"), q, [], V) is None and len(q.abrufe) == n


def test_eingabezustand_bleibt_unveraendert():
    q, e = tageslauf(); vorher = copy.deepcopy(e.zustand); laufen(e.zustand, t("2027-01-08T10:07"), q, [], V); assert e.zustand == vorher


def test_endwert_ist_markiert_und_danach_unveraenderlich():
    q, e = tageslauf(); f = laufen(e.zustand, t("2027-01-08T19:57"), q, [], V)
    assert punkt(f, 1)["final"] and not [p for p in f.punkte if p["id"] == 2 and p["final"]]
    q.quote[(T[0], T[1])] = (5., 4., 1.6)
    g = laufen(f.zustand, t("2027-01-08T20:07"), q, [], V)
    assert g is None or 1 not in {p["id"] for p in g.punkte}


def test_nach_anpfiff_keine_berechnung_mehr():
    q, e = tageslauf(); q.spiele[-2][3] = t("2027-01-08T17:40")
    g = laufen(e.zustand, t("2027-01-08T17:47"), q, [], V); assert 1 not in {p["id"] for p in g.punkte}


def test_ohne_frische_quoten_kein_endwert_sondern_neuer_versuch():
    q, e = tageslauf(); q.aus = {"quoten"}
    f = laufen(e.zustand, t("2027-01-08T19:57"), q, [], V)
    assert not any(p["final"] for p in f.punkte) and "1" not in f.zustand["final"]
    q.aus = set(); assert punkt(laufen(f.zustand, t("2027-01-08T20:02"), q, [], V), 1)["final"]


def test_verlegtes_spiel_bekommt_neue_zeit_und_neuen_endwert():
    q, e = tageslauf(); f = laufen(e.zustand, t("2027-01-08T19:57"), q, [], V); q.spiele[-2][3] = t("2027-01-12T18:30")
    g = laufen(f.zustand, t("2027-01-09T17:47"), q, [], V)
    assert punkt(g, 1)["anstoss"].startswith("2027-01-12T18:30") and not punkt(g, 1)["final"]
    assert punkt(laufen(g.zustand, t("2027-01-12T18:00"), q, [], V), 1)["final"]


def test_verlegung_wird_kurz_vor_dem_alten_anstoss_erkannt():
    q, e = tageslauf(); q.spiele[-2][3] = t("2027-01-12T18:30")
    f = laufen(e.zustand, t("2027-01-08T19:57"), q, [], V)
    assert not any(p["final"] for p in f.punkte)


def test_ausfall_football_data_behaelt_das_letzte_modell_und_meldet_es():
    q, e = tageslauf(); alt = e.zustand["quellen"]["football_data"]["stand"]; q.aus = {"football_data"}
    f = laufen(e.zustand, t("2027-01-08T17:47"), q, [], V)
    assert f.zustand["modell"]["1"] == e.zustand["modell"]["1"]
    assert f.zustand["quellen"]["football_data"]["stand"] == alt and "antwortet nicht" in f.zustand["quellen"]["football_data"]["fehler"]


def test_ausfall_openligadb_nutzt_den_letzten_spielplan():
    q, e = tageslauf(); q.aus = {"openligadb"}; f = laufen(e.zustand, t("2027-01-08T19:57"), q, [], V)
    assert punkt(f, 1)["final"]


def test_ausfall_der_quoten_nutzt_marktwert_hoechstens_24_stunden():
    q, e = tageslauf(); q.aus = {"quoten", "ersatz"}
    f = laufen(e.zustand, t("2027-01-08T10:07"), q, [], V); assert punkt(f, 1)["markt"] is not None
    g = laufen(f.zustand, t("2027-01-08T17:48"), q, [], V); assert punkt(g, 1)["markt"] is None and punkt(g, 1)["p"] == punkt(g, 1)["modell"]


def test_alle_quellen_ausgefallen_beim_ersten_start_ist_ein_fehler():
    q = Quellen(); q.aus = {"openligadb"}
    with pytest.raises(QuellenFehler): laufen({}, t("2027-01-07T17:47"), q, [], V)


def test_unbekannter_verein_bricht_den_ganzen_lauf_ab():
    q = Quellen(); q.spiele[-1][1] = "FC Neuling"
    with pytest.raises(UnbekannterVerein): laufen({}, t("2027-01-07T17:47"), q, [], V)


def test_ausfaelle_aendern_nur_das_eigene_modell():
    a = [{"spieler": "X", "team": T[0], "grund": "g", "quelle": "https://q.example", "datum": "2027-01-06", "tore_minus_prozent": 10}]
    o, m = tageslauf()[1], tageslauf(ausfaelle=a)[1]
    assert punkt(m, 1)["modell"][0] < punkt(o, 1)["modell"][0] and punkt(m, 1)["markt"] == punkt(o, 1)["markt"] and punkt(m, 1)["p"] == punkt(o, 1)["p"]


def test_ablage_archiv_wird_nur_verlaengert_und_seite_enthaelt_keine_beendeten_spiele(tmp_path):
    q, e = tageslauf(); ablage.speichern(tmp_path, e, t("2027-01-07T17:47"), V, [])
    a1 = (tmp_path / "archiv/2026-27/1.jsonl").read_text()
    f = laufen(e.zustand, t("2027-01-08T19:57"), q, [], V); ablage.speichern(tmp_path, f, t("2027-01-08T19:57"), V, [])
    a2 = (tmp_path / "archiv/2026-27/1.jsonl").read_text(); assert a2.startswith(a1) and len(a2) > len(a1)
    s = json.loads((tmp_path / "site/daten/spiele.json").read_text())["spiele"]
    assert s[0]["vorhersage"]["final"] and s[0]["vorhersage"]["minuten_vor_anpfiff"] == 33 and round(sum(s[0]["vorhersage"]["prozent"]), 6) == 100
    v = json.loads((tmp_path / "site/daten/verlauf/1.json").read_text())["punkte"]; assert [p["final"] for p in v] == [False, True]
    q.spiele[-2][4] = (3, 0); g = laufen(f.zustand, t("2027-01-09T17:47"), q, [], V); ablage.speichern(tmp_path, g, t("2027-01-09T17:47"), V, [])
    assert [x["id"] for x in json.loads((tmp_path / "site/daten/spiele.json").read_text())["spiele"]] == [2]
    assert not (tmp_path / "site/daten/verlauf/1.json").exists() and (tmp_path / "archiv/2026-27/1.jsonl").read_text() == a2
    assert g.zustand["auswertung"] == [{**g.zustand["auswertung"][0], "id": 1, "y": 0, "minuten": 33}]


def test_verfehlter_endwert_heisst_letzter_stand(tmp_path):
    q, e = tageslauf(); f = laufen(e.zustand, t("2027-01-08T17:47"), q, [], V)
    ablage.speichern(tmp_path, f, t("2027-01-08T20:40"), V, [])
    s = json.loads((tmp_path / "site/daten/spiele.json").read_text())["spiele"][0]["vorhersage"]; assert s["final"] is False


def test_oeffentliche_dateien_enthalten_keine_einzelnen_anbieter_oder_rohstatistiken(tmp_path):
    q, e = tageslauf(); ablage.speichern(tmp_path, e, t("2027-01-07T17:47"), V, [])
    alles = "".join(p.read_text() for p in tmp_path.rglob("*.json*")); assert not any(w in alles for w in ("bookmakers", "B365", "HxG", "FTHG"))


def test_verlauf_nennt_den_grund_je_punkt(tmp_path):
    from betrieb.ablage import mit_grund
    a = {"zeit": "2027-01-05T18:00+01:00", "anstoss": "x", "p": [.6, .2, .2], "modell": [.6, .2, .2], "markt": [.6, .2, .2], "final": False}
    b = a | {"zeit": "2027-01-06T18:00+01:00", "p": [.5, .2, .3], "markt": [.5, .2, .3]}
    v = mit_grund([a, b], ("Dortmund", "Mainz")); assert [x["grund"]["titel"] for x in v] == ["Erste Berechnung", "Wettanbieter trauen Mainz mehr zu"]
    b["anlass"] = {"ereignisse": ["Mainz hat 2:0 gegen Köln gewonnen"], "meldungen": []}
    assert mit_grund([a, b], ("Dortmund", "Mainz"))[1]["grund"]["titel"] == "Mainz hat 2:0 gegen Köln gewonnen"
