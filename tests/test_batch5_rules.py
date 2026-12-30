"""Batch 5 -sääntöjen ja -laajennusten testit (tarkkuus ensin, Voikko-varmennetut)."""
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from punakyna.backend_voikko import get_voikko  # noqa: E402
from punakyna.pipeline import apply_fixes, check_text  # noqa: E402
from punakyna.rules import _POSTP_PRON, _POSTP_SPECS  # noqa: E402

NEW_POSTPOSITIONS = (
    'puolelle', 'puolelta',
    'vieressä', 'vierestä', 'viereen', 'vierelle', 'viereltä',
    'avulla', 'seurassa', 'ansiosta', 'johdosta', 'ohella', 'sijasta',
    'alapuolella', 'yläpuolella', 'ulkopuolella', 'sisäpuolella',
    'rinnalla', 'rinnalle', 'rinnalta',
    'kannalta', 'suhteen', 'välityksellä',
    'keskuudessa', 'keskuuteen', 'keskuudesta',
)


def _hits(text, rule_id):
    return [s for s in check_text(text, use_spelling=False) if s.rule == rule_id]


def test_all_postposition_forms_pass_voikko():
    voikko = get_voikko()
    assert len(_POSTP_SPECS) == 39
    for (_, postp), repl in _POSTP_PRON.items():
        gen, head = repl.split()
        assert voikko.spell(gen), (postp, repl)
        assert voikko.spell(head), (postp, repl)


@pytest.mark.parametrize('postp', NEW_POSTPOSITIONS)
@pytest.mark.parametrize('pron', ('minä', 'sinä', 'hän', 'me', 'te', 'he'))
def test_postp_pron_case_expanded(postp, pron):
    bad = f'Hän oli {pron} {postp} eilen.'
    hits = _hits(bad, 'POSTP_PRON_CASE')
    assert len(hits) == 1, (bad, hits)
    assert hits[0].severity == 'error'
    fixed, applied, _ = apply_fixes(bad, hits)
    assert applied == 1
    assert not _hits(fixed, 'POSTP_PRON_CASE'), fixed


@pytest.mark.parametrize('text', [
    'Hän asuu minun vieressäni.',
    'Meidän keskuudessamme oli hyvä henki.',
    'Olen minä mukana hankkeessa.',
    'Olin minä jäljessä aikataulusta.',
    'Minä seuraan uutisia päivittäin.',
    'Minä aikana tämä tapahtui?',
    'Hän takaa lainan.',
    'Me alle 18-vuotiaat emme pääse sisään.',
    'Tulen minä lähelle.',
    'Hän sanoi minä sijaan?',
    'Talon ympärillä kasvaa puita.',
    'Kaupungin keskellä on tori.',
])
def test_postp_pron_case_no_false_positives(text):
    assert not _hits(text, 'POSTP_PRON_CASE'), text


@pytest.mark.parametrize('bad,expected', [
    ('Kyseessä on 10-%:inen alennus.', 'Kyseessä on 10-prosenttinen alennus.'),
    ('Kyseessä on 10 %:inen alennus.', 'Kyseessä on 10-prosenttinen alennus.'),
    ('Kyseessä on 10%:inen alennus.', 'Kyseessä on 10-prosenttinen alennus.'),
    ('Hän omistaa 4,5-%:ista osaketta.', 'Hän omistaa 4,5-prosenttista osaketta.'),
    ('Arvo nousi 50-%:isesti vuodessa.', 'Arvo nousi 50-prosenttisesti vuodessa.'),
])
def test_typo_percent_compound_positive_and_fix(bad, expected):
    suggs = check_text(bad, use_spelling=False)
    hits = [s for s in suggs if s.rule == 'TYPO_PERCENT_COMPOUND']
    assert len(hits) == 1, (bad, suggs)
    if '-%:' in bad or ' %:' in bad:
        assert not [s for s in suggs if s.rule == 'TYPO_PERCENT_SPACE'], (bad, suggs)
    fixed, applied, _ = apply_fixes(bad, hits)
    assert applied == 1
    assert fixed == expected
    assert not _hits(fixed, 'TYPO_PERCENT_COMPOUND')


@pytest.mark.parametrize('text', [
    'Kyseessä on 10-prosenttinen alennus.',
    'Korotus on 10 %:n luokkaa.',
    'Alennus on 10 % tänään.',
    'Luku oli 4,5 %:lla suurempi.',
])
def test_typo_percent_compound_negative(text):
    assert not _hits(text, 'TYPO_PERCENT_COMPOUND'), text


