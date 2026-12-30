"""Uudet säännöt: TYPO_UNIT_SPACE, TYPO_ABBR_NO_DOT, PUNCT_COMMA_SPACE,
WORD_SITA_MUKAA, WORD_DOUBLE_COMP sekä laajennettu TYPO_SANAPARI.
"""
from punakyna.pipeline import check_text


def hits(text, rule):
    return [s for s in check_text(text, use_spelling=False, use_gc=False)
            if s.rule == rule]


def test_unit_space():
    for text, fix in (
        ('Ostan 10kg perunoita.', '10\xa0kg'),
        ('Matka on 5km pitkä.', '5\xa0km'),
        ('Paketti painaa 2,5kg.', '2,5\xa0kg'),
        ('Pituus on 180cm.', '180\xa0cm'),
        ('Määrä on 2dl maitoa.', '2\xa0dl'),
        ('Lämpötila on 21°C.', '21\xa0°C'),
        ('Taajuus on 50Hz.', '50\xa0Hz'),
        ('Teho on 10kW.', '10\xa0kW'),
        ('Jännite on 230V.', '230\xa0V'),
        ('Korkeus on 100m.', '100\xa0m'),
    ):
        res = hits(text, 'TYPO_UNIT_SPACE')
        assert len(res) == 1 and res[0].replacements == [fix], text
    # Tiivis m2/m3 kuuluu TYPO_UNIT_POWERille: kaksi paallekkaista ehdotusta
    # samalle jaksolle jatti hyvaksy-kaikki-kierroksella ylaindeksin tekematta.
    assert not hits('Huone on 20m2.', 'TYPO_UNIT_SPACE')
    assert len(hits('Huone on 20m2.', 'TYPO_UNIT_POWER')) == 1
    for clean in (
        'Ostan 10 kg perunoita.',
        'Matka on 5 km pitkä.',
        'Koodi on A10m.',
        'Kone on v2l.',
        'Laitteen malli on 100m2x.',
        'Määrä on 50gilla.',
        'Päiväys on 2020-luku.',
        'Hinta on 10 euroa.',
    ):
        assert not hits(clean, 'TYPO_UNIT_SPACE'), clean


def test_abbr_no_dot():
    for text, fix in (
        ('Tulen klo. 12.', 'klo'),
        ('Klo. 9 alkaa kokous.', 'Klo'),
        ('Katso nro. 5 listasta.', 'nro'),
        ('Mukana 3 hlö. yhteensä.', 'hlö'),
    ):
        res = hits(text, 'TYPO_ABBR_NO_DOT')
        assert len(res) == 1 and res[0].replacements == [fix], text
    for clean in (
        'Tulen klo 12.',
        'Katso nro 5 listasta.',
        'Mukana on 3 hlö.',
        'Osoite on esim. Katu 1.',
    ):
        assert not hits(clean, 'TYPO_ABBR_NO_DOT'), clean


def test_comma_space():
    for text in (
        'Hän tuli,ja lähti.',
        'Hei,mitä kuuluu?',
        'Omenat,päärynät ja luumut.',
    ):
        res = hits(text, 'PUNCT_COMMA_SPACE')
        assert len(res) == 1 and res[0].replacements == [', '], text
    for clean in (
        'Hän tuli, ja lähti.',
        'Hinta on 1,5 euroa.',
        'Osoite https://example.com/a,b toimii.',
        'Lähetä foo@bar,baz osoitteeseen.',
        'Hän sanoi "hei, maailma".',
    ):
        assert not hits(clean, 'PUNCT_COMMA_SPACE'), clean


def test_sita_mukaa():
    for text in (
        'Ostan sitä mukaan kuin ehdin.',
        'Lista täydentyy sitä mukaan kun paikkoja avautuu.',
    ):
        res = hits(text, 'WORD_SITA_MUKAA')
        assert len(res) == 1 and res[0].replacements == ['mukaa'], text
    for clean in (
        'Ostan sitä mukaa kuin ehdin.',
        'Lista täydentyy sitä mukaa kun paikkoja avautuu.',
        'Ota sitä mukaan matkalle.',
        'Hän tuli mukaan.',
    ):
        assert not hits(clean, 'WORD_SITA_MUKAA'), clean


