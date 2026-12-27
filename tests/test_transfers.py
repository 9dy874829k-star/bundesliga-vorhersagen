import datetime as dt, json
import pytest
from betrieb import transfers
from modell import wechsel
from betrieb.planung import BERLIN
from betrieb.quellen import QuellenFehler

J = dt.datetime(2026, 12, 27, 12, 5, tzinfo=BERLIN)


def eintrag(titel, link, zeit, kat):
    return f"<item><title><![CDATA[{titel}]]></title><link>{link}</link><pubDate>{zeit}</pubDate><category><![CDATA[{kat}]]></category><description>Text &amp; mehr</description></item>"


def feed(*e): return ('<rss version="2.0"><channel><title>x</title>' + "".join(e) + "</channel></rss>").encode()


A = eintrag("Winter-Leihe: Bayern wird bei Rashford aktiv", "https://www.fussballtransfers.com/a1-rashford", "Sat, 26 Dec 2026 19:43:00 +0100", "Fußball, Deutschland, Bundesliga, England, Premier League, Marcus Rashford")
B = eintrag("BVB: Die Topelf des Jahrtausends", "https://www.fussballtransfers.com/a2-topelf", "Sat, 26 Dec 2026 17:58:00 +0100", "Fußball, Deutschland")
C = eintrag("Klick mich", "javascript:alert(1)", "Sat, 26 Dec 2026 17:58:00 +0100", "Fußball")
D = eintrag("Alt", "https://www.fussballtransfers.com/a3-alt", "Tue, 15 Dec 2026 09:00:00 +0100", "Fußball, Spanien")
NBA = """===Trades===
{| class="wikitable"
! colspan="4" |December
|-
| rowspan=2 | December 16
|align="left" valign="top" |To [[Denver Nuggets]]<hr/>
*[[Kris Dunn]]
*2031 CLE first-round pick{{refn|group=a|Text mit {{klammer}} darin}}
|align="left" valign="top" |To [[Los Angeles Clippers]]<hr/>
*[[Aaron Gordon (basketball)|Aaron Gordon]]
*Cash considerations
|<ref>{{cite web|title=A|b}}</ref>
|-
|colspan=2 align="left" |To [[Washington Wizards]]<hr/>
*2030 second-round pick swap right
*Draft rights to [[Tre Mann]] (from Charlotte)
|-
| September 8
|To [[Utah Jazz]]<hr/>
*[[Josh Green]]
|To [[Chicago Bulls]]<hr/>
*[[Buddy Hield]]
|}
===Free agents===
{| class="wikitable"
|-
| style="width:20px; background:#cfc;"| <sup>R</sup>
| Denotes something
|}
{| class="wikitable sortable"
! Player
|-
| {{sortname|Gary|Trent Jr.}}
|align="center" rowspan=2| December 25
|align="center"| [[Portland Trail Blazers]]
|align="center"| [[Milwaukee Bucks]]<br>{{small|(Contract voided on December 25)}}
|align="center"| <ref name="x" />
|-
| {{sortname|Jevon|Carter|dab=basketball}}
|colspan=2 align="center"| [[Orlando Magic]]
|align="center"| <ref>x</ref>
|-
| {{sortname|Kevin|Love}}
|align="center"| 
|align="center"| 
|align="center"| [[Utah Jazz]]
|align="center"| 
|}
===Two-way contracts===
{|
|-
| {{sortname|Tyreke|Key}}
| December 19
| [[Toronto Raptors]]
| [[Raptors 905]]<br>{{small|([[NBA G League]])}}
|}
===Waived===
{|
|-
| style=background:#aee| {{sortname|Drew|Peterson}}<sup>†</sup>
|align="center"| December 24
|align="center"| [[Chicago Bulls]]
|}
====Training camp cuts====
"""


