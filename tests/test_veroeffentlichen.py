import pytest
from betrieb.veroeffentlichen import geschuetzt, veroeffentlichen, NichtGeschuetzt

LOGIN = (302, "https://team.cloudflareaccess.com/cdn-cgi/access/login/x")


class Welt:
    """antworten: was die Adresse nach dem n-ten Hochladen ohne Anmeldung liefert."""
    def __init__(self, *antworten): self.antworten, self.hochgeladen = antworten, []
    def abruf(self): return self.antworten[min(len(self.hochgeladen), len(self.antworten) - 1)]
    def lade_hoch(self, ordner): self.hochgeladen.append(ordner)
    def los(self): veroeffentlichen(self.abruf, self.lade_hoch, warte=lambda: None)


@pytest.mark.parametrize("antwort,soll", [(LOGIN, True), ((200, ""), False), ((404, ""), False), ((302, "https://boese.example/?x=cloudflareaccess.com"), False),
                                         ((302, "https://cloudflareaccess.com.boese.example/"), False), ((500, ""), False)])
def test_nur_die_weiterleitung_zur_anmeldung_gilt_als_schutz(antwort, soll):
    assert geschuetzt(antwort) is soll


def test_geschuetzte_seite_wird_direkt_aktualisiert():
    w = Welt(LOGIN); w.los(); assert w.hochgeladen == ["site"]


def test_erste_veroeffentlichung_prueft_den_schutz_mit_einer_leeren_seite():
    w = Welt((404, ""), LOGIN); w.los(); assert w.hochgeladen == ["platzhalter", "site"]


def test_ohne_schutz_gehen_nie_daten_online():
    w = Welt((404, ""), (200, ""))
    with pytest.raises(NichtGeschuetzt): w.los()
    assert w.hochgeladen == ["platzhalter"]


def test_faellt_der_schutz_spaeter_weg_werden_die_daten_entfernt():
    w = Welt((200, ""))
    with pytest.raises(NichtGeschuetzt): w.los()
    assert w.hochgeladen == ["platzhalter"]
    w = Welt(LOGIN, (200, ""))
    with pytest.raises(NichtGeschuetzt): w.los()
    assert w.hochgeladen == ["site", "platzhalter"]
