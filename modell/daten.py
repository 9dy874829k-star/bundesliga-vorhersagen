"""Laden und Prüfen der Spieldaten aus Football-Data.co.uk und OpenLigaDB."""
import csv, datetime as dt, json
from dataclasses import dataclass
from pathlib import Path
from zoneinfo import ZoneInfo

BERLIN = ZoneInfo("Europe/Berlin")
LIGEN = {"bl1": "D1", "bl2": "D2"}
SAMMELSPALTEN = {"Max", "Avg", "BFE"}  # Maximum, Mittel und Wettbörse sind keine einzelnen Buchmacher
STATISTIKEN = {"schuesse": "S", "schuesse_aufs_tor": "ST", "ecken": "C", "gelbe": "Y", "rote": "R"}

# Football-Data-Name -> OpenLigaDB-Name
VEREINE = {
    "Augsburg": "FC Augsburg", "Bayern Munich": "FC Bayern München", "Bielefeld": "DSC Arminia Bielefeld",
    "Bochum": "VfL Bochum", "Braunschweig": "Eintracht Braunschweig", "Cottbus": "Energie Cottbus",
    "Darmstadt": "SV Darmstadt 98", "Dortmund": "Borussia Dortmund", "Dresden": "Dynamo Dresden",
    "Ein Frankfurt": "Eintracht Frankfurt", "Elversberg": "SV 07 Elversberg", "Erzgebirge Aue": "Erzgebirge Aue",
    "FC Koln": "1. FC Köln", "Fortuna Dusseldorf": "Fortuna Düsseldorf", "Freiburg": "SC Freiburg",
    "Greuther Furth": "SpVgg Greuther Fürth", "Hamburg": "Hamburger SV", "Hannover": "Hannover 96",
    "Hansa Rostock": "Hansa Rostock", "Heidenheim": "1. FC Heidenheim 1846", "Hertha": "Hertha BSC",
    "Hoffenheim": "TSG Hoffenheim", "Holstein Kiel": "Holstein Kiel", "Ingolstadt": "FC Ingolstadt 04",
    "Kaiserslautern": "1. FC Kaiserslautern", "Karlsruhe": "Karlsruher SC", "Leverkusen": "Bayer 04 Leverkusen",
    "M'gladbach": "Borussia Mönchengladbach", "Magdeburg": "1. FC Magdeburg", "Mainz": "1. FSV Mainz 05",
    "Nurnberg": "1. FC Nürnberg", "Osnabruck": "VfL Osnabrück", "Paderborn": "SC Paderborn 07",
    "Preußen Münster": "Preußen Münster", "RB Leipzig": "RB Leipzig", "Regensburg": "Jahn Regensburg",
    "Sandhausen": "SV Sandhausen", "Schalke 04": "FC Schalke 04", "St Pauli": "FC St. Pauli",
    "Stuttgart": "VfB Stuttgart", "Ulm": "SSV Ulm 1846", "Union Berlin": "1. FC Union Berlin",
    "Wehen": "SV Wehen Wiesbaden", "Werder Bremen": "SV Werder Bremen", "Wolfsburg": "VfL Wolfsburg",
    "Wurzburger Kickers": "Würzburger Kickers",
}
# Abgebrochen oder nachträglich gewertet: Der Endstand spiegelt nicht das Spiel wider.
GEWERTET = {("VfL Bochum", "Borussia Mönchengladbach", "2022-03-18"), ("1. FC Union Berlin", "VfL Bochum", "2024-12-14")}
_BEKANNT = set(VEREINE.values())


class DatenFehler(Exception):
    pass


class UnbekannterVerein(DatenFehler):
    pass


@dataclass(frozen=True)
class Spiel:
    heim: str
    gast: str
    anstoss: dt.datetime        # Europe/Berlin
    bekannt_ab: dt.date         # Tag, an dem das Ergebnis frühestens feststand
    tore_h: int
    tore_a: int
    xg_h: float | None
    xg_a: float | None
    statistik: dict             # Name -> (Heim, Gast)
    quoten_frueh: list
    quoten_schluss: list


def _zahl(x):
    return float(x) if x not in (None, "") else None


def _aus_fd(name):
    if name not in VEREINE:
        raise UnbekannterVerein(f"Unbekannter Verein bei Football-Data.co.uk: {name!r}")
    return VEREINE[name]


def _aus_ol(name):
    if name.strip() not in _BEKANNT:
        raise UnbekannterVerein(f"Unbekannter Verein bei OpenLigaDB: {name!r}")
    return name.strip()


