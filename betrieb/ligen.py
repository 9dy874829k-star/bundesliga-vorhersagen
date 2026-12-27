"""Weitere Ligen neben der Bundesliga. Ohne Zusatzpakete, damit die Vorprüfung schnell bleibt.
fd: Kürzel der Ergebnisdatei bei Football-Data.co.uk, nur für Fußball mit eigenem Modell.
slot: Uhrzeit des täglichen Laufs (Berlin). taeglich_ab: So viele Tage vor dem nächsten Termin werden Quoten täglich geholt, sonst alle 3 Tage."""
import datetime as dt
from zoneinfo import ZoneInfo

BERLIN = ZoneInfo("Europe/Berlin")
LIGEN = {
    "epl": {"name": "Premier League", "fd": "E0", "sport": "soccer_epl", "slot": (11, 7), "taeglich_ab": 3, "remis": True},
    "laliga": {"name": "La Liga", "fd": "SP1", "sport": "soccer_spain_la_liga", "slot": (11, 7), "taeglich_ab": 3, "remis": True},
    "elc": {"name": "Championship", "fd": "E1", "sport": "soccer_efl_champ", "slot": (11, 7), "taeglich_ab": 1, "remis": True},
    "laliga2": {"name": "La Liga 2", "fd": "SP2", "sport": "soccer_spain_segunda_division", "slot": (11, 7), "taeglich_ab": 1, "remis": True},
    "ucl": {"name": "Champions League", "sport": "soccer_uefa_champs_league", "slot": (16, 7), "taeglich_ab": 2, "remis": True},
    "nfl": {"name": "NFL", "sport": "americanfootball_nfl", "slot": (17, 47), "taeglich_ab": 3, "remis": False},
    "nba": {"name": "NBA", "sport": "basketball_nba", "slot": (17, 47), "taeglich_ab": 3, "remis": False},
    "ufc": {"name": "UFC", "sport": "mma_mixed_martial_arts", "slot": (17, 47), "taeglich_ab": 2, "remis": False},
    "f1": {"name": "Formel 1", "sport": None, "slot": (17, 47), "taeglich_ab": 0, "remis": False},
}
RESERVE = 40        # so viele Credits bleiben zusätzlich zu den Bundesliga-Endwerten unberührt


def faellig(jetzt, zustand):
    """Ligen, deren letzter Lauf vor dem jüngsten Slot liegt."""
    lokal, aus = jetzt.astimezone(BERLIN), []
    for k, l in LIGEN.items():
        slot = lokal.replace(hour=l["slot"][0], minute=l["slot"][1], second=0, microsecond=0)
        if lokal < slot:
            slot = (slot - dt.timedelta(days=1)).replace(hour=l["slot"][0], minute=l["slot"][1])
        letzte = zustand.get(k, {}).get("letzte")
        if letzte is None or dt.datetime.fromisoformat(letzte) < slot:
            aus.append(k)
    return aus


def quoten_noetig(liga, termine, letzter_abruf, jetzt):
    """Ein Abruf kostet einen Credit und liefert alle Termine der Liga."""
    tage = [(dt.datetime.fromisoformat(t["anstoss"]) - jetzt).total_seconds() / 86400 for t in termine]
    if not any(0 < x and (x <= 21 or liga == "ufc") for x in tage):
        return False
    if letzter_abruf is None or any(0 < x <= LIGEN[liga]["taeglich_ab"] for x in tage):
        return True
    return jetzt - dt.datetime.fromisoformat(letzter_abruf) >= dt.timedelta(days=2, hours=20)


def credits_erlaubt(rest, offen):
    return rest is None or rest > offen + RESERVE
