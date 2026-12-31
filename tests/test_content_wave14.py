# -*- coding: utf-8 -*-
"""Wave 14: remaining Kotus-2024 Voikko-accepted language-name compounds
in TYPO_SANAPARI (+45), conservative STYLE_PLEONASM expansions (+15),
and PERFECT_PASSIVE_PARTICIPLE expansion (+15 strictly intransitive verbs)."""
from pathlib import Path

import pytest

from punakyna.backend_voikko import get_voikko
from punakyna.pipeline import check_text
from punakyna.rules import _INTRANSITIVE_NUT, _SANAPARI_APART, _passive_only_participle_verb

_KOTUS_CACHE = Path('/Users/dst/.cache/punakyna/kotus/nykysuomensanalista2024.txt')


def _hits(text, rule):
    return [s for s in check_text(text, use_spelling=False, use_gc=False)
            if s.rule == rule]


# --- 1. TYPO_SANAPARI: remaining Kotus-2024 language-name compounds (+45) ---

_NEW_LANG_APART = [
    ('abhaasinkieli', 'abhaasin kieli'),
    ('albaniankieli', 'albanian kieli'),
    ('azerbaidžaninkieli', 'azerbaidžanin kieli'),
    ('azerinkieli', 'azerin kieli'),
    ('bosniankieli', 'bosnian kieli'),
    ('farsinkieli', 'farsin kieli'),
    ('flaaminkieli', 'flaamin kieli'),
    ('fäärinkieli', 'fäärin kieli'),
    ('gaelinkieli', 'gaelin kieli'),
    ('hantinkieli', 'hantin kieli'),
    ('jakuutinkieli', 'jakuutin kieli'),
    ('kalmukinkieli', 'kalmukin kieli'),
    ('karjalankieli', 'karjalan kieli'),
    ('koltankieli', 'koltan kieli'),
    ('kominkieli', 'komin kieli'),
    ('kveeninkieli', 'kveenin kieli'),
    ('kymrinkieli', 'kymrin kieli'),
    ('liivinkieli', 'liivin kieli'),
    ('makedoniankieli', 'makedonian kieli'),
    ('malaijinkieli', 'malaijin kieli'),
    ('mansinkieli', 'mansin kieli'),
    ('maorinkieli', 'maorin kieli'),
    ('mongolinkieli', 'mongolin kieli'),
    ('mordvankieli', 'mordvan kieli'),
    ('nenetsinkieli', 'nenetsin kieli'),
    ('osmaninkieli', 'osmanin kieli'),
    ('retoromaaninkieli', 'retoromaanin kieli'),
    ('romaninkieli', 'romanin kieli'),
    ('ruteeninkieli', 'ruteenin kieli'),
    ('slovakinkieli', 'slovakin kieli'),
    ('sloveeninkieli', 'sloveenin kieli'),
    ('somalinkieli', 'somalin kieli'),
    ('sumerinkieli', 'sumerin kieli'),
    ('swahilinkieli', 'swahilin kieli'),
    ('tamilinkieli', 'tamilin kieli'),
    ('tataarinkieli', 'tataarin kieli'),
    ('tiibetinkieli', 'tiibetin kieli'),
    ('tšetšeeninkieli', 'tšetšeenin kieli'),
    ('udmurtinkieli', 'udmurtin kieli'),
    ('uiguurinkieli', 'uiguurin kieli'),
    ('urdunkieli', 'urdun kieli'),
    ('uzbekinkieli', 'uzbekin kieli'),
    ('valkovenäjänkieli', 'valkovenäjän kieli'),
    ('vatjankieli', 'vatjan kieli'),
    ('vepsänkieli', 'vepsän kieli'),
]


def test_sanapari_apart_count_expanded():
    assert len(_SANAPARI_APART) >= 198, len(_SANAPARI_APART)


@pytest.mark.parametrize('joined,apart', _NEW_LANG_APART)
def test_new_lang_sanapari_wrongly_accepted_by_voikko(joined, apart):
    assert get_voikko().spell(joined), joined


@pytest.mark.parametrize('joined,apart', _NEW_LANG_APART)
def test_new_lang_sanapari_flagged_and_separate_clean(joined, apart):
    h = _hits(f'Asia oli {joined} esillä.', 'TYPO_SANAPARI')
    assert len(h) == 1, (joined, h)
    assert h[0].replacements == [apart], (joined, h)
    assert h[0].severity == 'warning'
    assert _hits(f'Asia oli {apart} esillä.', 'TYPO_SANAPARI') == []


@pytest.mark.parametrize('word', [
    'albaniankielinen',
    'karjalankielinen',
    'kymrinkielinen',
    'slovakinkielinen',
    'sloveeninkielinen',
    'somalinkielinen',
    'swahilinkielinen',
    'valkovenäjänkielinen',
    'vepsänkielinen',
    'äidinkieli',
    'viittomakieli',
    'kirjakieli',
    'puhekieli',
    'ennaltaehkäisevä',
    'ensisijassa',
    'nurinpäin',
    'oikeinpäin',
    'väärinpäin',
    'niinpäin',
    'näinpäin',
    'kumminpäin',
])
def test_lang_sanapari_guards_clean(word):
    assert _hits(f'Tämä on {word} esimerkki.', 'TYPO_SANAPARI') == [], word


