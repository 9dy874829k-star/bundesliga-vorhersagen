"""Wahrscheinliche Startelf aus den Einsatzzahlen der Saisonartikel der englischen Wikipedia.

Es ist eine Schätzung: wer zuletzt in der Startelf stand, zählt am meisten, dazu ein wenig die ganze Saison.
Rückblick auf 1.120 echte Aufstellungen der Premier League 2023/24 und 2024/25: im Schnitt 8,6 von 11 richtig
(letzte zwei Spiele), nur nach der ganzen Saison 7,6. Verletzte und Gesperrte kennt die Quelle nicht."""
import collections, copy, datetime as dt, json, re
from pathlib import Path
from .fehler import QuellenFehler
from .ligen import BERLIN

GRUPPEN = {"GK": (1, 1), "DF": (3, 5), "MF": (2, 6), "FW": (1, 3)}
SAISONANTEIL = .05
AELTER = 2              # so viele Spiele soll der Vergleichsstand zurückliegen
RUECKSTAND = 2          # so viele Ligaspiele darf eine Tabelle hinterherhängen
VORRAT = 8              # so viele Stände je Verein bleiben gespeichert
# Kurzname auf der Seite -> Verein im Titel „2026–27 … season“
ARTIKEL = {"Arsenal": "Arsenal F.C.", "Aston Villa": "Aston Villa F.C.", "Bournemouth": "AFC Bournemouth", "Brentford": "Brentford F.C.", "Brighton": "Brighton & Hove Albion F.C.",
           "Chelsea": "Chelsea F.C.", "Coventry": "Coventry City F.C.", "Crystal Palace": "Crystal Palace F.C.", "Everton": "Everton F.C.", "Fulham": "Fulham F.C.",
           "Hull": "Hull City A.F.C.", "Ipswich": "Ipswich Town F.C.", "Leeds": "Leeds United F.C.", "Liverpool": "Liverpool F.C.", "Man City": "Manchester City F.C.",
           "Man United": "Manchester United F.C.", "Newcastle": "Newcastle United F.C.", "Nottingham": "Nottingham Forest F.C.", "Sunderland": "Sunderland A.F.C.", "Tottenham": "Tottenham Hotspur F.C.",
           "Birmingham": "Birmingham City F.C.", "Blackburn": "Blackburn Rovers F.C.", "Bolton": "Bolton Wanderers F.C.", "Bristol City": "Bristol City F.C.", "Burnley": "Burnley F.C.",
           "Cardiff": "Cardiff City F.C.", "Charlton": "Charlton Athletic F.C.", "Derby": "Derby County F.C.", "Lincoln": "Lincoln City F.C.", "Middlesbrough": "Middlesbrough F.C.",
           "Millwall": "Millwall F.C.", "Norwich": "Norwich City F.C.", "Portsmouth": "Portsmouth F.C.", "Preston": "Preston North End F.C.", "QPR": "Queens Park Rangers F.C.",
           "Sheffield United": "Sheffield United F.C.", "Southampton": "Southampton F.C.", "Stoke": "Stoke City F.C.", "Swansea": "Swansea City A.F.C.", "Watford": "Watford F.C.",
           "West Brom": "West Bromwich Albion F.C.", "West Ham": "West Ham United F.C.", "Wolves": "Wolverhampton Wanderers F.C.", "Wrexham": "Wrexham A.F.C.", "Alavés": "Deportivo Alavés",
           "Bilbao": "Athletic Bilbao", "Atlético": "Atlético Madrid", "Barcelona": "FC Barcelona", "Betis": "Real Betis", "Celta Vigo": "RC Celta de Vigo",
           "Elche": "Elche CF", "Espanyol": "RCD Espanyol", "Getafe": "Getafe CF", "La Coruña": "Deportivo de A Coruña", "Levante": "Levante UD",
           "Málaga": "Málaga CF", "Osasuna": "CA Osasuna", "Real Madrid": "Real Madrid CF", "Santander": "Racing de Santander", "Sevilla": "Sevilla FC",
           "Sociedad": "Real Sociedad", "Valencia": "Valencia CF", "Vallecano": "Rayo Vallecano", "Villarreal": "Villarreal CF", "Andorra": "FC Andorra",
           "Sabadell": "CE Sabadell FC", "Tenerife": "CD Tenerife", "Augsburg": "FC Augsburg", "Bayern": "FC Bayern Munich", "Bremen": "SV Werder Bremen",
           "Dortmund": "Borussia Dortmund", "Elversberg": "SV Elversberg", "Frankfurt": "Eintracht Frankfurt", "Freiburg": "SC Freiburg", "Gladbach": "Borussia Mönchengladbach",
           "Hamburg": "Hamburger SV", "Hoffenheim": "TSG 1899 Hoffenheim", "Köln": "1. FC Köln", "Leipzig": "RB Leipzig", "Leverkusen": "Bayer 04 Leverkusen",
           "Mainz": "1. FSV Mainz 05", "Paderborn": "SC Paderborn 07", "Schalke": "FC Schalke 04", "Stuttgart": "VfB Stuttgart", "Union Berlin": "1. FC Union Berlin",
           "Bochum": "VfL Bochum", "Cottbus": "FC Energie Cottbus", "Hannover": "Hannover 96", "Magdeburg": "1. FC Magdeburg", "Nürnberg": "1. FC Nürnberg"}
