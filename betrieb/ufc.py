"""UFC-Veranstaltungen aus der englischen Wikipedia: Name, Datum, Ort und Main Card. Die Prozente kommen weiter aus den Quoten.
Die Quotenquelle nennt weder Veranstaltung noch Main Card und führt auch Gerüchte. Gezeigt wird deshalb nur, was auf einer Kampfkarte steht."""
import datetime as dt, hashlib, html, re, unicodedata
from .planung import zeit
from .quellen import QuellenFehler

UTC = dt.timezone.utc
GEWICHT = {"Strawweight": "Strohgewicht", "Flyweight": "Fliegengewicht", "Bantamweight": "Bantamgewicht", "Featherweight": "Federgewicht", "Lightweight": "Leichtgewicht", "Welterweight": "Weltergewicht",
           "Middleweight": "Mittelgewicht", "Light Heavyweight": "Halbschwergewicht", "Heavyweight": "Schwergewicht"}
LAND = {"United States": "USA", "U.S.": "USA", "Canada": "Kanada", "Australia": "Australien", "Brazil": "Brasilien", "France": "Frankreich", "Kazakhstan": "Kasachstan", "Mexico": "Mexiko", "Poland": "Polen",
        "Saudi Arabia": "Saudi-Arabien", "Singapore": "Singapur", "Azerbaijan": "Aserbaidschan", "United Arab Emirates": "Vereinigte Arabische Emirate", "Germany": "Deutschland", "Ireland": "Irland", "Spain": "Spanien",
        "South Korea": "Südkorea", "Scotland": "Schottland", "Turkey": "Türkei", "Italy": "Italien", "Sweden": "Schweden", "Netherlands": "Niederlande", "New Zealand": "Neuseeland"}
MONATE = {m: i + 1 for i, m in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split())}


# ---------- Wikitext lesen ----------

def _rein(t):
    """Belege, Kommentare und Verweise entfernen, Vorlagen der Kampfkarte bleiben stehen."""
    t = re.sub(r"<!--.*?-->|<ref[^>]*/>|<ref.*?</ref>", "", t, flags=re.S)
    t = re.sub(r"\[\[(?:[^\[\]|]*\|)?([^\[\]|]*)\]\]", r"\1", t)
    return re.sub(r"\{\{(?!MMAevent|dts)[^{}|]*\|([^{}|]*)\}\}", r"\1", t)


def _text(t):
    return " ".join(html.unescape(re.sub(r"<[^>]+>|'{2,}", "", t)).replace("\xa0", " ").split())


def _plan(liste):
    m = re.search(r"\n==+\s*Scheduled events\s*==+(.*?)(?=\n==+[^=]|\Z)", liste, re.S)
    if not m:
        raise QuellenFehler("Wikipedia: unerwartetes Format der UFC-Liste")
    return m.group(1)


def seitentitel(liste):
    """Seiten der geplanten Veranstaltungen: der Verweis in der ersten Spalte."""
    plan = re.sub(r"<!--.*?-->", "", _plan(liste), flags=re.S)
    return [m.strip() for m in re.findall(r"\n\|-[^\n]*\n\|\s*\[\[([^\]|#]+)", plan)]


def _zeilen(plan):
    offen, aus = {}, []
    for block in re.split(r"\n\|-[^\n]*", _rein(plan))[1:]:
        roh = [z[1:] for z in re.split(r"\n(?=\|)", "\n" + block.split("\n|}")[0].strip()) if z.strip().startswith("|") or z.startswith("|")]
        zellen, i = [], 0
        while len(zellen) < 4 and (i < len(roh) or len(zellen) in offen):
            s = len(zellen)
            if offen.get(s, (0,))[0] > 0:
                n, w = offen[s]; offen[s] = (n - 1, w); zellen.append(w); continue
            if i >= len(roh): break
            z = roh[i]; i += 1; m = re.match(r'\s*[^|{}]*rowspan\s*=\s*"?(\d+)"?[^|{}]*\|(.*)', z, re.S)
            if m:
                z = m.group(2); offen[s] = (int(m.group(1)) - 1, z)
            zellen.append(z)
        if len(zellen) == 4:
            aus.append(zellen)
    return aus


