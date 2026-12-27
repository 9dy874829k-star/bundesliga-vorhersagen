"""Hängt an Programm- und Stildateien eine Prüfsumme an, damit Browser nach einer Änderung nie alte Dateien mit neuen Seiten mischen.
Nach jeder Änderung in site/ aufrufen: python3 versionen.py"""
import hashlib, json, re
from pathlib import Path

SITE = Path(__file__).parent / "site"


def mit_version(html):
    return re.sub(r'(src|href)="(app\.js|farben\.js|live\.js|logos\.js|rollen\.js|info\.js|stil\.css)(?:\?v=\w+)?"', lambda m: f'{m[1]}="{m[2]}?v={hashlib.sha256((SITE / m[2]).read_bytes()).hexdigest()[:10]}"', html)


def logoliste():
    return "// Automatisch erzeugt von versionen.py\nconst LOGOS = " + json.dumps({d.name: sorted(f.stem for f in d.glob("*.webp")) for d in sorted((SITE / "logos").iterdir()) if d.is_dir()}, separators=(",", ":")) + ";\n" \
        + "const LOGO_STAND = " + json.dumps({d.name: hashlib.sha256(b"".join(f.read_bytes() for f in sorted(d.glob("*.webp")))).hexdigest()[:10] for d in sorted((SITE / "logos").iterdir()) if d.is_dir()}, separators=(",", ":")) + ";\n"


if __name__ == "__main__":
    (SITE / "logos.js").write_text(logoliste(), encoding="utf-8")
    for f in SITE.glob("*.html"):
        f.write_text(mit_version(f.read_text(encoding="utf-8")), encoding="utf-8")
