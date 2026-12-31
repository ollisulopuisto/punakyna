# -*- coding: utf-8 -*-
"""Batch 7: TYPO_DOUBLE_DOT, TYPO_UNIT_POWER, _DEC_UNITS ja STYLE_OFFICIALESE."""
import pytest

from punakyna.backend_voikko import get_voikko
from punakyna.pipeline import apply_fixes, check_text
from punakyna.registry import BY_ID, REGISTRY
from punakyna.style import StyleProfile


def hits(text, rule, style_profile=None):
    return [
        s for s in check_text(
            text, use_spelling=False, use_gc=False, style_profile=style_profile
        )
        if s.rule == rule
    ]


# --- 1. TYPO_DOUBLE_DOT ---

@pytest.mark.parametrize('text,bad_span,expected_fixed', [
    ('Tämä on testi..', '..', 'Tämä on testi.'),
    ('Osta esim.. omenoita.', '..', 'Osta esim. omenoita.'),
    ('Sitten hän lähti.. Ja palasi.', '..', 'Sitten hän lähti. Ja palasi.'),
    ('Katso (esim..)', '..', 'Katso (esim.)'),
    ('Vuonna 2020..', '..', 'Vuonna 2020.'),
    ('Hän sanoi ”hyvä”..', '..', 'Hän sanoi ”hyvä”.'),
    ('Odota hetki.. sitten jatka.', '..', 'Odota hetki. sitten jatka.'),
])
def test_typo_double_dot_flagged(text, bad_span, expected_fixed):
    res = hits(text, 'TYPO_DOUBLE_DOT')
    assert len(res) == 1, (text, res)
    s = res[0]
    assert s.severity == 'warning'
    assert text[s.start:s.end] == bad_span
    assert s.replacements == ['.']
    assert 'piste' in s.message.lower()
    assert '…' in s.message or 'kolme' in s.message.lower()
    fixed, applied, _ = apply_fixes(text, res)
    assert applied == 1
    assert fixed == expected_fixed
    assert hits(fixed, 'TYPO_DOUBLE_DOT') == []


@pytest.mark.parametrize('text', [
    'Tämä on testi.',
    'Odota hetki...',
    'Odota hetki....',
    'Odota hetki.....',
    'Polku on ../README.md.',
    'Polku on ./script.sh.',
    'Katso hakemisto foo/../bar.',
    'Polku on src\\..\\lib.',
    'Alue on 1..5 päivää.',
    'Väli on a..b välillä.',
    'Tunnisteet foo..bar eivät ole pisteitä.',
    'Katso https://example.com/a..b ja https://example.com/foo..',
    'Ota yhteyttä user@example.com..',
    'Nimi: ..',
    'Allekirjoitus: __..',
    'Taulukko [..] ja [0..] ja {..}.',
    'Merkintä (..) ei ole virhe.',
    'Piste. Piste.',
])
def test_typo_double_dot_guards(text):
    assert hits(text, 'TYPO_DOUBLE_DOT') == [], text


# --- 2. TYPO_UNIT_POWER ---

@pytest.mark.parametrize('text,fixed_text', [
    ('Asunnon pinta-ala on 50 m2.', 'Asunnon pinta-ala on 50\u00a0m².'),
    ('Tilavuus on 120 m3.', 'Tilavuus on 120\u00a0m³.'),
    ('Alue on 2,5 km2.', 'Alue on 2,5\u00a0km².'),
    ('Alue on 2,5 km3.', 'Alue on 2,5\u00a0km³.'),
    ('Pinta-ala on 10 cm2.', 'Pinta-ala on 10\u00a0cm².'),
    ('Tilavuus on 10 cm3.', 'Tilavuus on 10\u00a0cm³.'),
    ('Ala on 100 mm2.', 'Ala on 100\u00a0mm².'),
    ('Tilavuus on 100 mm3.', 'Tilavuus on 100\u00a0mm³.'),
    ('Ala on 4 dm2.', 'Ala on 4\u00a0dm².'),
    ('Tilavuus on 4 dm3.', 'Tilavuus on 4\u00a0dm³.'),
    ('Huone on 50\u00a0m2.', 'Huone on 50\u00a0m².'),
    ('Huone on 50cm2.', 'Huone on 50\u00a0cm².'),
    ('Nopeus on 5 m2/s.', 'Nopeus on 5\u00a0m²/s.'),
])
def test_typo_unit_power_flagged(text, fixed_text):
    res = hits(text, 'TYPO_UNIT_POWER')
    assert len(res) == 1, (text, res)
    s = res[0]
    assert s.severity == 'style'
    assert s.category == 'style'
    assert len(s.replacements) == 1
    patched = text[:s.start] + s.replacements[0] + text[s.end:]
    assert patched == fixed_text
    assert hits(patched, 'TYPO_UNIT_POWER') == []


