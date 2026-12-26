"""Entscheidet bei jedem Aufruf, was gerade fällig ist. Der Zeitgeber darf sich verspäten oder doppelt auslösen."""
import datetime as dt
from dataclasses import dataclass, field
from modell.daten import BERLIN

FINAL_AB = dt.timedelta(minutes=35)


@dataclass
class Auftrag:
    taeglich: bool = False
    ligen: set = field(default_factory=set)
    final: set = field(default_factory=set)

    def __bool__(self):
        return bool(self.taeglich or self.ligen or self.final)


def zeit(s):
    return dt.datetime.fromisoformat(s)


def endwerte(jetzt, spielplan, zustand):
    fertig = zustand.get("final", {})
    return {s["id"] for s in spielplan if not s["beendet"]
            and dt.timedelta(0) < zeit(s["anstoss"]) - jetzt <= FINAL_AB
            and fertig.get(str(s["id"]), {}).get("anstoss") != s["anstoss"]}


def auftrag(jetzt, spielplan, zustand):
    lokal = jetzt.astimezone(BERLIN)
    letzte = zustand.get("letzte", {})
    slot = lokal.replace(hour=17, minute=47, second=0, microsecond=0)
    if lokal < slot:
        slot = (slot - dt.timedelta(days=1)).replace(hour=17, minute=47)
    a = Auftrag(taeglich="taeglich" not in letzte or zeit(letzte["taeglich"]) < slot)
    for liga in {s["liga"] for s in spielplan}:
        heute = [zeit(s["anstoss"]) for s in spielplan if s["liga"] == liga and zeit(s["anstoss"]).astimezone(BERLIN).date() == lokal.date()]
        if not heute or jetzt > max(heute) or (lokal.hour, lokal.minute) < (10, 7):
            continue
        stunde = lokal.replace(minute=7, second=0, microsecond=0)
        if lokal.minute < 7:
            stunde -= dt.timedelta(hours=1)
        vorher = letzte.get("stuendlich", {}).get(liga)
        if vorher is None or zeit(vorher) < stunde:
            a.ligen.add(liga)
    a.final = endwerte(jetzt, spielplan, zustand)
    return a


def offene_endwerte(spielplan, jetzt):
    """Zahl der Abrufe, die bis Monatsende (UTC) noch für Endwerte gebraucht werden."""
    monat = lambda x: x.astimezone(dt.timezone.utc).strftime("%Y-%m")
    return len({(s["liga"], s["anstoss"]) for s in spielplan if zeit(s["anstoss"]) > jetzt and monat(zeit(s["anstoss"])) == monat(jetzt)})


def quoten_erlaubt(rest, final, letzter_abruf, jetzt, offen):
    if rest is None:
        return True
    if final:
        return rest > 0
    if rest <= offen:
        return False
    return rest >= 80 or letzter_abruf is None or jetzt - letzter_abruf >= dt.timedelta(hours=2)
