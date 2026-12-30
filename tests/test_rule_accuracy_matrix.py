"""Kattava sääntö- ja tarkkuusmatriisi kaikille sääntötason ja tyylitason säännöille.

Varmistaa, että:
- jokainen REGISTRY:n oletuksena päällä oleva layer=='rules'-sääntö osuu
  positiiviseen esimerkkeensä, pysyy hiljaisena puhtaassa suomenkielisessä
  vastineessa ja poistaa virheensä, kun sen ainoa korjausehdotus sovelletaan;
- jokainen layer=='style' opt-in -sääntö on hiljaa oletusprofiililla
  ('standard') ja aktivoituu oikealla opt-in-profiililla;
- jokainen matriisissa palautettu Suggestion täyttää rakenteelliset invariantit.
"""
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from punakyna.pipeline import apply_fixes, check_text  # noqa: E402
from punakyna.registry import BY_ID, REGISTRY  # noqa: E402
from punakyna.style import StyleProfile  # noqa: E402

VALID_SEVERITIES = {'error', 'warning', 'style', 'info'}
VALID_CATEGORIES = {'spelling', 'grammar', 'style'}

# Jokainen layer=='rules', default_on=True -sääntö:
# rule_id -> (positiivinen esimerkki, puhdas negatiivinen esimerkki)
RULES_MATRIX = {
    'PERFECT_PASSIVE_PARTICIPLE': (
        'Minä olen menty kotiin.',
        'Minä olen mennyt kotiin.',
    ),
    'SV_AGREEMENT': (
        'Kissat on pöydällä.',
        'Kissat ovat pöydällä.',
    ),
    'PRON_VERB_AGREEMENT': (
        'Minä olet kotona.',
        'Minä olen kotona.',
    ),
    'SV_NUMBER_NONOLLA': (
        'Kissa juoksevat pihalla.',
        'Kissat juoksevat pihalla.',
    ),
    'NUM_NOUN_CASE': (
        'Kolme lapsi leikkii pihalla.',
        'Kolme lasta leikkii pihalla.',
    ),
    'ATTR_AGREEMENT': (
        'Isot talo näkyy mäellä.',
        'Isot talot näkyvät mäellä.',
    ),
    'TYPO_PERCENT_SPACE': (
        'Alennus on 10% tänään.',
        'Alennus on 10 % tänään.',
    ),
    'TYPO_CURRENCY_SPACE': (
        'Kirja maksaa 29,90€ kaupassa.',
        'Kirja maksaa 29,90 € kaupassa.',
    ),
    'TYPO_UNIT_SPACE': (
        'Paketti painaa 10kg.',
        'Paketti painaa 10 kg.',
    ),
    'TYPO_NUM_HYPHEN': (
        'Rakennus valmistui 1990 luvulla.',
        'Rakennus valmistui 1990-luvulla.',
    ),
    'TYPO_PAREN_SPACE': (
        'Tämä ( esimerkki) toimii.',
        'Tämä (esimerkki) toimii.',
    ),
    'POSTP_PRON_CASE': (
        'Lähden minä kanssa ulos.',
        'Lähden minun kanssani ulos.',
    ),
    'ADPOS_PRON_PART': (
        'Hän lähti ilman minä.',
        'Hän lähti ilman minua.',
    ),
    'TYPO_CURRENCY_ORDER': (
        'Lippu maksaa €10.',
        'Lippu maksaa 10 €.',
    ),
    'TYPO_DATE_MONTH_CASE': (
        'Kokous on 15. tammikuu.',
        'Kokous on 15. tammikuuta.',
    ),
    'TYPO_DATE_SPACE': (
        'Tapahtuma on 1. 2. 2025.',
        'Tapahtuma on 1.2.2025.',
    ),
    'TYPO_DEGREE_SPACE': (
        'Ulkona on 20° C.',
        'Ulkona on 20 °C.',
    ),
    'TYPO_UNIT_CASE_COLON': (
        'Korotus on 10 %n luokkaa.',
        'Korotus on 10 %:n luokkaa.',
    ),
    'TYPO_SLASH_SPACE': (
        'Nopeus on 80 km / h.',
        'Nopeus on 80 km/h.',
    ),
    'STYLE_JA_TAI': (
        'Ota kahvia ja/tai teetä.',
        'Ota kahvia tai teetä.',
    ),
    'TYPO_ABBR_NO_DOT': (
        'Kokous alkaa klo. 9.',
        'Kokous alkaa klo 9.',
    ),
    'TYPO_SPACE_BEFORE_PUNCT': (
        'Tuletko mukaan ?',
        'Tuletko mukaan?',
    ),
    'TYPO_ELLIPSIS_DOTS': (
        'Odota hetki....',
        'Odota hetki…',
    ),
    'TYPO_COLON_SPACE': (
        'Huomaa esimerkki:tämä toimii.',
        'Huomaa esimerkki: tämä toimii.',
    ),
    'TYPO_PERCENT_COMPOUND': (
        'Kyseessä on 10-%:inen alennus.',
        'Kyseessä on 10-prosenttinen alennus.',
    ),
    'STYLE_ABBR_KTS': (
        'Lisätietoja löytyy ohjeesta, kts. sivu 5.',
        'Lisätietoja löytyy ohjeesta, ks. sivu 5.',
    ),
    'STYLE_PERCENT_UNIT': (
        'Korko nousi 2%-yksikköä vuoden aikana.',
        'Korko nousi 2 prosenttiyksikköä vuoden aikana.',
    ),
    'TYPO_UNIT_NO_DOT': (
        'Paino on 5 kg. ja pituus on 2 m.',
        'Paino on 5 kg ja pituus on 2 m.',
    ),
    'TYPO_DOUBLE_DOT': (
        'Tämä on testi..',
        'Tämä on testi.',
    ),
    'TYPO_UNIT_POWER': (
        'Asunnon pinta-ala on 50 m2.',
        'Asunnon pinta-ala on 50 m².',
    ),
    'TYPO_PUNCT_SPACE': (
        'Mitä kuuluu?Hyvää.',
        'Mitä kuuluu? Hyvää.',
    ),
    'TYPO_DASH_HYPHEN': (
        'Tämä on hyvä - jopa erinomainen.',
        'Tämä on hyvä – jopa erinomainen.',
    ),
    'PUNCT_COMMA_SPACE': (
        'Hän tuli,ja lähti.',
        'Hän tuli, ja lähti.',
    ),
    'WORD_SITA_MUKAA': (
        'Asia etenee sitä mukaan kun opimme.',
        'Asia etenee sitä mukaa kun opimme.',
    ),
    'WORD_SITA_HUOLIMATTA': (
        'Lähdemme sitä huolimatta ulos.',
        'Lähdemme siitä huolimatta ulos.',
    ),
    'WORD_DOUBLE_COMP': (
        'Tulos on enemmän parempi.',
        'Tulos on parempi.',
    ),
    'STYLE_PLEONASM': (
        'Osta hedelmiä, kuten esimerkiksi omenoita.',
        'Osta hedelmiä, kuten omenoita.',
    ),
    'TYPO_CLOCK_FORMAT': (
        'Juna lähtee klo 9:15.',
        'Juna lähtee klo 9.15.',
    ),
    'TYPO_DECIMAL_POINT': (
        'Paketti painaa 3.5 kg.',
        'Paketti painaa 3,5 kg.',
    ),
    'TYPO_ABBR_DOT': (
        'Osta esim omenoita.',
        'Osta esim. omenoita.',
    ),
    'TYPO_RANGE_HYPHEN': (
        'Sivut 20-30 ovat tärkeitä.',
        'Sivut 20–30 ovat tärkeitä.',
    ),
    'TYPO_DATE_FORMAT': (
        'Päivä on 2025-12-24.',
        'Päivä on 24.12.2025.',
    ),
    'TYPO_NUMBER_GROUP': (
        'Kaupungissa asuu 5603075 ihmistä.',
        'Kaupungissa asuu 5\u00a0603\u00a0075 ihmistä.',
    ),
    'ABBR_SS_VV': (
        'Katso tarkemmin ss. 10–12.',
        'Katso tarkemmin s. 10–12.',
    ),
    'PUNCT_COMMA_MUTTA_VAAN': (
        'Halusin tulla mutta juna myöhästyi.',
        'Halusin tulla, mutta juna myöhästyi.',
    ),
    'PUNCT_COMMA_SUBORD': (
        'Minä uskon että tämä toimii.',
        'Minä uskon, että tämä toimii.',
    ),
    'PUNCT_COMMA_RELATIVE': (
        'Luin kirjan jonka ostin eilen.',
        'Luin kirjan, jonka ostin eilen.',
    ),
    'PUNCT_COMMA_RINNASTUS': (
        'Aurinko paistoi kirkkaasti ja tuuli puhalsi.',
        'Aurinko paistoi kirkkaasti, ja tuuli puhalsi.',
    ),
    'PUNCT_COMMA_KUIN': (
        'Hän on nopeampi, kuin minä.',
        'Hän on nopeampi kuin minä.',
    ),
    'PUNCT_COMMA_JOHTOLAUSE': (
        '”Olen kotona” ministeri vastasi.',
        '”Olen kotona”, ministeri vastasi.',
    ),
    'PUNCT_COMMA_LAUSEENVASTIKE': (
        'Auringon noustua, lähdimme matkaan.',
        'Auringon noustua lähdimme matkaan.',
    ),
    'PUNCT_COMMA_LIST_JA': (
        'Ostin omenan, banaanin, ja appelsiinin.',
        'Ostin omenan, banaanin ja appelsiinin.',
    ),
    'PUNCT_COMMA_INDIRECT_QUESTION': (
        'En tiedä missä hän asuu.',
        'En tiedä, missä hän asuu.',
    ),
    'STYLE_ETTA_QUESTION': (
        'En tiedä, että tuleeko hän.',
        'En tiedä, tuleeko hän.',
    ),
    'TYPO_QUOTE_MARK': (
        'Hän luki "Tuntemattoman sotilaan".',
        'Hän luki ”Tuntemattoman sotilaan”.',
    ),
    'PUNCT_COMMA_TITLES': (
        'Paikalla oli toimitusjohtaja ekonomi Liisa Järvinen.',
        'Paikalla oli toimitusjohtaja, ekonomi Liisa Järvinen.',
    ),
    'PUNCT_COMMA_KUTEN': (
        'Tulos heikkeni kuten kuvasta näkyy.',
        'Tulos heikkeni, kuten kuvasta näkyy.',
    ),
    'PUNCT_COMMA_MITA_SITA': (
        'Mitä korkeammalla aurinko on sitä enemmän valoa saamme.',
        'Mitä korkeammalla aurinko on, sitä enemmän valoa saamme.',
    ),
    'TYPO_SANAPARI': (
        'Olen itseasiassa samaa mieltä.',
        'Olen itse asiassa samaa mieltä.',
    ),
    'WORD_KUN_KUIN': (
        'Lähdemme ennen kun sataa.',
        'Lähdemme ennen kuin sataa.',
    ),
    'NEG_CONNEGATIVE': (
        'Minä en tienneet asiasta.',
        'Minä en tiennyt asiasta.',
    ),
    'NEG_NUMBER': (
        'He ei tule huomenna.',
        'He eivät tule huomenna.',
    ),
    'DOUBLE_WORD': (
        'Hän meni kotiin kotiin.',
        'Hän meni kotiin.',
    ),
    'CAP_COMMON_NOUN': (
        'Kokous pidetään Maanantaina.',
        'Kokous pidetään maanantaina.',
    ),
}

