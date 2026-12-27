"""Schnelle Vorprüfung ohne Zusatzpakete: Ist gerade etwas zu tun? Spart Rechenminuten auf GitHub."""
import datetime as dt, json
from pathlib import Path
from modell.daten import BERLIN
from . import aufstellung, bilanz, ligen, transfers
from .planung import auftrag


def main():
    lies = lambda n: json.loads(f.read_text(encoding="utf-8")) if (f := Path(__file__).parent.parent / "zustand" / n).exists() else {}
    z, jetzt = lies("zustand.json"), dt.datetime.now(BERLIN)
    print("faellig=" + ("true" if auftrag(jetzt, z.get("spielplan", []), z) or ligen.faellig(jetzt, lies("weitere.json")) or transfers.faellig(jetzt, transfers.laden(Path(__file__).parent.parent)) or aufstellung.faellig(jetzt, lies("aufstellungen.json")) or bilanz.faellig(jetzt, lies("bilanz.json")) else "false"))


if __name__ == "__main__":
    main()
