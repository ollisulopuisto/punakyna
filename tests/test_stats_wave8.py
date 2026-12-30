"""Wave 8 tests: long-sentence readability metrics and wiki_sweep CLI/JSON."""
import importlib.util
import json
from pathlib import Path

import pytest

from punakyna.stats import format_stats, text_stats

_WIKI_SWEEP_PATH = Path(__file__).resolve().parent.parent / 'scripts' / 'wiki_sweep.py'


def _load_wiki_sweep():
    spec = importlib.util.spec_from_file_location('wiki_sweep', _WIKI_SWEEP_PATH)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _sentence_of_words(n, word='sana', punct='.'):
    return ' '.join([word] * n) + punct


def test_long_sentence_stats_empty_and_no_words():
    for empty in ('', '   \n\t  ', '😀🎉🚀'):
        st = text_stats(empty)
        assert st['sentences'] == 0
        assert st['long_sentences_gt15'] == 0
        assert st['long_sentences_gt22'] == 0
        assert st['long_sentence_pct_gt15'] == 0.0


def test_long_sentence_stats_exact_thresholds():
    # Strict '>' boundaries: 15 -> no, 16 -> gt15, 22 -> gt15, 23 -> gt15 & gt22.
    s15 = _sentence_of_words(15)
    s16 = _sentence_of_words(16)
    s22 = _sentence_of_words(22)
    s23 = _sentence_of_words(23)

    assert text_stats(s15)['long_sentences_gt15'] == 0
    assert text_stats(s15)['long_sentences_gt22'] == 0
    assert text_stats(s15)['long_sentence_pct_gt15'] == 0.0

    assert text_stats(s16)['long_sentences_gt15'] == 1
    assert text_stats(s16)['long_sentences_gt22'] == 0
    assert text_stats(s16)['long_sentence_pct_gt15'] == 100.0

    assert text_stats(s22)['long_sentences_gt15'] == 1
    assert text_stats(s22)['long_sentences_gt22'] == 0

    assert text_stats(s23)['long_sentences_gt15'] == 1
    assert text_stats(s23)['long_sentences_gt22'] == 1

    # Combined document (last sentence without trailing punctuation to test EOF flush)
    doc = ' '.join([s15, s16, s22, _sentence_of_words(23, punct='')])
    st = text_stats(doc)
    assert st['sentences'] == 4
    assert st['long_sentences_gt15'] == 3
    assert st['long_sentences_gt22'] == 1
    assert st['long_sentence_pct_gt15'] == 75.0

    # Percentage rounding: 1 / 3 -> 33.3
    third = ' '.join([_sentence_of_words(5), _sentence_of_words(6), _sentence_of_words(16)])
    st_third = text_stats(third)
    assert st_third['sentences'] == 3
    assert st_third['long_sentences_gt15'] == 1
    assert st_third['long_sentences_gt22'] == 0
    assert st_third['long_sentence_pct_gt15'] == 33.3


def test_long_sentence_keys_and_format_stats():
    existing_keys = {
        'chars', 'chars_no_spaces', 'words', 'unique_words', 'type_token_ratio',
        'sentences', 'paragraphs', 'avg_words_per_sentence', 'max_sentence_words',
        'avg_word_len', 'long_words_gt12', 'long_word_pct_gt12', 'lix',
        'reading_time_sec', 'total_suggestions', 'counts_by_severity', 'counts_by_rule',
    }
    new_keys = {'long_sentences_gt15', 'long_sentences_gt22', 'long_sentence_pct_gt15'}

    st_empty = text_stats('')
    assert (existing_keys | new_keys).issubset(st_empty.keys())
    assert 'Pitkät virkkeet (>15 sanaa): 0 (0.0 %); >22 sanaa: 0' in format_stats(st_empty)

    doc = ' '.join([_sentence_of_words(15), _sentence_of_words(16), _sentence_of_words(22), _sentence_of_words(23)])
    st = text_stats(doc)
    assert (existing_keys | new_keys).issubset(st.keys())
    assert 'Pitkät virkkeet (>15 sanaa): 3 (75.0 %); >22 sanaa: 1' in format_stats(st)