def _datum(zelle):
    m = re.search(r"\{\{dts\|(\d{4})\|(\w+)\|(\d+)", zelle)
    if not m:
        return None
    monat = int(m.group(2)) if m.group(2).isdigit() else MONATE.get(m.group(2)[:3].lower())
    return dt.date(int(m.group(1)), monat, int(m.group(3))).isoformat() if monat else None


def _ort(halle, stadt):
    t = [x.strip() for x in _text(stadt).split(",")]; t[-1] = LAND.get(t[-1], t[-1])
    return ", ".join(x for x in [_text(halle), *t] if x)


def _gewicht(t):
    t = _text(t); frauen = "Women's " in t; t = t.split("Women's ")[-1]
    t = next((g for g in sorted(GEWICHT, key=len, reverse=True) if t.endswith(" " + g)), t)      # z. B. Turniername davor
    return GEWICHT.get(t, t) + (" der Frauen" if frauen else "")


def _kampf(gewicht, a, b, note=""):
    a, b = (re.sub(r"\s*\([^)]*\)", "", _text(x)).strip() for x in (a, b))
    if any(not x or re.match(r"TB[AD]\b", x) for x in (a, b)):
        return None      # Gegner noch offen
    titel = ("Interims-Titelkampf" if "interim" in note.lower() else "Titelkampf") if "Championship" in note else None
    return {"a": a, "b": b, "gewicht": _gewicht(gewicht), "titel": titel, "haupt": False}


def _karte(seite, name):
    seite = _rein(seite); main, offen, teil = [], [], "offen"
    for art, inhalt in re.findall(r"\{\{MMAevent (card|bout)(.*?)\}\}", seite, re.S):
        f = [x.strip() for x in inhalt.split("|")[1:]]
        if art == "card":
            teil = "main" if "main card" in f[0].lower() else "vor" if "prelim" in f[0].lower() else "offen"
        elif len(f) >= 4 and (k := _kampf(f[0], f[1], f[3], " ".join(f[4:]))) and teil != "vor":
            (main if teil == "main" else offen).append(k)
    if main:
        main[0]["haupt"] = True
        return "main", main
    if offen:
        offen[0]["haupt"] = True
    if m := re.search(r"\n==+\s*Announced bouts\s*==+(.*?)(?=\n==+[^=]|\Z)", seite, re.S):
        for g, a, b in re.findall(r"^\*\s*(.+?) (?:bout|final):\s*(.+?)\s+vs\.?\s+(.+)$", m.group(1), re.M):
            k = _kampf(g, a, b)
            if k and not any(gleich(k["a"], x["a"]) and gleich(k["b"], x["b"]) for x in offen):
                offen.append(k)
    if offen and not offen[0]["haupt"]:
        saetze = [name] + [s for s in re.split(r"(?<=[a-z)])\.\s", _text(seite.split("Announced bouts")[0])) if re.search(r"(?<!co-)(headline|main event)", s)]
        for k in offen:
            if any(all(_teile(k[x])[-1] in _teile(s) for x in "ab") for s in saetze):
                k["haupt"] = True; offen.sort(key=lambda x: not x["haupt"]); break
    return ("offen" if offen else "keine"), offen


def lies_events(liste, seiten):
    aus = []
    for zelle, tag, halle, stadt in _zeilen(_plan(liste)):
        name = _text(zelle)
        # Der Verweis ist nach _rein weg, die Seite findet sich über ihren Titel oder den Anfang des Namens.
        titel = next((s for s in seiten if s == name or name.startswith(s + ":")), None); seite = seiten.get(titel) or ""
        if m := re.search(r"\|\s*name\s*=\s*([^\n|]+)", _rein(seite)):
            name = _text(m.group(1))
        karte, kaempfe = _karte(seite, name)
        aus.append({"name": name, "seite": titel, "datum": _datum(tag), "ort": _ort(halle, stadt), "karte": karte, "kaempfe": kaempfe})
    if not aus:
        raise QuellenFehler("Wikipedia: keine geplanten UFC-Veranstaltungen gefunden")
    return sorted(aus, key=lambda e: e["datum"] or "9999")


def sieger(seite, a, b):
    """0 oder 1 für den Sieger, None solange der Kampf offen ist oder ohne Sieger endete."""
    for f in ([x.strip() for x in m.split("|")[1:]] for m in re.findall(r"\{\{MMAevent bout(.*?)\}\}", _rein(seite), re.S)):
        if len(f) >= 4 and f[2].lower().startswith("def"):
            s, v = (re.sub(r"\s*\([^)]*\)", "", _text(f[i])).strip() for i in (1, 3))
            for y, (x, w) in enumerate(((a, b), (b, a))):
                if _aehnlich(s, x) and _aehnlich(v, w) and (gleich(s, x) or gleich(v, w)): return y
    return None


