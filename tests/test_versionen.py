from versionen import SITE, logoliste, mit_version


def test_seiten_verweisen_auf_den_aktuellen_stand_der_dateien():
    for f in SITE.glob("*.html"):
        t = f.read_text(encoding="utf-8")
        assert "?v=" in t and t == mit_version(t), f"{f.name}: python3 versionen.py aufrufen"


def test_logoliste_ist_aktuell():
    assert (SITE / "logos.js").read_text(encoding="utf-8") == logoliste()
