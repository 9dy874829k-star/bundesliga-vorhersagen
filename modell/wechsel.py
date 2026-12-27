"""Wie oft wurde aus vergleichbaren Meldungen ein Wechsel? Eigene Trefferquote aus vergangenen Transferfenstern, geschätzt in ergebnisse/geruechte.json.

Gezählt wird, ob die genannte Person bis zum Ende des Fensters den Verein gewechselt hat, nicht wohin."""
import datetime as dt, json, math, re
from pathlib import Path

FUSSBALL = [
    ("absage", r"\bkein|bleibt|bleiben|Absage|absag|verläng|\bNein\b|Korb|unverkäuf|platzt|geplatzt|gescheitert|vom Tisch|auf keinen Fall|Machtwort|Veto|Riegel|Entwarnung|dementier|schließt|Verbleib|winkt ab|lehnt|abgelehnt|chancenlos|nicht verkauf"),
    ("fix", r"einig\b|Einigung|Medizincheck|Medizin-?check|so gut wie|perfekt|\bfix\b|steht bevor|\bvor (?:Wechsel|Abschied|Abgang|Unterschrift|Transfer|Leihe|Rückkehr|Verpflichtung|Abflug)|Vollzug|Durchbruch|Zusage|kurz vor|unterschreib|Unterschrift|auf dem Weg|bestätigt|Deal steht|finalisier|Entscheidung gefallen"),
    ("verhandlung", r"verhandel|Verhandlung|Gespräch|Angebot|bietet|biete[nt]|Offerte|Poker|Tauziehen|Endspurt|Forderung|Ablöse|Millionen|Leihe|Tausch|Klausel|Preis"),
    ("abschied", r"Abschied|Abgang|\bweg\b|verlass|verlässt|Verkauf|verkauf|Flucht|abgeben|loswerden|Markt|Tür|Absprung|auf dem Sprung|wechselwillig|Wechselwunsch|will weg|wechseln|Wechsel|Leih"),
    ("interesse", r"Interess|jagt|jag|Kandidat|Thema|dran|gehandelt|beobachte|Visier|Zettel|Liste|Spur|wirbt|lockt|buhl|umworben|Transfer|holen|will|Ziel|Anfrage|Werben|Gerücht|baggert|heiß|denkt|im Rennen|Duell|Wettbieten|Bieter|Option|Alternative|\bzu\b|\?")]
NBA = re.compile(r"\btrad(?:e|es|ed|ing)\b|\brumors\b|suitor|deadline|\bdeals?\b|interest(?:ed)? in|pursu|buyout", re.I)
NBA_OHNE = re.compile(r"Hoops Rumors|Transcript|And-Ones|Glossary|Mailbag|Podcast|Preview")      # eigene Beiträge der Seite und Spieler außerhalb der NBA
FENSTER = {"fussball": ((12, 1), (2, 1)), "nba": ((12, 15), (2, 5))}      # nur für diese Zeit im Jahr wurde getestet


def nba_meldung(titel):
    return bool(NBA.search(titel)) and not NBA_OHNE.search(titel)


def klasse(titel):
    return next((k for k, r in FUSSBALL if re.search(r, titel, 0 if k == "interesse" else re.I)), None)


def aktiv(sport, tag):
    if sport not in FENSTER:
        return False
    ab, bis = FENSTER[sport]; return (tag.month, tag.day) >= ab or (tag.month, tag.day) <= bis


def werte():
    f = Path(__file__).parent.parent / "ergebnisse/geruechte.json"
    return {k: v["werte"] for k, v in json.loads(f.read_text(encoding="utf-8")).items()} if f.exists() else {}


def chance(w, klasse, nennungen):
    """Anteil in Prozent, auf 5 gerundet. nennungen: frühere Meldungen zur selben Person in den 14 Tagen davor."""
    p = 1 / (1 + math.exp(-(w["basis"] + w["klassen"].get(klasse, 0) + w["nennungen"] * math.log1p(min(nennungen, 8)))))
    return min(95, max(5, 5 * round(p * 20)))
