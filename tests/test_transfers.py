import datetime as dt, json
import pytest
from betrieb import transfers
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


def test_schlagzeilen_nur_mit_titel_link_zeit_und_land():
    n = transfers.lies_feed(feed(A, B, C, D), J)
    assert n == [{"titel": "Winter-Leihe: Bayern wird bei Rashford aktiv", "link": "https://www.fussballtransfers.com/a1-rashford", "zeit": "2026-12-26T19:43+01:00", "laender": ["Deutschland", "England"]}]


def test_kaputter_feed_wird_gemeldet():
    with pytest.raises(QuellenFehler): transfers.lies_feed(b"<html>Wartung", J)
    with pytest.raises(QuellenFehler): transfers.lies_feed(feed(), J)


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
    def __init__(self, f=None, n=None): self.f, self.n, self.rufe = f, n, []
    def transferfeed(self):
        self.rufe.append("feed")
        if self.f is None: raise QuellenFehler("Feed nicht erreichbar")
        return self.f
    def nba_wechsel(self, titel):
        self.rufe.append("nba")
        if self.n is None: raise QuellenFehler("Wikipedia: 429")
        return self.n


def test_lauf_alle_zwei_stunden_nba_einmal_am_tag(tmp_path):
    assert transfers.faellig(J, {})
    q = Q(feed(A), NBA); z = transfers.laufen({}, J, q)
    assert len(z["news"]) == 1 and len(z["nba"]) == 5 and z["fehler"] is None
    assert not transfers.faellig(J + dt.timedelta(minutes=60), z) and transfers.faellig(J + dt.timedelta(minutes=121), z)
    q2 = Q(feed(A), NBA); transfers.laufen(z, J + dt.timedelta(hours=2, minutes=1), q2); assert q2.rufe == ["feed"]


def test_ausfall_behaelt_alte_werte_und_meldet_ihn():
    z = transfers.laufen({}, J, Q(feed(A), NBA)); n = transfers.laufen(z, J + dt.timedelta(days=1), Q())
    assert n["news"] == z["news"] and n["nba"] == z["nba"] and "Feed nicht erreichbar" in n["fehler"] and n["stand"] == z["stand"]
    assert not transfers.faellig(J + dt.timedelta(days=1, minutes=30), n)


def test_neue_schlagzeilen_ergaenzen_alte_ohne_doppelte():
    z = transfers.laufen({}, J, Q(feed(A), NBA))
    E = eintrag("Neu", "https://www.fussballtransfers.com/a9", "Sun, 27 Dec 2026 13:00:00 +0100", "Fußball, Spanien")
    n = transfers.laufen(z, J + dt.timedelta(hours=3), Q(feed(E, A), NBA)); assert [x["titel"] for x in n["news"]] == ["Neu", "Winter-Leihe: Bayern wird bei Rashford aktiv"]
