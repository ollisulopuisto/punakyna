# -*- coding: utf-8 -*-
"""Wave 13: PUNCT_COMMA_RELATIVE 'siinä missä' guard, Kotus-2024-verified
TYPO_SANAPARI expansions (non-language idioms + language-name compounds),
and PERFECT_PASSIVE_PARTICIPLE expansion to 100+ strictly intransitive verbs."""
from pathlib import Path

import pytest

from punakyna.backend_voikko import get_voikko
from punakyna.pipeline import check_text
from punakyna.rules import _INTRANSITIVE_NUT, _passive_only_participle_verb

_KOTUS_CACHE = Path('/Users/dst/.cache/punakyna/kotus/nykysuomensanalista2024.txt')


def _hits(text, rule):
    return [s for s in check_text(text, use_spelling=False, use_gc=False)
            if s.rule == rule]


# --- 1. PUNCT_COMMA_RELATIVE: fixed contrastive idiom "siinä missä" ---

@pytest.mark.parametrize('text', [
    'Siinä missä erikoinen suhteellisuusteoria on ristiriitainen, yleinen teoria on laajempi.',
    'Siinä missä toinen väsyy, toinen jaksaa.',
    'Tämä malli on yksinkertainen siinä missä vanha oli monimutkainen.',
])
def test_siina_missa_not_flagged_as_relative_comma(text):
    assert _hits(text, 'PUNCT_COMMA_RELATIVE') == [], text


@pytest.mark.parametrize('text,expected', [
    ('Pituus pienenee siinä suunnassa johon liikekin suuntautuu.', ', johon'),
    ('Hän oli varma mitä teki.', ', mitä'),
    ('Se on paikka missä tapasimme.', ', missä'),
])
def test_other_relative_clauses_still_flagged(text, expected):
    r = _hits(text, 'PUNCT_COMMA_RELATIVE')
    assert len(r) == 1, (text, r)
    assert r[0].replacements == [expected], (text, r)
    assert r[0].severity == 'warning'


# --- 2. TYPO_SANAPARI: Kotus-2024-verified non-language pairs (+14) ---

_NEW_NON_LANG_APART = [
    ('itsekukin', 'itse kukin'),
    ('kiikunkaakun', 'kiikun kaakun'),
    ('kipinkapin', 'kipin kapin'),
    ('mullinmallin', 'mullin mallin'),
    ('nippanappa', 'nippa nappa'),
    ('tillintallin', 'tillin tallin'),
    ('paikkapaikoin', 'paikka paikoin'),
    ('vuoronperään', 'vuoron perään'),
    ('yksintein', 'yksin tein'),
    ('autuaaksitekevä', 'autuaaksi tekevä'),
    ('ihmeitätekevä', 'ihmeitä tekevä'),
    ('merkillepantava', 'merkille pantava'),
    ('sanoinkuvaamaton', 'sanoin kuvaamaton'),
    ('dragshow', 'drag show'),
]

# --- 3. TYPO_SANAPARI: Kotus-2024-verified language-name compounds (+39) ---

_NEW_LANG_APART = [
    ('suomenkieli', 'suomen kieli'),
    ('ruotsinkieli', 'ruotsin kieli'),
    ('englanninkieli', 'englannin kieli'),
    ('saksankieli', 'saksan kieli'),
    ('ranskankieli', 'ranskan kieli'),
    ('espanjankieli', 'espanjan kieli'),
    ('italiankieli', 'italian kieli'),
    ('venäjänkieli', 'venäjän kieli'),
    ('japaninkieli', 'japanin kieli'),
    ('kiinankieli', 'kiinan kieli'),
    ('koreankieli', 'korean kieli'),
    ('arabiankieli', 'arabian kieli'),
    ('hepreankieli', 'heprean kieli'),
    ('hindinkieli', 'hindin kieli'),
    ('hollanninkieli', 'hollannin kieli'),
    ('norjankieli', 'norjan kieli'),
    ('tanskankieli', 'tanskan kieli'),
    ('islanninkieli', 'islannin kieli'),
    ('puolankieli', 'puolan kieli'),
    ('tšekinkieli', 'tšekin kieli'),
    ('unkarinkieli', 'unkarin kieli'),
    ('kreikankieli', 'kreikan kieli'),
    ('latinankieli', 'latinan kieli'),
    ('turkinkieli', 'turkin kieli'),
    ('eestinkieli', 'eestin kieli'),
    ('vironkieli', 'viron kieli'),
    ('portugalinkieli', 'portugalin kieli'),
    ('saamenkieli', 'saamen kieli'),
    ('ukrainankieli', 'ukrainan kieli'),
    ('bulgariankieli', 'bulgarian kieli'),
    ('kroatiankieli', 'kroatian kieli'),
    ('serbiankieli', 'serbian kieli'),
    ('romaniankieli', 'romanian kieli'),
    ('persiankieli', 'persian kieli'),
    ('thainkieli', 'thain kieli'),
    ('vietnaminkieli', 'vietnamin kieli'),
    ('latviankieli', 'latvian kieli'),
    ('liettuankieli', 'liettuan kieli'),
    ('iirinkieli', 'iirin kieli'),
]

_ALL_NEW_APART = _NEW_NON_LANG_APART + _NEW_LANG_APART


@pytest.mark.parametrize('joined,apart', _ALL_NEW_APART)
def test_new_sanapari_apart_wrongly_accepted_by_voikko(joined, apart):
    assert get_voikko().spell(joined), joined