W = {"fussball": {"klassen": {"absage": -1.0, "fix": 1.0, "verhandlung": 0.5, "abschied": 0.5}, "basis": -1.0, "nennungen": 0.5}, "nba": {"klassen": {}, "basis": -1.0, "nennungen": 0.8}}
E1 = eintrag("BVB: Klares Votum zu Bensebaini & Sabitzer im Poker", "https://www.fussballtransfers.com/a4", "Sat, 26 Dec 2026 20:46:00 +0100", "Fußball, Deutschland, Bundesliga, Ramy Bensebaïni, Marcel Sabitzer, BVB, Borussia Dortmund")
OFF = """<article class="articleCompact "> <a class="articleCompact__link " href="https://www.fussballtransfers.com/a1-rashford"> <span class="articleCompact__date">26/12</span> <h3 class="articleCompact__title">Winter-Leihe: Bayern wird bei Rashford aktiv</h3> </a> </article>
<article class="articleCompact "> <a class="articleCompact__link " href="https://www.fussballtransfers.com/a8-fix"> <span class="articleCompact__date">26/12</span> <span class="articleCompact__specificity"> <span class="tags ">Offiziell</span> </span> <h3 class="articleCompact__title">Dresden holt B&amp;B-Neuzugang</h3> </a> </article>
<article class="articleCompact "> <a class="articleCompact__link " href="https://www.fussballtransfers.com/a9-vertrag"> <span class="articleCompact__date">26/12</span> <span class="tags ">Offiziell</span> <h3 class="articleCompact__title">Buendía verlängert bei Villa</h3> </a> </article>""".encode()


def tags(*k): return "".join(f"<category><![CDATA[{x}]]></category>" for x in k)
def us(titel, zeit, *k, host="www.hoopsrumors.com"): return f"<item><title>{titel}</title><link>https://{host}/{abs(hash(titel))}.html</link><pubDate>{zeit}</pubDate>{tags(*k)}</item>"


HR = feed(us("Trade Rumors: Morant, Kuminga, Wizards", "Sat, 26 Dec 2026 22:07:19 +0000", "Memphis Grizzlies", "Ja Morant", "Jonathan Kuminga", "CJ McCollum"),
          us("Celtics’ Tatum Out Two Weeks", "Sat, 26 Dec 2026 21:07:19 +0000", "Boston Celtics", "Jayson Tatum"),
          us("Jazz Waive Kobe Bufkin After Trade", "Sat, 26 Dec 2026 18:15:17 +0000", "Transactions", "Utah Jazz", "Kobe Bufkin"))
PFR = feed(us("Texans Could Trade Will Anderson", "Sat, 26 Dec 2026 22:07:19 +0000", "Houston Texans", "Will Anderson", host="www.profootballrumors.com"),
           us("Cardinals Sign S Andrew Wingard", "Sat, 26 Dec 2026 01:01:40 +0000", "Arizona Cardinals", "Transactions", host="www.profootballrumors.com"),
           us("Panthers Activate LT Ikem Ekwonu", "Sat, 26 Dec 2026 01:01:40 +0000", "Transactions", host="www.profootballrumors.com"))
MST = feed(us("Entscheidung im Januar: Ferrari lässt sich Zeit bei Teamchef-Entscheidung", "Sat, 26 Dec 2026 14:33:04 +0100", host="www.motorsport-total.com"),
           us("Formel-1-TV-Quoten 2026: Verluste", "Sat, 26 Dec 2026 14:33:04 +0100", host="www.motorsport-total.com"),
           us("Warum der Wechsel des Reifens half", "Sat, 12 Dec 2026 14:33:04 +0100", host="www.motorsport-total.com"))
