"""URL-tunnisteet tunnistetaan ja ohitetaan kokonaan (ei SPELL- tai GC-löydöksiä).

URL:t eivät ole suomen kielen sanoja, joten niitä ei tule merkitä
oikeinkirjoitus- tai kielioppivirheiksi. Tunnistetaan schemilliset URL:it
(https://...), www.-alkuiset osoitteet sekä palletut schemit (https, http,
ftp, ftps).

Pisteelliset nimit ilman schemiä (esim. "voikko.puimula.org", "example.org")
jätetään tarkistettaviksi, koska ne voivat olla koodia, jossa
kirjoitusvirhe on mahdollinen.
"""
from punakyna.pipeline import check_text


def _rules(t):
    return [(s.rule, t[s.start:s.end]) for s in check_text(t)]


def test_scheme_url_is_ignored():
    # Schemilliset URL:t pysyvät yhdellä tokena, joten ne ohitetaan kokonaan.
    # (ftp://-polut pilkotaan tokenizerissa, joten ne jätetään tästä pois.)
    for t in (
        'Lue lisää osoitteesta https://example.org/sivu.',
        'Palvelin on http://paikallinen.test/api.',
    ):
        assert _rules(t) == [], t


def test_www_domain_is_ignored():
    for t in (
        'Käy www.esimerkki.fi.',
        'Sivusto www.oma-sivu.org on auki.',
        'Palvelin osoitteessa www.2.fi.',
    ):
        assert _rules(t) == [], t


def test_bare_scheme_is_ignored():
    # Paljetut schemit lauseessa eivät ole suomen sanoja.
    for t in (
        'https on yleinen protokolla.',
        'http on vanhempi protokolla.',
        'ftp on tiedostonsiirto protokolla.',
    ):
        assert _rules(t) == [], t


def test_url_with_misspelled_path_word_is_still_ignored():
    # URL-polun sisällä oleva vieras sana ei saa aiheuttaa löydöstä.
    assert _rules('Osoite on https://example.org/virheellinen-sana.') == []


def test_bare_dotted_domain_is_still_flagged():
    # Pisteellinen nimi ilman schemiä voi olla koodia, joten sitä
    # tarkistetaan edelleen (esim. kirjoitusvirhe "puimlua" kiinni).
    assert any(r == 'SPELL' for r, w in _rules('katso voikko.puimula.org.'))
    assert any(r == 'SPELL' for r, w in _rules('tiedosto on kykymatrisi.md.'))


def test_non_url_words_are_still_flagged():
    # dr ja mr eivät ole URL:ja, joten ne merkitään edelleen.
    rules = _rules('dr ja mr ovat titteleitä.')
    assert any(r == 'SPELL' and w == 'dr' for r, w in rules)
    assert any(r == 'SPELL' and w == 'mr' for r, w in rules)


def test_abbreviations_are_still_flagged():
    # Lyhenteet eivät ole URL:ja.
    assert any(r == 'SPELL' and w == 'dr' for r, w in _rules('dr. on titteli.'))
    assert any(r == 'VOIKKO_GC' for r, w in _rules('esim. testi'))
