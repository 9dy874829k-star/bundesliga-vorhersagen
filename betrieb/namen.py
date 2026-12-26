"""Kurznamen, Kürzel und Schreibweisen der Vereine."""
import re, unicodedata
from modell.daten import UnbekannterVerein

KURZ = {
    "FC Augsburg": ("Augsburg", "FCA"), "FC Bayern München": ("Bayern", "FCB"), "DSC Arminia Bielefeld": ("Bielefeld", "DSC"),
    "VfL Bochum": ("Bochum", "BOC"), "Eintracht Braunschweig": ("Braunschweig", "EBS"), "Energie Cottbus": ("Cottbus", "FCE"),
    "SV Darmstadt 98": ("Darmstadt", "D98"), "Borussia Dortmund": ("Dortmund", "BVB"), "Dynamo Dresden": ("Dresden", "SGD"),
    "Eintracht Frankfurt": ("Frankfurt", "SGE"), "SV 07 Elversberg": ("Elversberg", "ELV"), "Erzgebirge Aue": ("Aue", "AUE"),
    "1. FC Köln": ("Köln", "KOE"), "Fortuna Düsseldorf": ("Düsseldorf", "F95"), "SC Freiburg": ("Freiburg", "SCF"),
    "SpVgg Greuther Fürth": ("Fürth", "SGF"), "Hamburger SV": ("Hamburg", "HSV"), "Hannover 96": ("Hannover", "H96"),
    "Hansa Rostock": ("Rostock", "HRO"), "1. FC Heidenheim 1846": ("Heidenheim", "HDH"), "Hertha BSC": ("Hertha", "BSC"),
    "TSG Hoffenheim": ("Hoffenheim", "TSG"), "Holstein Kiel": ("Kiel", "KSV"), "FC Ingolstadt 04": ("Ingolstadt", "FCI"),
    "1. FC Kaiserslautern": ("Kaiserslautern", "FCK"), "Karlsruher SC": ("Karlsruhe", "KSC"), "Bayer 04 Leverkusen": ("Leverkusen", "B04"),
    "Borussia Mönchengladbach": ("Gladbach", "BMG"), "1. FC Magdeburg": ("Magdeburg", "FCM"), "1. FSV Mainz 05": ("Mainz", "M05"),
    "1. FC Nürnberg": ("Nürnberg", "FCN"), "VfL Osnabrück": ("Osnabrück", "OSN"), "SC Paderborn 07": ("Paderborn", "SCP"),
    "Preußen Münster": ("Münster", "PRM"), "RB Leipzig": ("Leipzig", "RBL"), "Jahn Regensburg": ("Regensburg", "SSV"),
    "SV Sandhausen": ("Sandhausen", "SVS"), "FC Schalke 04": ("Schalke", "S04"), "FC St. Pauli": ("St. Pauli", "STP"),
    "VfB Stuttgart": ("Stuttgart", "VFB"), "SSV Ulm 1846": ("Ulm", "ULM"), "1. FC Union Berlin": ("Union Berlin", "FCU"),
    "SV Wehen Wiesbaden": ("Wiesbaden", "WWI"), "SV Werder Bremen": ("Bremen", "SVW"), "VfL Wolfsburg": ("Wolfsburg", "WOB"),
    "Würzburger Kickers": ("Würzburg", "FWK"),
}
_FUELL = {"fc", "sv", "sc", "vfl", "vfb", "tsg", "fsv", "bsc", "spvgg", "dsc", "ssv", "sg", "1", "04", "05", "07", "96", "98", "1846", "1848", "1899", "1900", "1910"}
_WEITERE = {
    "Bayern Munich": "FC Bayern München", "Bayer Leverkusen": "Bayer 04 Leverkusen", "Borussia Monchengladbach": "Borussia Mönchengladbach",
    "Hertha Berlin": "Hertha BSC", "Arminia Bielefeld": "DSC Arminia Bielefeld", "Union Berlin": "1. FC Union Berlin", "FC Cologne": "1. FC Köln",
    "Hamburg": "Hamburger SV", "Karlsruhe": "Karlsruher SC", "Greuther Furth": "SpVgg Greuther Fürth", "Furth": "SpVgg Greuther Fürth",
    "St Pauli": "FC St. Pauli", "Saint Pauli": "FC St. Pauli", "Hansa Rostock": "Hansa Rostock", "Preussen Munster": "Preußen Münster",
    "SG Dynamo Dresden": "Dynamo Dresden", "Nuremberg": "1. FC Nürnberg", "Wurzburger Kickers": "Würzburger Kickers", "Augsburg": "FC Augsburg",
    "Werder Bremen": "SV Werder Bremen", "Bremen": "SV Werder Bremen", "FC Energie Cottbus": "Energie Cottbus", "SSV Jahn Regensburg": "Jahn Regensburg",
}


def _kern(name):
    s = unicodedata.normalize("NFKD", name.replace("ß", "ss")).encode("ascii", "ignore").decode().lower()
    return " ".join(w for w in re.findall(r"[a-z0-9]+", s) if w not in _FUELL)


_TABELLE = {_kern(k): v for k, v in _WEITERE.items()} | {_kern(v): v for v in KURZ}


def verein_aus_quoten(name):
    v = _TABELLE.get(_kern(name))
    if v is None:
        raise UnbekannterVerein(f"Unbekannter Verein bei The Odds API: {name!r}")
    return v