NFLW = """=== Trades ===
Text <!-- * March 1: Las Vegas traded X [[Falsch]] to Buffalo in exchange for nichts. -->
* March 11: Detroit traded RB [[David Montgomery (American football)|David Montgomery]] to Houston in exchange for a pick.<ref>x</ref>
* November 10: Las Vegas traded QB [[Kirk Cousins]] and a 2027 pick to Minnesota in exchange for a 2027 third-round selection.<ref name="a">{{cite|x}}</ref>
* November 10: Atlanta traded C [[Ryan Neuzil]] to the New York Jets in exchange for G [[Andrew Vorhees]] and a 2028 sixth-round selection.
=== Retirements ===
"""
F26 = """== Entries ==
{| class="wikitable"
|-
| data-sort-value="Haas" | {{flagg|cnxa|United States}}[[Toyota Gazoo Racing|TGR]] Haas F1 Team
! [[Haas F1 Team|Haas]]-[[Scuderia Ferrari|Ferrari]]
| align="center" | 31<br>51<br>87
| {{flagg|cnxa|France}}[[Esteban Ocon]]<br>{{flagg|cnxa|Brazil}}[[Rafael Câmara]]<br>{{nowrap|{{flagg|cnxa|United Kingdom}}[[Oliver Bearman]]}}
| align="center" | 1–19{{efn|[[Esteban Ocon]] war dabei.}}<br>20–23<br>All
|-
| data-sort-value="Audi" | {{flagg|cnxa|Germany}}Audi
| align="center" | 5<br>27
| {{flagg|cnxa|Brazil}}[[Gabriel Bortoleto]]<br>{{flagg|cnxa|Germany}}[[Nico Hülkenberg]]
| align="center" | All<br>All
|}
=== Driver changes ===
"""
F27 = """==Entries==
{| class="wikitable"
|-
| <span data-sort-value="Haas">{{flagg|cnxa|United States}}Haas</span>
| {{flagg|cnxa|Brazil}}[[Rafael Câmara]]<br>{{flagg|cnxa|Germany}}[[Nico Hülkenberg]]
|-
| <span data-sort-value="Audi">{{flagg|cnxa|Germany}}Audi</span>
| {{flagg|cnxa|Brazil}}[[Gabriel Bortoleto]]<br>TBA
|}
=== Driver changes ===
"""


def test_geruechte_ohne_ranglisten_und_fremde_links():
    n = transfers.lies_fussball(feed(A, B, C, D), J)
    assert n == [{"titel": "Winter-Leihe: Bayern wird bei Rashford aktiv", "link": "https://www.fussballtransfers.com/a1-rashford", "zeit": "2026-12-26T19:43+01:00", "klasse": "verhandlung", "personen": ["Marcus Rashford"], "genannt": ["Marcus Rashford"]}]


def test_personen_aus_den_schlagworten_und_nur_wenn_im_titel_genannt():
    n = transfers.lies_fussball(feed(E1), J)[0]; assert n["genannt"] == ["Ramy Bensebaïni", "Marcel Sabitzer"]


def test_kaputter_feed_wird_gemeldet():
    with pytest.raises(QuellenFehler): transfers.lies_fussball(b"<html>Wartung", J)
    with pytest.raises(QuellenFehler): transfers.lies_fussball(feed(), J)


def test_offizielle_wechsel_ohne_vertragsverlaengerung():
    assert transfers.lies_offiziell(OFF, J.date()) == ([{"titel": "Dresden holt B&B-Neuzugang", "link": "https://www.fussballtransfers.com/a8-fix", "tag": "2026-12-27"}], {"https://www.fussballtransfers.com/a8-fix", "https://www.fussballtransfers.com/a9-vertrag"})


def test_nba_nfl_und_formel_1_werden_getrennt():
    g, v = transfers.lies_us(HR, J, "nba"); assert [(x["titel"], x["genannt"]) for x in g] == [("Trade Rumors: Morant, Kuminga, Wizards", ["Ja Morant", "Jonathan Kuminga"])]
    g, v = transfers.lies_us(PFR, J, "nfl"); assert [x["titel"] for x in g] == ["Texans Could Trade Will Anderson"] and [x["titel"] for x in v] == ["Cardinals Sign S Andrew Wingard"]
    assert [x["titel"] for x in transfers.lies_f1(MST, J)] == ["Entscheidung im Januar: Ferrari lässt sich Zeit bei Teamchef-Entscheidung"]


