"""Reproducible standalone benchmark harness for Punakynä.

Addresses PR #79 review item #25 by replacing ad-hoc timings with a committed,
deterministic harness that flushes libvoikko's 1-slot paragraph cache before
cold measurements and executes interleaved rounds to neutralize CPU drift.

Usage:
  uv run python scripts/bench.py [--quick] [--rounds N] [--json]
"""
from __future__ import annotations

import argparse
import ctypes as C
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import platform
import statistics
import subprocess
import sys
import time
from typing import Any, Dict, List, Sequence, Tuple

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from punakyna import markdown_mask as mm  # noqa: E402
from punakyna import pipeline  # noqa: E402
from punakyna.rules import Suggestion  # noqa: E402

REPO_MD_FILES = ('README.md', 'TODO.md', 'docs/threat-model.md')

_TOPICS = (
    'kirjaston toimintaa', 'tietoverkon rakennetta', 'kielen huoltoa',
    'ohjelmiston laatua', 'tiedon hakua', 'tekstin jäsentämistä',
    'järjestelmän suorituskykyä', 'käyttäjän kokemusta',
)
_CITIES = (
    'Helsingissä', 'Tampereella', 'Turussa', 'Oulussa',
    'Jyväskylässä', 'Kuopiossa', 'Lahdessa', 'Espoossa',
)
_ADJECTIVES = (
    'laajasti', 'huolellisesti', 'nopeasti', 'systemaattisesti',
    'varmasti', 'selkeästi', 'tarkasti', 'toistuvasti',
)
_VERBS = (
    'käsittelee', 'tarkistaa', 'kuvaa', 'analysoi',
    'kehittää', 'arvioi', 'seuraa', 'mittaa',
)