# Jokainen layer=='style' opt-in -sääntö:
# rule_id -> (profiili, positiivinen esimerkki, puhdas negatiivinen esimerkki)
STYLE_MATRIX = {
    'STYLE_SENTENCE_LENGTH': (
        StyleProfile.preset('writing'),
        'Tämä on tarkoituksella hyvin pitkä ja polveileva suomenkielinen virke, '
        'jossa on selvästi yli kaksikymmentäkaksi sanaa, jotta opt-in '
        'virkeenpituussääntö varmasti laukeaa testin aikana ilman ongelmia.',
        'Tämä on lyhyt ja selkeä virke.',
    ),
    'STYLE_ACTOR': (
        StyleProfile.preset('virkakieli'),
        'Päätös tehdään huomenna.',
        'Hallitus päättää asiasta huomenna.',
    ),
    'STYLE_PERSON': (
        StyleProfile(narrator='mina'),
        'Minä aloitan työn, mutta me lopetamme sen.',
        'Minä aloitan työn, ja minä lopetan sen.',
    ),
    'STYLE_OFFICIALESE': (
        StyleProfile.preset('virkakieli'),
        'Hakija voi suorittaa maksun verkossa.',
        'Hakija voi maksaa verkossa.',
    ),
    'STYLE_REPETITION': (
        StyleProfile(detect_repetition=True),
        'Raportti kuvaa nykytilan. Raportti vertaa vaihtoehtoja. Raportti suosittaa ratkaisua.',
        'Raportti kuvaa nykytilan. Vertailu kattaa vaihtoehdot. Suositus esitetään lopussa.',
    ),
}