def test_double_comp():
    for text, fix in (
        ('Hän on enemmän parempi kuin minä.', 'parempi'),
        ('Uusi malli on enemmän isompi.', 'isompi'),
        ('Tulos oli enemmän suurempi.', 'suurempi'),
    ):
        res = hits(text, 'WORD_DOUBLE_COMP')
        assert len(res) == 1 and res[0].replacements == [fix], text
    for clean in (
        'Hän on parempi kuin minä.',
        'Tarvitsen enemmän parempia ideoita.',
        'Se on enemmän tai vähemmän valmis.',
        'Hän on enemmän huolissaan kuin eilen.',
        'Kirja on kaikkein paras.',
    ):
        assert not hits(clean, 'WORD_DOUBLE_COMP'), clean


def test_expanded_sanapari():
    for text, fix in (
        ('Yli päänsä asia on selvä.', 'Ylipäänsä'),
        ('Tottakai tulen.', 'Totta kai'),
        ('Alunperin hän asui Turussa.', 'Alun perin'),
        ('Suurinpiirtein kymmenen ihmistä.', 'Suurin piirtein'),
        ('Muunmuassa tämä on tärkeää.', 'Muun muassa'),
        ('Sensijaan menimme kotiin.', 'Sen sijaan'),
        ('Jokatapauksessa nähdään.', 'Joka tapauksessa'),
        ('Sitäpaitsi hän oli myöhässä.', 'Sitä paitsi'),
        ('Kaikenkaikkiaan hyvä päivä.', 'Kaiken kaikkiaan'),
        ('Loppujenlopuksi tämä toimii.', 'Loppujen lopuksi'),
        ('Itseasiassa.', 'Itse asiassa'),
    ):
        res = hits(text, 'TYPO_SANAPARI')
        assert len(res) == 1 and res[0].replacements == [fix], text
    for clean in (
        'Ylipäänsä asia on selvä.',
        'Totta kai tulen.',
        'Alun perin hän asui Turussa.',
        'Sen sijaan menimme kotiin.',
    ):
        assert not hits(clean, 'TYPO_SANAPARI'), clean
    assert hits('Hän on kaikenlisäksi myöhässä.', 'TYPO_SANAPARI')[0].replacements == ['kaiken lisäksi']


def test_unit_space_time():
    assert hits('Kesto on 500ms.', 'TYPO_UNIT_SPACE')[0].replacements == ['500\xa0ms']
    assert hits('Aikaa on 15min.', 'TYPO_UNIT_SPACE')[0].replacements == ['15\xa0min']


def test_space_before_punct():
    for text, fix in (
        ('Mitä sinulle kuuluu ?', '?'),
        ('Olen iloinen !', '!'),
        ('Hän sanoi : tervetuloa.', ':'),
        ('Ensimmäinen osa ; toinen osa.', ';'),
        ('Minä asun Turussa .', '.'),
    ):
        res = hits(text, 'TYPO_SPACE_BEFORE_PUNCT')
        assert len(res) == 1 and res[0].replacements == [fix], text
    for clean in (
        'Mitä sinulle kuuluu?',
        'Olen iloinen!',
        'Hän sanoi: tervetuloa.',
        'Hei :)',
        'Moi :-)',
        'Suhde on 5 : 3.',
        'palkka := palkka-vero;',
        'Asetukset ovat .env-tiedostossa.',
        'Ja sitten ...',
    ):
        assert not hits(clean, 'TYPO_SPACE_BEFORE_PUNCT'), clean


