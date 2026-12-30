"""Regression tests for PR #79 review findings (rules.py & style.py)."""
import pytest

from punakyna.backend_voikko import get_voikko
from punakyna.pipeline import apply_fixes, check_text
from punakyna.rules import _Ctx, _lv_marker
from punakyna.style import StyleProfile
from punakyna.voikko_compat import Token


def hits(text, rule, **kwargs):
    return [
        s for s in check_text(text, use_spelling=False, use_gc=False, **kwargs)
        if s.rule == rule
    ]


# --- #1 (PR #78 guard — must stay fixed) ---

def test_item1_alkaa_vasyneina_ajako_stays_clean():
    assert hits('Älkää väsyneinä ajako.', 'NEG_CONNEGATIVE') == []


# --- #2 SV_NUMBER_NONOLLA: genitive NP1/NP2 modifying singular head ---

@pytest.mark.parametrize('s', [
    'Sekä koiran että kissan omistaja nukkuu.',
    'Sekä pienen koiran että ison kissan omistaja nukkuu.',
    'Sekä Suomen että Ruotsin pääministeri saapui.',
    'Sekä minun että sinun ystäväsi tuli.',
])
def test_item2_seka_etta_genitive_modifiers_not_flagged(s):
    assert hits(s, 'SV_NUMBER_NONOLLA') == [], s


def test_item2_seka_etta_nominative_still_flagged():
    h = hits('Sekä kissa että koira juoksee pihalla.', 'SV_NUMBER_NONOLLA')
    assert len(h) == 1


# --- #3 SV_AGREEMENT: parenthetical clause before passive participle ---

@pytest.mark.parametrize('s', [
    'Sekä talo että piha on, kuten tiedetään, myyty.',
    'Sekä auto että vene on, onneksi kyllä, korjattu.',
])
def test_item3_sv_agreement_passive_after_parenthetical_not_flagged(s):
    assert hits(s, 'SV_AGREEMENT') == [], s


@pytest.mark.parametrize('s', [
    'Sekä talo että piha on, kuten tiedetään, iso.',
    'Sekä talo että piha on iso, ja se on myyty.',
])
def test_item3_sv_agreement_non_passive_still_flagged(s):
    h = hits(s, 'SV_AGREEMENT')
    assert len(h) == 1 and h[0].replacements == ['ovat'], (s, h)


# --- #4 TYPO_CURRENCY_ORDER: en-dash/hyphen ranges ---

@pytest.mark.parametrize('text,expected', [
    ('Takki maksoi £50–60.', '50–60\u00a0£'),
    ('Hinta on €10–20.', '10–20\u00a0€'),
    ('Hinta on € 10–20.', '10–20\u00a0€'),
    ('Hinta on €10,50–20,50.', '10,50–20,50\u00a0€'),
])
def test_item4_currency_order_ranges(text, expected):
    h = hits(text, 'TYPO_CURRENCY_ORDER')
    assert len(h) == 1 and h[0].replacements == [expected], (text, h)


def test_item4_currency_order_range_apply_fixes():
    text = 'Hinta on €10–20.'
    fixed, applied, _ = apply_fixes(text, check_text(text, use_spelling=False, use_gc=False))
    assert applied == 1
    assert fixed == 'Hinta on 10–20\u00a0€.'


# --- #5 TYPO_DATE_SPACE: ordinal lists ---

@pytest.mark.parametrize('s', [
    'Voittajat olivat 1. 2., 3. ja 4.',
    'Sijat 1. 2., 3. ja 4.',
    '1. 2., 3. ja 4.',
    'Numerot 1. 2. ja 3.',
])
def test_item5_date_space_ordinal_list_not_flagged(s):
    assert hits(s, 'TYPO_DATE_SPACE') == [], s


@pytest.mark.parametrize('text,expected', [
    ('Kokous on 1. 2. 2025.', '1.2.2025'),
    ('Loma alkaa 24. 12.', '24.12.'),
])
def test_item5_date_space_real_dates_still_flagged(text, expected):
    h = hits(text, 'TYPO_DATE_SPACE')
    assert len(h) == 1 and h[0].replacements == [expected], (text, h)


# --- #6 TYPO_ELLIPSIS_DOTS: form fill-in blanks ---

@pytest.mark.parametrize('s', [
    'Nimi: ........',
    'Nimi: ....',
    'Nimi:  ....',
    '_ ........',
    '_ ....',
    'Ja sitten......',
])
def test_item6_ellipsis_dots_blanks_and_long_runs_not_flagged(s):
    assert hits(s, 'TYPO_ELLIPSIS_DOTS') == [], s