def _assert_invariants(text, suggestions):
    for s in suggestions:
        assert isinstance(s.rule, str) and s.rule
        assert s.severity in VALID_SEVERITIES, (s.rule, s.severity)
        assert s.category in VALID_CATEGORIES, (s.rule, s.category)
        assert 0 <= s.start < s.end <= len(text), (s.rule, s.start, s.end, len(text))
        assert isinstance(s.message, str) and s.message.strip(), s.rule
        assert isinstance(s.replacements, list), (s.rule, type(s.replacements))
        assert all(isinstance(r, str) for r in s.replacements), (s.rule, s.replacements)


def test_matrix_covers_all_registry_rules_and_style_rules():
    expected_rules = {
        r.id for r in REGISTRY if r.layer == 'rules' and r.default_on
    }
    expected_style = {
        r.id for r in REGISTRY if r.layer == 'style'
    }
    assert set(RULES_MATRIX) == expected_rules
    assert set(STYLE_MATRIX) == expected_style
    # Kaikki matriisin säännöt ovat rekisterissä.
    for rule_id in set(RULES_MATRIX) | set(STYLE_MATRIX):
        assert rule_id in BY_ID


@pytest.mark.parametrize('rule_id,pair', sorted(RULES_MATRIX.items()))
def test_rule_positive_negative_and_fix(rule_id, pair):
    pos_text, neg_text = pair

    pos_suggs = check_text(pos_text, use_spelling=False)
    _assert_invariants(pos_text, pos_suggs)
    hits = [s for s in pos_suggs if s.rule == rule_id]
    assert hits, f'{rule_id} ei lauennut tekstille: {pos_text!r}'
    assert all(s.severity == BY_ID[rule_id].severity for s in hits), (
        f'{rule_id} vakavuus ei täsmää rekisteriin: '
        f'{[s.severity for s in hits]} != {BY_ID[rule_id].severity}'
    )

    # Varmistetaan yksittäisen korjausehdotuksen toimivuus.
    single_repl_hits = [s for s in hits if len(s.replacements) == 1]
    if single_repl_hits:
        first = single_repl_hits[0]
        patched = pos_text[:first.start] + first.replacements[0] + pos_text[first.end:]
        after_suggs = check_text(patched, use_spelling=False)
        _assert_invariants(patched, after_suggs)
        after_hits = [s for s in after_suggs if s.rule == rule_id]
        if len(hits) == 1:
            assert not after_hits, (
                f'{rule_id} jäi voimaan korjauksen jälkeen: '
                f'{pos_text!r} -> {patched!r} ({after_hits})'
            )
        else:
            assert len(after_hits) < len(hits), (
                f'{rule_id} ei vähentynyt korjauksen jälkeen: '
                f'{pos_text!r} -> {patched!r}'
            )

        # Yksiosumaisille error/warning-säännöille myös apply_fixes poistaa osuman.
        if len(hits) == 1 and first.severity in ('error', 'warning'):
            fixed, applied, _ = apply_fixes(pos_text, [first])
            assert applied == 1
            assert fixed == patched

    neg_suggs = check_text(neg_text, use_spelling=False)
    _assert_invariants(neg_text, neg_suggs)
    neg_hits = [s for s in neg_suggs if s.rule == rule_id]
    assert not neg_hits, f'{rule_id} laukesi puhtaalle tekstille: {neg_text!r} -> {neg_hits}'


