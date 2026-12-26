import subprocess, sys
from pathlib import Path


def test_vorpruefung_laeuft_ohne_zusatzpakete():
    code = "import sys; sys.modules['numpy'] = None; from betrieb.faellig import main; main()"
    r = subprocess.run([sys.executable, "-c", code], cwd=Path(__file__).parent.parent, capture_output=True, text=True)
    assert r.returncode == 0 and r.stdout.strip() in ("faellig=true", "faellig=false")