def make_dirty_finnish_doc(paragraphs: int = 20, seed: int = 0) -> str:
    """Generate deterministic multi-paragraph Finnish prose with realistic errors."""
    out: List[str] = []
    for i in range(paragraphs):
        idx = seed * 31 + i
        topic = _TOPICS[idx % len(_TOPICS)]
        city = _CITIES[(idx // 2 + i) % len(_CITIES)]
        adj = _ADJECTIVES[(idx + 3) % len(_ADJECTIVES)]
        verb = _VERBS[(idx * 3 + 1) % len(_VERBS)]
        num = seed * 100 + i + 1
        out.append(
            f'Kappale {num} {verb}  {topic} ja ja {city} tehtyä tutkimusta. '
            f'Tekstiä luetaan {adj} , mutta virheellinen kirjoitusasuu sekä '
            f'ääkkösiä kuten äiti ja öljy toistuvat.'
        )
    return '\n\n'.join(out)


def make_clean_finnish_doc(paragraphs: int = 20, seed: int = 0) -> str:
    """Generate deterministic multi-paragraph grammatical Finnish prose."""
    out: List[str] = []
    for i in range(paragraphs):
        idx = seed * 31 + i
        topic = _TOPICS[idx % len(_TOPICS)]
        city = _CITIES[(idx // 2 + i) % len(_CITIES)]
        adj = _ADJECTIVES[(idx + 3) % len(_ADJECTIVES)]
        verb = _VERBS[(idx * 3 + 1) % len(_VERBS)]
        num = seed * 100 + i + 1
        out.append(
            f'Kappale {num} {verb} {topic} ja {city} tehtyä tutkimusta. '
            f'Tekstiä luetaan {adj}, ja suomalainen oikeinkirjoitus sekä '
            f'ääkköset kuten äiti ja öljy säilyvät ehjinä.'
        )
    return '\n\n'.join(out)


def make_adversarial_unclosed_comment(size_bytes: int = 100 * 1024) -> str:
    """100 KB unclosed HTML comment (no closing -->)."""
    prefix = '<!-- '
    return prefix + ('a' * max(0, size_bytes - len(prefix)))


def make_adversarial_backtick_runs(size_bytes: int = 100 * 1024) -> str:
    """100 KB mixed-length backtick runs testing inline-code scanning."""
    pattern_parts = ('`x`', '``yy``', '```zzz```', '````w', '`a ', '``b ', '`````c````` ')
    line = ' '.join(pattern_parts) + '\n'
    reps = (size_bytes // len(line)) + 1
    return (line * reps)[:size_bytes]


def make_apply_fixes_fixture(count: int) -> Tuple[str, List[Suggestion]]:
    """Create `count` non-overlapping 5-char single-replacement suggestions."""
    text = 'abcdefghij' * count
    suggestions = [
        Suggestion(
            rule='BENCH_FIX',
            category='spelling',
            severity='warning',
            start=i * 10,
            end=i * 10 + 5,
            message='bench',
            replacements=['VWXYZ'],
        )
        for i in range(count)
    ]
    return text, suggestions


def make_span_overlap_fixture(
    num_spans: int = 400,
    span_width: int = 5,
    stride: int = 10,
) -> Tuple[List[Suggestion], List[Tuple[int, int]], Dict[str, Any]]:
    """Match Bolt #4 distribution: 400 non-overlapping 5-char spans every 10 chars.

    Produces 800 queries: 400 hits (inside each span) and 400 misses (in gaps).
    """
    items = [
        Suggestion('BENCH', 'style', 'warning', i * stride, i * stride + span_width, 'm', [])
        for i in range(num_spans)
    ]
    queries: List[Tuple[int, int]] = []
    for i in range(num_spans):
        base = i * stride
        queries.append((base + 1, base + span_width - 1))  # hit
        queries.append((base + span_width + 1, base + stride - 1))  # miss

    merged = pipeline._merge_spans(items)
    hits = sum(1 for qs, qe in queries if pipeline._overlaps_any(qs, qe, merged))
    misses = len(queries) - hits
    meta = {
        'num_spans': num_spans,
        'span_width': span_width,
        'stride': stride,
        'num_queries': len(queries),
        'hits': hits,
        'misses': misses,
    }
    return items, queries, meta


class CacheFlusher:
    """Flushes libvoikko's 1-slot paragraph cache with rotating unique nonces."""

    def __init__(self, gc: Any) -> None:
        self._gc = gc
        self._counter = 0

    def flush(self) -> None:
        self._counter += 1
        self._gc.check(f'Välimuistin tyhjennyskutsu numero {self._counter}.')


def _clear_pipeline_caches() -> None:
    pipeline._ANALYZE_CACHE.clear()
    pipeline._SPELL_CACHE.clear()
    pipeline._SUGGEST_CACHE.clear()


def _percentile(sorted_vals: Sequence[float], q: float) -> float:
    n = len(sorted_vals)
    if n == 1:
        return sorted_vals[0]
    pos = q * (n - 1)
    lo = int(pos)
    hi = min(lo + 1, n - 1)
    frac = pos - lo
    return sorted_vals[lo] + (sorted_vals[hi] - sorted_vals[lo]) * frac


def summarize_samples(samples_ms: Sequence[float]) -> Dict[str, Any]:
    """Compute median, IQR, min, max, and rounded sample list."""
    rounded = [round(float(v), 4) for v in samples_ms]
    ordered = sorted(rounded)
    q1 = _percentile(ordered, 0.25)
    q3 = _percentile(ordered, 0.75)
    return {
        'median_ms': round(float(statistics.median(ordered)), 4),
        'iqr_ms': round(float(q3 - q1), 4),
        'min_ms': round(float(ordered[0]), 4),
        'max_ms': round(float(ordered[-1]), 4),
        'samples_ms': rounded,
    }


def _detect_cpu() -> str:
    if sys.platform == 'darwin':
        try:
            proc = subprocess.run(
                ['sysctl', '-n', 'machdep.cpu.brand_string'],
                capture_output=True,
                text=True,
                timeout=3,
                check=False,
            )
            if proc.returncode == 0 and proc.stdout.strip():
                return proc.stdout.strip()
        except Exception:
            pass
    elif sys.platform.startswith('linux'):
        try:
            for line in Path('/proc/cpuinfo').read_text(encoding='utf-8').splitlines():
                if line.lower().startswith('model name'):
                    parts = line.split(':', 1)
                    if len(parts) == 2 and parts[1].strip():
                        return parts[1].strip()
        except Exception:
            pass
    return platform.processor() or platform.machine() or 'unknown'


def _detect_git_state(cwd: Path | None = None) -> Dict[str, Any]:
    """Palauta HEAD ja tieto siita, onko tyopuu likainen.

    Ilman dirty-lippua ajotunnisteet valehtelevat: ajot commitoimattomalla
    koodilla nayttavat samalta kuin puhtaan HEADin ajot.
    """
    workdir = Path(cwd) if cwd is not None else ROOT
    state: Dict[str, Any] = {'sha': None, 'dirty': None}
    try:
        proc = subprocess.run(
            ['git', 'rev-parse', 'HEAD'],
            cwd=str(workdir),
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        if proc.returncode == 0:
            state['sha'] = proc.stdout.strip() or None
        else:
            return state
        status = subprocess.run(
            ['git', 'status', '--porcelain'],
            cwd=str(workdir),
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        if status.returncode == 0:
            state['dirty'] = bool(status.stdout.strip())
    except Exception:
        pass
    return state


def _detect_git_sha(cwd: Path | None = None) -> str | None:
    return _detect_git_state(cwd)['sha']


def _read_repo_md_files() -> Tuple[Dict[str, str], List[str]]:
    """Lue REPO_MD_FILES ja palauta (sisalto, varoitukset).

    Puuttuva tiedosto ei saa kadota hiljaa: se pudottaisi benchmarkin
    raportista ilman mitaan merkintaa.
    """
    texts: Dict[str, str] = {}
    warnings: List[str] = []
    for rel in REPO_MD_FILES:
        p = ROOT / rel
        if p.is_file():
            texts[rel] = p.read_text(encoding='utf-8')
        else:
            warnings.append(f'corpus file missing, benchmark skipped: {rel}')
    return texts, warnings


def _detect_libvoikko_version(lib: Any) -> str | None:
    if lib is None or not hasattr(lib, 'voikkoGetVersion'):
        return None
    try:
        lib.voikkoGetVersion.argtypes = []
        lib.voikkoGetVersion.restype = C.c_char_p
        raw = lib.voikkoGetVersion()
        return raw.decode('utf-8', errors='replace') if raw else None
    except Exception:
        return None


def _time_ms(fn) -> Tuple[float, Any]:
    t0 = time.perf_counter()
    res = fn()
    return (time.perf_counter() - t0) * 1000.0, res


def collect_metadata(
    args: argparse.Namespace,
    rounds: int,
    libvoikko_version: str | None,
    warnings: Sequence[str] = (),
) -> Dict[str, Any]:
    git_state = _detect_git_state()
    return {
        'timestamp': datetime.now(timezone.utc).isoformat(),
        'os': platform.platform(),
        'platform': f'{platform.system()} {platform.release()}',
        'machine': platform.machine(),
        'cpu': _detect_cpu(),
        'cpu_count': os.cpu_count(),
        'python_version': platform.python_version(),
        'libvoikko_version': libvoikko_version,
        'git_sha': git_state['sha'],
        'git_dirty': git_state['dirty'],
        'warnings': list(warnings),
        'args': {
            'quick': bool(args.quick),
            'rounds': rounds,
            'json': bool(args.json),
        },
    }


def run_benchmarks(rounds: int, quick: bool) -> Tuple[Dict[str, Any], str | None, List[str]]:
    gc = pipeline._get_gc()
    flusher = CacheFlusher(gc)
    libvoikko_version = _detect_libvoikko_version(getattr(gc, '_lib', None))

    # Prepare deterministic per-round unique corpora and static fixtures.
    dirty_docs = [make_dirty_finnish_doc(paragraphs=20, seed=r) for r in range(rounds)]
    clean_docs = [make_clean_finnish_doc(paragraphs=20, seed=r) for r in range(rounds)]

    repo_md_texts, warnings = _read_repo_md_files()

    adv_texts = {
        'unclosed_html_comment_100k': make_adversarial_unclosed_comment(),
        'backtick_runs_100k': make_adversarial_backtick_runs(),
    }

    fix_sizes = (1000, 5000) if quick else (1000, 10000, 20000)
    fix_fixtures = {size: make_apply_fixes_fixture(size) for size in fix_sizes}

    span_items, span_queries, span_meta = make_span_overlap_fixture()

    # Sample collectors.
    samples: Dict[str, List[float]] = {
        'check_text_cold_unique': [],
        'check_text_warm_unique': [],
        'voikko_gc_cold_dirty_unique': [],
        'voikko_gc_warm_dirty_unique': [],
        'voikko_gc_cold_clean_unique': [],
        'span_merge_overlap': [],
    }
    md_repo_samples: Dict[str, List[float]] = {rel: [] for rel in repo_md_texts}
    md_adv_samples: Dict[str, List[float]] = {k: [] for k in adv_texts}
    fix_samples: Dict[str, List[float]] = {str(s): [] for s in fix_sizes}

    last_counts: Dict[str, int] = {}

    # Interleaved rounds neutralize CPU frequency drift and thermal effects.
    for r in range(rounds):
        dirty_doc = dirty_docs[r]
        clean_doc = clean_docs[r]

        # 1) check_text cold (flushed libvoikko 1-slot + cleared pipeline caches) -> warm
        flusher.flush()
        _clear_pipeline_caches()
        ms, res = _time_ms(lambda d=dirty_doc: pipeline.check_text(d))
        samples['check_text_cold_unique'].append(ms)
        last_counts['check_text_suggestions'] = len(res)

        ms, _ = _time_ms(lambda d=dirty_doc: pipeline.check_text(d))
        samples['check_text_warm_unique'].append(ms)

        # 2) VoikkoGC cold dirty -> warm dirty -> cold clean
        flusher.flush()
        ms, res = _time_ms(lambda d=dirty_doc: gc.check(d))
        samples['voikko_gc_cold_dirty_unique'].append(ms)
        last_counts['gc_dirty_errors'] = len(res)

        ms, _ = _time_ms(lambda d=dirty_doc: gc.check(d))
        samples['voikko_gc_warm_dirty_unique'].append(ms)

        flusher.flush()
        ms, res = _time_ms(lambda d=clean_doc: gc.check(d))
        samples['voikko_gc_cold_clean_unique'].append(ms)
        last_counts['gc_clean_errors'] = len(res)

        # 3) markdown_mask on real repo files
        for rel, text in repo_md_texts.items():
            ms, _ = _time_ms(lambda t=text: mm.mask_markdown_with_spans(t))
            md_repo_samples[rel].append(ms)

        # 4) markdown_mask on adversarial 100 KB inputs
        for name, text in adv_texts.items():
            ms, _ = _time_ms(lambda t=text: mm.mask_markdown_with_spans(t))
            md_adv_samples[name].append(ms)

        # 5) apply_fixes scaling
        for size in fix_sizes:
            text, suggs = fix_fixtures[size]
            ms, _ = _time_ms(lambda t=text, s=suggs: pipeline.apply_fixes(t, s))
            fix_samples[str(size)].append(ms)

        # 6) _merge_spans + _overlaps_any (Bolt #4 distribution)
        def _run_span_bench(items=span_items, queries=span_queries):
            merged = pipeline._merge_spans(items)
            hits = 0
            for qs, qe in queries:
                if pipeline._overlaps_any(qs, qe, merged):
                    hits += 1
            return hits

        ms, _ = _time_ms(_run_span_bench)
        samples['span_merge_overlap'].append(ms)

    def _entry(vals: Sequence[float], description: str, meta: Dict[str, Any] | None = None) -> Dict[str, Any]:
        d = summarize_samples(vals)
        d['description'] = description
        if meta is not None:
            d['meta'] = meta
        return d

    dirty_meta = {
        'paragraphs': 20,
        'chars_round0': len(dirty_docs[0]),
        'bytes_round0': len(dirty_docs[0].encode('utf-8')),
    }
    clean_meta = {
        'paragraphs': 20,
        'chars_round0': len(clean_docs[0]),
        'bytes_round0': len(clean_docs[0].encode('utf-8')),
    }

    benchmarks: Dict[str, Any] = {
        'check_text_cold_unique': _entry(
            samples['check_text_cold_unique'],
            '20-paragraph unique dirty Finnish prose; libvoikko 1-slot + pipeline caches flushed',
            {**dirty_meta, 'suggestions': last_counts['check_text_suggestions']},
        ),
        'check_text_warm_unique': _entry(
            samples['check_text_warm_unique'],
            'Immediate repeat of the same round document (warm caches)',
            dirty_meta,
        ),
        'voikko_gc_cold_dirty_unique': _entry(
            samples['voikko_gc_cold_dirty_unique'],
            'Direct VoikkoGC.check on unique 20-paragraph dirty Finnish prose; 1-slot cache flushed',
            {**dirty_meta, 'errors': last_counts['gc_dirty_errors']},
        ),
        'voikko_gc_warm_dirty_unique': _entry(
            samples['voikko_gc_warm_dirty_unique'],
            'Immediate repeat of the same round dirty document (hits 1-slot cache)',
            dirty_meta,
        ),
        'voikko_gc_cold_clean_unique': _entry(
            samples['voikko_gc_cold_clean_unique'],
            'Direct VoikkoGC.check on unique 20-paragraph clean Finnish prose; 1-slot cache flushed',
            {**clean_meta, 'errors': last_counts['gc_clean_errors']},
        ),
        'markdown_mask_repo_files': {
            rel: _entry(
                vals,
                f'mask_markdown_with_spans({rel})',
                {'chars': len(repo_md_texts[rel]), 'bytes': len(repo_md_texts[rel].encode('utf-8'))},
            )
            for rel, vals in md_repo_samples.items()
        },
        'markdown_mask_adversarial': {
            name: _entry(
                vals,
                f'mask_markdown_with_spans(adversarial:{name})',
                {'chars': len(adv_texts[name]), 'bytes': len(adv_texts[name].encode('utf-8'))},
            )
            for name, vals in md_adv_samples.items()
        },
        'apply_fixes_scaling': {
            key: _entry(
                vals,
                f'apply_fixes on {key} non-overlapping 5-char suggestions',
                {'suggestions': int(key), 'text_chars': int(key) * 10},
            )
            for key, vals in fix_samples.items()
        },
        'span_merge_overlap': _entry(
            samples['span_merge_overlap'],
            '400 non-overlapping 5-char spans spaced every 10 chars, 800 queries (400 hits + 400 misses)',
            span_meta,
        ),
    }
    return benchmarks, libvoikko_version, warnings


def format_human_report(payload: Dict[str, Any]) -> str:
    meta = payload['metadata']
    lines = [
        'Punakynä benchmark',
        f"  timestamp : {meta['timestamp']}",
        f"  os        : {meta['os']}",
        f"  cpu       : {meta['cpu']} ({meta['cpu_count']} cores)",
        f"  python    : {meta['python_version']}",
        f"  libvoikko : {meta['libvoikko_version'] or 'unknown'}",
        f"  git_sha   : {meta['git_sha'] or 'unavailable'}"
        f"{' (dirty tree)' if meta.get('git_dirty') else ''}",
        f"  rounds    : {meta['args']['rounds']} (quick={meta['args']['quick']})",
        '',
        f"{'benchmark':46s} {'median_ms':>10s} {'iqr_ms':>9s} {'min_ms':>9s} {'max_ms':>9s}",
        '-' * 87,
    ]

    def _row(label: str, entry: Dict[str, Any]) -> str:
        return (
            f'{label:46s} {entry["median_ms"]:10.3f} {entry["iqr_ms"]:9.3f}'
            f' {entry["min_ms"]:9.3f} {entry["max_ms"]:9.3f}'
        )

    b = payload['benchmarks']
    for key in (
        'check_text_cold_unique',
        'check_text_warm_unique',
        'voikko_gc_cold_dirty_unique',
        'voikko_gc_warm_dirty_unique',
        'voikko_gc_cold_clean_unique',
    ):
        lines.append(_row(key, b[key]))

    for group in ('markdown_mask_repo_files', 'markdown_mask_adversarial', 'apply_fixes_scaling'):
        for subkey, entry in b[group].items():
            lines.append(_row(f'{group}/{subkey}', entry))

    lines.append(_row('span_merge_overlap', b['span_merge_overlap']))
    lines.append('')
    lines.append(f"note: span_merge_overlap = {b['span_merge_overlap']['description']}")
    return '\n'.join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description='Punakynä reproducible benchmark harness')
    parser.add_argument('--quick', action='store_true', help='Use 3 rounds and smaller apply_fixes scaling')
    parser.add_argument('--rounds', type=int, default=None, help='Number of interleaved rounds (default: 7, or 3 with --quick)')
    parser.add_argument('--json', action='store_true', help='Emit clean JSON to stdout')
    args = parser.parse_args(argv)

    rounds = args.rounds if args.rounds is not None else (3 if args.quick else 7)
    if rounds < 1:
        parser.error('--rounds must be >= 1')

    benchmarks, libvoikko_version, warnings = run_benchmarks(rounds=rounds, quick=args.quick)
    payload = {
        'metadata': collect_metadata(
            args, rounds=rounds, libvoikko_version=libvoikko_version, warnings=warnings
        ),
        'benchmarks': benchmarks,
    }
    for warning in warnings:
        print(f'warning: {warning}', file=sys.stderr)
    if args.json:
        print(json.dumps(payload, indent=2, ensure_ascii=False))
    else:
        print(format_human_report(payload))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
