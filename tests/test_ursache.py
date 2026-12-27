from betrieb.ursache import neue_ergebnisse, neue_formen, schlagzeilen, ursache

N = ("Dortmund", "Mainz")
def pk(p, markt=True, zeit="2027-01-05T18:00+01:00", modell=(.45, .25, .30)):
    return {"p": list(p), "markt": list(p) if markt else None, "modell": list(modell) if modell else None, "zeit": zeit, "anstoss": "2027-01-08T20:30+01:00"}


def test_erste_berechnung():
    assert ursache(None, pk((.6, .2, .2)), N)["titel"] == "Erste Berechnung" and "eigenen Modell" in ursache(None, pk((.45, .25, .3), False), N)["text"][0]


def test_erste_quoten():
    u = ursache(pk((.45, .25, .3), False), pk((.6, .2, .2)), N); assert u["titel"] == "Erstmals Quoten der Wettanbieter"


def test_quoten_fehlen_wieder():
    assert ursache(pk((.6, .2, .2)), pk((.45, .25, .3), False), N)["titel"] == "Keine aktuellen Quoten mehr"


def test_quotenbewegung_nennt_richtung_und_erfindet_kein_ereignis():
    u = ursache(pk((.6, .2, .2)), pk((.55, .2, .25)), N)
    assert u["titel"] == "Wettanbieter trauen Mainz mehr zu" and any("kein Ereignis" in t for t in u["text"])
    assert ursache(pk((.6, .2, .2)), pk((.55, .25, .2)), N)["titel"] == "Wettanbieter rechnen eher mit einem Unentschieden"
    assert ursache(pk((.6, .4)), pk((.65, .35)), ("Ravens", "Browns"))["titel"] == "Wettanbieter trauen Ravens mehr zu"


def test_ereignis_steht_vor_der_quotenbewegung():
    u = ursache(pk((.6, .2, .2)), pk((.55, .2, .25)), N, ["Mainz hat 2:0 gegen Köln gewonnen"])
    assert u["titel"] == "Mainz hat 2:0 gegen Köln gewonnen" and any("Mainz mehr zu" in t for t in u["text"]) and not any("kein Ereignis" in t for t in u["text"])


def test_kaum_veraendert_nennt_kein_ereignis_als_grund():
    u = ursache(pk((.6, .2, .2)), pk((.601, .2, .199)), N, ["Mainz hat 2:0 gegen Köln gewonnen"])
    assert u["titel"] == "Nichts Neues mit Wirkung" and "Mainz hat 2:0 gegen Köln gewonnen" in u["text"][0]
    assert ursache(pk((.6, .2, .2)), pk((.6, .2, .2)), N) == {"titel": "Nichts Neues", "text": ["Quoten und Daten sind praktisch gleich geblieben."]}


def test_nur_modell():
    assert ursache(pk((.45, .25, .3), False), pk((.5, .25, .25), False), N)["titel"] == "Neue Spieldaten im eigenen Modell"


def test_schlagzeile_nur_als_zeitgleich():
    u = ursache(pk((.6, .2, .2)), pk((.55, .2, .25)), N, meldungen=["Dortmund bangt um Kobel"])
    assert u["titel"] == "Wettanbieter trauen Mainz mehr zu" and u["text"][-1] == "Zur selben Zeit gemeldet: „Dortmund bangt um Kobel“. Ob das der Grund war, ist offen."


def test_neue_ergebnisse_aus_dem_spielplan():
    s = lambda h, g, a, e: {"heim": h, "gast": g, "anstoss": a, "beendet": bool(e), "ergebnis": e}
    plan = [s("D", "K", "2027-01-05T18:30:00+01:00", [1, 1]), s("M", "D", "2027-01-02T18:30:00+01:00", [1, 0]), s("X", "M", "2027-01-05T20:30:00+01:00", [0, 2]), s("M", "Y", "2027-01-06T20:30:00+01:00", None)]
    k = {"D": "Dortmund", "K": "Köln", "M": "Mainz", "X": "Bayern", "Y": "Y"}.get
    assert neue_ergebnisse(plan, ("D", "M"), "2027-01-05T18:00+01:00", "2027-01-06T18:00+01:00", k) == ["Dortmund hat 1:1 gegen Köln gespielt", "Mainz hat 2:0 gegen Bayern gewonnen"]
    # lief bei der vorigen Berechnung noch: das Ergebnis ist trotzdem neu
    assert neue_ergebnisse(plan, ("D", "K"), "2027-01-05T19:30+01:00", "2027-01-06T18:00+01:00", k) == ["Dortmund hat 1:1 gegen Köln gespielt"]


def test_neue_formen():
    a = [{"spiele": 5, "form": ["S"]}, {"spiele": 5, "form": ["N"]}]; b = [{"spiele": 6, "form": ["S", "N"]}, {"spiele": 7, "form": ["N", "S", "U"]}]
    assert neue_formen(a, b, N) == ["Dortmund hat das letzte Spiel verloren", "Mainz hat das letzte Spiel unentschieden gespielt"] and neue_formen(None, b, N) == [] and neue_formen(a, a, N) == []


def test_schlagzeilen_im_zeitraum_und_mit_vereinsnamen():
    m = [{"titel": "Dortmund holt X", "zeit": "2027-01-05T19:00+01:00"}, {"titel": "Dortmunder Bier", "zeit": "2027-01-05T19:00+01:00"}, {"titel": "Mainz holt Y", "zeit": "2027-01-01T19:00+01:00"}]
    assert schlagzeilen(m, N, "2027-01-05T18:00+01:00", "2027-01-06T18:00+01:00") == ["Dortmund holt X"]
