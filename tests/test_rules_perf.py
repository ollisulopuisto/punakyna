"""Parity tests for Bolt #8 lookbehind-free / C-anchored typography & fulltext rules."""
import json
import subprocess
import types
from pathlib import Path

import pytest

from punakyna import rules as new_rules

ROOT = Path(__file__).resolve().parent.parent


# Fixed pre-Bolt #8 commit (PR #81 head) so parity tests never compare HEAD to itself.
_BASELINE_COMMIT = '9576f949'


def _load_baseline_rules():
    res = subprocess.run(
        ['git', 'show', f'{_BASELINE_COMMIT}:punakyna/rules.py'],
        cwd=str(ROOT),
        text=True,
        capture_output=True,
    )
    if res.returncode != 0:
        pytest.skip(f'baseline commit {_BASELINE_COMMIT} unavailable in shallow clone')
    mod = types.ModuleType('punakyna._baseline_rules_perf_parity')
    mod.__package__ = 'punakyna'
    exec(compile(res.stdout, f'{_BASELINE_COMMIT}:punakyna/rules.py', 'exec'), mod.__dict__)
    return mod


def _to_tuples(suggs):
    return [
        (s.rule, s.category, s.severity, s.start, s.end, s.message, tuple(s.replacements))
        for s in suggs
    ]


_EDGE_CASES = [
    '',
    '....',
    '.....',
    '......',
    'a..b',
    'a..',
    '..b',
    'foo:bar',
    'foo:bar-baz',
    'a:b',
    'ab:cd',
    '1foo:bar',
    'foo:bar/',
    '_foo:bar',
    'ctypes:llä',
    'a:hover',
    'foo ? !',
    'foo .',
    'foo .bar',
    'foo ..',
    'foo ;)',
    'foo :',
    'foo\t. ',
    'foo\t?',
    'foo\t;x',
    'foo\t: ',
    'foo?bar',
    'foo!bar',
    'foo;bar',
    '10;b',
    'foo&amp;bar',
    'a - b',
    'a -- b',
    'a - 5',
    ' - b',
    '+ - b',
    'foo )',
    '( )',
    'foo\t)',
    '10%',
    '10,5%',
    '10%:inen',
    '12345',
    '123456',
    'a12345',
    '_12345',
    '1234567890',
    '1234 kg',
    '1234567890 kg',
    '€12345',
    '-12345',
    '12,34567',
    '10 kg. ja',
    '10 km. lopussa',
    '1990 luvulla',
    '20 vuotias',
    '3 henkinen',
    '0 luku',
    'esim',
    'ESIM',
    'foo_esim',
    'esim.',
    'ks',
    'vrt',
    'foo.vrt',
    '2025-01-02',
    'a2025-01-02',
    '2025-01-02-03',
    '12345-01-02',
    '2025-01-02 12:30',
    '2025-13-01',
    '3/4/2025',
    '13/4/2025',
    '4/13/2025',
    '123/4/2025',
    'a12/4/2025',
    '03.04.2025',
    '1.02.2025',
    '005.04.2025',
    '1.12.04.2025',
    '15. tammikuu',
    '15. joulukuu',
    '123. tammikuu',
    '1. helmikuu,',
    'foo.15. tammikuu',
    '2025-12-30 and 2026-01-01 and 2026-01-02',
    '01.02.2025, 03.04.2025',
]


def test_frozen_golden_sanity():
    """Fails even in shallow clones if typography/fulltext rules silently drop diagnostics."""
    cases = [
        (True, 'foo:bar', 'TYPO_COLON_SPACE', ['foo: bar']),
        (True, 'foo ?', 'TYPO_SPACE_BEFORE_PUNCT', ['?']),
        (True, 'foo )', 'TYPO_PAREN_SPACE', [')']),
        (True, '10%', 'TYPO_PERCENT_SPACE', ['10\u00a0%']),
        (True, '12345', 'TYPO_NUMBER_GROUP', ['12\u00a0345']),
        (True, '2025-01-02', 'TYPO_DATE_FORMAT', ['2.1.2025']),
        (True, 'a..', 'TYPO_DOUBLE_DOT', ['.']),
        (True, '....', 'TYPO_ELLIPSIS_DOTS', ['\u2026']),
        (False, '1990 luvulla', 'TYPO_NUM_HYPHEN', ['1990-luvulla']),
        (False, 'esim', 'TYPO_ABBR_DOT', ['esim.']),
        (False, '50m2', 'TYPO_UNIT_POWER', ['50\u00a0m\u00b2']),
    ]
    for clock, text, rule, repls in cases:
        got = new_rules.check_typography(text, 0, clock=clock)
        matched = [s for s in got if s.rule == rule]
        assert matched, f'expected {rule} for clock={clock} text={text!r}, got {got!r}'
        assert matched[0].replacements == repls, (clock, text, rule, matched[0].replacements)


@pytest.mark.parametrize('clock', [True, False])
def test_edge_cases_parity_with_baseline(clock):
    base_rules = _load_baseline_rules()
    for text in _EDGE_CASES:
        assert _to_tuples(new_rules.check_typography(text, 0, clock=clock)) == _to_tuples(
            base_rules.check_typography(text, 0, clock=clock)
        ), f'mismatch for clock={clock} text={text!r}'


@pytest.mark.parametrize(
    'rel_path',
    ['README.md', 'TODO.md', 'docs/cli-and-api.md'],
)
def test_repo_docs_parity_with_baseline(rel_path):
    base_rules = _load_baseline_rules()
    text = (ROOT / rel_path).read_text(encoding='utf-8')
    for clock in (True, False):
        assert _to_tuples(new_rules.check_typography(text, 0, clock=clock)) == _to_tuples(
            base_rules.check_typography(text, 0, clock=clock)
        )


@pytest.mark.parametrize(
    'rel_path',
    ['eval/smoke_clean.jsonl', 'eval/smoke_errors.jsonl'],
)
def test_smoke_jsonl_parity_with_baseline(rel_path):
    base_rules = _load_baseline_rules()
    lines = (ROOT / rel_path).read_text(encoding='utf-8').splitlines()
    for line in lines:
        if not line.strip():
            continue
        text = json.loads(line)['text']
        for clock in (True, False):
            assert _to_tuples(new_rules.check_typography(text, 0, clock=clock)) == _to_tuples(
                base_rules.check_typography(text, 0, clock=clock)
            )
