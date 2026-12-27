"""Transfer-News nach Sportart: Gerüchte (nur Überschrift, Zeit und Link der Nachrichtenseite, dazu die eigene Trefferquote) und vollzogene Wechsel."""
import datetime as dt, html, json, re, unicodedata
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
from pathlib import Path
from modell import wechsel
from .planung import BERLIN
from .fehler import QuellenFehler
from .teams import NFL

DATEI = "site/daten/transfers.json"
SPORT = ("fussball", "nba", "nfl", "f1")
TAKT, TAGE, NBA_TAGE, NFL_TAGE, GEDAECHTNIS, HOECHSTENS = dt.timedelta(hours=2), dt.timedelta(days=7), dt.timedelta(days=30), dt.timedelta(days=120), dt.timedelta(days=14), 80
SEITE = {"fussball": ("FussballTransfers.com", "https://www.fussballtransfers.com/"), "nba": ("Hoops Rumors", "https://www.hoopsrumors.com/"),
         "nfl": ("Pro Football Rumors", "https://www.profootballrumors.com/"), "f1": ("Motorsport-Total.com", "https://www.motorsport-total.com/")}
KEIN_WECHSEL = re.compile(r"Topelf|\b[Dd]ie (?:drei|\d+) |Trainer|Coach")      # Ranglisten und Trainerposten
TRAINER = set("simeone klopp slot arteta guardiola flick hjulmand kompany kovac toppmoller glasner amorim maresca nagelsmann rose werner ancelotti mourinho conte tedesco tuchel rangnick terzic hurzeler farke sahin inzaghi zerbi motta postecoglou emery frank iraola".split())      # im Test ebenfalls ausgenommen
NEUZUGANG = re.compile(r"verpflicht|\bholt\b|Neuzugang|schnappt sich|Neuer (?:Klub|Verein)|verlässt|[Vv]erleih|Leihe|leiht|[Ww]echsel|\bgibt .+ ab\b|löst .*Vertrag|Transfer|Rückkehr|kehrt .*zurück|-Deal (?:besiegelt|perfekt|fix)|schließt .+-Deal ab|verkauft|landet bei|heuert")
KEIN_NEUZUGANG = re.compile(r"verläng|bleib|langfristig|Trainer|Coach|Direktor|platzt", re.I)
KEINE_PERSON = re.compile(r"Lig|League|Serie |Premier|Championship|Staaten|Division|Nations|\d")
F1_THEMA = re.compile(r"Teamchef|Cockpit|\bWechsel|wechselt|Vertrag|verpflicht|Nachfolge|verlässt|Abschied|Rückkehr|Fahrermarkt|Gerücht|Ersatzfahrer|Teilnehmerliste")
NFL_THEMA = re.compile(r"\btrad(?:e|es|ed|ing)\b|\brumors\b|interest(?:ed)? in|suitor|free agen|franchise tag|\bmarket\b", re.I)
NFL_VOLLZOGEN = re.compile(r"\b(?:Sign|Re-Sign|Claim|Trade|Acquire|Release|Waive|Cut|Poach|Add)s?\b|Transactions:")
NFL_AMT = re.compile(r"\b(?:HC|OC|DC|GM|[Cc]oach\w*|Mailbag)\b")
MONATE = {m: i + 1 for i, m in enumerate("January February March April May June July August September October November December".split())}
norm = lambda t: "".join(c for c in unicodedata.normalize("NFD", t.replace("ø", "o").replace("ł", "l").replace("đ", "d").replace("ı", "i").replace("ß", "ss")) if not unicodedata.combining(c)).lower()
worte = lambda t: re.findall(r"[a-z]+", re.sub(r"['’]s\b", "", norm(t)))


# ---------- Schlagzeilen ----------

