"""Wave 14: verified Kotus virkakieli / Selkokeskus STYLE_OFFICIALESE expansion."""
import pytest

from punakyna.backend_voikko import get_voikko
from punakyna.pipeline import check_text
from punakyna.style import StyleProfile

SUORITTAA_PAIRS = [
    ('kuljetus', 'kuljetuksen', 'kuljettaa'),
    ('purku', 'purun', 'purkaa'),
    ('säilytys', 'säilytyksen', 'säilyttää'),
    ('seulonta', 'seulonnan', 'seuloa'),
    ('haastattelu', 'haastattelun', 'haastatella'),
    ('tunnistus', 'tunnistuksen', 'tunnistaa'),
    ('varmistus', 'varmistuksen', 'varmistaa'),
    ('oikaisu', 'oikaisun', 'oikaista'),
    ('jakelu', 'jakelun', 'jakaa'),
    ('tilastointi', 'tilastoinnin', 'tilastoida'),
    ('arkistointi', 'arkistoinnin', 'arkistoida'),
    ('analysointi', 'analysoinnin', 'analysoida'),
    ('hyväksyntä', 'hyväksynnän', 'hyväksyä'),
    ('puhdistus', 'puhdistuksen', 'puhdistaa'),
    ('tallennus', 'tallennuksen', 'tallentaa'),
    ('tarkennus', 'tarkennuksen', 'tarkentaa'),
]

LIGHT_VERB_PAIRS = [
    ('tehdä', 'tekee', 'tarkastus', 'tarkastuksen', 'tarkastaa'),
    ('tehdä', 'tekee', 'tarkistus', 'tarkistuksen', 'tarkistaa'),
    ('tehdä', 'tekee', 'selvitys', 'selvityksen', 'selvittää'),
    ('tehdä', 'tekee', 'valinta', 'valinnan', 'valita'),
    ('tehdä', 'tekee', 'korjaus', 'korjauksen', 'korjata'),
    ('tehdä', 'tekee', 'arviointi', 'arvioinnin', 'arvioida'),
    ('tehdä', 'tekee', 'hankinta', 'hankinnan', 'hankkia'),
    ('tehdä', 'tekee', 'kartoitus', 'kartoituksen', 'kartoittaa'),
    ('antaa', 'antaa', 'arvio', 'arvion', 'arvioida'),
    ('antaa', 'antaa', 'lupaus', 'lupauksen', 'luvata'),
    ('antaa', 'antaa', 'kommentti', 'kommentin', 'kommentoida'),
    ('asettaa', 'asettaa', 'vaatimus', 'vaatimuksen', 'vaatia'),
    ('toteuttaa', 'toteuttaa', 'arviointi', 'arvioinnin', 'arvioida'),
    ('toteuttaa', 'toteuttaa', 'kilpailutus', 'kilpailutuksen', 'kilpailuttaa'),
]

ALL_TARGETS = sorted(
    {t for _, _, t in SUORITTAA_PAIRS} | {t for *_, t in LIGHT_VERB_PAIRS}
)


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


@pytest.mark.parametrize('nom,gen,target', SUORITTAA_PAIRS)
def test_suorittaa_nouns_and_targets_valid_voikko(nom, gen, target):
    voikko = get_voikko()
    nom_an = voikko.analyze(nom)
    gen_an = voikko.analyze(gen)
    tgt_an = voikko.analyze(target)
    assert any(
        a.get('CLASS') == 'nimisana' and a.get('SIJAMUOTO') == 'nimento' and a.get('BASEFORM') == nom
        for a in nom_an
    ), (nom, nom_an)
    assert any(
        a.get('CLASS') == 'nimisana' and a.get('SIJAMUOTO') == 'omanto' and a.get('BASEFORM') == nom
        for a in gen_an
    ), (gen, gen_an)
    assert any(
        a.get('CLASS') == 'teonsana' and a.get('BASEFORM') == target
        for a in tgt_an
    ), (target, tgt_an)


@pytest.mark.parametrize('verb_base,verb_form,nom,gen,target', LIGHT_VERB_PAIRS)
def test_light_verb_nouns_and_targets_valid_voikko(verb_base, verb_form, nom, gen, target):
    voikko = get_voikko()
    lv_an = voikko.analyze(verb_base)
    nom_an = voikko.analyze(nom)
    gen_an = voikko.analyze(gen)
    tgt_an = voikko.analyze(target)
    assert any(
        a.get('CLASS') == 'teonsana' and a.get('BASEFORM') == verb_base
        for a in lv_an
    ), (verb_base, lv_an)
    assert any(
        a.get('CLASS') == 'nimisana' and a.get('SIJAMUOTO') == 'nimento' and a.get('BASEFORM') == nom
        for a in nom_an
    ), (nom, nom_an)
    assert any(
        a.get('CLASS') == 'nimisana' and a.get('SIJAMUOTO') == 'omanto' and a.get('BASEFORM') == nom
        for a in gen_an
    ), (gen, gen_an)
    assert any(
        a.get('CLASS') == 'teonsana' and a.get('BASEFORM') == target
        for a in tgt_an
    ), (target, tgt_an)


@pytest.mark.parametrize('text', [
    # "suorittaa koulutus" = complete a training program, not "kouluttaa" (train others).
    'Opiskelija suorittaa koulutuksen.',
    'On syytä suorittaa koulutus.',
    # "tehdä sopimus" = sign/enter a contract, narrower than "sopia" (agree/fit/arrange).
    'Yritys tekee sopimuksen.',
    'On syytä tehdä sopimus.',
    # "antaa todistus" = issue a certificate, not "todistaa" (prove/testify).
    'Koulu antaa todistuksen.',
    # "asettaa ehto" != "ehdottaa" (propose).
    'Virasto asettaa ehdon.',
    # "muodostaa käsitys" != "käsittää" (comprehend/include).
    'Lukija muodostaa käsityksen.',
    # "suorittaa käännös" is ambiguous between translate and make a turn.
    'Kuljettaja suorittaa käännöksen.',
    # "suorittaa poisto" is ambiguous with accounting depreciation.
    'Yritys suorittaa poiston.',
    # "suorittaa kuvaus" is ambiguous between filming and writing a description.
    'Työryhmä suorittaa kuvauksen.',
    # "suorittaa huuhtelu" has competing verbs huuhtoa vs huuhdella.
    'Hoitaja suorittaa huuhtelun.',
    # "tehdä hakemus" alters argument structure and "hakea" also means fetch.
    'Hakija tekee hakemuksen.',
    # "suhteen" can be literal relationship.
    'Kahden ihmisen suhteen laatu ratkaisee.',
])
def test_ambiguous_or_mismatched_candidates_skipped(text):
    for profile in ('standard', 'virkakieli', 'selkokieli'):
        assert _officialese(text, profile) == [], (profile, text)


@pytest.mark.parametrize('text', [
    'Hän erosi toimesta.',
    'Johtaja eroaa toimesta.',
    'Hän luopui toimesta.',
])
def test_idiomatic_toimesta_resignation_guards(text):
    for profile in ('standard', 'virkakieli', 'selkokieli'):
        assert _officialese(text, profile) == [], (profile, text)


def test_officialese_toimesta_still_flags():
    hits = _officialese('Päätös tehtiin viraston toimesta.', 'virkakieli')
    assert len(hits) == 1
    assert hits[0].rule == 'STYLE_OFFICIALESE'