JE_ABRUF = 20
UEBERSCHRIFT = re.compile(r"^(==+)\s*([^=\n].*?)\s*\1[^\n]*$", re.M)
PASSEND = re.compile(r"appearance|squad stat|player stat|statistics|squad and stat", re.I)
WEG = re.compile(r"left the club|left (?:on|during|permanently)|transferred out|away (?:on|from)|out on loan|on loan (?:to|at)|departed|no longer|players? (?:who|that|have|has) .{0,30}left|sold|former", re.I)
POSITION = [("GK", r"GK|[Gg]oal ?[Kk]eepers?"), ("DF", r"DF|[RLC]B|[Dd]efenders?"), ("MF", r"MF|[CAD]M|[Mm]idfielders?"), ("FW", r"FW|ST|[RL]W|CF|[Ff]orwards?|[Ss]trikers?|[Aa]ttackers?")]


def _name(t):
    m = re.search(r"\{\{\s*sort ?name\s*\|([^|}]+)\|([^|}]+)", t, re.I)
    if m:
        return f"{m[1].strip()} {m[2].strip()}"
    for m in re.finditer(r"\[\[([^\]|]+)(?:\|([^\]]+))?\]\]", t):
        if not re.match(r"(?:File|Image|Category):", m[1], re.I):
            return re.sub(r"\s*\([^)]*\)$", "", (m[2] or m[1]).strip())
    t = re.sub(r"\{\{[^{}]*\}\}|<[^>]*>|'{2,}", "", t).strip()
    return t if re.fullmatch(r"[^\W\d_][^\d|{}=!]{2,40}", t) and not re.match(r"(?:own goals?|totals?)\b", t, re.I) else None


def _position(t):
    t = re.sub(r"'{2,}|<[^>]*>", "", re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]", r"\1", t)).strip(); m = re.fullmatch(r"\{\{\s*(?:sort|abbr|tooltip|hs|center)\s*\|(.+)\}\}", t, re.I)
    teile = [x.strip() for x in m[1].split("|")] if m else [t]
    return next((k for x in teile[::-1] + teile for k, r in POSITION if re.fullmatch(r, x)), None)


def _starts(t):
    """„12+3“, „12 (3)“ oder „12“ → 12, leer → 0, alles andere None."""
    t = re.sub(r"<ref.*?(?:/>|</ref>)|'{2,}|<[^>]*>|\{\{0\}\}|&nbsp;", "", t, flags=re.S).strip()
    if t in ("", "-", "–", "—"):
        return 0
    m = re.fullmatch(r"(\d{1,2})\s*(?:\+\s*\d{1,2}|\(\s*\+?\d{1,2}\s*\))?", t)
    return int(m[1]) if m else None


