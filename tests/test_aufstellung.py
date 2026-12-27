import datetime as dt
from betrieb import aufstellung as a

KOPF = "== Squad ==\n===Appearances and goals===\n{{Efs start|[[Bundesliga]]|[[DFB-Pokal]]}}\n"


def efs(n, pos, name, einsatz): return f"{{{{Efs player|no={n}|name=[[{name} (footballer)|{name}]]|pos={pos}|nat=GER |{einsatz}|0|1+0|0}}}}\n"


def kader(spiele=10):
    z = [("GK", "Tor A", f"{spiele}")] + [("DF", f"Ab {i}", f"{spiele}+1") for i in range(4)] + [("MF", f"Mit {i}", f"{spiele}") for i in range(3)]
    z += [("FW", f"St {i}", f"{spiele}") for i in range(2)] + [("FW", "St 2", f"{spiele - 3}+3"), ("MF", "Bank", "3+7"), ("GK", "Tor B", "0")]
    return KOPF + "".join(efs(i, *x) for i, x in enumerate(z)) + "=== Clean sheets ===\n{{Efs player|no=9|pos=GK|name=[[Falsch]]|99|0}}\n"


def test_vorlage_wird_gelesen_und_geprueft():
    e = a.lies_einsaetze(kader())
    assert e["Tor A"] == ["GK", 10] and e["Bank"] == ["MF", 3] and "Falsch" not in e and a.spiele(e) == 10


def test_tabelle_mit_klammern_und_sortname():
    r = "\n|-\n".join(f'|align="left"|{i}||align="left"|{p}||align="left"|{{{{flagicon|BEL}}}} {n}\n|{s}||0||1||0' for i, (p, n, s) in enumerate(
        [("GK", "{{sortname|Senne|Lammens}}", "8")] + [("DF", f"[[D{i}]]", "8(1)") for i in range(4)] + [("MF", f"[[M{i}]]", "8") for i in range(4)] + [("FW", f"''[[F{i}]]''", "8(2)") for i in range(2)]))
    e = a.lies_einsaetze("==Squad statistics==\n{| class=\"wikitable\"\n!No.!!Pos.!!Name!!Apps\n|-\n" + r + "\n|}\n")
    assert e["Senne Lammens"] == ["GK", 8] and e["F1"] == ["FW", 8] and len(e) == 11


def test_startspalte_statt_einsatzspalte():
    # A = Einsätze samt Einwechslungen, S = Startelf: nur S geht mit elf Spielern je Spiel auf
    z = [("Goalkeepers", "G", 8, 8)] + [("Defenders", f"D{i}", 8, 8) for i in range(4)] + [("Midfielders", f"M{i}", 8, 8) for i in range(4)] + [("Forwards", f"F{i}", 8, 8) for i in range(2)] + [("Forwards", "Joker", 8, 0)]
    t, alt = "", ""
    for g, n, e, s in z:
        if g != alt: t += f"|-\n| colspan=\"9\" | '''{g}'''\n"; alt = g
        t += f"|-\n|7||align=\"left\"|[[{n}]]||{{{{flagicon|GER}}}}\n|'''{e}'''||{s}||0\n"
    e = a.lies_einsaetze("===Squad statistics===\n{|\n!A!!S!!G\n" + t + "|}\n")
    assert e["Joker"] == ["FW", 0] and e["G"] == ["GK", 8]


def test_unstimmige_zahlen_werden_verworfen():
    assert a.lies_einsaetze(kader().replace("|10+1|", "|20+1|")) is None and a.lies_einsaetze("== Kader ==\nnichts") is None


def test_wer_den_verein_verlassen_hat_zaehlt_fuer_die_pruefung_aber_nicht_fuer_die_elf():
    zeile = next(z for z in kader().split("\n") if "St 1 (" in z)
    t = kader().replace(zeile + "\n", "").replace("=== Clean", "|-\n! colspan=14 | Players transferred out during the season\n" + zeile + "\n=== Clean")
    e = a.lies_einsaetze(t); assert e["St 0"] == ["FW", 10] and e["St 1"][0] == "weg"
    assert "St 1" not in [n for n, *_ in a.elf(e, None)]


def test_elf_bevorzugt_die_letzten_spiele():
    alt, neu = a.lies_einsaetze(kader(10)), a.lies_einsaetze(kader(13))
    assert [n for n, *_ in a.elf(alt, None)][-1] == "St 2"
    neu["St 2"][1] = 7; neu["Bank"][1] = 6                 # dreimal in Folge Bank statt St 2
    e = a.elf(neu, alt); namen = [x[0] for x in e]
    assert "Bank" in namen and "St 2" not in namen and len(e) == 11 and e[0] == ["Tor A", "GK", 13]