@pytest.mark.skipif(not _KOTUS_CACHE.exists(), reason='local Kotus 2024 cache absent')
def test_new_lang_sanapari_verified_in_kotus_2024():
    headwords = {
        line.split('\t', 1)[0].strip()
        for line in _KOTUS_CACHE.read_text(encoding='utf-8').splitlines()
        if line
    }
    for joined, apart in _NEW_LANG_APART:
        assert apart in headwords, f'missing separate form in Kotus 2024: {apart}'
        assert joined not in headwords, f'joined form exists in Kotus 2024: {joined}'


# --- 2. STYLE_PLEONASM: conservative redundant expressions (+15) ---

_NEW_PLEONASMS = [
    'Hän lähti sen takia koska satoi.',
    'Tulin sen vuoksi koska pyysit.',
    'Hän vaikeni sen tähden koska pelkäsi.',
    'Monet eläimet, kuten mm. kissa, nukkuvat paljon.',
    'Monet maat, kuten muun muassa Suomi, osallistuvat.',
    'Hedelmät, esimerkiksi mm. omena, ovat terveellisiä.',
    'Kaupungit, esimerkiksi muun muassa Turku, kasvavat.',
    'Monet kielet, esimerkiksi kuten suomi, taipuvat paljon.',
    'Tämä on yhteinen yhteistyö kaikkien kesken.',
    'Osapuolet saavuttivat yhteinen yhteisymmärrys.',
    'Kaduilla käveli iäkäs vanhus hitaasti.',
    'Tämä on matkan lopullinen päätepiste.',
    'Liput on ostettava etukäteen ennakkoon.',
    'Luin kirjan sähköinen e-kirja muodossa.',
    'Kahvilassa toimii langaton wlan asiakkaille.',
]


@pytest.mark.parametrize('text', _NEW_PLEONASMS)
def test_new_pleonasms_flagged(text):
    h = _hits(text, 'STYLE_PLEONASM')
    assert len(h) == 1, (text, h)
    assert h[0].severity == 'style', (text, h)


@pytest.mark.parametrize('text', [
    'Hän lähti sen takia, että satoi.',
    'Tulin, koska pyysit.',
    'Hän vaikeni sen tähden, että pelkäsi.',
    'Monet eläimet, kuten kissa, nukkuvat paljon.',
    'Monet eläimet, mm. kissa, nukkuvat paljon.',
    'Monet maat, muun muassa Suomi, osallistuvat.',
    'Hallituksen uusi uudistus astui voimaan.',
    'Hän palasi takaisin kotiin illalla.',
    'Hänellä on oma henkilökohtainen avustaja.',
    'Tämä on täysin ilmainen lahja.',
    'Luin sähköisen kirjan illalla.',
    'Luin e-kirja -tiedoston tabletilla.',
    'Kahvilassa toimii langaton verkko asiakkaille.',
    'Kahvilassa toimii WLAN-verkko asiakkaille.',
    'Tiivistelmä on lyhyt ja selkeä.',
])
def test_pleonasm_guards_clean(text):
    assert _hits(text, 'STYLE_PLEONASM') == [], text


# --- 3. PERFECT_PASSIVE_PARTICIPLE (+15 strictly intransitive verbs: 104 -> 119) ---

_NEW_INTRANSITIVE = [
    ('perehtyä', 'perehdytty', 'perehtynyt', 'perehtyneet'),
    ('sopeutua', 'sopeuduttu', 'sopeutunut', 'sopeutuneet'),
    ('uppoutua', 'uppouduttu', 'uppoutunut', 'uppoutuneet'),
    ('kotoutua', 'kotouduttu', 'kotoutunut', 'kotoutuneet'),
    ('hämmästyä', 'hämmästytty', 'hämmästynyt', 'hämmästyneet'),
    ('järkyttyä', 'järkytytty', 'järkyttynyt', 'järkyttyneet'),
    ('pettyä', 'petytty', 'pettynyt', 'pettyneet'),
    ('raivostua', 'raivostuttu', 'raivostunut', 'raivostuneet'),
    ('ystävystyä', 'ystävystytty', 'ystävystynyt', 'ystävystyneet'),
    ('turhautua', 'turhauduttu', 'turhautunut', 'turhautuneet'),
    ('rohkaistua', 'rohkaistuttu', 'rohkaistunut', 'rohkaistuneet'),
    ('tukehtua', 'tukehduttu', 'tukehtunut', 'tukehtuneet'),
    ('syrjäytyä', 'syrjäydytty', 'syrjäytynyt', 'syrjäytyneet'),
    ('tyyntyä', 'tyynnytty', 'tyyntynyt', 'tyyntyneet'),
    ('jähmettyä', 'jähmetytty', 'jähmettynyt', 'jähmettyneet'),
]


def test_intransitive_nut_expanded_to_119():
    assert len(_INTRANSITIVE_NUT) >= 119, len(_INTRANSITIVE_NUT)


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