def test_typo_unit_power_tight_m2_converges_in_one_pass():
    # Tiivis m2/m3 sai ennen kaksi paallekkaista ehdotusta samalle jaksolle:
    # TYPO_UNIT_SPACE (warning) voitti hyvaksy-kaikki-jarjestyksen ja jatti "50 m2".
    text = 'Huone on 50m2.'
    suggs = check_text(text, use_spelling=False, use_gc=False)
    power = [s for s in suggs if s.rule == 'TYPO_UNIT_POWER']
    assert len(power) == 1, suggs
    assert not [s for s in suggs if s.rule == 'TYPO_UNIT_SPACE'], suggs
    fixed, applied, _ = apply_fixes(text, suggs, severities=('error', 'warning', 'style'))
    assert applied >= 1
    assert fixed == 'Huone on 50\u00a0m².'


def test_typo_unit_power_tight_units_accept_all_once():
    text = 'Ajoimme 50m2 asunnossa ja 3m3 kuutiota.'
    suggs = check_text(text, use_spelling=False, use_gc=False)
    assert not [s for s in suggs if s.rule == 'TYPO_UNIT_SPACE'], suggs
    fixed, _, _ = apply_fixes(text, suggs, severities=('error', 'warning', 'style'))
    assert fixed == 'Ajoimme 50\u00a0m² asunnossa ja 3\u00a0m³ kuutiota.'


@pytest.mark.parametrize('text', [
    'Asunnon pinta-ala on 50 m².',
    'Tilavuus on 120 m³.',
    'Ajoin autolla BMW M3.',
    'Uusi siru on Apple M2.',
    'Malli on 2 M2.',
    'Muuttuja on 50 m2_var.',
    'Kuvassa on foo_m2.png.',
    'Osoite http://example.com/50m2 toimii.',
    'Tunnus on A50m2.',
    'Sana on m2 ilman numeroa.',
    'Arvo on 50 m2a.',
    'Koodi on 50 m20.',
])
def test_typo_unit_power_guards(text):
    assert hits(text, 'TYPO_UNIT_POWER') == [], text


# --- 3. TYPO_DECIMAL_POINT (_DEC_UNITS laajennus: $, £, °F) ---

@pytest.mark.parametrize('text,bad,fix', [
    ('Hinta on 10.50 $ kaupassa.', '10.50', '10,50'),
    ('Takki maksaa 12.95 £.', '12.95', '12,95'),
    ('Lämpötila on 98.6 °F.', '98.6', '98,6'),
    ('Hinta on 10.50\u00a0$.', '10.50', '10,50'),
    ('Lämpötila on 68.5°F.', '68.5', '68,5'),
])
def test_decimal_point_currency_and_fahrenheit(text, bad, fix):
    res = hits(text, 'TYPO_DECIMAL_POINT')
    assert len(res) == 1, (text, res)
    assert text[res[0].start:res[0].end] == bad
    assert res[0].replacements == [fix]


@pytest.mark.parametrize('text', [
    'Ohjelman versio 2.5 julkaistiin.',
    'Kokous pidetään 31.8.',
    'Hinta on 10,50 $.',
    'Takki maksaa 12,95 £.',
    'Lämpötila on 98,6 °F.',
])
def test_decimal_point_guards(text):
    assert hits(text, 'TYPO_DECIMAL_POINT') == [], text


# --- 4. STYLE_OFFICIALESE light-verb laajennukset ---