def test_wiki_sweep_parse_args_and_validation():
    ws = _load_wiki_sweep()
    defaults = ws.parse_args([])
    assert defaults.rules is None
    assert defaults.limit == len(ws.ARTICLES)
    assert defaults.profile == 'standard'
    assert defaults.samples == 12
    assert defaults.json is False

    custom = ws.parse_args([
        '--rules', 'TYPO_UNIT_SPACE,STYLE_OFFICIALESE',
        '--limit', '3',
        '--profile', 'virkakieli',
        '--samples', '5',
        '--json',
    ])
    assert custom.rules == 'TYPO_UNIT_SPACE,STYLE_OFFICIALESE'
    assert custom.limit == 3
    assert custom.profile == 'virkakieli'
    assert custom.samples == 5
    assert custom.json is True

    with pytest.raises(SystemExit):
        ws.parse_args(['--profile', 'unknown_profile'])
    with pytest.raises(SystemExit):
        ws.parse_args(['--samples', '-1'])
    with pytest.raises(SystemExit):
        ws.parse_args(['--limit', '-1'])


def test_wiki_sweep_json_profile_rules_and_samples(monkeypatch, capsys):
    ws = _load_wiki_sweep()
    fake_texts = {
        'Artikkeli A': 'Virasto suorittaa tarkastuksen. Matka oli 10kg ja toinen oli 20kg.',
        'Artikkeli B': 'Paino oli 30kg ja leveys oli 40cm.',
    }
    requested_titles = []

    def fake_fetch_all(titles):
        requested_titles.extend(titles)
        return fake_texts

    monkeypatch.setattr(ws, 'fetch_all', fake_fetch_all)

    # Standard profile: STYLE_OFFICIALESE must not trigger
    ws.main(['--limit', '2', '--json'])
    out_std = capsys.readouterr().out
    data_std = json.loads(out_std)
    assert requested_titles == ws.ARTICLES[:2]
    assert set(data_std.keys()) == {'articles', 'words', 'profile', 'rules_filter', 'counts', 'samples'}
    assert data_std['articles'] == 2
    assert data_std['words'] == sum(len(t.split()) for t in fake_texts.values())
    assert data_std['profile'] == 'standard'
    assert data_std['rules_filter'] is None
    assert data_std['counts'].get('STYLE_OFFICIALESE', 0) == 0
    assert data_std['counts']['TYPO_UNIT_SPACE'] >= 3

    # Virkakieli profile + samples cap
    ws.main(['--limit', '2', '--profile', 'virkakieli', '--samples', '1', '--json'])
    data_vk = json.loads(capsys.readouterr().out)
    assert data_vk['profile'] == 'virkakieli'
    assert data_vk['counts']['STYLE_OFFICIALESE'] >= 1
    assert len(data_vk['samples']['TYPO_UNIT_SPACE']) == 1
    sample_entry = data_vk['samples']['TYPO_UNIT_SPACE'][0]
    assert set(sample_entry.keys()) == {'title', 'context'}
    assert sample_entry['title'] in fake_texts

    # Rules filter + samples 0
    ws.main(['--limit', '2', '--profile', 'virkakieli', '--rules', 'TYPO_UNIT_SPACE', '--samples', '0', '--json'])
    data_flt = json.loads(capsys.readouterr().out)
    assert data_flt['rules_filter'] == ['TYPO_UNIT_SPACE']
    assert list(data_flt['counts'].keys()) == ['TYPO_UNIT_SPACE']
    assert data_flt['samples']['TYPO_UNIT_SPACE'] == []


def test_wiki_sweep_human_output_backwards_compatible(monkeypatch, capsys):
    ws = _load_wiki_sweep()
    monkeypatch.setattr(ws, 'fetch_all', lambda titles: {'Suomi': 'Matka oli 10kg.'})
    ws.main(['--limit', '1'])
    out = capsys.readouterr().out
    assert out.startswith('artikkeleita: 1 sanoja: 3\n')
    assert 'TYPO_UNIT_SPACE: 1\n' in out
    assert '  [Suomi] ...' in out