def test_nfl_trades_mit_beiden_richtungen():
    assert transfers.lies_nfl_trades(NFLW, J.date()) == [
        {"art": "Trade", "tag": "2026-11-10", "spieler": "Kirk Cousins", "zu": "Minnesota Vikings", "von": "Las Vegas Raiders"},
        {"art": "Trade", "tag": "2026-11-10", "spieler": "Ryan Neuzil", "zu": "New York Jets", "von": "Atlanta Falcons"},
        {"art": "Trade", "tag": "2026-11-10", "spieler": "Andrew Vorhees", "zu": "Atlanta Falcons", "von": "New York Jets"}]


def test_formel_1_fahrerwechsel_zur_neuen_saison():
    assert transfers.lies_f1_wechsel(F26, F27, 2027) == [{"art": "Saison 2027", "tag": None, "spieler": "Nico Hülkenberg", "zu": "Haas", "von": "Audi"}, {"art": "Saison 2027", "tag": None, "spieler": "Rafael Câmara", "zu": "Haas", "von": None}]


def test_chance_nur_im_zeitraum_fuer_den_getestet_wurde():
    w = W["fussball"]; assert wechsel.chance(w, "fix", 3) > wechsel.chance(w, "fix", 0) > wechsel.chance(w, "absage", 0)
    assert all(wechsel.chance(w, k, n) % 5 == 0 and 5 <= wechsel.chance(w, k, n) <= 95 for k in ("fix", "absage", "interesse") for n in (0, 4, 50))
    assert wechsel.aktiv("fussball", dt.date(2026, 12, 27)) and not wechsel.aktiv("fussball", dt.date(2027, 6, 1)) and not wechsel.aktiv("nba", dt.date(2027, 3, 1)) and not wechsel.aktiv("nfl", dt.date(2026, 12, 27))


def test_nba_wechsel_mit_datum_teams_und_uebersetzung():
    w = transfers.lies_nba(NBA, J.date())
    trades = [x for x in w if x["art"] == "Trade"]
    assert trades == [{"art": "Trade", "tag": "2026-12-16", "seiten": [
        {"team": "Denver Nuggets", "erhaelt": ["Kris Dunn", "Erstrundenpick 2031 (CLE)"]},
        {"team": "Los Angeles Clippers", "erhaelt": ["Aaron Gordon", "Geldzahlung"]},
        {"team": "Washington Wizards", "erhaelt": ["Tauschrecht Zweitrundenpick 2030", "Draft-Rechte an Tre Mann"]}]}]
    assert {"art": "Neuer Vertrag", "tag": "2026-12-25", "spieler": "Gary Trent Jr.", "zu": "Portland Trail Blazers", "von": "Milwaukee Bucks"} in w
    assert {"art": "Neuer Vertrag", "tag": "2026-12-25", "spieler": "Jevon Carter", "zu": "Orlando Magic", "von": "Orlando Magic"} in w
    assert {"art": "Zwei-Wege-Vertrag", "tag": "2026-12-19", "spieler": "Tyreke Key", "zu": "Toronto Raptors", "von": "Raptors 905"} in w
    assert {"art": "Entlassen", "tag": "2026-12-24", "spieler": "Drew Peterson", "zu": None, "von": "Chicago Bulls"} in w
    assert len(w) == 5 and [x["tag"] for x in w] == sorted((x["tag"] for x in w), reverse=True)


@pytest.mark.parametrize("tag,titel", [(dt.date(2026, 12, 27), "List of 2026–27 NBA season transactions"), (dt.date(2027, 3, 1), "List of 2026–27 NBA season transactions"), (dt.date(2027, 7, 2), "List of 2027–28 NBA season transactions")])
def test_titel_der_nba_liste(tag, titel): assert transfers.nba_titel(tag) == titel