def _quoten(zeile, schluss):
    aus = []
    for spalte in zeile:
        if not spalte or not spalte.endswith("H"):
            continue
        stamm = spalte[:-1]
        if stamm + "D" not in zeile or stamm + "A" not in zeile:
            continue
        ist_schluss = stamm.endswith("C")
        anbieter = stamm[:-1] if ist_schluss else stamm
        if ist_schluss != schluss or anbieter in SAMMELSPALTEN:
            continue
        q = tuple(_zahl(zeile[stamm + k]) for k in "HDA")
        if all(x and x > 1 for x in q):
            aus.append(q)
    return aus



def anstosszeit(m):
    return dt.datetime.fromisoformat(m["matchDateTimeUTC"].replace("Z", "+00:00")).astimezone(BERLIN)


def _index(eintraege, quelle):
    aus = {}
    for schluessel, wert in eintraege:
        if schluessel in aus:
            raise DatenFehler(f"Spiel doppelt bei {quelle}: {' - '.join(schluessel)}")
        aus[schluessel] = wert
    return aus


def abgleichen(fd_zeilen, ol_spiele):
    """Verwendet nur Spiele, deren Endstand in beiden Quellen gleich ist."""
    fd = _index((((_aus_fd(z["HomeTeam"]), _aus_fd(z["AwayTeam"])), z) for z in fd_zeilen), "Football-Data.co.uk")
    ol = _index((((_aus_ol(m["team1"]["teamName"]), _aus_ol(m["team2"]["teamName"])), m) for m in ol_spiele), "OpenLigaDB")
    spiele, meldungen = [], []
    for k in sorted(fd.keys() | ol.keys()):
        name, m, z = " - ".join(k), ol.get(k), fd.get(k)
        end = [r for r in m["matchResults"] if r["resultTypeID"] == 2] if m and m["matchIsFinished"] else []
        if not end:
            if z:
                meldungen.append(f"{name}: Endstand nur in Football-Data.co.uk, nicht verwendet")
            continue
        if not z:
            meldungen.append(f"{name}: Endstand nur in OpenLigaDB, nicht verwendet")
            continue
        t_ol, t_fd = (end[0]["pointsTeam1"], end[0]["pointsTeam2"]), (int(z["FTHG"]), int(z["FTAG"]))
        if t_ol != t_fd:
            meldungen.append(f"{name}: Widerspruch beim Endstand, OpenLigaDB {t_ol[0]}:{t_ol[1]}, "
                             f"Football-Data.co.uk {t_fd[0]}:{t_fd[1]}, nicht verwendet")
            continue
        an = anstosszeit(m)
        if (*k, str(an.date())) in GEWERTET:
            meldungen.append(f"{name}: abgebrochen oder am grünen Tisch gewertet, nicht verwendet")
            continue
        statistik = {n: (_zahl(z.get("H" + s)), _zahl(z.get("A" + s))) for n, s in STATISTIKEN.items()}
        if all(None in v for v in statistik.values()):
            meldungen.append(f"{name}: Endstand ohne Spielstatistik, Wertung prüfen, nicht verwendet")
            continue
        tag = dt.datetime.strptime(z["Date"], "%d/%m/%Y").date()
        if tag != an.date():
            meldungen.append(f"{name}: Datum weicht ab, OpenLigaDB {an.date()}, Football-Data.co.uk {tag}")
        spiele.append(Spiel(*k, an, max(tag, an.date()), *t_fd, _zahl(z.get("HxG")), _zahl(z.get("AxG")),
                            statistik, _quoten(z, False), _quoten(z, True)))
    return sorted(spiele, key=lambda s: (s.anstoss, s.heim)), meldungen


def quotenstand(tag):
    """Football-Data sammelt freitags fürs Wochenende (Fr-Mo) und dienstags für Di-Do."""
    w = tag.weekday()
    return tag - dt.timedelta((w - 4) % 7 if w in (4, 5, 6, 0) else w - 1)


def lade_saison(ordner, liga, jahr):
    """jahr = Startjahr der Saison, z. B. 2026 für 2026/27."""
    s = f"{jahr % 100:02d}{(jahr + 1) % 100:02d}"
    with open(Path(ordner) / f"{LIGEN[liga]}_{s}.csv", encoding="utf-8-sig", errors="replace") as f:
        fd = [z for z in csv.DictReader(f) if z.get("HomeTeam")]
    ol = json.loads((Path(ordner) / f"{liga}_{jahr}.json").read_text())
    return (*abgleichen(fd, ol), ol)
