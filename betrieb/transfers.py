"""Transfer-News: Schlagzeilen aus dem RSS-Feed von FussballTransfers.com (nur Überschrift, Zeit und Link) und bestätigte NBA-Wechsel aus der englischen Wikipedia."""
import datetime as dt, html, json, re
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
from pathlib import Path
from .planung import BERLIN
from .fehler import QuellenFehler

DATEI = "site/daten/transfers.json"
TAKT, TAGE, NBA_TAGE, HOECHSTENS = dt.timedelta(hours=2), dt.timedelta(days=7), dt.timedelta(days=30), 80
LAENDER = ("Deutschland", "England", "Spanien")
OHNE_WECHSEL = re.compile(r"Topelf|\b[Dd]ie (?:drei|\d+) ")      # Ranglisten statt Nachrichten
MONATE = {m: i + 1 for i, m in enumerate("January February March April May June July August September October November December".split())}


# ---------- Schlagzeilen ----------

def lies_feed(roh, jetzt):
    try:
        eintraege = list(ET.fromstring(roh).iter("item"))
    except ET.ParseError:
        eintraege = []
    if not eintraege:
        raise QuellenFehler("FussballTransfers.com: unerwartetes Format")
    aus = []
    for e in eintraege:
        titel, link, kat = " ".join((e.findtext("title") or "").split()), (e.findtext("link") or "").strip(), {k.strip() for k in (e.findtext("category") or "").split(",")}
        try:
            zeit = parsedate_to_datetime(e.findtext("pubDate") or "").astimezone(BERLIN)
        except ValueError:
            continue
        if titel and link.startswith("https://www.fussballtransfers.com/") and not OHNE_WECHSEL.search(titel) and jetzt - TAGE <= zeit <= jetzt + dt.timedelta(minutes=10):
            aus.append({"titel": titel, "link": link, "zeit": zeit.isoformat(timespec="minutes"), "laender": [l for l in LAENDER if l in kat]})
    return aus


# ---------- NBA ----------

def nba_titel(tag):
    j = tag.year if tag.month >= 6 else tag.year - 1
    return f"List of {j}–{(j + 1) % 100:02d} NBA season transactions"


def _rein(t):
    t = re.sub(r"<!--.*?-->|<ref[^>]*/>|<ref.*?</ref>|<sup>.*?</sup>", "", t, flags=re.S)
    t = re.sub(r"\[\[(?:[^\[\]|]*\|)?([^\[\]|]*)\]\]", r"\1", t)
    while (n := re.sub(r"\{\{([^{}]*)\}\}", lambda m: _vorlage(m.group(1).split("|")), t)) != t:
        t = n
    return t


def _vorlage(teile):
    return " ".join(x.strip() for x in teile[1:] if "=" not in x) if teile[0].strip().lower() == "sortname" else ""


def _tabelle(abschnitt):
    """Zeilen als Zellen, über mehrere Zeilen oder Spalten reichende Zellen werden wiederholt."""
    offen = {}
    for block in re.split(r"\n\|-[^\n]*", _rein(abschnitt)):
        if "\n{|" in block or "\n!" in block:
            offen = {}; continue
        roh, zellen = re.split(r"\n\|", block.split("\n|}")[0])[1:], []
        while roh or offen.get(len(zellen), (0,))[0] > 0:
            s = len(zellen)
            if offen.get(s, (0,))[0] > 0:
                n, w = offen[s]; offen[s] = (n - 1, w); zellen.append(w); continue
            z = roh.pop(0); m = re.match(r"([^|\n]*\w+ ?= ?[^|\n]*)\|(.*)", z, re.S); att, w = m.groups() if m else ("", z)
            spanne = lambda k: int(x.group(1)) if (x := re.search(k + r' ?= ?"?(\d+)', att)) else 1
            for _ in range(spanne("colspan")):
                offen[len(zellen)] = (spanne("rowspan") - 1, w); zellen.append(w)
        yield zellen


def _text(t):
    return " ".join(html.unescape(re.sub(r"<[^>]+>|'{2,}", " ", t)).split())


def _tag(t, heute):
    m = re.fullmatch(r"([A-Z][a-z]+) (\d{1,2})", _text(t))
    if not m or m.group(1) not in MONATE:
        return None
    monat = MONATE[m.group(1)]; start = heute.year if heute.month >= 6 else heute.year - 1
    return dt.date(start if monat >= 6 else start + 1, monat, int(m.group(2)))