class Q:
    def __init__(self, **k): self.k, self.rufe = {"feed": feed(A, E1), "offiziell": OFF, "nba": HR, "nfl": PFR, "f1": MST, "wiki": {"List of 2026–27 NBA season transactions": NBA, "2026 NFL season": NFLW, "2026 Formula One World Championship": F26, "2027 Formula One World Championship": F27}} | k, []
    def _gib(self, n):
        self.rufe.append(n)
        if self.k[n] is None: raise QuellenFehler(f"{n} nicht erreichbar")
        return self.k[n]
    def transferfeed(self): return self._gib("feed")
    def transferarchiv(self, tag): return self._gib("offiziell")
    def newsfeed(self, sport): return self._gib(sport)
    def wikiseiten(self, titel): return self._gib("wiki")


def test_lauf_fuer_vier_sportarten():
    q = Q(); z = transfers.laufen({}, J, q, W); s = z["sport"]
    assert z["fehler"] is None and list(s) == ["fussball", "nba", "nfl", "f1"]
    a, b = s["fussball"]["geruechte"]; assert a["chancen"] == [] and b["chancen"] == [["Marcus Rashford", 40]]      # zwei Namen im Titel: nicht getestet, also keine Zahl
    assert [n for n, _ in s["nba"]["geruechte"][0]["chancen"]] == ["Ja Morant", "Jonathan Kuminga"] and all(x["chancen"] == [] for k in ("nfl", "f1") for x in s[k]["geruechte"])
    assert [len(s[k]["vollzogen"]) for k in s] == [1, 5, 3, 2] and [x["titel"] for x in s["nfl"]["meldungen"]] == ["Cardinals Sign S Andrew Wingard"]
    assert not any("klasse" in x or "personen" in x for k in s for x in s[k]["geruechte"])


def test_takt_und_wikipedia_nur_einmal_am_tag():
    assert transfers.faellig(J, {}); z = transfers.laufen({}, J, Q(), W)
    assert not transfers.faellig(J + dt.timedelta(minutes=60), z) and transfers.faellig(J + dt.timedelta(minutes=121), z)
    q = Q(); transfers.laufen(z, J + dt.timedelta(hours=2, minutes=1), q, W); assert "wiki" not in q.rufe and "feed" in q.rufe


def test_ausfall_einer_quelle_laesst_die_anderen_laufen():
    z = transfers.laufen({}, J, Q(), W); n = transfers.laufen(z, J + dt.timedelta(days=1), Q(feed=None, wiki=None), W)
    assert n["sport"]["fussball"]["geruechte"] == z["sport"]["fussball"]["geruechte"] and n["sport"]["nba"]["vollzogen"] == z["sport"]["nba"]["vollzogen"]
    assert "feed nicht erreichbar" in n["fehler"] and "wiki nicht erreichbar" in n["fehler"] and n["stand"] == (J + dt.timedelta(days=1)).isoformat(timespec="minutes")


def test_meldungen_werden_ergaenzt_und_erhoehen_die_zahl_der_nennungen():
    z = transfers.laufen({}, J, Q(), W)
    F = eintrag("Rashford: Angebot von Barça", "https://www.fussballtransfers.com/a9", "Sun, 27 Dec 2026 13:00:00 +0100", "Fußball, Spanien, La Liga, Marcus Rashford, FCB, FC Barcelona")
    n = transfers.laufen(z, J + dt.timedelta(hours=3), Q(feed=feed(F, A)), W); g = n["sport"]["fussball"]["geruechte"]
    assert [x["titel"][:8] for x in g] == ["Rashford", "BVB: Kla", "Winter-L"] and g[0]["chancen"][0][1] >= g[2]["chancen"][0][1] and n["nennungen"]["fussball"]["rashford"] == ["a1-rashford 2026-12-26", "a9 2026-12-27"]