def test_punct_space():
    for text, fix in (
        ('Mitä kuuluu?Hyvää kiitos.', '? '),
        ('Hieno homma!Lähdetään.', '! '),
        ('Olen lukenut;mutta en ymmärtänyt.', '; '),
    ):
        res = hits(text, 'TYPO_PUNCT_SPACE')
        assert len(res) == 1 and res[0].replacements == [fix], text
    for clean in (
        'Mitä kuuluu? Hyvää kiitos.',
        'Hieno homma! Lähdetään.',
        'Osoite https://example.com?a=1 toimii.',
        'Teksti&nbsp;jatkuu.',
        'Mitä?!',
    ):
        assert not hits(clean, 'TYPO_PUNCT_SPACE'), clean


def test_dash_hyphen():
    for text in (
        'Tämä - kuten monet muutkin - on tärkeää.',
        'Hän tuli eilen - ja lähti heti.',
        'Hän sanoi -- kuten aina -- olevansa valmis.',
    ):
        res = hits(text, 'TYPO_DASH_HYPHEN')
        assert res and all(r.severity == 'style' and r.replacements == [' \u2013 '] for r in res), text
    for clean in (
        'Tämä – kuten monet muutkin – on tärkeää.',
        '- Ensimmäinen kohta',
        'Lasku 5 - 3 = 2.',
        'Malli Boeing 737-800.',
    ):
        assert not hits(clean, 'TYPO_DASH_HYPHEN'), clean


def test_sita_huolimatta():
    res = hits('Hän teki sen sitä huolimatta.', 'WORD_SITA_HUOLIMATTA')
    assert len(res) == 1 and res[0].replacements == ['siitä']
    res2 = hits('Hän lähti sitä riippumatta.', 'WORD_SITA_HUOLIMATTA')
    assert len(res2) == 1 and res2[0].replacements == ['siitä']
    assert not hits('Hän teki sen siitä huolimatta.', 'WORD_SITA_HUOLIMATTA')
    assert not hits('Huolimatta sateesta lähdimme.', 'WORD_SITA_HUOLIMATTA')
    assert not hits('Hän lähti siitä riippumatta.', 'WORD_SITA_HUOLIMATTA')


def test_pleonasm():
    for text in (
        'Monet eläimet, kuten esimerkiksi kissa, nukkuvat paljon.',
        'Hän myöhästyi siksi koska bussi jäi välistä.',
        'Teen sen siinä tapauksessa jos ehdin.',
        'Lähdimme siitä huolimatta vaikka satoi.',
    ):
        res = hits(text, 'STYLE_PLEONASM')
        assert len(res) == 1 and res[0].severity == 'style', text
    for clean in (
        'Monet eläimet, kuten kissa, nukkuvat paljon.',
        'Hän myöhästyi, koska bussi jäi välistä.',
        'Teen sen, jos ehdin.',
        'Lähdimme, vaikka satoi.',
    ):
        assert not hits(clean, 'STYLE_PLEONASM'), clean


def test_num_hyphen():
    for text, fix in (
        ('Hän eli 1990 luvulla Helsingissä.', '1990-luvulla'),
        ('Hän on 20 vuotias opiskelija.', '20-vuotias'),
        ('Kyse on 5 vuotiaan lapsen asiasta.', '5-vuotiaan'),
        ('Se tapahtui 80 luvun alussa.', '80-luvun'),
        ('Olen asunut täällä 2000 luvulla.', '2000-luvulla'),
        ('Yhtiö viettää 50 vuotisjuhlia.', '50-vuotisjuhlia'),
    ):
        res = hits(text, 'TYPO_NUM_HYPHEN')
        assert len(res) == 1 and res[0].replacements == [fix], text
    for clean in (
        'Hän eli 1990-luvulla Helsingissä.',
        'Hän on 20-vuotias opiskelija.',
        'Lapsi on 10 vuotta vanha.',
        'Kirjassa on 10 lukua.',
        'Katso 5 luvun ohje.',
    ):
        assert not hits(clean, 'TYPO_NUM_HYPHEN'), clean


