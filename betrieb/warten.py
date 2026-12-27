"""Wartet auf das nächste Endwert-Fenster der Bundesliga. Ohne Zusatzpakete.

GitHub startet geplante Läufe statt alle 5 oft nur alle 30 bis 65 Minuten. Das Fenster von 35 Minuten würde so öfter verpasst.
Ein Lauf, der bis zu 100 Minuten vor einem Anpfiff startet, bleibt deshalb aktiv und berechnet den Endwert selbst."""
import datetime as dt, json, time
from pathlib import Path
from modell.daten import BERLIN
from .planung import zeit

VORAUS, ZIEL = 100, 32      # Minuten vor Anpfiff


def sekunden(jetzt, spielplan, zustand):
    fertig = zustand.get("final", {})
    rest = [(zeit(s["anstoss"]) - jetzt).total_seconds() for s in spielplan if not s["beendet"] and fertig.get(str(s["id"]), {}).get("anstoss") != s["anstoss"]]
    rest = [r for r in rest if 0 < r <= VORAUS * 60]
    return max(0, round(min(rest) - ZIEL * 60)) if rest else None


def main():
    f = Path(__file__).parent.parent / "zustand/zustand.json"; z = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
    n = sekunden(dt.datetime.now(BERLIN), z.get("spielplan", []), z)
    if n: time.sleep(n)
    print("endwert=" + ("false" if n is None else "true"))


if __name__ == "__main__":
    main()