def _teile(t):
    """Teilt an |, aber nicht in Links und Vorlagen."""
    aus, tief, b = [""], 0, 0
    while b < len(t):
        if t[b:b + 2] in ("[[", "{{"): tief += 1; aus[-1] += t[b:b + 2]; b += 2; continue
        if t[b:b + 2] in ("]]", "}}"): tief -= 1; aus[-1] += t[b:b + 2]; b += 2; continue
        if t[b] == "|" and not tief: aus.append("")
        else: aus[-1] += t[b]
        b += 1
    return aus


def _vorlagen(t):
    for m in re.finditer(r"\{\{\s*(?:Efs|Extended football squad) player", t, re.I):
        tief, i = 0, m.start()
        while i < len(t):
            if t[i:i + 2] == "{{": tief += 1; i += 2; continue
            if t[i:i + 2] == "}}":
                tief -= 1; i += 2
                if not tief: break
                continue
            i += 1
        yield m.start(), _teile(t[m.start() + 2:i - 2])[1:]


def _zeilen(t):
    """(Name, Position, Zahlen, weg) aller Spielerzeilen; weg = steht unter „hat den Verein verlassen“."""
    grenzen = [m.start() for m in re.finditer(r"^[!|][^\n]*(?:colspan)[^\n]*$|^;.*$|^'''.*$", t, re.M) if WEG.search(t[m.start():t.find("\n", m.start()) % (len(t) + 1)])]
    weg = min(grenzen, default=len(t)); aus = []
    v = list(_vorlagen(t))
    if v:
        for ort, teile in v:
            fest = {k.strip().lower(): w.strip() for k, _, w in (x.partition("=") for x in teile if re.match(r"\s*\w+\s*=", x))}
            zahlen = [_starts(x) for x in teile if not re.match(r"\s*\w+\s*=", x)]
            n = _name(fest.get("name", ""))
            if n: aus.append((n, _position(fest.get("pos", "")), zahlen, ort > weg))
        return aus
    gruppe, ort = None, 0
    for block in re.split(r"^\|-[^\n]*$", t, flags=re.M):
        start = t.find(block, ort); ort = start + len(block)
        zellen = []
        for z in block.split("\n"):
            if z[:1] in "|!" and z[:2] not in ("|}", "|+") and z:
                for c in re.split(r"\|\||!!", z[1:]):
                    s = _teile(c); zellen.append(s[-1].strip() if len(s) > 1 and "=" in s[0] else c.strip())
        g = [k for c in zellen for k, r in POSITION[:4] if re.fullmatch(r"'*(?:" + r + r")'*", c)]
        if len([c for c in zellen if c]) == 1 and g:
            gruppe = g[0]; continue
        namen = [(i, n) for i, c in enumerate(zellen) if not _position(c) and _starts(c) is None and (n := _name(c))]
        if not namen:
            continue
        i, n = namen[0]; pos = next((p for c in zellen if (p := _position(c))), gruppe)
        rest = [c for c in zellen[i + 1:] if not _position(c) and not re.fullmatch(r"\{\{\s*(?:flag|sort)[^}]*\}\}", c, re.I)]
        if pos: aus.append((n, pos, [_starts(c) for c in rest], start > weg))
    return aus


def spiele(e):
    return round(sum(s for _, s in e.values()) / 11)


def lies_einsaetze(text):
    """{Name: [Position, Startelfeinsätze]} oder None. Angenommen wird nur eine Spalte, deren Summe elf Spieler je Spiel ergibt."""
    k = list(UEBERSCHRIFT.finditer(text))
    for i, m in enumerate(k):
        if not PASSEND.search(m[2]):
            continue
        ende = next((n.start() for n in k[i + 1:]), len(text)); z = _zeilen(text[m.end():ende])
        if len(z) < 11:
            continue
        for s in range(min(8, max(len(w) for _, _, w, _ in z))):
            werte = [(n, p, w[s], weg) for n, p, w, weg in z if len(w) > s and w[s] is not None]
            if len(werte) < .8 * len(z): continue
            summe = sum(x[2] for x in werte); n = round(summe / 11); tor = sum(x[2] for x in werte if x[1] == "GK")
            if n >= 4 and abs(summe - 11 * n) <= max(2, .01 * summe) and max(x[2] for x in werte) <= n and abs(tor - n) <= 1:
                e = {}
                for name, p, w, weg in werte: e.setdefault(name, ["weg" if weg else p, w])
                return e
    return None