def test_paren_space():
    assert len(hits('Sano ( esimerkki ) näin.', 'TYPO_PAREN_SPACE')) == 2
    assert hits('Sano (esimerkki ) näin.', 'TYPO_PAREN_SPACE')[0].replacements == [')']
    assert hits('Sano ( esimerkki) näin.', 'TYPO_PAREN_SPACE')[0].replacements == ['(']
    for clean in ('Sano (esimerkki) näin.', 'Tyhjä () pari.', 'Luku (1+2) on kolme.'):
        assert not hits(clean, 'TYPO_PAREN_SPACE'), clean


def test_postp_pron_case():
    for text, fix in (
        ('Hän tuli minä kanssa.', 'minun kanssani'),
        ('Lähdemme sinä kanssa.', 'sinun kanssasi'),
        ('Puhuin hän kanssa.', 'hänen kanssaan'),
        ('Me kanssa menimme.', 'Meidän kanssamme'),
        ('Hän oli minä mielestä oikeassa.', 'minun mielestäni'),
        ('He mielestä asia on selvä.', 'Heidän mielestään'),
        ('Hän asuu minä luona.', 'minun luonani'),
        ('Olen sinä puolella.', 'sinun puolellasi'),
        ('Tämä on hän takia.', 'hänen takiaan'),
        ('Tein sen sinä vuoksi.', 'sinun vuoksesi'),
        ('Tulimme he jälkeen.', 'heidän jälkeensä'),
        ('Istuimme minä edessä.', 'minun edessäni'),
        ('Hän meni me luokse.', 'meidän luoksemme'),
        ('Teimme sen hän puolesta.', 'hänen puolestaan'),
    ):
        res = hits(text, 'POSTP_PRON_CASE')
        assert len(res) == 1 and res[0].severity == 'error' and res[0].replacements == [fix], text
    for clean in (
        'Hän tuli minun kanssani.',
        'Hän oli minun mielestäni oikeassa.',
        'Heidän mielestään asia on selvä.',
        'Minä tulin mukaan.',
        'Hän mukaan lukien kaikki tulivat.',
    ):
        assert not hits(clean, 'POSTP_PRON_CASE'), clean


def test_etta_question_and_ks():
    for text in (
        'En tiedä, että tuleeko hän.',
        'Kysyin, että missä hän asuu.',
        'Ihmettelen, että miksi hän lähti.',
    ):
        res = hits(text, 'STYLE_ETTA_QUESTION')
        assert len(res) == 1 and res[0].severity == 'style', text
        fixed = text[:res[0].start] + res[0].replacements[0] + text[res[0].end:]
        assert not hits(fixed, 'STYLE_ETTA_QUESTION'), fixed
    for clean in (
        'En tiedä, tuleeko hän.',
        'Kysyin, missä hän asuu.',
        'Hän sanoi, että sataa.',
        'En tiedä, että mitä vain tapahtuu.',
    ):
        assert not hits(clean, 'STYLE_ETTA_QUESTION'), clean
    assert hits('Katu on ks kartta.', 'TYPO_ABBR_DOT')[0].replacements == ['ks.']
    assert not hits('Katu on ks. kartta.', 'TYPO_ABBR_DOT')


def test_more_intransitive_perfect_and_sanapari():
    for text, fix in (
        ('Olen päästy kotiin.', 'päässyt'),
        ('Olen pysytty kotona.', 'pysynyt'),
        ('Olen kadottu metsään.', 'kadonnut'),
        ('Olen eksytty kaupungissa.', 'eksynyt'),
        ('Olen nukahdettu sohvalle.', 'nukahtanut'),
    ):
        res = hits(text, 'PERFECT_PASSIVE_PARTICIPLE')
        assert len(res) == 1 and res[0].replacements == [fix], text
    for text, fix in (
        ('Voin tulla ensiviikolla.', 'ensi viikolla'),
        ('Tapaamme viimeviikolla.', 'viime viikolla'),
        ('Sitävastoin hän jäi kotiin.', 'Sitä vastoin'),
        ('Se on näinollen selvä.', 'näin ollen'),
        ('Hän on kertakaikkiaan upea.', 'kerta kaikkiaan'),
        ('Kokoajanhan se satoi.', 'Koko ajanhan'),
    ):
        res = hits(text, 'TYPO_SANAPARI')
        assert len(res) == 1 and res[0].replacements == [fix], text


