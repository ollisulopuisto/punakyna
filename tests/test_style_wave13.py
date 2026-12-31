"""Wave 13: verified Kotus virkakieli / Selkokeskus STYLE_OFFICIALESE pairs."""
import pytest

from punakyna.backend_voikko import get_voikko
from punakyna.pipeline import check_text
from punakyna.style import StyleProfile

SUORITTAA_PAIRS = [
    ('tarkastelu', 'tarkastelun', 'tarkastella'),
    ('käsittely', 'käsittelyn', 'käsitellä'),
    ('siivous', 'siivouksen', 'siivota'),
    ('toteutus', 'toteutuksen', 'toteuttaa'),
    ('tiedotus', 'tiedotuksen', 'tiedottaa'),
    ('lajittelu', 'lajittelun', 'lajitella'),
    ('kilpailutus', 'kilpailutuksen', 'kilpailuttaa'),
    ('rekisteröinti', 'rekisteröinnin', 'rekisteröidä'),
    ('peruutus', 'peruutuksen', 'perua'),
    ('testaus', 'testauksen', 'testata'),
    ('valmistelu', 'valmistelun', 'valmistella'),
]

LIGHT_VERB_PAIRS = [
    ('tehdä', 'tekee', 'ilmoitus', 'ilmoituksen', 'ilmoittaa'),
    ('tehdä', 'tekee', 'varaus', 'varauksen', 'varata'),
    ('tehdä', 'tekee', 'tilaus', 'tilauksen', 'tilata'),
    ('tehdä', 'tekee', 'valitus', 'valituksen', 'valittaa'),
    ('tehdä', 'tekee', 'vertailu', 'vertailun', 'vertailla'),
    ('antaa', 'antaa', 'ohje', 'ohjeen', 'ohjeistaa'),
    ('antaa', 'antaa', 'varoitus', 'varoituksen', 'varoittaa'),
    ('antaa', 'antaa', 'kehotus', 'kehotuksen', 'kehottaa'),
    ('antaa', 'antaa', 'selitys', 'selityksen', 'selittää'),
    ('asettaa', 'asettaa', 'rajoitus', 'rajoituksen', 'rajoittaa'),
    ('asettaa', 'asettaa', 'kielto', 'kiellon', 'kieltää'),
]

ALL_TARGETS = sorted({t for _, _, t in SUORITTAA_PAIRS} | {t for *_, t in LIGHT_VERB_PAIRS})


def _officialese(text, profile):
    return [
        s for s in check_text(
            text,
            use_spelling=False,
            use_gc=False,
            style_profile=StyleProfile.preset(profile),
        )
        if s.rule == 'STYLE_OFFICIALESE'
    ]


@pytest.mark.parametrize('nom,gen,target', SUORITTAA_PAIRS)
def test_suorittaa_pairs(nom, gen, target):
    for text in (f'Virasto suorittaa {gen}.', f'On syytä suorittaa {nom}.'):
        assert _officialese(text, 'standard') == [], text
        for profile in ('virkakieli', 'selkokieli'):
            hits = _officialese(text, profile)
            assert len(hits) == 1, (profile, text, hits)
            assert hits[0].severity == 'style'
            assert hits[0].replacements == []
            assert f'"{target}"' in hits[0].message


@pytest.mark.parametrize('verb_base,verb_form,nom,gen,target', LIGHT_VERB_PAIRS)
def test_light_verb_pairs(verb_base, verb_form, nom, gen, target):
    for text in (f'Virasto {verb_form} {gen}.', f'On syytä {verb_base} {nom}.'):
        assert _officialese(text, 'standard') == [], text
        for profile in ('virkakieli', 'selkokieli'):
            hits = _officialese(text, profile)
            assert len(hits) == 1, (profile, text, hits)
            assert hits[0].severity == 'style'
            assert hits[0].replacements == []
            assert f'"{target}"' in hits[0].message


@pytest.mark.parametrize('target', ALL_TARGETS)
def test_direct_verb_stays_clean(target):
    text = f'On syytä {target}.'
    for profile in ('standard', 'virkakieli', 'selkokieli'):
        assert _officialese(text, profile) == [], (profile, text)


@pytest.mark.parametrize('target', ALL_TARGETS)
def test_target_verb_is_valid_voikko_teonsana(target):
    voikko = get_voikko()
    analyses = voikko.analyze(target)
    assert any(
        a.get('CLASS') == 'teonsana' and a.get('BASEFORM') == target
        for a in analyses
    ), (target, analyses)


def test_semantic_mismatch_skipped():
    # "antaa todistus" (issue a certificate) != "todistaa" (prove/testify).
    for text in ('Koulu antaa todistuksen.', 'Koulun on syytä antaa todistus.'):
        for profile in ('standard', 'virkakieli', 'selkokieli'):
            assert _officialese(text, profile) == [], (profile, text)
