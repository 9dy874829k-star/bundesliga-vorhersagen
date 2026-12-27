import copy, datetime as dt, json
import pytest
from betrieb import ligen, ufc, weitere
from betrieb.quellen import QuellenFehler
from test_weitere import J, Q, ereignis

TABELLE = """Text {| \n| [[UFC 1]] \n|}
==Scheduled events==

{| id="Scheduled events" class="wikitable"
! scope="col" | Event
! scope="col" | Date
! scope="col" | Venue
! scope="col" | Location
! scope="col" | Ref.
|-
|UFC Fight Night
|{{dts|2027}}
|[[Almaty Arena]]
|[[Almaty]], Kazakhstan
|<ref name="a">{{cite web|title=x|url=y}}</ref>
|-
|UFC 338
|{{dts|2027|Mar|13}}
|[[Honda Center]]
|[[Anaheim, California]], U.S.
|<ref name="b" />
|-
|[[UFC Fight Night 301]]
|{{dts|2027|Mar|6}}<!-- Ortszeit -->
|rowspan=2|[[UFC Apex|Meta Apex]]
|rowspan=2|[[Las Vegas, Nevada]], U.S.
|
|-
|[[UFC Fight Night 300]]
|{{dts|2027|Feb|27}}
|
|-
|[[UFC 336|UFC 336: Van vs. Kape]]
|{{dts|2027|Jan|30}}
|[[Scotiabank Arena]]
|[[Toronto, Ontario]], Canada
|
|-
|[[UFC Fight Night: Rodríguez vs. Garcia]]
|{{dts|2027|Jan|16}}
|[[American Airlines Center]]
|[[Dallas, Texas]], U.S.
|
|}

==Past events==
{|
|[[UFC 335]]
|}
"""
kampf = lambda klasse, a, b, note="", w="vs.": "{{MMAevent bout\n|%s\n|%s\n|%s\n|%s\n|\n|\n|\n|%s\n}}\n" % (klasse, a, w, b, note)
kopf = lambda name: "{{Infobox MMA event\n|name= %s\n|date= {{start date|2027|1|16}}\n}}\n" % name
SEITEN = {
    "UFC Fight Night: Rodríguez vs. Garcia": kopf("UFC Fight Night: Rodríguez vs. Garcia") + "==Fight card==\n{{MMAevent}}\n{{MMAevent card|Main card (Paramount+)}}\n"
        + kampf("Featherweight", "[[Yair Rodríguez]]", "[[Steve Garcia]]<ref>x|y</ref>") + kampf("Welterweight", "[[Daniel Rodriguez (fighter)|Daniel Rodriguez]]", "[[Roberto Soldić]]")
        + "{{MMAevent card|Preliminary card (Paramount+)|header=no}}\n" + kampf("Heavyweight", "Steven Asplund", "Gökhan Saricam") + "{{MMAevent end}}\n==Announced bouts==\n*Middleweight bout: [[Jackson McVey]] vs. Douglas da Lapa\n",
    "UFC 336": kopf("UFC 336: Van vs. Kape") + "==Fight card==\n{{MMAevent card|Fight card (Paramount+)}}\n" + kampf("Flyweight", "[[Joshua Van]] (c)", "[[Manel Kape]]", "For the [[UFC Flyweight Championship]].")
        + kampf("Welterweight", "[[Carlos Prates]]", "[[Michael Morales (fighter)|Michael Morales]]", "For the interim [[UFC Welterweight Championship]].") + "==Announced bouts==\n* Women's Strawweight bout: Alice Ardelean vs. Delphine Benouaich\n* Middleweight bout: Robert Valentin vs. TBD\n==See also==\n* [[2027 in UFC]]",
    "UFC Fight Night 300": kopf("UFC Fight Night 300") + "==Background==\nA lightweight bout between [[Rafael Fiziev]] and [[Esteban Ribovics]] is scheduled to headline the event.\n== Announced bouts ==\n*Welterweight bout: Bruce Whitehead vs. Salhahuddin Everett\n*Lightweight bout: [[Rafael Fiziev]] vs. [[Esteban Ribovics]]\n",
    "UFC Fight Night 301": kopf("UFC Fight Night 301"),
}


def events(): return ufc.lies_events(TABELLE, SEITEN)


def test_alle_geplanten_veranstaltungen_in_zeitlicher_reihenfolge():
    e = events()
    assert [(x["name"], x["datum"]) for x in e] == [("UFC Fight Night: Rodríguez vs. Garcia", "2027-01-16"), ("UFC 336: Van vs. Kape", "2027-01-30"), ("UFC Fight Night 300", "2027-02-27"),
                                                    ("UFC Fight Night 301", "2027-03-06"), ("UFC 338", "2027-03-13"), ("UFC Fight Night", None)]
    assert e[0]["ort"] == "American Airlines Center, Dallas, Texas, USA"
    assert e[2]["ort"] == e[3]["ort"] == "Meta Apex, Las Vegas, Nevada, USA" and e[5]["ort"] == "Almaty Arena, Almaty, Kasachstan"
    assert ufc.seitentitel(TABELLE) == ["UFC Fight Night 301", "UFC Fight Night 300", "UFC 336", "UFC Fight Night: Rodríguez vs. Garcia"]