def test_adpos_pron_part():
    for text, fix in (
        ('Hän tuli ilman minä.', 'ilman minua'),
        ('Lähdimme ilman sinä.', 'ilman sinua'),
        ('Olin ilman hän.', 'ilman häntä'),
        ('Työ jäi ilman me.', 'ilman meitä'),
        ('Pärjäämme ilman te.', 'ilman teitä'),
        ('Se onnistui ilman he.', 'ilman heitä'),
        ('Tein sen sinä varten.', 'sinua varten'),
        ('Tämä lahja on hän varten.', 'häntä varten'),
        ('He varten ostettiin kahvia.', 'Heitä varten'),
        ('Tämä oli vailla minä.', 'vailla minua'),
        ('He jäivät minä vailla.', 'minua vailla'),
    ):
        res = hits(text, 'ADPOS_PRON_PART')
        assert len(res) == 1 and res[0].severity == 'error' and res[0].replacements == [fix], text
    for clean in (
        'Hän tuli ilman minua.',
        'Tein sen sinua varten.',
        'Olin vailla häntä.',
        'Me ilman muuta tulemme.',
        'Ennen minä asuin Turussa.',
        'Minä vastaan puhelimeen.',
        'Hän lähti ilman.',
    ):
        assert not hits(clean, 'ADPOS_PRON_PART'), clean


def test_currency_order():
    for text, fix in (
        ('Hinta on €10.', '10\xa0€'),
        ('Hinta on € 10.', '10\xa0€'),
        ('Maksoi €29,90.', '29,90\xa0€'),
        ('Vuokra on €1 000 kuussa.', '1\xa0000\xa0€'),
    ):
        res = hits(text, 'TYPO_CURRENCY_ORDER')
        assert len(res) == 1 and res[0].replacements == [fix], text
    for clean in (
        'Hinta on 10 €.',
        'Maksoi 29,90 €.',
        'Hinta on €10.50.',
    ):
        assert not hits(clean, 'TYPO_CURRENCY_ORDER'), clean


def test_date_month_case_and_leading_zero():
    for text, fix in (
        ('Tapahtuma on 15. tammikuu.', '15. tammikuuta'),
        ('Hän syntyi 5. maaliskuu 1990.', '5. maaliskuuta'),
        ('Aloitamme 1. kesäkuu.', '1. kesäkuuta'),
    ):
        res = hits(text, 'TYPO_DATE_MONTH_CASE')
        assert len(res) == 1 and res[0].replacements == [fix], text
    for clean in (
        'Tapahtuma on 15. tammikuuta.',
        'Hän syntyi 5. maaliskuuta 1990.',
        '1. Tammikuu',
        'Aika on 1.2. kesäkuuta.',
    ):
        assert not hits(clean, 'TYPO_DATE_MONTH_CASE'), clean
    for text, fix in (
        ('Päiväys on 03.04.2025.', '3.4.2025'),
        ('Kokous on 05.12.2025.', '5.12.2025'),
        ('Alkaa 15.04.2025.', '15.4.2025'),
        ('Alkaa 1.02.2025.', '1.2.2025'),
    ):
        res = hits(text, 'TYPO_DATE_FORMAT')
        assert len(res) == 1 and res[0].severity == 'style' and res[0].replacements == [fix], text
    for clean in (
        'Päiväys on 3.4.2025.',
        'Kokous on 15.12.2025.',
        'Versio 01.02.03 julkaistiin.',
    ):
        assert not hits(clean, 'TYPO_DATE_FORMAT'), clean


