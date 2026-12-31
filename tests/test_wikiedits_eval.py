"""Aitojen kirjoitusvirheiden aineisto (Wikipedia-muokkaukset) ja sen pisteytys.

Kaikki esimerkit ovat itse keksittyjä; verkkoa tai Wikipedian tekstiä ei käytetä.
"""
import json

import pytest

from eval import score_wikiedits as score
from eval import wikiedits as we
from punakyna.rules import Suggestion

KNOWN = {'pojat', 'on', 'ovat', 'juoksee', 'juoksevat', 'kissa', 'koira', 'talossa', 'talo'}
LEMMAS = {'on': {'olla'}, 'ovat': {'olla'}, 'oli': {'olla'}}
TENSES = {'on': {'present'}, 'ovat': {'present'}, 'oli': {'past'}}


class FakeLex:
    def spell(self, word):
        return word.lower() in KNOWN

    def lemmas(self, word):
        return LEMMAS.get(word.lower(), set())

    def tenses(self, word):
        return TENSES.get(word.lower(), set())


def _cats(src, tgt):
    edits = we.extract_edits(src, tgt, FakeLex())
    return None if edits is None else [e['category'] for e in edits]


def test_strip_wikitext_keeps_visible_text():
    raw = ("'''Kissa''' on [[eläin|eläimen]] ja [[koira]]n ystävä.<ref name=\"a\">Lähde. Toinen.</ref> "
           'Katso [https://example.org sivu]<!-- piilo -->&nbsp;nyt.<ref name="b" />')
    assert we.strip_wikitext(raw) == 'Kissa on eläimen ja koiran ystävä. Katso sivu nyt.'


def test_sentences_with_templates_or_markup_are_dropped():
    old = 'Pituus on {{Muunnos|5|km}} noin. Kissa istu matolla ihan hiljaa.'
    new = 'Pituus oli {{Muunnos|5|km}} noin. Kissa istuu matolla ihan hiljaa.'
    assert we.sentence_pairs(old, new) == [
        ('Kissa istu matolla ihan hiljaa.', 'Kissa istuu matolla ihan hiljaa.')]


@pytest.mark.parametrize('line', ['| nimi = Kissa', '{{Malline', '== Otsikko ==', '! Sarake', '[[Luokka:Kissat]]'])
def test_non_prose_lines_are_skipped(line):
    assert we.sentence_pairs(line + ' yksi kaksi kolme neljä', line + ' yksi kaksi kolme viisi') == []


def test_unaligned_sentences_are_skipped():
    assert we.sentence_pairs('Yksi kaksi kolme neljä viisi.', 'Yksi kaksi kolme. Neljä viisi kuusi.') == []


@pytest.mark.parametrize('src,tgt,want', [
    ('Hän sanoi että tulee.', 'Hän sanoi, että tulee.', ['comma']),
    ('Hän tuli , ja lähti.', 'Hän tuli ja lähti.', ['comma']),
    ('Se on "hyvä" asia.', 'Se on ”hyvä” asia.', ['punct', 'punct']),
    ('Hän osaa suomen kieltä kieli taito.', 'Hän osaa suomen kieltä kielitaito.', ['compound']),
    ('Etelä suomalainen talo.', 'Etelä-suomalainen talo.', ['compound']),
    ('Elinaika oli 1912-2002 kai.', 'Elinaika oli 1912–2002 kai.', ['punct']),
    ('Hän näki David´s nimen.', 'Hän näki David’s nimen.', ['punct']),
    ('Hän tuli Maanantaina kotiin.', 'Hän tuli maanantaina kotiin.', ['case']),
    ('Tämä on on hyvä.', 'Tämä on hyvä.', ['repeat']),
    ('Iso kisssa nukkuu.', 'Iso kissa nukkuu.', ['spelling']),
    ('Kaikki pojat juoksee.', 'Kaikki pojat juoksevat.', ['form']),
    ('Kaikki pojat on täällä.', 'Kaikki pojat ovat täällä.', ['form']),
])
def test_edit_categories(src, tgt, want):
    assert _cats(src, tgt) == want


@pytest.mark.parametrize('src,tgt', [
    ('Hän syntyi vuonna 1950.', 'Hän syntyi vuonna 1951.'),
    ('Iso kissa nukkuu.', 'Iso koira nukkuu.'),
    ('Iso kissa nukkuu.', 'Iso ja vanha kissa nukkuu.'),
    ('Iso kissa nukkuu.', 'Kissa nukkuu.'),
    ('Hän on kuuluisa.', 'Hän oli kuuluisa.'),
])
def test_content_changes_reject_the_pair(src, tgt):
    assert _cats(src, tgt) is None


def test_edits_reproduce_the_target():
    src, tgt = 'Hän on on sanonut että iso kisssa nukkuu.', 'Hän on sanonut, että iso kissa nukkuu.'
    edits = we.extract_edits(src, tgt, FakeLex())
    out = src
    for e in reversed(edits):
        out = out[:e['start']] + e['replacement'] + out[e['end']:]
    assert out == tgt
    assert [e['category'] for e in edits] == ['repeat', 'comma', 'spelling']


def test_adjacent_errors_that_merge_are_rejected():
    assert _cats('Iso kisssa on on täällä.', 'Iso kissa on täällä.') is None