OFFICIALESE_PAIRS = (
    ('tehdä', 'havainto', 'havainnon', 'havaita'),
    ('tehdä', 'arvio', 'arvion', 'arvioida'),
    ('tehdä', 'muutos', 'muutoksen', 'muuttaa'),
    ('tehdä', 'ehdotus', 'ehdotuksen', 'ehdottaa'),
    ('tehdä', 'päätelmä', 'päätelmän', 'päätellä'),
    ('antaa', 'määräys', 'määräyksen', 'määrätä'),
    ('antaa', 'lupa', 'luvan', 'sallia'),
    ('antaa', 'lausunto', 'lausunnon', 'lausua'),
    ('asettaa', 'tavoite', 'tavoitteen', 'tavoitella'),
    ('toteuttaa', 'muutos', 'muutoksen', 'muuttaa'),
    ('toteuttaa', 'uudistus', 'uudistuksen', 'uudistaa'),
    ('toteuttaa', 'kysely', 'kyselyn', 'kysyä'),
    ('toteuttaa', 'selvitys', 'selvityksen', 'selvittää'),
)


@pytest.mark.parametrize('verb,nom,gen,target', OFFICIALESE_PAIRS)
def test_officialese_light_verbs(verb, nom, gen, target):
    v = get_voikko()
    assert v.spell(target), target
    prof = StyleProfile.preset('virkakieli')
    for noun in (nom, gen):
        text = f'Virasto aikoo {verb} {noun} asiasta.'
        # Oletuksena pois päältä.
        assert hits(text, 'STYLE_OFFICIALESE') == [], text
        res = hits(text, 'STYLE_OFFICIALESE', style_profile=prof)
        assert len(res) == 1, (text, res)
        assert target in res[0].message, res[0].message
        assert res[0].severity == 'style'
    clean = f'Virasto aikoo {target} asian.'
    assert hits(clean, 'STYLE_OFFICIALESE', style_profile=prof) == [], clean


# --- 5. Rekisteri ---

def test_registry_batch7_counts_and_sources():
    assert len(REGISTRY) == 78
    assert sum(1 for r in REGISTRY if r.source_status == 'verified') == 74
    assert sum(1 for r in REGISTRY if r.source_status == 'chapter') == 0
    assert sum(1 for r in REGISTRY if r.source_status == 'engine') == 4

    dd = BY_ID['TYPO_DOUBLE_DOT']
    assert dd.layer == 'rules'
    assert dd.severity == 'warning'
    assert dd.default_on is True
    assert dd.source_status == 'verified'
    assert 'https://kielitoimistonohjepankki.fi/ohje/kolme-pistetta/' in dd.sources

    up = BY_ID['TYPO_UNIT_POWER']
    assert up.layer == 'rules'
    assert up.severity == 'style'
    assert up.default_on is True
    assert up.source_status == 'verified'
    assert 'https://kielitoimistonohjepankki.fi/ohje/lyhenteet-pisteettomat/' in up.sources


# --- 4. TYPO_DOUBLE_DOT: etuliiketarkistus skaalautuu lineaarisesti ---

def test_typo_double_dot_prefix_scan_is_linear():
    import time

    from punakyna.rules import _check_fulltext_typo

    def best(n, repeat=3):
        best_t, out = None, None
        for _ in range(repeat):
            text = 'Sana .. ' * n
            t0 = time.perf_counter()
            out = _check_fulltext_typo(text, 0, False)
            dt = time.perf_counter() - t0
            if best_t is None or dt < best_t:
                best_t = dt
        return best_t, out

    # Jokainen ".." laukaisi ennen _RE_BLANK_BEFORE.search(text[:m.start()]),
    # eli koko etuliitteen viipaloinnin: O(n^2), 8000 osumalla ~0,6 s.
    best(100)  # lammittely
    t_small, _ = best(1000)
    t_large, out = best(8000)

    assert len([s for s in out if s.rule == 'TYPO_DOUBLE_DOT']) == 8000
    assert t_large < 0.20, f'{t_large * 1000:.1f} ms / 8000 osumaa'
    # 8x syote ei saa maksaa 64x aikaa (neliollinen kasvu)
    assert t_large < 40 * t_small + 0.05, f'{t_small * 1000:.1f} ms -> {t_large * 1000:.1f} ms'