def test_noch_leeres_archiv_von_heute_ist_kein_fehler():
    class L(Q):
        def transferarchiv(self, tag): return OFF if tag < J.date() else b"<html>noch nichts</html>"
    z = transfers.laufen({}, J, L(), W); assert z["fehler"] is None and [x["tag"] for x in z["sport"]["fussball"]["vollzogen"]] == ["2026-12-26"]
    assert "unerwartetes Format" in transfers.laufen({}, J, Q(offiziell=b"<html>Umbau</html>"), W)["fehler"]


def test_keine_zahl_fuer_trainer_und_doppelte_schlagzeilen_und_kurzer_name():
    k = "Fußball, Italien, Serie A, "; t = lambda titel, kat, i: eintrag(titel, f"https://www.fussballtransfers.com/b{i}", "Sat, 26 Dec 2026 19:43:00 +0100", k + kat)
    z = transfers.laufen({}, J, Q(feed=feed(t("Wilder Tausch um Simeone?", "Diego Simeone, ATM, Atlético Madrid", 1), t("Kane im Fokus | Vini-Hammer im Winter?", "Harry Kane, FCB, FC Bayern", 2),
                                                t("Werder wittert Mbangula-Millionen", "Samuel-Germain Kinduelu Mbangula Tshifunda, SVW, SV Werder Bremen", 3))), W)
    assert [x["chancen"] for x in z["sport"]["fussball"]["geruechte"]] == [[], [], [["Mbangula", 40]]]


def test_offiziell_zeigt_nur_eindeutige_vereinswechsel():
    a = lambda t, i: f'<article class="articleCompact "><a href="https://www.fussballtransfers.com/o{i}"><span class="tags ">Offiziell</span><h3 class="articleCompact__title">{t}</h3></a></article>'
    ja = ["Neuer Klub für Zinchenko", "Bayer verleiht Oermann", "Mit Klausel: Richarlison verlässt die Spurs", "Brunner-Deal besiegelt", "Schalke gibt Porath ab", "Ex-Schalker Raman löst Vertrag auf", "Köln bricht Leihe ab"]
    nein = ["Rice hat unterschrieben", "Compper muss gehen", "Eriksen verkündet Karriereende", "Satter Gehaltssprung: Anton schwört dem BVB die Treue", "Große Aufgabe für Pandev", "Bitterer Korb für United"]
    assert [x["titel"] for x in transfers.lies_offiziell("".join(a(t, i) for i, t in enumerate(ja + nein)).encode(), J.date())[0]] == ja


def test_nba_ohne_trainer_und_eigene_beitraege_der_seite():
    f = feed(us("Knicks Notes: Towns, Trade Talk, Brown", "Sat, 26 Dec 2026 22:07:19 +0000", "New York Knicks", "Karl-Anthony Towns", "Mike Brown"),
             us("Hoops Rumors Front Office Subscriber Chat Transcript: 12/24/2026", "Sat, 26 Dec 2026 21:07:19 +0000", "Front Office Chats"),
             us("Hoops Rumors Glossary: Starter Criteria", "Sat, 26 Dec 2026 21:07:19 +0000", "Hoops Rumors Glossary"), us("And-Ones: Hezonja, TV Deal", "Sat, 26 Dec 2026 21:07:19 +0000", "Mario Hezonja"))
    assert [(x["titel"], x["genannt"]) for x in transfers.lies_us(f, J, "nba")[0]] == [("Knicks Notes: Towns, Trade Talk, Brown", ["Karl-Anthony Towns"])]


def test_kurzmeldung_zum_neuen_datenformat():
    z = {"fehler": "NBA: Timeout", "sport": {"fussball": {"geruechte": [1, 2], "vollzogen": [1]}, "nba": {"geruechte": [], "vollzogen": [1]}}}
    assert transfers.kurzmeldung(z) == "Transfer-News: fussball 2 Gerüchte, 1 vollzogen; nba 0 Gerüchte, 1 vollzogen. Hinweis: NBA: Timeout"