def _feed(roh, jetzt, sport):
    """(Titel, Link, Zeit, Rubriken) der letzten Tage, nur Links auf die Nachrichtenseite selbst."""
    name, basis = SEITE[sport]
    try:
        eintraege = list(ET.fromstring(roh).iter("item"))
    except ET.ParseError:
        eintraege = []
    if not eintraege:
        raise QuellenFehler(f"{name}: unerwartetes Format")
    for e in eintraege:
        titel, link = " ".join(html.unescape(e.findtext("title") or "").split()), (e.findtext("link") or "").strip()
        try:
            zeit = parsedate_to_datetime(e.findtext("pubDate") or "").astimezone(BERLIN)
        except ValueError:
            continue
        if titel and link.startswith(basis) and jetzt - TAGE <= zeit <= jetzt + dt.timedelta(minutes=10):
            yield titel, link, zeit.isoformat(timespec="minutes"), [" ".join((k.text or "").split()) for k in e.findall("category")]


def schluessel(person, titel):
    """Der Namensteil, mit dem die Person in der Überschrift steht, sonst None. Vornamen zählen nur, wenn der Nachname fehlt."""
    t = set(worte(titel)); return next((w for w in reversed(worte(person)) if len(w) >= 3 and w != "junior" and w in t), None)


def kurzname(person, titel):
    """Sehr lange amtliche Namen so, wie sie in der Überschrift stehen."""
    if len(person.split()) <= 3:
        return person
    k = schluessel(person, titel); return next((w for w in re.findall(r"[^\W\d_]+", titel) if norm(w) == k), person)


def lies_fussball(roh, jetzt):
    aus = []
    for titel, link, zeit, kat in _feed(roh, jetzt, "fussball"):
        if KEIN_WECHSEL.search(titel):
            continue
        personen = []
        for k in (x.strip() for x in ",".join(kat).split(",")):
            if re.fullmatch(r"[A-Z0-9]{2,4}", k):      # ab hier folgen Vereinskürzel und Vereine
                break
            if " " in k and not KEINE_PERSON.search(k):
                personen.append(k)
        aus.append({"titel": titel, "link": link, "zeit": zeit, "klasse": wechsel.klasse(titel), "personen": personen, "genannt": [p for p in personen if schluessel(p, titel)]})
    return aus


def lies_offiziell(roh, tag):
    """Archivseite eines Tages: als offiziell gekennzeichnete Wechsel und alle so gekennzeichneten Links."""
    t = roh.decode("utf-8", "replace") if isinstance(roh, bytes) else roh; aus, links = [], set()
    for a in re.findall(r'<article class="articleCompact.*?</article>', t, re.S):
        link, titel = re.search(r'href="([^"]+)"', a), re.search(r'__title">(.*?)</h3>', a, re.S)
        if not link or not titel or not re.search(r'class="tags\s*">\s*Offiziell', a) or not link[1].startswith(SEITE["fussball"][1]):
            continue
        links.add(link[1]); titel = _text(titel[1])
        if NEUZUGANG.search(titel) and not KEIN_NEUZUGANG.search(titel):
            aus.append({"titel": titel, "link": link[1], "tag": tag.isoformat()})
    if "articleCompact" not in t:
        raise QuellenFehler("FussballTransfers.com: unerwartetes Format des Archivs")
    return aus, links


def lies_us(roh, jetzt, sport):
    """(Gerüchte, Vollzugsmeldungen) aus NBA oder NFL. Die Rubrik „Transactions“ steht für vollzogen."""
    geruechte, fertig = [], []
    for titel, link, zeit, kat in _feed(roh, jetzt, sport):
        x = {"titel": titel, "link": link, "zeit": zeit}
        if sport == "nfl" and NFL_AMT.search(titel):
            continue
        if "Transactions" in kat:
            if sport == "nfl" and NFL_VOLLZOGEN.search(titel): fertig.append(x)
        elif wechsel.nba_meldung(titel) if sport == "nba" else NFL_THEMA.search(titel):
            personen = [k for k in kat if " " in k and k not in NBA_TEAMS and k not in NBA_TRAINER and k not in NFL and not re.search(r"\d|Rumors|Notes", k)] if sport == "nba" else []
            geruechte.append({**x, "klasse": "nba", "personen": personen, "genannt": [p for p in personen if schluessel(p, titel)]})
    return geruechte, fertig


