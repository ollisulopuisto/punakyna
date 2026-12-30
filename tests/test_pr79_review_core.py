"""Regression tests for PR #79 core/mask/pipeline/report review findings."""
import difflib
import random
import time

from punakyna import pipeline
from punakyna.markdown_mask import mask_markdown, mask_markdown_with_spans
from punakyna.pipeline import (
    _GC_CHUNK_THRESHOLD,
    _iter_gc_chunks,
    _merge_spans,
    _overlaps_any,
    Suggestion,
    apply_fixes,
    unified_diff_fixes,
)
from punakyna.report import _render_highlighted_text, render_html_report


# ---------------------------------------------------------------------------
# #12 Markdown mask ReDoS: linear single-pass scanners
# ---------------------------------------------------------------------------

def test_mask_redos_unclosed_html_comments():
    # ~100 KB of unclosed HTML comments (20k repeats of "<!--a")
    text = '<!--a' * 20_000
    assert len(text) == 100_000
    t0 = time.perf_counter()
    masked, _ = mask_markdown_with_spans(text)
    elapsed = time.perf_counter() - t0
    assert len(masked) == len(text)
    assert elapsed < 0.1, f'unclosed <!-- took {elapsed:.3f}s (expected < 0.1s)'


def test_mask_redos_backtick_runs():
    # ~100 KB of pathological alternating backtick runs without matching closes
    pattern = '`a``b```c````d`````e'
    text = pattern * (100_000 // len(pattern))
    assert len(text) >= 99_000
    t0 = time.perf_counter()
    masked, _ = mask_markdown_with_spans(text)
    elapsed = time.perf_counter() - t0
    assert len(masked) == len(text)
    assert elapsed < 0.1, f'backtick runs took {elapsed:.3f}s (expected < 0.1s)'

    # Also test a single long line of unmatched single/multi backticks
    single_line = ('`' * 500 + 'x') * 200
    t0 = time.perf_counter()
    masked2, _ = mask_markdown_with_spans(single_line)
    elapsed2 = time.perf_counter() - t0
    assert len(masked2) == len(single_line)
    assert elapsed2 < 0.1, f'single-line backticks took {elapsed2:.3f}s'


def test_mask_closed_comments_and_inline_code_still_work():
    md = (
        'Ennen <!-- kommentti\nusealla rivillä --> jälkeen 10kg.\n'
        'Inline `20kg` ja tupla ``30kg `sisällä` `` ja proosa 40kg.\n'
        '```python\nx = "50kg"\n```\n'
        'Lopussa 60kg.\n'
    )
    masked = mask_markdown(md)
    assert len(masked) == len(md)
    assert masked.count('\n') == md.count('\n')
    for hidden in ('kommentti', 'usealla', '20kg', '30kg', 'sisällä', '50kg'):
        assert hidden not in masked, hidden
    for visible in ('Ennen', 'jälkeen 10kg.', 'proosa 40kg.', 'Lopussa 60kg.'):
        assert visible in masked, visible


# ---------------------------------------------------------------------------
# #24 Mask holes: CRLF frontmatter, unclosed fences, indented code blocks
# ---------------------------------------------------------------------------

def test_mask_crlf_frontmatter_and_rejects_inline_dashes():
    crlf_md = '---\r\ntitle: 10kg\r\nauthor: 20kg\r\n---\r\nProosassa 30kg.\r\n'
    masked = mask_markdown(crlf_md)
    assert len(masked) == len(crlf_md)
    assert masked.count('\n') == crlf_md.count('\n')
    assert masked.count('\r') == crlf_md.count('\r')
    assert '10kg' not in masked
    assert '20kg' not in masked
    assert '30kg' in masked

    inline_dashes = '---prose---\nSeuraava rivi 40kg.\n---\nLoppu.'
    masked2 = mask_markdown(inline_dashes)
    assert '---prose---' in masked2
    assert '40kg' in masked2
    assert 'Loppu.' in masked2


def test_mask_unclosed_fenced_code_block():
    md = 'Alussa 10kg.\n```python\nx = "20kg"\ny = "30kg"\n'
    masked = mask_markdown(md)
    assert len(masked) == len(md)
    assert masked.count('\n') == md.count('\n')
    assert '10kg' in masked
    assert '20kg' not in masked
    assert '30kg' not in masked

    # Tilde fence too
    md_tilde = 'Ennen 10kg.\n~~~\nkoodia 20kg\n'
    masked_t = mask_markdown(md_tilde)
    assert '10kg' in masked_t
    assert '20kg' not in masked_t

    # Inline triple backticks on one line must NOT open an unclosed fence
    md_inline = '```koodia``` ja proosaa 30kg.\n'
    masked_i = mask_markdown(md_inline)
    assert 'koodia' not in masked_i
    assert '30kg' in masked_i


def test_mask_indented_code_blocks_and_preserves_prose_and_lists():
    md = (
        '    koodia_alussa = "10kg"\n'
        '    toinen = "20kg"\n'
        '\n'
        'Normaali proosakappale 30kg.\n'
        '    jatkorivi ilman tyhjää riviä 40kg.\n'
        '\n'
        '    x = 50kg\n'
        '\n'
        '\t# tab-sisennetty koodi 60kg\n'
        '\n'
        '- Listakohta 70kg.\n'
        '\n'
        '    Listan jatkokappale 80kg.\n'
        '\n'
        'Takaisin proosaan 90kg.\n'
    )
    masked = mask_markdown(md)
    assert len(masked) == len(md)
    assert masked.count('\n') == md.count('\n')
    for hidden in ('10kg', '20kg', '50kg', '60kg'):
        assert hidden not in masked, f'expected {hidden} to be masked'
    for visible in ('30kg', '40kg', '70kg', '80kg', '90kg'):
        assert visible in masked, f'expected {visible} to stay unmasked'


# ---------------------------------------------------------------------------
# #15 GC chunking: token-count subdivision & Finnish abbreviation safety
# ---------------------------------------------------------------------------

def test_gc_chunking_splits_short_high_token_paragraph():
    # Shorter than 4000 chars, but > 500 tokens!
    doc = 'a,b,c,d,' * 100
    assert len(doc) == 800 < _GC_CHUNK_THRESHOLD
    chunks = list(_iter_gc_chunks(doc))
    assert len(chunks) >= 2
    for off, chunk in chunks:
        assert doc[off:off + len(chunk)] == chunk
        assert chunk[0] not in ' \t\r\n'

    # Also verify _voikko_gc_suggestions uses chunking (not single unsplit call)
    called = []

    class DummyGC:
        def check(self, text):
            called.append(text)
            return []

    orig = pipeline._get_gc
    pipeline._get_gc = lambda: DummyGC()
    try:
        pipeline._voikko_gc_suggestions(doc)
    finally:
        pipeline._get_gc = orig
    assert len(called) >= 2


def test_gc_chunking_does_not_split_after_finnish_abbreviations():
    abbrevs = (
        'esim.', 'jne.', 'tms.', 'yms.', 'mm.', 'ym.', 'ns.', 'ts.', 'ks.',
        'vrt.', 'huom.', 's.', 'v.', 'alk.', 'puh.', 'os.', 'toim.', 'prof.',
    )
    for abbr in abbrevs:
        # Use long words so we stay well below the 450-token cap and hit the 4000-char cap
        # with the abbreviation placed right before char 4000.
        prefix = 'Turvallinen virke päättyy tähän. '
        long_word = 'pitkäsuomenkielinensana '  # 24 chars, 1 token
        count = (_GC_CHUNK_THRESHOLD - len(prefix) - len(abbr) - 40) // len(long_word)
        doc = prefix + (long_word * count) + abbr + ' jatko jatkuu tästä eteenpäin vielä paljon pidemmälle loppuun asti.'
        assert len(doc) > _GC_CHUNK_THRESHOLD
        chunks = list(_iter_gc_chunks(doc))
        assert len(chunks) >= 2
        assert chunks[0][1] == prefix.rstrip(), f'expected safe split before {abbr!r}, got end={chunks[0][1][-30:]!r}'
        assert not chunks[0][1].rstrip().endswith(abbr), f'split right after {abbr!r}'
        for off, chunk in chunks:
            assert doc[off:off + len(chunk)] == chunk


# ---------------------------------------------------------------------------
# #16 Invalid spans + O(n log n) performance in apply_fixes & report
# ---------------------------------------------------------------------------

def test_apply_fixes_and_report_skip_invalid_spans():
    text = 'Hei maailma!'
    invalid = [
        Suggestion('R1', 'typo', 'error', '0', 3, 'non-int start', ['Moi']),
        Suggestion('R2', 'typo', 'error', 0, '3', 'non-int end', ['Moi']),
        Suggestion('R3', 'typo', 'error', True, 3, 'bool start', ['Moi']),
        Suggestion('R4', 'typo', 'error', -1, 3, 'negative start', ['Moi']),
        Suggestion('R5', 'typo', 'error', 5, 2, 'end < start', ['Moi']),
        Suggestion('R6', 'typo', 'error', 0, 999, 'end > len', ['Moi']),
        Suggestion('R7', 'typo', 'error', None, 3, 'None start', ['Moi']),
    ]
    valid = Suggestion('OK', 'typo', 'error', 0, 3, 'valid', ['Moi'])
    all_suggs = invalid + [valid]

    fixed, applied, skipped = apply_fixes(text, all_suggs)
    assert fixed == 'Moi maailma!'
    assert applied == 1
    assert skipped == len(invalid)

    highlighted, chosen_ids = _render_highlighted_text(text, all_suggs)
    assert chosen_ids == {len(all_suggs)}
    assert 'Hei' in highlighted
    assert 'maailma!' in highlighted

    full_html = render_html_report(text, all_suggs)
    assert 'Moi' in full_html or 'Hei' in full_html


def test_apply_fixes_and_report_20k_suggestions_perf():
    n = 20_000
    text = 'ab ' * n
    # Reverse order stresses worst-case insertion when sorted by severity then start.
    suggs = [
        Suggestion(
            'R', 'typo', 'error' if i % 2 else 'warning',
            (n - 1 - i) * 3, (n - 1 - i) * 3 + 2, 'm', ['cd'],
        )
        for i in range(n)
    ]

    t0 = time.perf_counter()
    fixed, applied, skipped = apply_fixes(text, suggs)
    elapsed_apply = time.perf_counter() - t0
    assert applied == n and skipped == 0
    assert fixed == 'cd ' * n
    assert elapsed_apply < 0.5, f'apply_fixes(20k) took {elapsed_apply:.3f}s'

    t0 = time.perf_counter()
    highlighted, chosen_ids = _render_highlighted_text(text, suggs)
    elapsed_report = time.perf_counter() - t0
    assert len(chosen_ids) == n
    assert highlighted
    assert elapsed_report < 0.5, f'_render_highlighted_text(20k) took {elapsed_report:.3f}s'


# ---------------------------------------------------------------------------
# #20 unified_diff_fixes() without trailing newline
# ---------------------------------------------------------------------------

def test_unified_diff_fixes_without_trailing_newline():
    # Neither has trailing newline
    text = 'ensimmäinen\n10kg'
    suggs = [Suggestion('U', 'style', 'warning', 12, 16, 'väli', ['10 kg'])]
    diff = unified_diff_fixes(text, suggs, filename='doc.txt')
    assert '-10kg\n\\ No newline at end of file\n' in diff
    assert '+10 kg\n\\ No newline at end of file\n' in diff
    assert '-10kg+10 kg' not in diff

    # Only original lacks trailing newline
    text2 = 'rivi\nvanha'
    suggs2 = [Suggestion('U', 'style', 'warning', 5, 10, 'fix', ['uusi\n'])]
    diff2 = unified_diff_fixes(text2, suggs2, filename='doc.txt')
    assert '-vanha\n\\ No newline at end of file\n' in diff2
    assert '+uusi\n' in diff2
    assert '+uusi\n\\ No newline at end of file\n' not in diff2

    # Only fixed lacks trailing newline
    text3 = 'rivi\nvanha\n'
    suggs3 = [Suggestion('U', 'style', 'warning', 5, 11, 'fix', ['uusi'])]
    diff3 = unified_diff_fixes(text3, suggs3, filename='doc.txt')
    assert '-vanha\n' in diff3
    assert '-vanha\n\\ No newline at end of file\n' not in diff3
    assert '+uusi\n\\ No newline at end of file\n' in diff3

    # Sanity check: still looks like a valid unified diff header
    assert diff.startswith('--- a/doc.txt\n+++ b/doc.txt\n@@ ')
    # Compare normal with-newline input stays exact
    text4 = 'a\n10kg\n'
    suggs4 = [Suggestion('U', 'style', 'warning', 2, 6, 'väli', ['10 kg'])]
    expected4 = ''.join(difflib.unified_diff(
        text4.splitlines(keepends=True),
        'a\n10 kg\n'.splitlines(keepends=True),
        fromfile='a/doc.txt',
        tofile='b/doc.txt',
    ))
    assert unified_diff_fixes(text4, suggs4, filename='doc.txt') == expected4


# ---------------------------------------------------------------------------
# #27 Bolt #4 zero-width semantics fuzz test
# ---------------------------------------------------------------------------

def test_merge_spans_and_overlaps_any_zero_width_fuzz():
    # Direct known counterexample: adjacent intervals + zero-width query at seam
    raw_items = [Suggestion('A', 'c', 'info', 2, 5, '', []), Suggestion('B', 'c', 'info', 5, 8, '', [])]
    merged = _merge_spans(raw_items)
    assert _overlaps_any(5, 5, merged) is False

    # Randomized fuzz: 10,000 queries across varied span sets including zero-width
    rng = random.Random(79_027)
    checks = 0
    for _ in range(100):
        k = rng.randint(0, 20)
        raw = []
        items = []
        for _ in range(k):
            s0 = rng.randint(0, 15)
            # ~40% zero-width intervals
            e0 = s0 if rng.random() < 0.4 else rng.randint(s0, 15)
            raw.append((s0, e0))
            items.append(Suggestion('R', 'c', 'info', s0, e0, '', []))
        merged = _merge_spans(items)
        for _ in range(100):
            start = rng.randint(0, 15)
            end = start if rng.random() < 0.4 else rng.randint(start, 15)
            expected = any(start < e0 and s0 < end for s0, e0 in raw)
            actual = _overlaps_any(start, end, merged)
            assert actual == expected, (
                f'mismatch for raw={raw}, query=({start}, {end}): '
                f'got {actual}, expected {expected}'
            )
            checks += 1
    assert checks == 10_000

    # Also fuzz _IntervalTracker with chunk=4 to stress splitting + zero-width intervals
    from punakyna.pipeline import _IntervalTracker
    for _ in range(50):
        tracker = _IntervalTracker(chunk=4)
        chosen = []
        for _ in range(60):
            s0 = rng.randint(0, 25)
            e0 = s0 if rng.random() < 0.35 else rng.randint(s0, 25)
            expected = not any(s0 < e1 and s1 < e0 for s1, e1 in chosen)
            actual = tracker.add_if_disjoint(s0, e0)
            assert actual == expected, f'tracker mismatch: ({s0}, {e0}) vs {chosen}'
            if expected:
                chosen.append((s0, e0))