def test_slash_space_and_ja_tai():
    for text, fix in (
        ('Nopeus on 80 km / h.', 'km/h'),
        ('Hinta on 50 € / kk.', '€/kk'),
        ('Hinta on 5 € / kg.', '€/kg'),
        ('Virtaus on 3 l / min.', 'l/min'),
    ):
        res = hits(text, 'TYPO_SLASH_SPACE')
        assert len(res) == 1 and res[0].replacements == [fix], text
    for clean in (
        'Nopeus on 80 km/h.',
        'Helsingin Sanomat / Hufvudstadsbladet',
    ):
        assert not hits(clean, 'TYPO_SLASH_SPACE'), clean
    for text, fix in (
        ('Ota kahvia ja/tai teetä.', 'tai'),
        ('Unohditko tunnuksen ja / tai salasanan?', 'tai'),
        ('Ja/tai molemmat.', 'Tai'),
    ):
        res = hits(text, 'STYLE_JA_TAI')
        assert len(res) == 1 and res[0].severity == 'style' and res[0].replacements == [fix], text
    for clean in (
        'Ota kahvia tai teetä.',
        'https://example.com/ja/tai',
    ):
        assert not hits(clean, 'STYLE_JA_TAI'), clean


def test_expanded_rules_imp_num_comp_hyphen_vrt():
    # NEG_CONNEGATIVE: monikon ja 3. persoonan kielteinen imperatiivi (VISK §118)
    for bad in ('Älkää tee sitä.', 'Älkää mene sinne.', 'Älköön tee sitä.'):
        assert len(hits(bad, 'NEG_CONNEGATIVE')) == 1, bad
    for ok in ('Älkää tehkö sitä.', 'Älkää menkö sinne.', 'Älköön tehkö sitä.',
               'Älkäämme unohtako sitä.', 'Älä tee sitä.', 'Älä mene sinne.',
               'Älkää olko huolissanne.', 'Älköön tehtäkö virheitä.'):
        assert not hits(ok, 'NEG_CONNEGATIVE'), ok
    # NUM_NOUN_CASE: monikon nominatiivi numeraalin jälkeen
    for bad in ('Kaksi talot ovat isoja.', 'Kolme lapset leikkivät.', 'Hän osti 5 kirjat.'):
        assert len(hits(bad, 'NUM_NOUN_CASE')) == 1, bad
    for ok in ('Kaksi taloa on isoja.', 'Kolme lasta leikkii.', 'Hän osti 5 kirjaa.'):
        assert not hits(ok, 'NUM_NOUN_CASE'), ok
    # WORD_DOUBLE_COMP: myös monikon nominatiivi
    assert hits('Uudet mallit ovat enemmän paremmat.', 'WORD_DOUBLE_COMP')[0].replacements == ['paremmat']
    # TYPO_NUM_HYPHEN: uudet johdokset
    for text, fix in (
        ('Kyseessä on 5 henkinen perhe.', '5-henkinen'),
        ('Talossa on 4 kerroksinen rakenne.', '4-kerroksinen'),
        ('Kirja on 3 osainen.', '3-osainen'),
        ('Matka on 100 metrinen.', '100-metrinen'),
        ('Hän osti 2 litraisen pullon.', '2-litraisen'),
    ):
        res = hits(text, 'TYPO_NUM_HYPHEN')
        assert len(res) == 1 and res[0].replacements == [fix], text
    for clean in ('Perheessä on 5 henkeä.', 'Talossa on 4 kerrosta.', 'Matka on 100 metriä.'):
        assert not hits(clean, 'TYPO_NUM_HYPHEN'), clean
    # TYPO_ABBR_DOT: vrt
    assert hits('Tämä eroaa (vrt s. 5).', 'TYPO_ABBR_DOT')[0].replacements == ['vrt.']
    assert not hits('Tämä eroaa (vrt. s. 5).', 'TYPO_ABBR_DOT')