def elf(neu, alt, fehlt=()):
    """Elf Einträge [Name, Position, Startelfeinsätze], sortiert von Tor bis Sturm."""
    w = {n: (s - (alt.get(n, [0, 0])[1] if alt else 0) if alt else 0) + SAISONANTEIL * s for n, (p, s) in neu.items() if p in GRUPPEN and s and n not in fehlt}
    rang = sorted(w, key=lambda n: -w[n]); zahl = collections.Counter(); aus = []
    for g, (min_, _) in GRUPPEN.items():
        for n in [n for n in rang if neu[n][0] == g][:min_]: aus.append(n); zahl[g] += 1
    for n in rang:
        if len(aus) == 11: break
        if n not in aus and zahl[neu[n][0]] < GRUPPEN[neu[n][0]][1]: aus.append(n); zahl[neu[n][0]] += 1
    return [[n, *neu[n]] for n in sorted(aus, key=lambda n: (list(GRUPPEN).index(neu[n][0]), rang.index(n)))] if len(aus) == 11 else None


def merke(z, verein, text, tag):
    """Hebt je Verein die letzten Stände auf, einen je Anzahl Spiele."""
    e = lies_einsaetze(text)
    if e is None:
        return False
    l = z.setdefault(verein, [])
    if l and spiele(e) < spiele(l[-1][1]):      # im Artikel zurückgesetzt oder verschrieben
        return False
    if l and spiele(e) == spiele(l[-1][1]): l.pop()
    l.append([tag.isoformat(), e]); del l[:-VORRAT]
    return True


def fuer_seite(z, gespielt=None, fehlt=None):
    """gespielt: Ligaspiele je Verein laut Ergebnisquelle; Tabellen, die zu weit zurückliegen, fallen weg."""
    aus = {}
    for v, l in z.items():
        tag, neu = l[-1]; n = spiele(neu)
        if n < (gespielt or {}).get(v, n) - RUECKSTAND: continue
        alt = next((e for _, e in l[-2::-1] if n - spiele(e) >= AELTER), None)
        x = elf(neu, alt, (fehlt or {}).get(v, ()))
        if x: aus[v] = {"stand": tag, "spiele": n, "zuletzt": n - spiele(alt) if alt else None, "elf": x}
    return aus


def _saison(tag):
    j = tag.year - (tag.month < 7); return f"{j}–{(j + 1) % 100:02d}"


def titel(verein, tag):
    return f"{_saison(tag)} {ARTIKEL[verein]} season"


def laden(wurzel):
    f = Path(wurzel) / "zustand/aufstellungen.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}


def faellig(jetzt, z):
    return not z.get("versuch") or z["versuch"][:10] < jetzt.astimezone(BERLIN).date().isoformat()


def laufen(z, jetzt, quellen):
    """Einmal am Tag. Fällt die Quelle aus, bleiben die letzten Stände."""
    lokal = jetzt.astimezone(BERLIN); heute = lokal.date(); s = _saison(heute)
    n = {"versuch": lokal.isoformat(timespec="minutes"), "saison": s, "fehler": None, "staende": copy.deepcopy(z.get("staende") or {}) if z.get("saison") == s else {}}
    T = {titel(v, heute): v for v in ARTIKEL}; alle = list(T)
    try:
        for i in range(0, len(alle), JE_ABRUF):
            for t, text in quellen.wikiseiten(alle[i:i + JE_ABRUF]).items(): merke(n["staende"], T[t], text, heute)
    except QuellenFehler as f:
        n["fehler"] = str(f)
    return n


def speichern(wurzel, z, gespielt=None, fehlt=None):
    wurzel = Path(wurzel); tag = dt.date.fromisoformat(z["versuch"][:10])
    v = {k: {**x, "titel": titel(k, tag)} for k, x in fuer_seite(z["staende"], gespielt, fehlt).items()}
    for datei, inhalt in ((wurzel / "zustand/aufstellungen.json", z), (wurzel / "site/daten/aufstellungen.json", {"stand": z["versuch"], "vereine": v})):
        datei.parent.mkdir(parents=True, exist_ok=True); datei.write_text(json.dumps(inhalt, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
