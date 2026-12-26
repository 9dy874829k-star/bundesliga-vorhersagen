"""Lädt die Website zu Cloudflare hoch, aber nur hinter der Anmeldung.
Vor und nach jedem Hochladen wird die Adresse ohne Anmeldung aufgerufen. Ist sie offen, bleibt nur eine leere Seite online."""
import os, re, subprocess, sys, time, urllib.error, urllib.request
from pathlib import Path
from urllib.parse import urlsplit

HIER = Path(__file__).parent.parent


class NichtGeschuetzt(Exception):
    pass


def geschuetzt(antwort):
    code, ziel = antwort
    host = urlsplit(ziel).hostname or ""
    return code in (302, 303, 307) and host.endswith(".cloudflareaccess.com")


def veroeffentlichen(abruf, lade_hoch, warte):
    def pruefe():
        for n in range(6):
            if geschuetzt(abruf()):
                return True
            if n < 5:
                warte()
        return False
    if not geschuetzt(abruf()):
        lade_hoch("platzhalter")
        if not pruefe():
            raise NichtGeschuetzt("Die Adresse ist ohne Anmeldung erreichbar. Online ist nur eine leere Seite ohne Vorhersagen. "
                                  "Bei Cloudflare unter Workers & Pages „Protect all Workers“ mit „All traffic“ einschalten.")
    lade_hoch("site")
    if not pruefe():
        lade_hoch("platzhalter")
        raise NichtGeschuetzt("Der Zugangsschutz ist weggefallen. Die Vorhersagen wurden wieder entfernt.")


class _OhneFolgen(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a):
        return None


def _abruf(adresse):
    try:
        with urllib.request.build_opener(_OhneFolgen).open(urllib.request.Request(adresse, headers={"User-Agent": "Mozilla/5.0", "Cache-Control": "no-cache"}), timeout=20) as r:
            return r.status, ""
    except urllib.error.HTTPError as f:
        return f.code, f.headers.get("Location") or ""
    except (urllib.error.URLError, TimeoutError, ConnectionError):
        return 0, ""


def main():
    seite = os.environ["SEITE"].strip().removeprefix("https://").strip("/")
    m = re.fullmatch(r"([a-z0-9-]+)\.[a-z0-9-]+\.workers\.dev", seite)
    if not m:
        print("SEITE muss die Form name.konto.workers.dev haben.", file=sys.stderr); return 1

    def lade_hoch(ordner):
        subprocess.run(["npx", "--yes", "wrangler@4.177.0", "deploy", "--config", "wrangler.json", "--name", m[1], "--assets", ordner], cwd=HIER, check=True)
    try:
        veroeffentlichen(lambda: _abruf(f"https://{seite}/"), lade_hoch, lambda: time.sleep(10))
    except (NichtGeschuetzt, subprocess.CalledProcessError) as f:
        print("NICHT VERÖFFENTLICHT:", f, file=sys.stderr); return 1
    print("Veröffentlicht, der Zugangsschutz ist aktiv."); return 0


if __name__ == "__main__":
    sys.exit(main())