def test_date_space_degree_unit_colon():
    for text, fix in (
        ('Kokous on 1. 2. 2025.', '1.2.2025'),
        ('Tänään 30. 12. 2026.', '30.12.2026'),
        ('Loma alkaa 24. 12.', '24.12.'),
    ):
        res = hits(text, 'TYPO_DATE_SPACE')
        assert len(res) == 1 and res[0].replacements == [fix], text
    for clean in ('Kokous on 1.2.2025.', 'Loma alkaa 24.12.', 'Katso kohdat 1. 2. ja 3.'):
        assert not hits(clean, 'TYPO_DATE_SPACE'), clean
    for text, fix in (
        ('Lämpötila on 20° C.', '20\xa0°C'),
        ('Lämpötila on 20 ° C.', '20\xa0°C'),
        ('Ulkona on 68° F.', '68\xa0°F'),
    ):
        res = hits(text, 'TYPO_DEGREE_SPACE')
        assert len(res) == 1 and res[0].replacements == [fix], text
    for clean in ('Lämpötila on 20 °C.', 'Kulma on 90°.'):
        assert not hits(clean, 'TYPO_DEGREE_SPACE'), clean
    for text, fix in (
        ('Saat 10 %n alennuksen.', '10\xa0%:n'),
        ('Hinta on 5 €lla.', '5\xa0€:lla'),
        ('Nousu on 15 %ssa.', '15\xa0%:ssa'),
    ):
        res = hits(text, 'TYPO_UNIT_CASE_COLON')
        assert len(res) == 1 and res[0].replacements == [fix], text
    for clean in ('Saat 10 %:n alennuksen.', 'Hinta on 5 €:lla.', 'Saat 10 % alennuksen.'):
        assert not hits(clean, 'TYPO_UNIT_CASE_COLON'), clean


def test_sanapari_pleonasm_and_seka_etta():
    assert hits('Hän tuli yhtaikaa kanssani.', 'TYPO_SANAPARI')[0].replacements == ['yhtä aikaa']
    assert hits('He puhuivat kaikenaikaa.', 'TYPO_SANAPARI')[0].replacements == ['kaiken aikaa']
    assert not hits('Hän tuli yhtä aikaa kanssani.', 'TYPO_SANAPARI')
    for text in (
        'Monet eläimet, kuten esim. kissa, nukkuvat.',
        'Monet maat, esim. esimerkiksi Suomi.',
        'Ostin hedelmiä muun muassa mm. omenia.',
    ):
        assert len(hits(text, 'STYLE_PLEONASM')) == 1, text
    assert hits('Sekä kissa että koira on sisällä.', 'SV_AGREEMENT')[0].replacements == ['ovat']
    assert not hits('Sekä kissa että koira ovat sisällä.', 'SV_AGREEMENT')
    assert not hits('Sekä kissa että koira on ruokittu.', 'SV_AGREEMENT')


def test_double_comp_only_in_the_nominative():
    """Muissa sijoissa "enemmän" on usein oma määränsä: "maksaa enemmän / paremmasta"."""
    for clean in (
        'Maksan enemmän paremmasta laadusta.',
        'Kuluttajat maksavat enemmän nopeammasta yhteydestä.',
        'Meidän pitää tehdä enemmän paremman maailman puolesta.',
        'Haluan enemmän parempaa kahvia.',
        'Tarvitsen enemmän parempia ideoita.',
        'Panostamme enemmän parempaan palveluun.',
        'Hän luottaa enemmän vanhempiin työntekijöihin.',
    ):
        assert not hits(clean, 'WORD_DOUBLE_COMP'), clean


def test_negative_imperative_with_its_verb_later():
    """Kieltosanan ja -ko/-kö-muodon välissä saa olla partisiippi tai verbiltä näyttävä sana."""
    for clean in (
        'Älkää väsyneinä ajako autoa.',
        'Älkää humaltuneina menkö veteen.',
        'Älkää muista välittäkö.',
        'Älkää väsyneinä tai muuten huonossa kunnossa ajako autoa.',
        'Älkää väsyneinä, sairaina tai humalassa ajako autoa.',
        'Älköön kukaan väsyneenä ajako autoa.',
    ):
        assert not hits(clean, 'NEG_CONNEGATIVE'), clean
    for bad in ('Älkää tee sitä, älkää menkö sinne.', 'Älkää tulkaa tänne.', 'Älkää tee sitä älkääkä menkö sinne.'):
        assert len(hits(bad, 'NEG_CONNEGATIVE')) == 1, bad
