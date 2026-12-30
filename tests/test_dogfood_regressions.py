"""Regressiotestit koiraruokinta-auditoinnin (docs/, eval/RESULTS.md) FP-korjauksille."""
import pytest

from punakyna.pipeline import check_text


def rules(text):
    return [s.rule for s in check_text(text, use_spelling=False, use_gc=False)]


def test_lauseenvastike_pois_lukien_and_relative_comma():
    txt = 'Testijaon parit pois lukien dev-parit ja parit, joiden puhdas lause esiintyy.'
    assert 'PUNCT_COMMA_LAUSEENVASTIKE' not in rules(txt)


def test_neg_connegative_contrastive_infinitive_and_boundaries():
    # Kontrastiivinen infinitiivin kielto (, ei <A-inf>) ei ole virhe.
    assert 'NEG_CONNEGATIVE' not in rules('Valinta: osoittaa virheet ja antaa ehdotuksia, ei kirjoittaa tekstiä.')
    # Lainausmerkit, sulkeet ja asteriski katkaisevat kieltoverbin skannauksen.
    assert 'NEG_CONNEGATIVE' not in rules('"Ei voisi maksaa" on oikein mutta liputettiin.')
    assert 'NEG_CONNEGATIVE' not in rules('"et" (=että) Voikko jäsentää kieltoverbiksi.')
    assert 'NEG_CONNEGATIVE' not in rules('("on osallistunut", ei *"osallistuneet").')
    # Oikea virhe liputetaan edelleen.
    assert 'NEG_CONNEGATIVE' in rules('Hän ei kirjoittaa kirjaa.')


def test_attr_agreement_plus_joiner_compound():
    assert 'ATTR_AGREEMENT' not in rules('Sääntötaso nappaa vierekkäiset pronomini+verbi-tapaukset.')
    assert 'ATTR_AGREEMENT' in rules('Isot talo näkyy.')


def test_subord_skip_vain_jos():
    assert 'PUNCT_COMMA_SUBORD' not in rules('Käyttäjä suostuu tarkistimeen vain jos puhdas teksti jää rauhaan.')
    assert 'PUNCT_COMMA_SUBORD' in rules('Hän sanoi että sataa.')


def test_bare_url_and_markdown_table_dash_no_fp():
    assert 'TYPO_PUNCT_SPACE' not in rules('Katso kaino.kotus.fi/visk/sisallys.php?p=1581 sivulta.')
    assert 'TYPO_DASH_HYPHEN' not in rules('| SV-# | held | - | 17,0 % |')


def test_min_severity_invalid_raises_value_error():
    with pytest.raises(ValueError):
        check_text('Tämä on testi.', min_severity='bogus')
