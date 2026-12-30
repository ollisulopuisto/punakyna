# -*- coding: utf-8 -*-
"""Batch 6: laajennukset ja uudet varmennetut säännöt."""
import pytest

from punakyna.backend_voikko import get_voikko
from punakyna.pipeline import check_text
from punakyna.rules import _INTRANSITIVE_NUT, _passive_only_participle_verb, _slim_analyses

NEW_INTRANSITIVE_VERBS = (
    ('myöhästyä', 'myöhästytty', 'myöhästynyt', 'myöhästyneet'),
    ('onnistua', 'onnistuttu', 'onnistunut', 'onnistuneet'),
    ('keskittyä', 'keskitytty', 'keskittynyt', 'keskittyneet'),
    ('ryhtyä', 'ryhdytty', 'ryhtynyt', 'ryhtyneet'),
    ('tyytyä', 'tyydytty', 'tyytynyt', 'tyytyneet'),
    ('suostua', 'suostuttu', 'suostunut', 'suostuneet'),
    ('kieltäytyä', 'kieltäydytty', 'kieltäytynyt', 'kieltäytyneet'),
    ('unohtua', 'unohduttu', 'unohtunut', 'unohtuneet'),
    ('muuttua', 'muututtu', 'muuttunut', 'muuttuneet'),
    ('tapahtua', 'tapahduttu', 'tapahtunut', 'tapahtuneet'),
    ('sattua', 'satuttu', 'sattunut', 'sattuneet'),
    ('loppua', 'loputtu', 'loppunut', 'loppuneet'),
    ('päättyä', 'päätytty', 'päättynyt', 'päättyneet'),
    ('hukkua', 'hukuttu', 'hukkunut', 'hukkuneet'),
    ('pelästyä', 'pelästytty', 'pelästynyt', 'pelästyneet'),
    ('paleltua', 'palelluttu', 'paleltunut', 'paleltuneet'),
    ('haihtua', 'haihduttu', 'haihtunut', 'haihtuneet'),
    ('jäätyä', 'jäädytty', 'jäätynyt', 'jäätyneet'),
    ('sammua', 'sammuttu', 'sammunut', 'sammuneet'),
    ('aueta', 'auettu', 'auennut', 'auenneet'),
    ('sulkeutua', 'sulkeuduttu', 'sulkeutunut', 'sulkeutuneet'),
    ('tottua', 'totuttu', 'tottunut', 'tottuneet'),
)


def hits(text, rule):
    return [s for s in check_text(text, use_spelling=False, use_gc=False) if s.rule == rule]


# --- 1. PERFECT_PASSIVE_PARTICIPLE ---

@pytest.mark.parametrize('verb,pp,sg,pl', NEW_INTRANSITIVE_VERBS)
def test_new_intransitive_verbs_flagged_and_voikko_clean(verb, pp, sg, pl):
    v = get_voikko()
    assert verb in _INTRANSITIVE_NUT
    assert _passive_only_participle_verb(_slim_analyses(v.analyze(pp))) == verb
    assert v.spell(sg) and v.spell(pl) and v.spell(pp)

    h_sg = hits(f'Minä olen {pp}.', 'PERFECT_PASSIVE_PARTICIPLE')
    assert len(h_sg) == 1, (verb, h_sg)
    assert h_sg[0].replacements == [sg]

    h_pl = hits(f'Me olemme {pp}.', 'PERFECT_PASSIVE_PARTICIPLE')
    assert len(h_pl) == 1, (verb, h_pl)
    assert h_pl[0].replacements == [pl]

    # Persoonaton 3. persoonan passiivin perfekti ("on myöhästytty") on kieliopillinen.
    assert hits(f'Silloin on {pp}.', 'PERFECT_PASSIVE_PARTICIPLE') == []
    assert hits(f'Minä olen {sg}.', 'PERFECT_PASSIVE_PARTICIPLE') == []


# --- 2. TYPO_NUM_HYPHEN ---

