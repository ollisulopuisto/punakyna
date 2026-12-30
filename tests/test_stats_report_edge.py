"""Reunatapaustestit: suomenkieliset virkerajat, sanaston monipuolisuus ja HTML-raportti."""
import re
import time

from punakyna.pipeline import Suggestion
from punakyna.report import render_html_report
from punakyna.stats import format_stats, text_stats


def test_finnish_abbreviations_no_false_sentence_split():
    cases = [
        'Hän näki esim. kissa ja koira.',
        'Tarvitsemme omenoita, päärynöitä jne. ja muita hedelmiä.',
        'Pöydällä oli kyniä tms. sekä paperia.',
        'Mukaan tuli hattuja yms. asusteita.',
        'Paikalla oli mm. Suomi ja Ruotsi.',
        'Tapahtumassa nähtiin kirjoja ym. materiaalia.',
        'Kyseessä on ns. hyvä ratkaisu.',
        'Muutos johtuu säästä ts. kovasta sateesta.',
        'Katso tarkemmat tiedot ks. liite A.',
        'Vertaa tulosta vrt. s. 12.',
        'Lue ohjeet huom. Tarkista myös luvut.',
        'Lainaus löytyy teoksesta s. 45.',
        'Teos julkaistiin v. 2025.',
        'Kurssi pidetään alk. 1.9. klo 9.15.',
        'Lisätietoja puh. 040 123 4567.',
        'Osoite on os. Mannerheimintie 1.',
        'Kirjan toim. Matti Meikäläinen.',
        'Tilaisuuden avasi prof. Virtanen.',
        'Esim. kissa pitää maidosta.',
    ]
    for text in cases:
        st = text_stats(text)
        assert st['sentences'] == 1, f'expected 1 sentence for {text!r}, got {st["sentences"]}'


def test_list_end_abbrev_and_single_upper_letter_split():
    assert text_stats('Ostimme omenoita jne. Sitten menimme kotiin.')['sentences'] == 2
    assert text_stats('Hän toi kyniä tms. Seuraavana päivänä alkoi koulu.')['sentences'] == 2
    assert text_stats('Kyseessä on osa S. Seuraava osa alkaa.')['sentences'] == 2


def test_dates_times_decimals_and_ordinals():
    single_sentence_cases = [
        'Kokous alkaa klo 9.15 huomenna.',
        'Tapahtuma järjestetään 3.4.2025 Helsingissä.',
        'Tapahtuma järjestetään 3.4. 2025 Helsingissä.',
        'Loma on ma 10.4. – pe 21.4.',
        'Kevät alkaa 15. tammikuuta virallisesti.',
        'Joulujuhla on 15. Tammikuuta salissa.',
        'Vuoden viimeinen päivä on 31. joulukuuta.',
        'Keskiarvo oli 5,5 ja maksimi 5.5 pistettä.',
        'Hän sai 1. sijan ja asuu 2. kerroksessa.',
    ]
    for text in single_sentence_cases:
        st = text_stats(text)
        assert st['sentences'] == 1, f'expected 1 sentence for {text!r}, got {st["sentences"]}'

    # Real sentence ends after times, full dates, and years
    assert text_stats('Hän saapui klo 9.15. Sitten kokous alkoi.')['sentences'] == 2
    assert text_stats('Päiväys on 3.4.2025. Seuraava palaveri on viikon päästä.')['sentences'] == 2
    assert text_stats('Kirja julkaistiin v. 2025. Vuonna 2026 tuli jatko-osa.')['sentences'] == 2
    assert text_stats('Hän sai 5. Oletko varma?')['sentences'] == 2

    # Decimals and dotted dates count as single tokens
    assert text_stats('Luku oli 5,5 ja toinen 5.5.')['words'] == 6
    assert text_stats('Kokous on 3.4.2025 klo 9.15.')['words'] == 5


def test_real_prose_readability_and_blank_line_breaks():
    prose = (
        'Kokous pidetään 15. tammikuuta klo 9.15 (ks. liite, s. 45). '
        'Paikalla ovat mm. prof. Virtanen ja toim. Järvinen, esim. hallituksen edustajat. '
        'Ostimme kahvia, teetä jne. ja keskustelimme budjetista v. 2025.'
    )
    st = text_stats(prose)
    assert st['sentences'] == 3
    assert st['avg_words_per_sentence'] == round(st['words'] / 3, 1)
    assert st['lix'] > 0

    assert text_stats('Otsikko\n\nEnsimmäinen virke. Toinen virke.')['sentences'] == 3
    assert text_stats('Katso esim.\n\nToinen kappale alkaa.')['sentences'] == 2


