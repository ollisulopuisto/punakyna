# -*- coding: utf-8 -*-
"""Batch 9: `_SANAPARI_JOIN` + `_SANAPARI_APART` + strictly intransitive verbs."""
import pytest

from punakyna.backend_voikko import get_voikko
from punakyna.pipeline import check_text
from punakyna.rules import _passive_only_participle_verb


def _hits(text, rule):
    return [s for s in check_text(text, use_spelling=False, use_gc=False)
            if s.rule == rule]


# --- 1. TYPO_SANAPARI: always-joined pairs (_SANAPARI_JOIN: 5 -> 17) ---

_NEW_JOIN = [
    ('etu', 'käteen', 'etukäteen'),
    ('yli', 'päätään', 'ylipäätään'),
    ('yli', 'päätänsä', 'ylipäätänsä'),
    ('ohi', 'mennen', 'ohimennen'),
    ('sivu', 'mennen', 'sivumennen'),
    ('liki', 'pitäen', 'likipitäen'),
    ('ylös', 'alaisin', 'ylösalaisin'),
    ('myötä', 'päivään', 'myötäpäivään'),
    ('etu', 'perin', 'etuperin'),
    ('pää', 'osin', 'pääosin'),
    ('pää', 'piirteittäin', 'pääpiirteittäin'),
    ('pää', 'sääntöisesti', 'pääsääntöisesti'),
]


@pytest.mark.parametrize('first,second,joined', _NEW_JOIN)
def test_new_sanapari_join_voikko_verified(first, second, joined):
    voikko = get_voikko()
    assert voikko.spell(first), first
    assert voikko.spell(second), second
    assert voikko.spell(joined), joined


@pytest.mark.parametrize('first,second,joined', _NEW_JOIN)
def test_new_sanapari_join_flagged_and_joined_clean(first, second, joined):
    h = _hits(f'Asia hoidettiin {first} {second} huolellisesti.', 'TYPO_SANAPARI')
    assert len(h) == 1, (first, second, h)
    assert h[0].replacements == [joined]
    assert _hits(f'Asia hoidettiin {joined} huolellisesti.', 'TYPO_SANAPARI') == []
    assert _hits(f'Asia hoidettiin {first}, {second} huolellisesti.', 'TYPO_SANAPARI') == []


@pytest.mark.parametrize('text', [
    'Tie kääntyy alas päin.',
    'Tie kääntyy alaspäin.',
    'Menimme eteen päin.',
    'Menimme eteenpäin.',
    'Päin vastoin se on totta.',
    'Päinvastoin se on totta.',
    'Hän asuu kadun toisella puolella.',
    'En nähnyt vielä vartaloa, vasta päätä.',
])
def test_sanapari_join_equal_variants_and_ambiguous_clean(text):
    assert _hits(text, 'TYPO_SANAPARI') == []


# --- 2. TYPO_SANAPARI: always-separate pairs (_SANAPARI_APART: 86 -> 100) ---

_NEW_APART = [
    ('kädenulottuvilla', 'käden ulottuvilla'),
    ('vuosienvarrella', 'vuosien varrella'),
    ('vuosiensaatossa', 'vuosien saatossa'),
    ('päivänpäätteeksi', 'päivän päätteeksi'),
    ('todenperään', 'toden perään'),
    ('alunalkujaan', 'alun alkujaan'),
    ('pitkänmatkaa', 'pitkän matkaa'),
    ('vähänmatkaa', 'vähän matkaa'),
    ('muutamanaikaa', 'muutaman aikaa'),
    ('ensikesänä', 'ensi kesänä'),
    ('ensitalvena', 'ensi talvena'),
    ('ensisyksynä', 'ensi syksynä'),
    ('ensikeväänä', 'ensi keväänä'),
    ('ensikuussa', 'ensi kuussa'),
]


@pytest.mark.parametrize('joined,apart', _NEW_APART)
def test_new_sanapari_apart_wrongly_accepted_by_voikko(joined, apart):
    assert get_voikko().spell(joined), joined


@pytest.mark.parametrize('joined,apart', _NEW_APART)
def test_new_sanapari_apart_flagged_and_separate_clean(joined, apart):
    h = _hits(f'Tämä näkyi {joined} selvästi.', 'TYPO_SANAPARI')
    assert len(h) == 1, (joined, h)
    assert h[0].replacements == [apart]
    assert _hits(f'Tämä näkyi {apart} selvästi.', 'TYPO_SANAPARI') == []


def test_kokoillan_compound_not_flagged():
    assert _hits('Katsoimme kokoillan elokuvan.', 'TYPO_SANAPARI') == []


# --- 3. PERFECT_PASSIVE_PARTICIPLE (+12 strictly intransitive verbs: 78 -> 90) ---

_NEW_INTRANSITIVE = [
    ('pyörtyä', 'pyörrytty', 'pyörtynyt', 'pyörtyneet'),
    ('kompastua', 'kompastuttu', 'kompastunut', 'kompastuneet'),
    ('toipua', 'toivuttu', 'toipunut', 'toipuneet'),
    ('laihtua', 'laihduttu', 'laihtunut', 'laihtuneet'),
    ('ilahtua', 'ilahduttu', 'ilahtunut', 'ilahtuneet'),
    ('ihastua', 'ihastuttu', 'ihastunut', 'ihastuneet'),
    ('hermostua', 'hermostuttu', 'hermostunut', 'hermostuneet'),
    ('punastua', 'punastuttu', 'punastunut', 'punastuneet'),
    ('pilaantua', 'pilaannuttu', 'pilaantunut', 'pilaantuneet'),
    ('mädäntyä', 'mädännytty', 'mädäntynyt', 'mädäntyneet'),
    ('tuhoutua', 'tuhouduttu', 'tuhoutunut', 'tuhoutuneet'),
    ('kotiutua', 'kotiuduttu', 'kotiutunut', 'kotiutuneet'),
]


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