@pytest.mark.parametrize('text', [
    'Tämä on kesken....',
    'Odota hetki.....',
])
def test_item6_ellipsis_dots_4_to_5_still_flagged(text):
    h = hits(text, 'TYPO_ELLIPSIS_DOTS')
    assert len(h) == 1 and h[0].replacements == ['…'], (text, h)


# --- #7 TYPO_COLON_SPACE: CSS pseudo-classes ---

@pytest.mark.parametrize('s', [
    'Käytä sääntöä input:focus tyylittelyssä.',
    'Tyyli button:hover muuttuu.',
    'Kenttä input:disabled on lukittu.',
    'Elementti div:first ja div:last.',
    'Tila input:focus-visible ja form:focus-within.',
    'Valitsin link:visited ja span:after.',
])
def test_item7_colon_space_css_pseudoclasses_not_flagged(s):
    assert hits(s, 'TYPO_COLON_SPACE') == [], s


def test_item7_colon_space_real_error_still_flagged():
    h = hits('esimerkki:tämä toimii.', 'TYPO_COLON_SPACE')
    assert len(h) == 1 and h[0].replacements == ['esimerkki: tämä']


# --- #8 TYPO_SANAPARI: tottakaikin ---

def test_item8_tottakaikin_not_corrupted():
    assert hits('Tottakaikin se onnistuu.', 'TYPO_SANAPARI') == []
    h = hits('Tottakai se onnistuu.', 'TYPO_SANAPARI')
    assert len(h) == 1 and h[0].replacements == ['Totta kai']


# --- #9 TYPO_SLASH_SPACE: math division ---

@pytest.mark.parametrize('s', [
    'Laske m / s.',
    'Jaa m / l kaavan mukaan.',
    'Kaava on m / s.',
])
def test_item9_slash_space_math_not_flagged(s):
    assert hits(s, 'TYPO_SLASH_SPACE') == [], s


@pytest.mark.parametrize('text,expected', [
    ('Nopeus on 80 km / h.', 'km/h'),
    ('Hinta on 50 € / kk.', '€/kk'),
])
def test_item9_slash_space_with_number_still_flagged(text, expected):
    h = hits(text, 'TYPO_SLASH_SPACE')
    assert len(h) == 1 and h[0].replacements == [expected], (text, h)


# --- #10 STYLE_OFFICIALESE: idiomatic toimesta & base-form wording ---

@pytest.mark.parametrize('s', [
    'Hän vapautettiin toimesta.',
    'Johtaja erotettiin toimesta.',
    'Virkamies pidätettiin toimesta.',
    'Hänet irtisanottiin toimesta.',
])
def test_item10_officialese_idiomatic_toimesta_not_flagged(s):
    assert hits(s, 'STYLE_OFFICIALESE', style_profile=StyleProfile.preset('virkakieli')) == [], s


def test_item10_officialese_paperish_toimesta_flagged():
    h = hits('Päätös tehtiin viraston toimesta.', 'STYLE_OFFICIALESE',
             style_profile=StyleProfile.preset('virkakieli'))
    assert len(h) == 1 and 'toimesta' in h[0].message


def test_item10_officialese_base_form_wording():
    h = hits('Lautakunta suoritti päätöksen.', 'STYLE_OFFICIALESE',
             style_profile=StyleProfile.preset('virkakieli'))
    assert len(h) == 1
    assert 'perusmuoto: "päättää"' in h[0].message

    h2 = hits('Johtaja teki päätöksen.', 'STYLE_OFFICIALESE',
              style_profile=StyleProfile.preset('virkakieli'))
    assert len(h2) == 1
    assert 'perusmuoto: "päättää"' in h2[0].message


# --- #11 Percent compound overlap ---

@pytest.mark.parametrize('text,expected_fixed', [
    ('Kyseessä on 10%:inen alennus.', 'Kyseessä on 10-prosenttinen alennus.'),
    ('Saimme 5%:ista kasvua.', 'Saimme 5-prosenttista kasvua.'),
])
def test_item11_percent_compound_no_percent_space_overlap(text, expected_fixed):
    assert hits(text, 'TYPO_PERCENT_SPACE') == [], text
    comp = hits(text, 'TYPO_PERCENT_COMPOUND')
    assert len(comp) == 1, (text, comp)
    fixed, applied, _ = apply_fixes(text, check_text(text, use_spelling=False, use_gc=False))
    assert applied == 1 and fixed == expected_fixed


# --- False negatives ---

@pytest.mark.parametrize('text,expected', [
    ('Tulen minun kanssa.', 'minun kanssani'),
    ('Seisoin hänen vieressä.', 'hänen vieressään'),
    ('Minun kanssa asia on selvä.', 'Minun kanssani'),
])
def test_fn_genitive_pron_postp_missing_possessive(text, expected):
    h = hits(text, 'POSTP_PRON_CASE')
    assert len(h) == 1 and h[0].replacements == [expected], (text, h)