@pytest.mark.parametrize('rule_id,case', sorted(STYLE_MATRIX.items()))
def test_style_rule_opt_in_profiles(rule_id, case):
    profile, pos_text, neg_text = case

    # Hiljainen oletusprofiililla (standard / None).
    for default_prof in (None, StyleProfile.preset('standard')):
        default_suggs = check_text(pos_text, use_spelling=False, style_profile=default_prof)
        _assert_invariants(pos_text, default_suggs)
        assert not [s for s in default_suggs if s.rule == rule_id], (
            f'{rule_id} laukesi oletusprofiililla {default_prof!r}'
        )

    # Laukeaa opt-in-profiililla positiiviseen tekstiin.
    opt_suggs = check_text(pos_text, use_spelling=False, style_profile=profile)
    _assert_invariants(pos_text, opt_suggs)
    assert [s for s in opt_suggs if s.rule == rule_id], (
        f'{rule_id} ei lauennut profiililla {profile!r} tekstille: {pos_text!r}'
    )

    # Pysyy hiljaisena puhtaalle vastineelle samalla opt-in-profiililla.
    neg_suggs = check_text(neg_text, use_spelling=False, style_profile=profile)
    _assert_invariants(neg_text, neg_suggs)
    assert not [s for s in neg_suggs if s.rule == rule_id], (
        f'{rule_id} laukesi puhtaalle tekstille profiililla {profile!r}: {neg_text!r}'
    )


def test_style_presets_enable_expected_rules():
    long_official = (
        'Tämä päätös tehdään huomenna, ja hakija voi suorittaa maksun verkossa, '
        'jotta koko monivaiheinen käsittelyprosessi etenee mahdollisimman '
        'sujuvasti ja ilman turhia viiveitä asiakkaan näkökulmasta.'
    )
    for preset_name in ('virkakieli', 'selkokieli'):
        suggs = check_text(
            long_official,
            use_spelling=False,
            style_profile=StyleProfile.preset(preset_name),
        )
        _assert_invariants(long_official, suggs)
        found = {s.rule for s in suggs}
        assert 'STYLE_SENTENCE_LENGTH' in found, preset_name
        assert 'STYLE_ACTOR' in found, preset_name
        assert 'STYLE_OFFICIALESE' in found, preset_name