def lies_f1(roh, jetzt):
    return [{"titel": t, "link": l, "zeit": z} for t, l, z, _ in _feed(roh, jetzt, "f1") if F1_THEMA.search(t)]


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


# ---------- NFL und Formel 1 ----------

NBA_TRAINER = set("Quin Snyder;Joe Mazzulla;Jordi Fernandez;Charles Lee;Tiago Splitter;Kenny Atkinson;Dusty May;David Adelman;J.B. Bickerstaff;Steve Kerr;Ime Udoka;Rick Carlisle;Tyronn Lue;JJ Redick;Tuomas Iisalo;Erik Spoelstra;Taylor Jenkins;Chris Finch;Jamahl Mosley;Mike Brown;Mark Daigneault;Sean Sweeney;Nick Nurse;Jordan Ott;Micah Nori;Mike Woodson;Mitch Johnson;Darko Rajakovic;Will Hardy;Adam Caporn;Brad Stevens".split(";"))      # Stand Dezember 2026, werden nicht getauscht
NBA_TEAMS = set("Atlanta Hawks;Boston Celtics;Brooklyn Nets;Charlotte Hornets;Chicago Bulls;Cleveland Cavaliers;Dallas Mavericks;Denver Nuggets;Detroit Pistons;Golden State Warriors;Houston Rockets;Indiana Pacers;Los Angeles Clippers;Los Angeles Lakers;Memphis Grizzlies;Miami Heat;Milwaukee Bucks;Minnesota Timberwolves;New Orleans Pelicans;New York Knicks;Oklahoma City Thunder;Orlando Magic;Philadelphia 76ers;Phoenix Suns;Portland Trail Blazers;Sacramento Kings;San Antonio Spurs;Toronto Raptors;Utah Jazz;Washington Wizards".split(";"))


def nfl_titel(tag):
    return f"{tag.year if tag.month >= 3 else tag.year - 1} NFL season"


def f1_titel(tag):
    j = tag.year if tag.month >= 7 else tag.year - 1
    return f"{j} Formula One World Championship", f"{j + 1} Formula One World Championship"


ohne_belege = lambda t: re.sub(r"<!--.*?-->|<ref[^>]*/>|<ref.*?</ref>|\{\{efn\|.*?\}\}", "", t, flags=re.S)


def lies_nfl_trades(text, heute):
    t, aus = _abschnitt(ohne_belege(text), "Trades"), []
    if not t:
        raise QuellenFehler("Wikipedia: unerwartetes Format der NFL-Saison")
    team = lambda n: next((v for v in NFL if v == n or v.rsplit(" ", 1)[0] == n), None)
    spieler = lambda x: re.findall(r"\[\[(?:[^\[\]|]*\|)?([^\[\]|]+)\]\]", x)
    for z in re.findall(r"\n\*\s*([A-Z][^\n]+)", t):
        m = re.match(r"([A-Z][a-z]+ \d{1,2}): (?:The )?(.+?) traded (.+?) to (?:the )?([A-Z][\w. ]+?)(?: in exchange)? for (.+)", z)
        tag = m and m[1].split()[0] in MONATE and dt.date(heute.year - (MONATE[m[1].split()[0]] > heute.month), MONATE[m[1].split()[0]], int(m[1].split()[1]))
        if not tag or not heute - NFL_TAGE <= tag <= heute or not team(m[2]) or not team(m[4]):
            continue
        a, b = team(m[2]), team(m[4])
        aus += [{"art": "Trade", "tag": tag.isoformat(), "spieler": n, "zu": zu, "von": von} for x, zu, von in ((m[3], b, a), (m[5], a, b)) for n in spieler(x)]
    return sorted(aus, key=lambda x: x["tag"], reverse=True)