# ---------- Mit den Quoten verbinden ----------

def _teile(name):
    n = unicodedata.normalize("NFD", name.lower().translate(str.maketrans({"ł": "l", "ø": "o", "đ": "d", "ß": "ss", "ı": "i"})))
    t = re.sub(r"[^a-z0-9]+", " ", "".join(c for c in n if not unicodedata.combining(c)).replace("'", "")).split()
    return [x for x in t if x not in ("jr", "sr", "ii", "iii")] or ["?"]


def gleich(a, b):
    """Derselbe Kämpfer trotz Akzent, Bindestrich, Namenszusatz oder fehlendem zweiten Vornamen."""
    a, b = _teile(a), _teile(b)
    return "".join(a) == "".join(b) or min(len(a), len(b)) > 1 and (set(a) <= set(b) or set(b) <= set(a))


def _aehnlich(a, b):
    return gleich(a, b) or _teile(a)[-1] == _teile(b)[-1]


def _passt(k, e):
    """Beide Kämpfer müssen passen, mindestens einer mit vollem Namen. Ergebnis: None oder ob die Ecken vertauscht sind."""
    for gedreht, (x, y) in ((False, (e["home_team"], e["away_team"])), (True, (e["away_team"], e["home_team"]))):
        if _aehnlich(k["a"], x) and _aehnlich(k["b"], y) and (gleich(k["a"], x) or gleich(k["b"], y)):
            return gedreht
    return None


def ende(e):
    return dt.datetime.combine(dt.date.fromisoformat(e["datum"]) + dt.timedelta(days=1), dt.time(12), UTC) if e["datum"] else None


def bauen(events, odds, alt, paare, jetzt):
    """Gibt (events, termine) zurück. odds = None: Quelle ausgefallen, dann gelten die bisherigen Zuordnungen weiter."""
    vorher, termine, neu = {t["id"]: t for t in alt}, {}, []
    for e in events:
        if e["datum"] and ende(e) <= jetzt:
            continue
        kaempfe = []
        for k in e["kaempfe"]:
            nr = "ufc-" + hashlib.sha256("|".join([*sorted("".join(_teile(k[x])) for x in "ab"), (e["datum"] or "")[:4]]).encode()).hexdigest()[:12]
            if nr in termine:
                continue
            # Nach dem Kampf nennt die Karte den Sieger zuerst. Die einmal gewählte Seite bleibt.
            if nr in paare and _aehnlich(paare[nr][0], k["b"]) and not gleich(paare[nr][0], k["a"]):
                k = {**k, "a": k["b"], "b": k["a"]}
            geplant = dt.datetime.combine(dt.date.fromisoformat(e["datum"]) + dt.timedelta(days=1), dt.time(3), UTC) if e["datum"] else jetzt + dt.timedelta(days=365)
            t = {"id": nr, "heim": k["a"], "gast": k["b"], "anstoss": geplant.astimezone().isoformat(), "uhrzeit": False, "quote": None}
            if odds is None:
                t = {**t, **{x: vorher[nr][x] for x in ("anstoss", "uhrzeit", "quote") if nr in vorher}}
            else:
                treffer = [(abs(zeit(o["commence_time"].replace("Z", "+00:00")) - geplant), o, g) for o in odds if (g := _passt(k, o)) is not None]
                if treffer:
                    abstand, o, g = min(treffer, key=lambda x: x[0]); t["quote"] = [f"ufc-{o['id'][:12]}", g]
                    if abstand <= dt.timedelta(days=2):
                        t |= {"anstoss": o["commence_time"].replace("Z", "+00:00"), "uhrzeit": True}
            termine[nr] = t; kaempfe.append({**k, "id": nr})
        neu.append({**e, "kaempfe": kaempfe})
    return neu, list(termine.values())


def quoten_zuordnen(termine, q):
    aus = {}
    for t in termine:
        if t["quote"] and (w := q.get(t["quote"][0])):
            aus[t["id"]] = {**w, "p": w["p"][::-1], "quote": w["quote"][::-1]} if t["quote"][1] else w
    return aus