@pytest.mark.parametrize('comment,ok', [
    ('typo', True), ('/* Historia */ kirjoitusvirhe korjattu', True), ('pilkutus', True),
    ('/* Typografia */', False), ('lisätty lähde', False), ('', False),
])
def test_comment_filter(comment, ok):
    assert we.is_language_fix({'comment': comment, 'tags': [], 'oldlen': 10, 'newlen': 11}) is ok


def test_reverted_and_large_edits_are_filtered():
    assert not we.is_language_fix({'comment': 'typo', 'tags': ['mw-reverted'], 'oldlen': 10, 'newlen': 11})
    assert not we.is_language_fix({'comment': 'typo', 'tags': [], 'oldlen': 10, 'newlen': 900})


def test_split_is_stable_and_by_page():
    assert we.split_of(123) == we.split_of(123)
    shares = [we.split_of(i) for i in range(2000)]
    assert 0.25 < shares.count('dev') / 2000 < 0.35


def _fake_api(**params):
    if params.get('list') == 'recentchanges':
        return {'query': {'recentchanges': [
            {'pageid': 7, 'title': 'Esimerkki', 'old_revid': 1, 'revid': 2, 'timestamp': '2026-12-01T00:00:00Z',
             'comment': 'typo', 'tags': [], 'oldlen': 30, 'newlen': 31}]}}
    text = {1: 'Iso kisssa nukkuu nyt matolla.', 2: 'Iso kissa nukkuu nyt matolla.'}
    return {'query': {'pages': [{'pageid': 7, 'revisions': [
        {'revid': r, 'slots': {'main': {'content': t}}} for r, t in text.items()]}]}}


def test_build_corpus_records_attribution():
    rows = we.build_corpus(_fake_api, FakeLex(), max_batches=1)
    assert len(rows) == 1
    row = rows[0]
    assert (row['title'], row['revid'], row['pageid']) == ('Esimerkki', 2, 7)
    assert row['license'] == 'CC BY-SA 4.0'
    assert row['url'] == 'https://fi.wikipedia.org/w/index.php?diff=2'
    assert row['edits'] == [{'start': 4, 'end': 10, 'replacement': 'kissa', 'category': 'spelling'}]


def test_write_refuses_git_repo(tmp_path):
    (tmp_path / '.git').mkdir()
    with pytest.raises(ValueError):
        we.write_corpus([], tmp_path / 'data', {})


def _sugg(start, end, repl, rule='R', severity='error'):
    return Suggestion(rule=rule, category='x', severity=severity, start=start, end=end,
                      message='', replacements=repl)


def _row(source='Hän sanoi että iso kisssa.', page=1):
    return {'pageid': page, 'source': source, 'target': 'Hän sanoi, että iso kissa.', 'edits': [
        {'start': 9, 'end': 9, 'replacement': ',', 'category': 'comma'},
        {'start': 19, 'end': 25, 'replacement': 'kissa', 'category': 'spelling'}]}


def test_correction_match_ignores_span_convention():
    # Säännöt korvaavat " että" -> ", että"; kulta lisää pelkän pilkun.
    r = score.score_row(_row(), [_sugg(9, 14, [', että'])], [])
    assert r['corrected'] == {0}
    assert r['detected'] == {0}


def test_wrong_fix_is_detection_only_and_unrelated_is_false_positive():
    r = score.score_row(_row(), [_sugg(19, 25, ['kisassa']), _sugg(0, 3, ['Hen'])], [])
    assert r['detected'] == {1} and r['corrected'] == set()
    assert r['n_sugg'] == 2 and r['n_sugg_hit'] == 1
    assert r['n_fix'] == 2 and r['n_fix_ok'] == 0


def test_only_first_replacement_counts():
    r = score.score_row(_row(), [_sugg(19, 25, ['kisassa', 'kissa'])], [])
    assert r['corrected'] == set()


def test_f05_weights_precision():
    assert score.f_beta(0.5, 0.5) == pytest.approx(0.5)
    assert score.f_beta(0.9, 0.1) > score.f_beta(0.1, 0.9)
    assert score.f_beta(0.0, 0.0) == 0.0


def test_aggregate_reports_metrics_and_overcorrection():
    rows = [
        score.score_row(_row(page=1), [_sugg(9, 14, [', että']), _sugg(0, 3, ['Hen'])], []),
        score.score_row(_row(page=2), [], [_sugg(0, 3, ['Hen'], rule='BAD')]),
    ]
    out = score.aggregate(rows, bootstrap=50)
    assert out['correction']['precision'] == pytest.approx(0.5)
    assert out['correction']['recall'] == pytest.approx(0.25)
    assert out['overcorrection_rate'] == pytest.approx(0.5)
    assert out['by_category']['comma'] == {'n': 2, 'detected': 1, 'corrected': 1}
    assert out['by_rule']['R'] == {'n': 2, 'hit': 1, 'corrected': 1}
    lo, hi = out['correction']['f05_ci95']
    assert 0.0 <= lo <= hi <= 1.0


def test_report_does_not_print_test_split_text(tmp_path, capsys):
    path = tmp_path / 'c.jsonl'
    path.write_text(json.dumps(dict(_row(), split='test')) + '\n', encoding='utf-8')
    with pytest.raises(SystemExit):
        score.main([str(path), '--split', 'test', '--show', '5'])
    assert 'kisssa' not in capsys.readouterr().out


def test_smoke_eval_counts_warnings_as_false_alarms():
    from eval import evaluate
    assert set(evaluate.FALSE_ALARM_SEVERITIES) == {'error', 'warning', 'style'}