def _posten(t):
    t = re.sub(r"\s*\(from [^)]*\)|\s*\(two-way contract\)", "", _text(t))
    if t.lower() == "cash considerations":
        return "Geldzahlung"
    if t.startswith("Draft rights to "):
        return "Draft-Rechte an " + t[16:]
    m = re.fullmatch(r"(\d{4}) (?:([A-Z]{3}) )?(?:(protected) )?(first|second)-round pick( swap right)?.*", t)
    if m:
        return ("Tauschrecht " if m[5] else "") + ("geschützter " if m[3] else "") + ("Erst" if m[4] == "first" else "Zweit") + f"rundenpick {m[1]}" + (f" ({m[2]})" if m[2] else "")
    return t


def _abschnitt(t, name):
    m = re.search(r"\n?===\s*" + name + r"\s*===[^\n]*(\n.*?)(?=\n===|\n==[^=]|\Z)", t, re.S)
    return m.group(1) if m else ""


def lies_nba(text, heute):
    aus, ab = [], heute - NBA_TAGE
    gilt = lambda tag: tag and ab <= tag <= heute
    verein = lambda z: _text(z.split("<br")[0])
    letzter = None
    for z in _tabelle(_abschnitt(text, "Trades")):
        tag = _tag(z[0], heute) if z else None; seiten = []
        for x in dict.fromkeys(z[1:]):
            m = re.match(r"\s*To ([^<\n]+)<hr ?/?>(.*)", x, re.S)
            if m: seiten.append({"team": _text(m[1]), "erhaelt": [_posten(p) for p in re.findall(r"\n\*([^\n]+)", m[2])]})
        if not gilt(tag) or not seiten:
            letzter = None; continue
        # Tausch mit mehr als zwei Teams: Die Folgezeile mit nur einem Team gehört dazu
        if letzter and letzter["tag"] == tag.isoformat() and len(seiten) == 1:
            letzter["seiten"] += seiten; continue
        letzter = {"art": "Trade", "tag": tag.isoformat(), "seiten": seiten}; aus.append(letzter)
    for name, art in (("Free agents", "Neuer Vertrag"), ("Two-way contracts", "Zwei-Wege-Vertrag"), ("Waived", "Entlassen")):
        for z in _tabelle(_abschnitt(text, name)):
            if len(z) < 3 or not gilt(_tag(z[1], heute)):
                continue
            # Eine über zwei Spalten reichende Zelle steht für eine Verlängerung beim selben Team
            zu, von = (None, verein(z[2])) if art == "Entlassen" else (verein(z[2]), verein(z[3]) if len(z) > 3 else "")
            aus.append({"art": art, "tag": _tag(z[1], heute).isoformat(), "spieler": _text(z[0]), "zu": zu, "von": von or None})
    if not text.strip() or "Trades" not in text:
        raise QuellenFehler("Wikipedia: unerwartetes Format der NBA-Liste")
    return sorted(aus, key=lambda x: x["tag"], reverse=True)


# ---------- Lauf ----------

def laden(wurzel):
    f = Path(wurzel) / DATEI
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}


def faellig(jetzt, z):
    return not z.get("versuch") or jetzt - dt.datetime.fromisoformat(z["versuch"]) >= TAKT


def laufen(z, jetzt, quellen):
    """Schlagzeilen bei jedem Lauf, die NBA-Liste einmal am Tag. Fällt eine Quelle aus, bleiben ihre letzten Werte."""
    n, fehler, iso = {"stand": None, "news": [], "nba": [], "nba_stand": None, **z}, [], jetzt.isoformat(timespec="minutes")
    n["versuch"] = iso
    try:
        neu = lies_feed(quellen.transferfeed(), jetzt); links = {x["link"] for x in neu}
        alt = [x for x in n["news"] if x["link"] not in links and jetzt - dt.datetime.fromisoformat(x["zeit"]) <= TAGE]
        n["news"] = sorted(neu + alt, key=lambda x: dt.datetime.fromisoformat(x["zeit"]), reverse=True)[:HOECHSTENS]; n["stand"] = iso
    except QuellenFehler as f:
        fehler.append(str(f))
    if not n["nba_stand"] or n["nba_stand"][:10] != iso[:10]:
        try:
            n["nba"] = lies_nba(quellen.nba_wechsel(nba_titel(jetzt.date())), jetzt.date()); n["nba_stand"], n["nba_titel"] = iso, nba_titel(jetzt.date())
        except QuellenFehler as f:
            fehler.append(str(f))
    n["fehler"] = "; ".join(fehler) or None
    return n


def speichern(wurzel, z):
    f = Path(wurzel) / DATEI; f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(z, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
