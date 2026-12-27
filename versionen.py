"""Hängt an Programm- und Stildateien eine Prüfsumme an, damit Browser nach einer Änderung nie alte Dateien mit neuen Seiten mischen.
Nach jeder Änderung in site/ aufrufen: python3 versionen.py"""
import hashlib, re
from pathlib import Path

SITE = Path(__file__).parent / "site"


def mit_version(html):
    return re.sub(r'(src|href)="(app\.js|info\.js|stil\.css)(?:\?v=\w+)?"', lambda m: f'{m[1]}="{m[2]}?v={hashlib.sha256((SITE / m[2]).read_bytes()).hexdigest()[:10]}"', html)


if __name__ == "__main__":
    for f in SITE.glob("*.html"):
        f.write_text(mit_version(f.read_text(encoding="utf-8")), encoding="utf-8")