@pytest.mark.parametrize('text', [
    'Odottelin puolitoista vuosi uutisia.',
    'Kokous kesti puolitoista tunti.',
    'Matka kesti puolitoista päivä.',
    'Laukku painoi puolitoista kilo.',
    'Kangasta tarvitaan puolitoista metri.',
    'Puolitoista kuukausi kului nopeasti.',
])
def test_num_noun_case_puolitoista_positive(text):
    hits = _hits(text, 'NUM_NOUN_CASE')
    assert len(hits) == 1, (text, hits)
    assert hits[0].severity == 'warning'


@pytest.mark.parametrize('text', [
    'Odottelin puolitoista vuotta uutisia.',
    'Kokous kesti puolitoista tuntia.',
    'Matka kesti puolitoista päivää.',
    'Laukku painoi puolitoista kiloa.',
    'Kangasta tarvitaan puolitoista metriä.',
    'Puolitoista on paljon.',
    'Se kesti puolitoista tai kaksi tuntia.',
    'Hän osti puolitoista sataa euroa maksaneen lampun.',
    'Saatiin puolitoista uutta ehdotusta.',
])
def test_num_noun_case_puolitoista_negative(text):
    assert not _hits(text, 'NUM_NOUN_CASE'), text


@pytest.mark.parametrize('bad,expected', [
    ('Lisätietoja löytyy ohjeesta, kts. sivu 5.', 'Lisätietoja löytyy ohjeesta, ks. sivu 5.'),
    ('Kts. liite 2.', 'Ks. liite 2.'),
    ('Katso taulukko (kts. alla).', 'Katso taulukko (ks. alla).'),
])
def test_style_abbr_kts_positive_and_fix(bad, expected):
    hits = _hits(bad, 'STYLE_ABBR_KTS')
    assert len(hits) == 1, (bad, hits)
    assert hits[0].severity == 'style'
    fixed, applied, _ = apply_fixes(bad, hits, severities=('error', 'warning', 'style'))
    assert applied == 1
    assert fixed == expected
    assert not _hits(fixed, 'STYLE_ABBR_KTS')


@pytest.mark.parametrize('text', [
    'Lisätietoja löytyy ohjeesta, ks. sivu 5.',
    'KTS. tarkoittaa keskipitkän tähtäimen suunnitelmaa.',
    'Uusi KTS hyväksyttiin eilen.',
])
def test_style_abbr_kts_negative(text):
    assert not _hits(text, 'STYLE_ABBR_KTS'), text


@pytest.mark.parametrize('bad,expected', [
    ('Johtajan psta. Matti Meikäläinen.', 'Johtajan psta Matti Meikäläinen.'),
    ('Luentoa pitää tri. Virtanen.', 'Luentoa pitää tri Virtanen.'),
])
def test_typo_abbr_no_dot_expanded(bad, expected):
    hits = _hits(bad, 'TYPO_ABBR_NO_DOT')
    assert len(hits) == 1, (bad, hits)
    fixed, applied, _ = apply_fixes(bad, hits)
    assert applied == 1
    assert fixed == expected
    assert not _hits(fixed, 'TYPO_ABBR_NO_DOT')


@pytest.mark.parametrize('text', [
    'Johtajan psta Matti Meikäläinen.',
    'Luentoa pitää tri Virtanen.',
    'Toimisto on 3. krs. Tervetuloa.',
])
def test_typo_abbr_no_dot_expanded_negative(text):
    assert not _hits(text, 'TYPO_ABBR_NO_DOT'), text


@pytest.mark.parametrize('bad,expected', [
    ('Nämä kulkevat käsikädessä.', 'Nämä kulkevat käsi kädessä.'),
    ('Hinta mukaanlukien postikulut.', 'Hinta mukaan lukien postikulut.'),
    ('Kaikki lukuunottamatta yhtä.', 'Kaikki lukuun ottamatta yhtä.'),
])
def test_typo_sanapari_batch5(bad, expected):
    hits = _hits(bad, 'TYPO_SANAPARI')
    assert len(hits) == 1, (bad, hits)
    fixed, applied, _ = apply_fixes(bad, hits)
    assert applied == 1
    assert fixed == expected
    assert not _hits(fixed, 'TYPO_SANAPARI')