def test_lexical_diversity_and_existing_keys_preserved():
    expected_keys = {
        'chars', 'chars_no_spaces', 'words', 'unique_words', 'type_token_ratio',
        'sentences', 'paragraphs', 'avg_words_per_sentence', 'max_sentence_words',
        'avg_word_len', 'long_words_gt12', 'long_word_pct_gt12', 'lix',
        'reading_time_sec', 'total_suggestions', 'counts_by_severity', 'counts_by_rule',
    }
    text = 'Kissa kissa koira KOIRA lintu.'
    st = text_stats(text)
    assert expected_keys.issubset(st.keys())
    assert st['words'] == 5
    assert st['unique_words'] == 3
    assert st['type_token_ratio'] == 0.6
    assert st['chars'] == len(text)
    assert st['chars_no_spaces'] == len(text.replace(' ', ''))

    formatted = format_stats(st)
    assert '3 uniikkia' in formatted
    assert '60.0 %' in formatted


def test_empty_single_word_emoji_and_large_100kb_perf():
    for empty in ('', '   \n\t  '):
        st = text_stats(empty)
        assert st['words'] == 0
        assert st['unique_words'] == 0
        assert st['type_token_ratio'] == 0.0
        assert st['sentences'] == 0
        assert st['chars_no_spaces'] == 0

    single = text_stats('Hei')
    assert single['words'] == 1 and single['unique_words'] == 1
    assert single['type_token_ratio'] == 1.0 and single['sentences'] == 1

    emoji_only = text_stats('😀🎉🚀')
    assert emoji_only['words'] == 0 and emoji_only['sentences'] == 0
    assert emoji_only['chars_no_spaces'] == 3

    emoji_text = text_stats('😀 Hei maailma! 🌍')
    assert emoji_text['words'] == 2 and emoji_text['sentences'] == 1

    para = (
        'Kokous pidetään 15. tammikuuta klo 9.15 (ks. liite, s. 45). '
        'Tavoite oli 5,5 yksikköä ja esim. uudet ohjeet toim. Virtanen v. 2025.\n\n'
    )
    large = para * (100_000 // len(para) + 1)
    assert len(large) >= 100_000
    t0 = time.perf_counter()
    st_large = text_stats(large)
    elapsed = time.perf_counter() - t0
    assert elapsed < 1.0, f'100 KB text_stats took {elapsed:.3f}s'
    assert st_large['sentences'] == 2 * (100_000 // len(para) + 1)


def test_html_report_anchors_filters_print_and_stats():
    text = 'Ensimmäinen virhe ja toinen varoitus sekä tyylihuomio ja info.'
    suggs = [
        Suggestion('R_ERR', 'grammar', 'error', 0, 11, 'Virheviesti', ['Eka']),
        Suggestion('R_WARN', 'typo', 'warning', 21, 27, 'Varoitusviesti', []),
        # Overlapping lower-severity suggestion on R_ERR span: must NOT get dangling anchor
        Suggestion('R_LOW', 'style', 'info', 2, 9, 'Päällekkäinen', []),
        Suggestion('R_STYLE', 'style', 'style', 42, 53, 'Tyyliviesti', []),
    ]
    out = render_html_report(text, suggs, title='Raportti')

    # Jump links point only to marks that exist
    mark_ids = set(re.findall(r'<mark id="(pk-issue-\d+)"', out))
    jump_targets = set(re.findall(r'href="#(pk-issue-\d+)"', out))
    assert mark_ids == {'pk-issue-1', 'pk-issue-2', 'pk-issue-4'}
    assert jump_targets == mark_ids
    assert 'pk-issue-3' not in mark_ids
    assert 'pk-issue-3' not in jump_targets

    # CSS :target pulse/outline and @media print
    assert 'mark:target' in out
    assert 'pk-pulse' in out
    assert '@media print' in out

    # Offline severity filter chips with exact counts
    assert 'Kaikki (4)' in out
    assert 'Virhe (1)' in out
    assert 'Varoitus (1)' in out
    assert 'Tyyli (1)' in out
    assert 'Info (1)' in out
    assert 'filter-btn' in out
    assert 'is-dim' in out

    # Lexical diversity in stats bar
    assert 'uniikkia' in out
    assert 'Sanasto:' in out

    # Zero external script/stylesheet/font references
    assert not re.search(r'<script[^>]+src=', out, re.I)
    assert not re.search(r'<link[^>]+href=', out, re.I)
    assert '@import' not in out


def test_html_report_full_xss_escaping():
    evil = '<img src=x onerror=alert(1)>'
    text = f'Alku {evil} loppu'
    suggs = [
        Suggestion(
            rule='R"><svg onload=alert(1)>',
            category='cat',
            severity='err" onclick="alert(1)',
            start=5,
            end=5 + len(evil),
            message='<script>alert(2)</script>',
            replacements=['<b>fix</b>'],
        ),
    ]
    out = render_html_report(text, suggs, title='"><script>alert(3)</script>')
    assert '<img src=x' not in out
    assert '<svg onload=' not in out
    assert 'onclick="alert(1)"' not in out
    assert '<script>alert(' not in out
    assert '&lt;img src=x onerror=alert(1)&gt;' in out
    assert '&lt;script&gt;alert(2)&lt;/script&gt;' in out
    assert '&lt;script&gt;alert(3)&lt;/script&gt;' in out
    assert '&lt;b&gt;fix&lt;/b&gt;' in out