def _fahrer(text):
    """{Fahrer: Team} der Stammfahrer: laut Tabelle ab dem ersten Rennen dabei, oder die Tabelle nennt noch keine Rennen."""
    m = re.search(r"==\s*Entries\s*==(.*?)\n\|\}", ohne_belege(text), re.S); aus = {}
    for z in re.split(r"\n\|-[^\n]*", m[1] if m else ""):
        team = re.search(r'data-sort-value="([^"]+)"', z); zellen = re.split(r"\n[|!]", z)[2:]
        if not team:
            continue
        for i, c in enumerate(zellen):
            f = [n for x in c.split("<br>") for n in re.findall(r"\{\{flagg\|[^}]*\}\}\s*\[\[(?:[^\[\]|]*\|)?([^\[\]|]+)\]\]", x)]
            if f:
                r = [x.strip() for x in re.sub(r"^[^|\n]*\|", "", zellen[i + 1]).split("<br>")] if i + 1 < len(zellen) else []
                aus |= {n: team[1].replace(" Racing", "") if team[1] == "Red Bull Racing" else team[1] for j, n in enumerate(f) if j >= len(r) or re.match(r"All|1(?:\D|$)", r[j])}
    if not aus:
        raise QuellenFehler("Wikipedia: unerwartetes Format der Formel-1-Saison")
    return aus


def lies_f1_wechsel(alt, neu, jahr):
    a, n = _fahrer(alt), _fahrer(neu)
    return sorted(({"art": f"Saison {jahr}", "tag": None, "spieler": f, "zu": t, "von": a.get(f)} for f, t in n.items() if a.get(f) != t), key=lambda x: (x["von"] is None, x["spieler"]))


# ---------- Lauf ----------

def laden(wurzel):
    f = Path(wurzel) / DATEI
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}


def kurzmeldung(z):
    """Eine Zeile für das Protokoll des Laufs."""
    return "Transfer-News: " + "; ".join(f"{s} {len(v['geruechte'])} Gerüchte, {len(v['vollzogen'])} vollzogen" for s, v in z["sport"].items()) + (f". Hinweis: {z['fehler']}" if z.get("fehler") else "")


def faellig(jetzt, z):
    return not z.get("versuch") or jetzt - dt.datetime.fromisoformat(z["versuch"]) >= TAKT


def _mit_chancen(sport, neu, merk, w, jetzt):
    """Zählt die Nennungen je Person und ergänzt die Trefferquote, wo sie getestet ist."""
    kennung = lambda x: x["link"].rstrip("/").rsplit("/", 1)[-1].removesuffix(".html")
    for x in neu:
        for p in x["genannt"]:
            l = merk.setdefault(schluessel(p, x["titel"]), []); k = f"{kennung(x)} {x['zeit'][:10]}"
            if k not in l: l.append(k)
    for l in merk.values(): l.sort(key=lambda k: k[-10:])
    aus = []
    for x in neu:
        if not x["klasse"]:
            continue
        tag = dt.date.fromisoformat(x["zeit"][:10]); chancen = []
        if w and wechsel.aktiv(sport, tag) and (sport == "nba" or len(x["genannt"]) == 1 and "|" not in x["titel"] and schluessel(x["genannt"][0], x["titel"]) not in TRAINER):      # Fußball: nur Meldungen zu genau einer Person sind getestet
            for p in x["genannt"]:
                n = sum((tag - GEDAECHTNIS).isoformat() <= k[-10:] <= tag.isoformat() for k in merk[schluessel(p, x["titel"])] if not k.startswith(kennung(x) + " "))
                chancen.append([kurzname(p, x["titel"]), wechsel.chance(w, x["klasse"], n)])
        aus.append({"titel": x["titel"], "link": x["link"], "zeit": x["zeit"], "chancen": chancen})
    return aus


