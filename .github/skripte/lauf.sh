#!/usr/bin/env bash
# Berechnet, was fällig ist, und sichert das Ergebnis. Aufruf: lauf.sh [--alles]
set -euo pipefail
umgebung="$RUNNER_TEMP/umgebung"
if [ ! -d "$umgebung" ]; then
  python3 -m venv "$umgebung"
  "$umgebung/bin/pip" install --quiet -r requirements.txt
fi
aus="$(mktemp)"
GITHUB_OUTPUT="$aus" "$umgebung/bin/python" lauf.py "$@"
if grep -q '^geaendert=true' "$aus"; then
  git config user.name "Vorhersage-Lauf"
  git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
  git add zustand archiv site/daten
  # Zwei Läufe in derselben Minute können dasselbe Ergebnis haben
  if git diff --cached --quiet; then echo "Nichts Neues zu sichern"; exit 0; fi
  git commit --quiet -m "Vorhersagen $(TZ=Europe/Berlin date '+%d.%m.%Y %H:%M')"
  git pull --quiet --rebase origin main
  git push --quiet origin HEAD:main
fi