def test_fn_genitive_pron_varten():
    h = hits('Tämä on minun varten.', 'ADPOS_PRON_PART')
    assert len(h) == 1 and h[0].replacements == ['minua varten'], h
    assert hits('Tämä on minua varten.', 'ADPOS_PRON_PART') == []


@pytest.mark.parametrize('text,rule,expected', [
    ('Lämpötila on -20° C.', 'TYPO_DEGREE_SPACE', '-20\u00a0°C'),
    ('Lämpötila on −20° C.', 'TYPO_DEGREE_SPACE', '−20\u00a0°C'),
    ('Muutos oli -5%.', 'TYPO_PERCENT_SPACE', '-5\u00a0%'),
    ('Muutos oli −5%.', 'TYPO_PERCENT_SPACE', '−5\u00a0%'),
    ('Paino muuttui -10kg.', 'TYPO_UNIT_SPACE', '-10\u00a0kg'),
])
def test_fn_signed_values_flagged(text, rule, expected):
    h = hits(text, rule)
    assert len(h) == 1 and h[0].replacements == [expected], (text, h)


@pytest.mark.parametrize('text,rule', [
    ('Luokka A-5% on täynnä.', 'TYPO_PERCENT_SPACE'),
    ('Koodi foo-10kg ei kelpaa.', 'TYPO_UNIT_SPACE'),
    ('Alue 10-20% on hyvä.', 'TYPO_PERCENT_SPACE'),
])
def test_fn_hyphenated_codes_not_flagged(text, rule):
    assert hits(text, rule) == [], (text, rule)


@pytest.mark.parametrize('text,expected', [
    ('Olen eilen muututtu.', 'muuttunut'),
    ('Olen tänään menty.', 'mennyt'),
    ('Olen jo eilen muututtu.', 'muuttunut'),
    ('Olen vihdoin tultu kotiin.', 'tullut'),
])
def test_fn_perfect_passive_with_time_or_two_adverbs(text, expected):
    h = hits(text, 'PERFECT_PASSIVE_PARTICIPLE')
    assert len(h) == 1 and h[0].replacements == [expected], (text, h)


@pytest.mark.parametrize('text', [
    'Odottelin puolitoista iso vuosi.',
    'Hänellä oli puolitoista pieni kissa.',
])
def test_fn_puolitoista_adjective_nominative_noun(text):
    h = hits(text, 'NUM_NOUN_CASE')
    assert len(h) == 1, (text, h)


def test_fn_puolitoista_adjective_partitive_stays_clean():
    assert hits('Saatiin puolitoista uutta ehdotusta.', 'NUM_NOUN_CASE') == []


@pytest.mark.parametrize('text', [
    'Hän ei mennä kotiin.',
    'Minä en mennä kotiin.',
    'Matti ei mennä kotiin.',
])
def test_fn_negation_a_infinitive_flagged(text):
    h = hits(text, 'NEG_CONNEGATIVE')
    assert len(h) == 1, (text, h)


@pytest.mark.parametrize('text', [
    'Hän ei voi tulla.',
    'Hän ei halua mennä.',
    'Tarkoituksena on kävellä, ei mennä bussilla.',
    'Sinne ei mennä kengät jalassa.',
    'Täällä ei juosta.',
    'Ei mennä sinne.',
])
def test_fn_negation_a_infinitive_valid_stays_clean(text):
    assert hits(text, 'NEG_CONNEGATIVE') == [], text


# --- #26 Bolt #2 clitic parity in _lv_marker ---

def _ungated_lv_marker(c, idx):
    return any(
        (a.get('MOOD') in ('E-infinitive', 'A-infinitive') and a.get('POSSESSIVE'))
        or (a.get('MOOD') == 'MA-infinitive' and a.get('SIJAMUOTO') == 'ulkoolento' and a.get('CLASS') == 'teonsana')
        or (a.get('PARTICIPLE') == 'past_passive' and a.get('POSSESSIVE'))
        for a in c.an(idx)
    )


@pytest.mark.parametrize('word', [
    'tekemälläkin',
    'soitettuaankaan',
    'tehtyäänkö',
    'voidaksemmeko',
    'tehdessäni',
    'tehdessänikin',
    'tehtyäänköhän',
    'tekemällä',
    'soitettuaan',
    'kissa',
    'juokseekin',
    'koiranko',
    'päivälläkin',
])
def test_item26_lv_marker_clitic_parity(word):
    voikko = get_voikko()

    class _W:
        text = word
        start = 0
        end = len(word)
        ttype = Token.WORD
        lower = word.lower()

    c = _Ctx(word, 0, [_W()], voikko, {})
    assert _lv_marker(c, 0) == _ungated_lv_marker(c, 0), word