@pytest.mark.parametrize('bad,good', [
    ('1 luokkainen lippu', '1-luokkainen'),
    ('5 arvoinen suoritus', '5-arvoinen'),
    ('2 laatuinen materiaali', '2-laatuinen'),
    ('3 tasoinen rakenne', '3-tasoinen'),
    ('10 pituinen kaapeli', '10-pituinen'),
    ('20 painoinen paketti', '20-painoinen'),
    ('5 kokoinen kenkä', '5-kokoinen'),
    ('100 tehoinen lamppu', '100-tehoinen'),
    ('3 nopeuksinen pyörä', '3-nopeuksinen'),
    ('2 puoleinen lomake', '2-puoleinen'),
    ('2 suuntainen liikenne', '2-suuntainen'),
    ('3 akselinen auto', '3-akselinen'),
    ('4 sylinterinen kone', '4-sylinterinen'),
    ('2 moottorinen vene', '2-moottorinen'),
    ('100 hevosvoimainen traktori', '100-hevosvoimainen'),
    ('16 gigainen muisti', '16-gigainen'),
    ('500 megainen liittymä', '500-megainen'),
    ('2 terainen levy', '2-terainen'),
    ('64 bittinen järjestelmä', '64-bittinen'),
    ('4 kaistainen tie', '4-kaistainen'),
    ('5 kanavainen ääni', '5-kanavainen'),
    ('2 taajuuksinen radio', '2-taajuuksinen'),
    ('8 merkkinen salasana', '8-merkkinen'),
    ('5 kirjaiminen sana', '5-kirjaiminen'),
    ('3 kappaleinen sarja', '3-kappaleinen'),
    ('4 jalkainen eläin', '4-jalkainen'),
    ('2 kätinen työkalu', '2-kätinen'),
    ('5 sorminen käsine', '5-sorminen'),
    ('1 silmäinen hahmo', '1-silmäinen'),
    ('3 päinen lohikäärme', '3-päinen'),
    ('2 korvainen muki', '2-korvainen'),
    ('20 kiloiselta laukulta', '20-kiloiselta'),
    ('3 sivuisestä vihosta', '3-sivuisestä'),
])
def test_num_hyphen_expanded_stems(bad, good):
    h = hits(f'Kyseessä on {bad}.', 'TYPO_NUM_HYPHEN')
    assert len(h) == 1, (bad, h)
    assert h[0].replacements == [good]
    assert hits(f'Kyseessä on {good} asia.', 'TYPO_NUM_HYPHEN') == []


def test_num_hyphen_no_false_positives_on_plain_units():
    for s in ('Tiedostossa on 64 bittiä.', 'Sana sisältää 5 kirjainta.', 'Pöydällä on 3 kappaletta.'):
        assert hits(s, 'TYPO_NUM_HYPHEN') == [], s


# --- 3. SV_NUMBER_NONOLLA (sekä–että) ---

@pytest.mark.parametrize('s,bad_verb', [
    ('Sekä kissa että koira juoksee pihalla.', 'juoksee'),
    ('Sekä pää- että ulkoministeri vastasi kysymyksiin.', 'vastasi'),
    ('Sekä pieni kissa että iso koira juoksee.', 'juoksee'),
    ('Sekä opettaja että oppilas tulee huomenna.', 'tulee'),
    ('Sekä Matti että Maija asuu Helsingissä.', 'asuu'),
])
def test_seka_etta_singular_verb_flagged(s, bad_verb):
    h = hits(s, 'SV_NUMBER_NONOLLA')
    assert len(h) == 1, (s, h)
    assert s[h[0].start:h[0].end] == bad_verb
    assert h[0].severity == 'warning'


@pytest.mark.parametrize('s', [
    'Sekä kissa että koira juoksevat pihalla.',
    'Sekä kissa että koira on pihalla.',      # SV_AGREEMENT hoitaa olla-verbin
    'Sekä maitoa että mehua kului juhlissa.', # partitiivisubjekti
    'Sekä kissaa että koiraa hoidettiin.',    # passiivi + partitiivi
    'Sekä kissa että koira ei juokse.',       # kielto
    'Hän näki sekä sen, että koira juoksi.',  # pilkulla erotettu sivulause
])
def test_seka_etta_valid_and_guarded_not_flagged(s):
    assert hits(s, 'SV_NUMBER_NONOLLA') == [], s


# --- 4. TYPO_SANAPARI ---

