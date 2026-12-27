import os, subprocess
from pathlib import Path

SKRIPT = Path(__file__).parent.parent / ".github/skripte/lauf.sh"


def test_lauf_ohne_neue_werte_ist_kein_fehler(tmp_path):
    git = lambda *a: subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *a], cwd=tmp_path / "klon", check=True, capture_output=True, text=True).stdout
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", tmp_path / "fern"], check=True); (tmp_path / "klon").mkdir(); git("init", "-q", "-b", "main")
    for o in ("zustand", "archiv", "site/daten"):
        (tmp_path / "klon" / o).mkdir(parents=True); (tmp_path / "klon" / o / "x.json").write_text("{}")
    git("add", "."); git("commit", "-qm", "a"); git("remote", "add", "origin", str(tmp_path / "fern")); git("push", "-q", "origin", "main")
    bin_ = tmp_path / "temp/umgebung/bin"; bin_.mkdir(parents=True); py = bin_ / "python"
    lauf = lambda: subprocess.run(["bash", SKRIPT], cwd=tmp_path / "klon", env={**os.environ, "RUNNER_TEMP": str(tmp_path / "temp")}, capture_output=True, text=True)
    py.write_text('#!/bin/bash\necho geaendert=true >> "$GITHUB_OUTPUT"\n'); py.chmod(0o755)
    assert lauf().returncode == 0 and git("rev-list", "--count", "origin/main").strip() == "1"
    py.write_text('#!/bin/bash\necho 1 > zustand/x.json; echo geaendert=true >> "$GITHUB_OUTPUT"\n')
    assert lauf().returncode == 0 and git("rev-list", "--count", "origin/main").strip() == "2"
