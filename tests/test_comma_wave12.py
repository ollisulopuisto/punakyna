"""Roadmap #4: kieltosana-alistuskonjunktiot ja puuttuvat relatiivimuodot
(joksi, jona). Ohjepankki: pilkku-ja-alistuskonjunktiolla-esim-etta-jos-alkava-lause,
VISK §108."""
from punakyna.pipeline import check_text


def hits(t, rule):
    return [s for s in check_text(t, use_spelling=False) if s.rule == rule]


def test_missing_comma_before_negated_ettei_jottei_vaikkei():
    cases = (
        # ettei
        ('Hän sanoi ettei hän tule.', 'ettei'),
        ('Minä luulen etten ehdi ajoissa.', 'etten'),
        ('Minä huomasin ettet vastannut viestiin.', 'ettet'),
        ('Me sovimme ettemme lähde tänään.', 'ettemme'),
        ('Minä tiedän ettette pidä kiireestä.', 'ettette'),
        ('Minä pelkään etteivät liput riitä.', 'etteivät'),
        # jottei
        ('Sulje ovi jottei kissa karkaa.', 'jottei'),
        ('Lähdin ajoissa jotten myöhästy.', 'jotten'),
        ('Ota takki jottet vilustu.', 'jottet'),
        ('Olemme hiljaa jottemme häiritse.', 'jottemme'),
        ('Pitäkää kiinni jottette kaadu.', 'jottette'),
        ('Autamme heitä jotteivät he eksy.', 'jotteivät'),
        # vaikkei
        ('Me lähdemme vaikkei sada.', 'vaikkei'),
        ('Yritän silti vaikken ole varma.', 'vaikken'),
        ('Sinä osaat vaikket usko sitä.', 'vaikket'),
        ('Menemme ulos vaikkemme viivy kauan.', 'vaikkemme'),
        ('Voitte tulla vaikkette ehdi alkuun.', 'vaikkette'),
        ('He jatkavat vaikkeivät jaksa enää.', 'vaikkeivät'),
        # siksi + ettei (ei _SUBORD_SKIP)
        ('Hän jäi kotiin siksi ettei jaksanut lähteä.', 'ettei'),
    )
    for t, conj in cases:
        r = hits(t, 'PUNCT_COMMA_SUBORD')
        assert len(r) == 1, t
        assert r[0].replacements == [', ' + conj], t
        assert r[0].severity == 'warning', t


def test_missing_comma_before_negated_koskei_ellei_jollei():
    cases = (
        # koskei
        ('Jäämme kotiin koskei sää parane.', 'koskei'),
        ('Jään kotiin kosken jaksa tulla.', 'kosken'),
        ('Olen väsynyt kosken nukkunut hyvin.', 'kosken'),
        ('Mene nukkumaan kosket voi hyvin.', 'kosket'),
        ('Lähdemme nyt koskemme ehdi myöhemmin.', 'koskemme'),
        ('Olette hiljaa koskette tiedä vastausta.', 'koskette'),
        ('He jäävät koskeivät ehdi junaan.', 'koskeivät'),
        # ellei
        ('En tule ellei hän pyydä.', 'ellei'),
        ('Jään pois ellen saa vapaata.', 'ellen'),
        ('Kysy apua ellet osaa itse.', 'ellet'),
        ('Emme ehdi ellemme lähde heti.', 'ellemme'),
        ('Te myöhästytte ellette pidä kiirettä.', 'ellette'),
        ('He peruvat elleivät saa kyytiä.', 'elleivät'),
        # jollei
        ('Emme mene jollei hän tule.', 'jollei'),
        ('En lähde jollen saa lupaa.', 'jollen'),
        ('Et pääse jollet yritä kovemmin.', 'jollet'),
        ('Emme voita jollemme pelaa hyvin.', 'jollemme'),
        ('Ette opi jollette harjoittele.', 'jollette'),
        ('He häviävät jolleivät tee maalia.', 'jolleivät'),
    )
    for t, conj in cases:
        r = hits(t, 'PUNCT_COMMA_SUBORD')
        assert len(r) == 1, t
        assert r[0].replacements == [', ' + conj], t
        assert r[0].severity == 'warning', t