def test_steht_die_main_card_fest_zaehlt_nur_sie():
    e = events()[0]
    assert e["karte"] == "main" and [(k["a"], k["b"], k["gewicht"], k["haupt"]) for k in e["kaempfe"]] == [
        ("Yair Rodríguez", "Steve Garcia", "Federgewicht", True), ("Daniel Rodriguez", "Roberto Soldić", "Weltergewicht", False)]


def test_ohne_feststehende_main_card_alle_angekuendigten_kaempfe():
    e = events()[1]
    assert e["karte"] == "offen" and [(k["a"], k["b"], k["titel"], k["haupt"]) for k in e["kaempfe"]] == [
        ("Joshua Van", "Manel Kape", "Titelkampf", True), ("Carlos Prates", "Michael Morales", "Interims-Titelkampf", False), ("Alice Ardelean", "Delphine Benouaich", None, False)]
    assert e["kaempfe"][2]["gewicht"] == "Strohgewicht der Frauen"


def test_hauptkampf_aus_dem_text_steht_oben():
    e = events()[2]
    assert [(k["a"], k["haupt"]) for k in e["kaempfe"]] == [("Rafael Fiziev", True), ("Bruce Whitehead", False)]
    assert [x["karte"] for x in events()[3:]] == ["keine"] * 3


def test_unlesbare_seite_ist_ein_fehler():
    with pytest.raises(QuellenFehler): ufc.lies_events("nichts", {})


@pytest.mark.parametrize("a,b,gleich", [("Yair Rodríguez", "Yair Rodriguez", True), ("Steve Garcia", "Steve Garcia Jr.", True), ("Benoît Saint Denis", "Benoit Saint-Denis", True),
                                        ("Carlos Diego Ferreira", "Diego Ferreira", True), ("Jan Błachowicz", "Jan Blachowicz", True), ("Daniel Rodriguez", "Gregory Rodrigues", False), ("Bruno Silva", "Jean Silva", False)])
def test_namen_vergleichen(a, b, gleich): assert ufc.gleich(a, b) is gleich


class U(Q):
    def __init__(self, odds, fehler=()): super().__init__({"ufc": odds}, fehler)
    def ufc_events(self):
        self.abrufe.append("wiki")
        if "wiki" in self.fehler: raise QuellenFehler("Wikipedia: weg")
        return events()


def odds(a, b, tag, preise, nr): return {**ereignis(a, b, 1, preise, nr=nr), "commence_time": tag}


ODDS = [odds("Steve Garcia Jr.", "Yair Rodriguez", "2027-01-17T03:00:00Z", (3.0, 1.4), "1"), odds("Joshua Van", "Manel Kape", "2027-01-31T04:00:00Z", (1.5, 2.6), "2"),
        odds("Rafael Fiziev", "Esteban Ribovics", "2027-02-28T03:00:00Z", (1.5, 2.6), "4"), odds("Conor McGregor", "Jemand", "2027-01-02T03:00:00Z", (1.5, 2.6), "3")]


def test_quoten_werden_der_richtigen_ecke_zugeordnet_und_geruechte_entfallen():
    z, neu = weitere.laufen({}, J, U(ODDS), ["ufc"], None, 0)
    t = {x["id"]: x for x in z["ufc"]["termine"]}
    assert len(t) == 7 and not any("McGregor" in x["heim"] for x in t.values())
    p = {t[x["id"]]["heim"]: x for x in neu}
    assert set(p) == {"Yair Rodríguez", "Joshua Van", "Rafael Fiziev"}
    assert p["Yair Rodríguez"]["p"][0] > .6 and p["Yair Rodríguez"]["quoten"]["quote"] == [1.4, 3.0] and p["Yair Rodríguez"]["anstoss"].startswith("2027-01-17T04:00")


def test_ergebnis_mit_sieger_zuerst_dreht_die_ecken_nicht(monkeypatch):
    z, neu = weitere.laufen({}, J, U(ODDS), ["ufc"], None, 0)
    seiten = {**SEITEN, "UFC Fight Night: Rodríguez vs. Garcia": SEITEN["UFC Fight Night: Rodríguez vs. Garcia"].replace("[[Yair Rodríguez]]\n|vs.\n|[[Steve Garcia]]", "[[Steve Garcia]]\n|def.\n|[[Yair Rodríguez]]")}
    q = U(ODDS); q.ufc_events = lambda: ufc.lies_events(TABELLE, seiten)
    z2, _ = weitere.laufen(z, J + dt.timedelta(hours=1), q, ["ufc"], None, 0)
    assert z2["ufc"]["termine"][0]["heim"] == "Yair Rodríguez"


