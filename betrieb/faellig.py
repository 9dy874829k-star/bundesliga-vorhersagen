"""Schnelle Vorprüfung ohne Zusatzpakete: Ist gerade etwas zu tun? Spart Rechenminuten auf GitHub."""
import datetime as dt, json
from pathlib import Path
from modell.daten import BERLIN
from .planung import auftrag


def main():
    f = Path(__file__).parent.parent / "zustand/zustand.json"
    z = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
    print("faellig=" + ("true" if auftrag(dt.datetime.now(BERLIN), z.get("spielplan", []), z) else "false"))


if __name__ == "__main__":
    main()