@pytest.mark.parametrize('joined,apart', _ALL_NEW_APART)
def test_new_sanapari_apart_flagged_and_separate_clean(joined, apart):
    h = _hits(f'Asia oli {joined} esillä.', 'TYPO_SANAPARI')
    assert len(h) == 1, (joined, h)
    assert h[0].replacements == [apart], (joined, h)
    assert _hits(f'Asia oli {apart} esillä.', 'TYPO_SANAPARI') == []


@pytest.mark.parametrize('word', [
    'suomenkielinen',
    'englanninkielinen',
    'ruotsinkielinen',
    'viittomakieli',
    'äidinkieli',
    'nurinpäin',
    'väärinpäin',
    'oikeinpäin',
    'niinpäin',
    'näinpäin',
    'kumminpäin',
    'ensisijassa',
    'ennaltaehkäisevä',
])
def test_sanapari_guards_clean(word):
    assert _hits(f'Tämä on {word} esimerkki.', 'TYPO_SANAPARI') == [], word


@pytest.mark.skipif(not _KOTUS_CACHE.exists(), reason='local Kotus 2024 cache absent')
def test_new_sanapari_apart_verified_in_kotus_2024():
    headwords = {
        line.split('\t', 1)[0].strip()
        for line in _KOTUS_CACHE.read_text(encoding='utf-8').splitlines()
        if line
    }
    for joined, apart in _ALL_NEW_APART:
        assert apart in headwords, f'missing separate form in Kotus 2024: {apart}'
        assert joined not in headwords, f'joined form exists in Kotus 2024: {joined}'


# --- 4. PERFECT_PASSIVE_PARTICIPLE (+14 strictly intransitive verbs: 90 -> 104) ---

_NEW_INTRANSITIVE = [
    ('vilustua', 'vilustuttu', 'vilustunut', 'vilustuneet'),
    ('uupua', 'uuvuttu', 'uupunut', 'uupuneet'),
    ('hengästyä', 'hengästytty', 'hengästynyt', 'hengästyneet'),
    ('ikääntyä', 'ikäännytty', 'ikääntynyt', 'ikääntyneet'),
    ('sokeutua', 'sokeuduttu', 'sokeutunut', 'sokeutuneet'),
    ('kuuroutua', 'kuurouduttu', 'kuuroutunut', 'kuuroutuneet'),
    ('halvaantua', 'halvaannuttu', 'halvaantunut', 'halvaantuneet'),
    ('lamaantua', 'lamaannuttu', 'lamaantunut', 'lamaantuneet'),
    ('kuihtua', 'kuihduttu', 'kuihtunut', 'kuihtuneet'),
    ('lakastua', 'lakastuttu', 'lakastunut', 'lakastuneet'),
    ('kovettua', 'kovetuttu', 'kovettunut', 'kovettuneet'),
    ('taantua', 'taannuttu', 'taantunut', 'taantuneet'),
    ('kehittyä', 'kehitytty', 'kehittynyt', 'kehittyneet'),
    ('vakiintua', 'vakiinnuttu', 'vakiintunut', 'vakiintuneet'),
]


def test_intransitive_nut_at_least_100():
    assert len(_INTRANSITIVE_NUT) >= 100, len(_INTRANSITIVE_NUT)


@pytest.mark.parametrize('verb,pas,sg,pl', _NEW_INTRANSITIVE)
def test_new_intransitive_verbs_voikko_verified(verb, pas, sg, pl):
    voikko = get_voikko()
    tag = f'[Xp]{verb}[X]'
    assert _passive_only_participle_verb(voikko.analyze(pas)) == verb, (verb, pas)
    assert any(
        tag in a.get('FSTOUTPUT', '')
        and a.get('PARTICIPLE') == 'past_active'
        and a.get('NUMBER') == 'singular'
        and a.get('SIJAMUOTO') == 'nimento'
        for a in voikko.analyze(sg)
    ), (verb, sg)
    assert any(
        tag in a.get('FSTOUTPUT', '')
        and a.get('PARTICIPLE') == 'past_active'
        and a.get('NUMBER') == 'plural'
        and a.get('SIJAMUOTO') == 'nimento'
        for a in voikko.analyze(pl)
    ), (verb, pl)


@pytest.mark.parametrize('verb,pas,sg,pl', _NEW_INTRANSITIVE)
def test_new_intransitive_verbs_sg_and_pl_flagged(verb, pas, sg, pl):
    h_sg = _hits(f'Minä olen {pas}.', 'PERFECT_PASSIVE_PARTICIPLE')
    assert len(h_sg) == 1, (verb, pas, h_sg)
    assert h_sg[0].replacements == [sg]

    h_pl = _hits(f'He ovat {pas}.', 'PERFECT_PASSIVE_PARTICIPLE')
    assert len(h_pl) == 1, (verb, pas, h_pl)
    assert h_pl[0].replacements == [pl]


@pytest.mark.parametrize('verb,pas,sg,pl', _NEW_INTRANSITIVE)
def test_new_intransitive_verbs_correct_and_impersonal_clean(verb, pas, sg, pl):
    assert _hits(f'Minä olen {sg}.', 'PERFECT_PASSIVE_PARTICIPLE') == []
    assert _hits(f'He ovat {pl}.', 'PERFECT_PASSIVE_PARTICIPLE') == []
    assert _hits(f'On {pas}.', 'PERFECT_PASSIVE_PARTICIPLE') == []