def test_datei_enthaelt_alle_veranstaltungen_und_auch_weit_entfernte_werte(tmp_path):
    z, neu = weitere.laufen({}, J, U(ODDS), ["ufc"], None, 0); weitere.speichern(tmp_path, z, neu, J)
    d = json.loads((tmp_path / "site/daten/ligen/ufc.json").read_text())
    assert [(e["name"], e["karte"], len(e["kaempfe"])) for e in d["events"]] == [("UFC Fight Night: Rodríguez vs. Garcia", "main", 2), ("UFC 336: Van vs. Kape", "offen", 3), ("UFC Fight Night 300", "offen", 2),
                                                                                 ("UFC Fight Night 301", "keine", 0), ("UFC 338", "keine", 0), ("UFC Fight Night", "keine", 0)]
    s = {x["id"]: x for x in d["spiele"]}; e = d["events"]
    assert len(s) == 3 and s[e[2]["kaempfe"][0]["id"]]["vorhersage"]["art"] == "ungefähr"
    assert e[0]["kaempfe"][1]["id"] not in s and e[0]["kaempfe"][1]["heim"] == "Daniel Rodriguez"
    assert (tmp_path / "site/daten/ligen/ufc" / f"{e[2]['kaempfe'][0]['id']}.json").exists()


@pytest.mark.parametrize("ausfall", ["wiki", "termine", "quoten"])
def test_ausfall_einer_quelle_behaelt_karten_und_werte(ausfall, tmp_path):
    z, neu = weitere.laufen({}, J, U(ODDS), ["ufc"], None, 0); weitere.speichern(tmp_path, z, neu, J)
    z2, n2 = weitere.laufen(z, J + dt.timedelta(days=4), U(ODDS, (ausfall,)), ["ufc"], None, 0); weitere.speichern(tmp_path, z2, n2, J + dt.timedelta(days=4))
    d = json.loads((tmp_path / "site/daten/ligen/ufc.json").read_text())
    assert d["fehler"] and len(d["events"]) == 6 and len(d["spiele"]) == 3


def test_vergangene_veranstaltung_verschwindet_nach_dem_kampfabend():
    z, _ = weitere.laufen({}, J, U(ODDS), ["ufc"], None, 0)
    for tag, n in ((dt.datetime(2027, 1, 17, 5, tzinfo=dt.timezone.utc), 6), (dt.datetime(2027, 1, 18, 5, tzinfo=dt.timezone.utc), 5)):
        z2, _ = weitere.laufen(z, tag, U(ODDS, ("wiki",)), ["ufc"], None, 0)
        assert len(z2["ufc"]["events"]) == n


def test_quotenabruf_auch_fuer_ferne_kaempfe_nur_bei_ufc():
    t = [{"anstoss": (J + dt.timedelta(days=60)).isoformat()}]; alt = (J - dt.timedelta(days=4)).isoformat()
    assert ligen.quoten_noetig("ufc", t, alt, J) and not ligen.quoten_noetig("nba", t, alt, J)


def test_wikipedia_ordnet_umleitungen_dem_angefragten_titel_zu(monkeypatch):
    from betrieb.quellen import Quellen
    q, urls = Quellen(), []
    seite = lambda t, x: {"title": t, "revisions": [{"slots": {"main": {"content": x}}}]}
    def _json(url, name, kopf=None):
        urls.append(url); return {"query": {"redirects": [{"from": "UFC 1", "to": "UFC One"}], "pages": [seite("UFC One", "a"), {"title": "Fehlt", "missing": True}]}}, {}
    monkeypatch.setattr(q, "_json", _json)
    assert q._wikipedia(["UFC 1", "Fehlt"]) == {"UFC 1": "a"} and "titles=UFC+1%7CFehlt" in urls[0]


def test_turnierfinale_zaehlt_als_angekuendigter_kampf():
    s = {**SEITEN, "UFC Fight Night 301": SEITEN["UFC Fight Night 301"] + "== Announced bouts ==\n*[[Road to UFC Season 5]] Women's Strawweight final: Park Bo-hyun vs. Meng Bo\n"}
    k, = ufc.lies_events(TABELLE, s)[3]["kaempfe"]
    assert (k["a"], k["b"], k["gewicht"], k["haupt"]) == ("Park Bo-hyun", "Meng Bo", "Strohgewicht der Frauen", False)


def test_neu_gelisteter_kampf_loest_einen_quotenabruf_aus_danach_wird_gespart():
    z, _ = weitere.laufen({}, J, U(ODDS[1:]), ["ufc"], None, 0)
    q = U(ODDS); z2, neu = weitere.laufen(z, J + dt.timedelta(hours=5), q, ["ufc"], None, 0)
    assert ("quoten", "ufc") in q.abrufe and len(neu) == 3
    q = U(ODDS); weitere.laufen(z2, J + dt.timedelta(hours=10), q, ["ufc"], None, 0)
    assert ("quoten", "ufc") not in q.abrufe
