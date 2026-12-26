import json
import pytest
from lauf import lies_ausfaelle
from modell.daten import DatenFehler

GUT = {"spieler": "X", "team": "Borussia Dortmund", "grund": "Muskelverletzung", "quelle": "https://verein.example/meldung", "datum": "2027-01-06"}


@pytest.mark.parametrize("aenderung,meldung", [({"quelle": ""}, "quelle"), ({"team": "BVB"}, "unbekannter Verein"), ({"quelle": "javascript:x"}, "https")])
def test_fehlerhafter_ausfall_wird_mit_grund_abgelehnt(tmp_path, aenderung, meldung):
    f = tmp_path / "a.json"; f.write_text(json.dumps([{**GUT, **aenderung}]))
    with pytest.raises(DatenFehler, match=meldung): lies_ausfaelle(f)


def test_gueltiger_ausfall_wird_gelesen(tmp_path):
    f = tmp_path / "a.json"; f.write_text(json.dumps([GUT])); assert lies_ausfaelle(f) == [GUT]