def test_verlauf_je_verein():
    z, t = {}, dt.date(2026, 12, 1)
    a.merke(z, "Köln", kader(10), t); a.merke(z, "Köln", kader(11), t + dt.timedelta(days=5)); a.merke(z, "Köln", kader(12), t + dt.timedelta(days=9))
    s = a.fuer_seite(z)["Köln"]
    assert s["spiele"] == 12 and s["stand"] == "2026-12-10" and s["zuletzt"] == 2 and len(s["elf"]) == 11
    a.merke(z, "Köln", "kaputt", t + dt.timedelta(days=12)); assert a.fuer_seite(z)["Köln"]["stand"] == "2026-12-10"
    a.merke(z, "Neu", kader(6), t); assert a.fuer_seite(z)["Neu"]["zuletzt"] is None


def test_faellig_einmal_am_tag():
    j = dt.datetime(2026, 12, 27, 17, 0, tzinfo=dt.timezone.utc)
    assert a.faellig(j, {}) and not a.faellig(j, {"versuch": "2026-12-27T10:00+01:00"}) and a.faellig(j, {"versuch": "2026-12-26T10:00+01:00"})


def test_position_als_link_und_gesamtspalte_vor_der_liga():
    # wie bei Nottingham und Norwich: Position verlinkt, erste Zahlenspalte zählt alle Einsätze
    z = [("Goalkeeper (association football)|GK", "T", "9", "8")] + [("Defender (association football)#Full-back|RB", f"D{i}", "11", "8+1") for i in range(4)]
    z += [("Midfielder#Central midfielder|CM", f"M{i}", "10", "8") for i in range(4)] + [("Forward (association football)|FW", f"F{i}", "10", "8") for i in range(2)]
    t = "==Appearances==\n{|\n" + "".join(f"|-\n|{i}||[[{p}]]||{{{{flagicon|WAL}}}}||[[{n}]]||'''{g}'''||{l}||0\n" for i, (p, n, g, l) in enumerate(z)) + "|}\n"
    e = a.lies_einsaetze(t)
    assert e["T"] == ["GK", 8] and e["D0"] == ["DF", 8] and e["M1"] == ["MF", 8] and e["F1"] == ["FW", 8]


def test_summenzeile_ist_kein_spieler():
    assert "Total" not in a.lies_einsaetze(kader() + "").keys() and a._name("'''Total'''") is None


def test_veraltete_tabelle_wird_nicht_gezeigt():
    z = {}; a.merke(z, "VfB Stuttgart", kader(5), dt.date(2026, 12, 20))
    assert a.fuer_seite(z, {"VfB Stuttgart": 14}) == {} and a.fuer_seite(z, {"VfB Stuttgart": 7})["VfB Stuttgart"]["spiele"] == 5


class Q:
    def __init__(self, seiten): self.seiten, self.abrufe = seiten, []
    def wikiseiten(self, titel): self.abrufe.append(titel); return {t: self.seiten[t] for t in titel if t in self.seiten}


def test_lauf_holt_gebuendelt_und_haelt_alte_staende(tmp_path):
    j = dt.datetime(2026, 12, 27, 11, 0, tzinfo=dt.timezone.utc)
    q = Q({"2026–27 FC Bayern Munich season": kader(14)}); z = a.laufen({}, j, q)
    assert all(len(t) <= 20 for t in q.abrufe) and len(q.abrufe) <= 6 and list(z["staende"]) == ["Bayern"] and z["fehler"] is None
    a.speichern(tmp_path, z, {"Bayern": 14}); import json
    s = json.loads((tmp_path / "site/daten/aufstellungen.json").read_text()); assert s["vereine"]["Bayern"]["titel"] == "2026–27 FC Bayern Munich season"
    assert a.laden(tmp_path) == z

    class Kaputt:
        def wikiseiten(self, t): from betrieb.fehler import QuellenFehler; raise QuellenFehler("Wikipedia: weg")
    z2 = a.laufen(z, j + dt.timedelta(days=1), Kaputt()); assert z2["staende"] == z["staende"] and z2["fehler"] == "Wikipedia: weg"


def test_neue_saison_beginnt_leer():
    z = a.laufen({}, dt.datetime(2026, 12, 27, 11, tzinfo=dt.timezone.utc), Q({"2026–27 FC Bayern Munich season": kader(14)}))
    assert a.laufen(z, dt.datetime(2027, 8, 27, 11, tzinfo=dt.timezone.utc), Q({}))["staende"] == {}


def test_eingetragener_ausfall_steht_nicht_in_der_elf():
    z = {}; a.merke(z, "Köln", kader(10), dt.date(2026, 12, 1))
    assert "St 0" not in [x[0] for x in a.fuer_seite(z, fehlt={"Köln": ["St 0"]})["Köln"]["elf"]]


def test_namen_passen_zu_den_ligen():
    from betrieb.namen import KURZ
    from betrieb import teams as t
    da = {v[0] for v in KURZ.values()} | {v[0] for T in (t.EPL, t.ELC, t.LALIGA, t.LALIGA2) for v in T.values()}
    assert not set(a.ARTIKEL) - da and {v[0] for v in t.EPL.values()} | {v[0] for v in t.ELC.values()} | {v[0] for v in t.LALIGA.values()} <= set(a.ARTIKEL)
