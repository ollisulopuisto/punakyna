"""NUM_NOUN_CASE (VISK §789, §773)."""
from punakyna.pipeline import check_text


def hits(t):
    return [s for s in check_text(t, use_spelling=False) if s.rule == 'NUM_NOUN_CASE']


def test_flagged():
    for t in ('Kolme lapsi leikkii pihalla.', 'Meillä on kaksi talo.',
              'Viisi kirja on pöydällä.', 'Kymmenen mies tuli.'):
        assert len(hits(t)) == 1, t


def test_correct_forms_not_flagged():
    for t in ('Kolme lasta leikkii pihalla.', 'Meillä on kaksi taloa.',
              'Viisi kirjaa on pöydällä.', 'Kymmenen miestä tuli.',
              'Kolmessa talossa asuu ihmisiä.', 'Yksi lapsi leikkii.',
              'Hän odotti kaksi tuntia.', 'Kello kaksi aamu valkeni.',
              'Kolme Viisasta tuli.', 'Kaksi, kolme päivää.',
              'Kuusi kuusi kasvoi pihalla.', 'Kaksi sataa euroa.'):
        assert not hits(t), t


def test_digit_numerals_flagged():
    # Samat säännöt kirjoitettiinpa luku sanoina tai numeroin (VISK §789).
    for t in ('Hän osti 5 kirja.', 'Meillä on 20 talo.',
              'Hän on kirjoittanut 100 kirja.'):
        assert len(hits(t)) == 1, t


def test_digit_numerals_correct_and_guarded():
    for t in ('Hän osti 5 kirjaa.', 'Meillä on 20 taloa.',
              '1 kirja katosi.',  # ykkönen + nominatiivi on oikein
              'Hän sijoittui 5. sijalle.',  # ordinaali: piste välissä
              'Paino on 5 kg.',  # lyhenne, ei taivutettava
              'Vuoden 2025 talouskasvu oli hyvä.',  # vuosiluku + appositio
              'Kello 5 herätys soi.', 'Sivu 5 on tyhjä.',
              'Numero 5 voitti.', 'Ostin 1,5 litraa maitoa.',
              'Tulos oli 0-0.', 'Hän asuu huoneessa 5.',
              'Bussilinja 5 liikenne jatkuu.', '2025 talouskasvu hidastui.',
              'Osa 2 sisältö on valmis.', 'Tulos oli 2-5 tauon jälkeen.',
              'Hän sai 5 asiakkaalta viestin.', 'Vika 123 kirjattiin.',
              'Koodi A-5 testaus jatkuu.', 'Tunniste 12 345 tarkistus jatkuu.',
              'Kuvassa 5 talo näkyy.', 'Hän osti 2–5 kirjaa.',
              'Hän osti 1 005 kirjaa.', 'Hän osti 5. kirjan.',
              'Hän osti: 5 kirja (tuotekoodi).'):
        assert not hits(t), t


def test_digit_arithmetic_operators_are_not_counted_nouns():
    for text in ('Paljonko on 5 plus 3?', 'Vastaus on 5 miinus 2.',
                 'Tulos on 5 plus −3.', 'Tulos on 5 miinus 0.',
                 'Vastaus on 5 kertaa 3.'):
        assert not hits(text), text


def test_digit_count_before_non_operator_still_requires_partitive():
    assert hits('Hän osti 5 kirja 3 eurolla.')
    assert not hits('Hän osti 5 kirjaa 3 eurolla.')
