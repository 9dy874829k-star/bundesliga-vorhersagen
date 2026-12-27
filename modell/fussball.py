"""Spiele der Premier League und La Liga aus Football-Data.co.uk (eine Quelle, ohne Gegenprüfung)."""
import datetime as dt
from zoneinfo import ZoneInfo
from .daten import STATISTIKEN, Spiel, _quoten, _zahl

LONDON = ZoneInfo("Europe/London")   # Football-Data nennt britische Zeit


def spiele_aus_fd(zeilen):
    aus = []
    for z in zeilen:
        if not z.get("HomeTeam") or z.get("FTHG") in (None, "") or z.get("FTAG") in (None, ""):
            continue
        an = dt.datetime.strptime(f"{z['Date']} {z.get('Time') or '15:00'}", "%d/%m/%Y %H:%M").replace(tzinfo=LONDON)
        aus.append(Spiel(z["HomeTeam"], z["AwayTeam"], an, an.date(), int(z["FTHG"]), int(z["FTAG"]), _zahl(z.get("HxG")), _zahl(z.get("AxG")),
                         {n: (_zahl(z.get("H" + s)), _zahl(z.get("A" + s))) for n, s in STATISTIKEN.items()}, _quoten(z, False), _quoten(z, True)))
    return sorted(aus, key=lambda s: (s.anstoss, s.heim))