def laufen(z, jetzt, quellen, gewichte=None):
    """Schlagzeilen bei jedem Lauf, Wikipedia einmal am Tag. Fällt eine Quelle aus, bleiben ihre letzten Werte."""
    w, heute, iso, fehler = wechsel.werte() if gewichte is None else gewichte, jetzt.date(), jetzt.isoformat(timespec="minutes"), []
    n = {"stand": z.get("stand"), "versuch": iso, "fehler": None, "wiki_stand": z.get("wiki_stand"), "titel": z.get("titel") or {},
         "nennungen": {s: {k: [x for x in l if x[-10:] >= (heute - GEDAECHTNIS - TAGE).isoformat()] for k, l in (z.get("nennungen") or {}).get(s, {}).items()} for s in ("fussball", "nba")},
         "sport": {s: {"geruechte": [], "vollzogen": [], **((z.get("sport") or {}).get(s) or {})} for s in SPORT}}
    S = n["sport"]
    zeit = lambda x: dt.datetime.fromisoformat(x["zeit"])

    def mische(alt, neu):
        links = {x["link"] for x in neu}
        return sorted(neu + [x for x in alt if x["link"] not in links and jetzt - zeit(x) <= TAGE], key=zeit, reverse=True)[:HOECHSTENS]

    def versuche(f):
        try:
            f(); n["stand"] = iso
        except QuellenFehler as e:
            if str(e) not in fehler: fehler.append(str(e))

    def fussball():
        S["fussball"]["geruechte"] = mische(S["fussball"]["geruechte"], _mit_chancen("fussball", lies_fussball(quellen.transferfeed(), jetzt), n["nennungen"]["fussball"], w.get("fussball"), jetzt))

    def offiziell():
        alle, da = [], {x["link"] for x in S["fussball"]["vollzogen"]}; fertig = set(da)
        for tag in (heute - dt.timedelta(days=1), heute):
            roh = quellen.transferarchiv(tag)
            if tag == heute and b"articleCompact" not in roh:      # am frühen Morgen noch leer
                continue
            neu, links = lies_offiziell(roh, tag); fertig |= links
            alle += [x for x in neu if x["link"] not in da]; da |= {x["link"] for x in neu}
        S["fussball"]["vollzogen"] = sorted([x for x in S["fussball"]["vollzogen"] if x["tag"] >= (heute - NBA_TAGE).isoformat()] + alle, key=lambda x: x["tag"], reverse=True)[:HOECHSTENS]
        S["fussball"]["geruechte"] = [x for x in S["fussball"]["geruechte"] if x["link"] not in fertig]

    def nba():
        S["nba"]["geruechte"] = mische(S["nba"]["geruechte"], _mit_chancen("nba", lies_us(quellen.newsfeed("nba"), jetzt, "nba")[0], n["nennungen"]["nba"], w.get("nba"), jetzt))

    def nfl():
        g, v = lies_us(quellen.newsfeed("nfl"), jetzt, "nfl")
        S["nfl"]["geruechte"] = mische(S["nfl"]["geruechte"], _mit_chancen("nfl", g, {}, None, jetzt)); S["nfl"]["meldungen"] = mische(S["nfl"].get("meldungen", []), v)

    def f1():
        S["f1"]["geruechte"] = mische(S["f1"]["geruechte"], [{**x, "chancen": []} for x in lies_f1(quellen.newsfeed("f1"), jetzt)])

    for f in (fussball, offiziell, nba, nfl, f1): versuche(f)
    if (n["wiki_stand"] or "")[:10] != iso[:10]:
        a, b = f1_titel(heute); T = {"nba": nba_titel(heute), "nfl": nfl_titel(heute), "f1": b}

        def wiki():
            s = quellen.wikiseiten([T["nba"], T["nfl"], a, b]); hol = lambda t: s.get(t) or _fehlt(t)
            for sport, lies in (("nba", lambda: lies_nba(hol(T["nba"]), heute)), ("nfl", lambda: lies_nfl_trades(hol(T["nfl"]), heute)), ("f1", lambda: lies_f1_wechsel(hol(a), hol(b), int(b[:4])))):
                def eins(sport=sport, lies=lies): S[sport]["vollzogen"] = lies()
                versuche(eins)
            n["wiki_stand"], n["titel"] = iso, T
        versuche(wiki)
    n["fehler"] = "; ".join(fehler) or None
    return n


def _fehlt(titel):
    raise QuellenFehler(f"Wikipedia: Seite „{titel}“ nicht gefunden")


def speichern(wurzel, z):
    f = Path(wurzel) / DATEI; f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(z, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
