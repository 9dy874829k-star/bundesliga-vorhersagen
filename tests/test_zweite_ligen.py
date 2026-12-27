import csv, datetime as dt
from pathlib import Path
import pytest
from betrieb import ligen, weitere
from betrieb.quellen import Quellen
from betrieb.teams import TABELLE, daten_name, kurz
from test_weitere import J, Q, ereignis

# Alle Vereine 2026/27, wie sie in den Ergebnisdaten heißen
DATEN = {"elc": "Birmingham;Blackburn;Bolton;Bristol City;Burnley;Cardiff;Charlton;Derby;Lincoln;Middlesbrough;Millwall;Norwich;Portsmouth;Preston;QPR;Sheffield United;Southampton;Stoke;Swansea;Watford;West Brom;West Ham;Wolves;Wrexham",
         "laliga2": "Albacete;Almeria;Andorra;Burgos;Cadiz;Castellon;Celta B;Ceuta;Cordoba;Eibar;Eldense;Girona;Granada;Las Palmas;Leganes;Mallorca;Oviedo;Sabadell;Sociedad B;Sp Gijon;Tenerife;Valladolid"}


@pytest.mark.parametrize("liga", DATEN)
def test_jeder_verein_der_zweiten_ligen_ist_genau_einmal_zugeordnet(liga):
    assert sorted(v[1] for v in TABELLE[liga].values()) == sorted(DATEN[liga].split(";"))
    assert len({v[0] for v in TABELLE[liga].values()}) == len(TABELLE[liga])


@pytest.mark.parametrize("liga,name,k", [("elc", "West Bromwich Albion", "West Brom"), ("elc", "Queens Park Rangers", "QPR"), ("laliga2", "Sporting Gijón", "Gijón"), ("laliga2", "Celta Fortuna", "Celta B")])
def test_kurznamen(liga, name, k): assert kurz(liga, name) == k and daten_name(liga, name)


@pytest.mark.parametrize("liga,datei", [("epl", "E0"), ("laliga", "SP1"), ("elc", "E1"), ("laliga2", "SP2")])
def test_ergebnisse_kommen_aus_der_richtigen_datei(liga, datei, monkeypatch):
    q, urls = Quellen(), []
    monkeypatch.setattr(q, "_hole", lambda url, *a, **k: (urls.append(url), (b"HomeTeam,AwayTeam\nA,B\n", {}))[1])
    q.fussball(liga, 2026); assert urls[0].endswith(f"/2627/{datei}.csv")


@pytest.mark.parametrize("liga,h,g", [("elc", "Wrexham AFC", "Millwall"), ("laliga2", "Cádiz CF", "Girona FC")])
def test_zweite_ligen_rechnen_mit_eigenem_modell_neben_dem_markt(liga, h, g):
    a, b = daten_name(liga, h), daten_name(liga, g); t = DATEN[liga].split(";"); zeilen = []
    for i in range(8):
        for k in range(0, 22, 2):
            x, y = t[(k + i) % 22], t[(k + 7 * i + 1) % 22]
            if x != y: zeilen.append({"Date": f"{1 + i * 3:02d}/11/2026", "Time": "15:00", "HomeTeam": x, "AwayTeam": y, "FTHG": "2", "FTAG": "1", "FTR": "H", "HC": "5", "AC": "4", "HxG": "1.4", "AxG": "1.0"})
    class M(Q):
        def fussball(self, liga, jahr): return zeilen
    z, neu = weitere.laufen({}, J, M({liga: [ereignis(h, g, .8, (2.1, 3.6), remis=3.3)]}), [liga], None, 0)
    p, = neu
    assert z[liga]["fehler"] is None and p["markt"] and p["modell"] and len(p["p"]) == 3 and z[liga]["statistik"]


def test_zweite_ligen_schonen_das_quotenkontingent():
    t = lambda d: [{"anstoss": (J + dt.timedelta(days=d)).isoformat()}]; gestern = (J - dt.timedelta(hours=24)).isoformat()
    for l in DATEN:
        assert ligen.quoten_noetig(l, t(.8), gestern, J) and not ligen.quoten_noetig(l, t(2), gestern, J)