def test_negated_subordinate_comma_guards():
    guards = (
        # jo pilkutettu (myös siksi, ettei)
        'Hän sanoi, ettei hän tule.',
        'Hän jäi kotiin siksi, ettei jaksanut lähteä.',
        'Lähdin ajoissa, jotten myöhästy.',
        'Me lähdemme, vaikkei sada.',
        'Jäämme kotiin, koskei sää parane.',
        'En tule, ellen saa vapaata.',
        'He häviävät, jolleivät tee maalia.',
        # virkkeen alku
        'Ettei hän tule, on yllätys.',
        'Vaikkei sada, otan takin.',
        'Ellei hän soita, lähdemme.',
        'Jollen ehdi, ilmoitan sinulle.',
        # yhden sanan päälause: pilkku valinnainen (range(2, ...))
        'Juoksen jotten myöhästy.',
        'Lähdemme vaikkei sada.',
        'Siksi ettei hän tullut.',
        # ja/mutta/tai/vaan/alistuskonjunktio edellä
        'En tiennyt, mutta ettei hän tullut, oli outoa.',
        'Hän sanoi, ja ettemme unohda, kirjoitin sen ylös.',
        'Lähden, tai ellen ehdi, soitan.',
        'En jäänyt, vaan jotten myöhästyisi, juoksin.',
        'Sanoin, että vaikkei hän tulisi, aloitamme.',
        # erisnimi Ellen (iso alkukirjain)
        'Näin ystäväni Ellen eilen.',
        # kaksoismerkitykset: koski (substantiivi) ja koskea (verbi)
        'Hän ui kosken yli.',
        'Hän kuuli kosken pauhun.',
        'Suomen kosket ovat kauniita.',
        'Minä kosken siihen.',
        'Me koskemme pöytään.',
        'Te koskette maalaukseen.',
        'Hän oli kosken ylittänyt soutaja.',
        'Se on meidän koskemme.',
        'Tiedätkö miksi sinä kosket?',
    )
    for t in guards:
        assert not hits(t, 'PUNCT_COMMA_SUBORD'), t


def test_kosken_noun_does_not_suppress_following_subord_comma():
    r = hits('Hän ylitti kosken kun aurinko laski.', 'PUNCT_COMMA_SUBORD')
    assert len(r) == 1
    assert r[0].replacements == [', kun']


def test_missing_comma_before_joksi_and_jona():
    for t, rel in (
        ('Löysin ratkaisun joksi en sitä aluksi luullut.', 'joksi'),
        ('Oli päivä jona kaikki muuttui.', 'jona'),
        ('Tämä on tila joksi sitä kutsutaan.', 'joksi'),
        ('Muistan illan jona tapasimme.', 'jona'),
    ):
        r = hits(t, 'PUNCT_COMMA_RELATIVE')
        assert len(r) == 1, t
        assert r[0].replacements == [', ' + rel], t
        assert r[0].severity == 'warning', t


def test_relative_joksi_jona_guards_and_no_keta_kenen():
    guards = (
        'Löysin ratkaisun, joksi en sitä aluksi luullut.',
        'Oli päivä, jona kaikki muuttui.',
        'Joksi sitä kutsuttiin, ei selvinnyt.',
        'Jona päivänä hän saapui, satoi.',
        'Oli hetki, jolloin ja jona kaikki oli hyvin.',
        # kysymys-/indefiniittipronominit eivät kuulu relatiivipronomineihin
        'En tiedä ketä hän tapasi.',
        'Kysyin kenen kirja tämä on.',
    )
    for t in guards:
        assert not hits(t, 'PUNCT_COMMA_RELATIVE'), t