@pytest.mark.parametrize('bad,good', [
    ('Tapasimme ensikerran kesällä.', 'ensi kerran'),
    ('Odotin ensialkuun vastausta.', 'ensi alkuun'),
    ('Tämä kuuluu ensikädessä sinulle.', 'ensi kädessä'),
    ('Hoida asia ensitilassa.', 'ensi tilassa'),
    ('Ensivuoden budjetti hyväksyttiin.', 'Ensi vuoden'),
    ('Asia hoitui kädenkäänteessä.', 'käden käänteessä'),
    ('Ymmärrän sen jollaintapaa.', 'jollain tapaa'),
    ('Ongelma ratkeaa jollaintavoin.', 'jollain tavoin'),
    ('Tilanne helpottuu jollaintavalla.', 'jollain tavalla'),
    ('Sitä oli aikapaljon pöydällä.', 'aika paljon'),
])
def test_sanapari_batch6_flagged(bad, good):
    h = hits(bad, 'TYPO_SANAPARI')
    assert len(h) == 1, (bad, h)
    assert h[0].replacements == [good]
    assert hits(bad.replace(bad.split()[0], good) if bad.startswith('Ensi') else good, 'TYPO_SANAPARI') == []


# --- 5. TYPO_CURRENCY_ORDER (£) ---

def test_currency_order_pound():
    h = hits('Takki maksoi £50 kaupassa.', 'TYPO_CURRENCY_ORDER')
    assert len(h) == 1
    assert h[0].replacements == ['50\u00a0£']

    h2 = hits('Hinta oli £ 120,50 tänään.', 'TYPO_CURRENCY_ORDER')
    assert len(h2) == 1
    assert h2[0].replacements == ['120,50\u00a0£']

    assert hits('Takki maksoi 50 £ kaupassa.', 'TYPO_CURRENCY_ORDER') == []


# --- 6. TYPO_DEGREE_SPACE (kulma-aste) ---

def test_degree_space_angle():
    h = hits('Se on 90 ° kulma.', 'TYPO_DEGREE_SPACE')
    assert len(h) == 1
    assert h[0].replacements == ['90°']

    h2 = hits('Käänny 90 °:n verran.', 'TYPO_DEGREE_SPACE')
    assert len(h2) == 1
    assert h2[0].replacements == ['90°']

    assert hits('Se on 90° kulma.', 'TYPO_DEGREE_SPACE') == []
    # Lämpötilan °C ei saa tuplahälytystä.
    h_temp = hits('Ulkona on 20 ° C.', 'TYPO_DEGREE_SPACE')
    assert len(h_temp) == 1
    assert h_temp[0].replacements == ['20\u00a0°C']
    assert hits('Ulkona on 20 °C.', 'TYPO_DEGREE_SPACE') == []


# --- 7. STYLE_PERCENT_UNIT ---

@pytest.mark.parametrize('text,repl', [
    ('Korko nousi 2 %-yksikköä.', ['prosenttiyksikköä']),
    ('Ero on 1 %-yksikkö.', ['prosenttiyksikkö']),
    ('Kasvu oli 0,5 %-yksikön suuruinen.', ['prosenttiyksikön']),
    ('Korko nousi 2%-yksikköä.', [' prosenttiyksikköä']),
    ('Muutos oli 3 %-yks.', []),
])
def test_style_percent_unit_flagged(text, repl):
    h = hits(text, 'STYLE_PERCENT_UNIT')
    assert len(h) == 1, (text, h)
    assert h[0].severity == 'style'
    assert h[0].replacements == repl


def test_style_percent_unit_clean():
    assert hits('Korko nousi 2 prosenttiyksikköä.', 'STYLE_PERCENT_UNIT') == []
    assert hits('Kasvu oli 10 % vuodessa.', 'STYLE_PERCENT_UNIT') == []


# --- 8. TYPO_UNIT_NO_DOT ---

@pytest.mark.parametrize('text,repl', [
    ('Paketti painaa 5 kg. ja maksaa vähän.', ['5 kg']),
    ('Pituus on 12 cm. tai enemmän.', ['12 cm']),
    ('Osta 3 kpl. ruuveja kaupasta.', ['3 kpl']),
    ('Lisää 2 dl. maitoa taikinaan.', ['2 dl']),
    ('Matka on 10 km, ei 12 km. tai pidempi.', ['12 km']),
])
def test_typo_unit_no_dot_flagged(text, repl):
    h = hits(text, 'TYPO_UNIT_NO_DOT')
    assert len(h) == 1, (text, h)
    assert h[0].replacements == repl


def test_typo_unit_no_dot_clean():
    for s in (
        'Paketti painaa 5 kg.',
        'Paketti painaa 5 kg. Seuraava lause alkaa.',
        'Paketti painaa 5 kg ja maksaa vähän.',
        'Pituus on 12 cm, leveys 5 cm.',
    ):
        assert hits(s, 'TYPO_UNIT_NO_DOT') == [], s
