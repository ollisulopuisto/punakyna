"""Tests for the standalone benchmark harness (scripts/bench.py)."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
BENCH_SCRIPT = ROOT / 'scripts' / 'bench.py'

STAT_KEYS = {'median_ms', 'iqr_ms', 'min_ms', 'max_ms', 'samples_ms'}


def _assert_stat_entry(entry: dict, expected_rounds: int) -> None:
    assert STAT_KEYS.issubset(entry.keys()), entry.keys()
    samples = entry['samples_ms']
    assert isinstance(samples, list)
    assert len(samples) == expected_rounds
    assert all(isinstance(v, (int, float)) and v >= 0 for v in samples)
    assert entry['min_ms'] <= entry['median_ms'] <= entry['max_ms']
    assert entry['iqr_ms'] >= 0
    assert entry['min_ms'] == pytest.approx(min(samples), abs=1e-6)
    assert entry['max_ms'] == pytest.approx(max(samples), abs=1e-6)


def test_bench_script_exists():
    assert BENCH_SCRIPT.is_file()


def test_bench_helpers_and_corpora():
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    import importlib.util

    spec = importlib.util.spec_from_file_location('punakyna_bench', BENCH_SCRIPT)
    assert spec is not None and spec.loader is not None
    bench = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(bench)

    # Deterministic corpora across calls
    d1 = bench.make_dirty_finnish_doc(seed=0)
    d2 = bench.make_dirty_finnish_doc(seed=0)
    d3 = bench.make_dirty_finnish_doc(seed=1)
    assert d1 == d2
    assert d1 != d3
    assert len(d1) > 1000

    c1 = bench.make_clean_finnish_doc(seed=0)
    c2 = bench.make_clean_finnish_doc(seed=1)
    assert c1 != c2
    assert len(c1) > 1000

    # Adversarial markdown inputs (~100 KB each)
    comment = bench.make_adversarial_unclosed_comment()
    assert comment.startswith('<!--')
    assert '-->' not in comment
    assert len(comment) >= 100 * 1024

    backticks = bench.make_adversarial_backtick_runs()
    assert '`' in backticks
    assert len(backticks) >= 100 * 1024

    # Summary stats correctness
    stats = bench.summarize_samples([10.0, 2.0, 4.0, 8.0, 6.0])
    assert stats['min_ms'] == 2.0
    assert stats['max_ms'] == 10.0
    assert stats['median_ms'] == 6.0
    assert stats['iqr_ms'] == 4.0
    assert len(stats['samples_ms']) == 5

    # Cache flush rotates nonces
    seen = []

    class DummyGC:
        def check(self, text: str):
            seen.append(text)
            return []

    flusher = bench.CacheFlusher(DummyGC())
    flusher.flush()
    flusher.flush()
    assert len(seen) == 2
    assert seen[0] != seen[1]

    # Span distribution matches documented Bolt #4 setup
    items, queries, meta = bench.make_span_overlap_fixture()
    assert len(items) == 400
    assert len(queries) == 800
    assert meta['hits'] == 400
    assert meta['misses'] == 400


def test_bench_json_cli_quick():
    proc = subprocess.run(
        [sys.executable, str(BENCH_SCRIPT), '--quick', '--json'],
        capture_output=True,
        text=True,
        cwd=str(ROOT),
        timeout=120,
    )
    assert proc.returncode == 0, proc.stderr
    data = json.loads(proc.stdout)

    assert 'metadata' in data
    assert 'benchmarks' in data

    meta = data['metadata']
    for key in (
        'timestamp',
        'os',
        'platform',
        'machine',
        'cpu',
        'cpu_count',
        'python_version',
        'libvoikko_version',
        'git_sha',
        'args',
    ):
        assert key in meta, f'missing metadata.{key}'
    assert meta['args']['quick'] is True
    assert meta['args']['rounds'] == 3

    b = data['benchmarks']
    for group_key in (
        'check_text_cold_unique',
        'check_text_warm_unique',
        'voikko_gc_cold_dirty_unique',
        'voikko_gc_warm_dirty_unique',
        'voikko_gc_cold_clean_unique',
        'markdown_mask_repo_files',
        'markdown_mask_adversarial',
        'apply_fixes_scaling',
        'span_merge_overlap',
    ):
        assert group_key in b, f'missing benchmark {group_key}'

    for key in (
        'check_text_cold_unique',
        'check_text_warm_unique',
        'voikko_gc_cold_dirty_unique',
        'voikko_gc_warm_dirty_unique',
        'voikko_gc_cold_clean_unique',
    ):
        _assert_stat_entry(b[key], 3)

    assert 'README.md' in b['markdown_mask_repo_files']
    for entry in b['markdown_mask_repo_files'].values():
        _assert_stat_entry(entry, 3)

    assert 'unclosed_html_comment_100k' in b['markdown_mask_adversarial']
    assert 'backtick_runs_100k' in b['markdown_mask_adversarial']
    for entry in b['markdown_mask_adversarial'].values():
        _assert_stat_entry(entry, 3)

    assert set(b['apply_fixes_scaling'].keys()) == {'1000', '5000'}
    for entry in b['apply_fixes_scaling'].values():
        _assert_stat_entry(entry, 3)

    span = b['span_merge_overlap']
    _assert_stat_entry(span, 3)
    assert span['meta']['hits'] == 400
    assert span['meta']['misses'] == 400
    assert '400' in span['description'] and '800' in span['description']


def test_bench_human_output_cli():
    proc = subprocess.run(
        [sys.executable, str(BENCH_SCRIPT), '--quick', '--rounds', '2'],
        capture_output=True,
        text=True,
        cwd=str(ROOT),
        timeout=120,
    )
    assert proc.returncode == 0, proc.stderr
    out = proc.stdout
    assert 'Punakynä benchmark' in out
    assert 'median_ms' in out or 'median' in out.lower()
    assert 'span_merge_overlap' in out
    assert 'apply_fixes_scaling' in out
    assert 'markdown_mask_adversarial' in out
