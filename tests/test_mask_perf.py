"""Parity tests for gate-anchored bare URL scanning in markdown_mask."""
from pathlib import Path

from punakyna import markdown_mask as mm
from punakyna.pipeline import Suggestion


def _ref_bare_urls(text):
    spans = []
    for m in mm._RE_BARE_URL.finditer(text):
        end = m.end()
        while end > m.start() and text[end - 1] in '.,;:!?':
            end -= 1
        if end > m.start():
            spans.append((m.start(), end))
    return spans


def test_bare_url_gate_parity_edge_cases():
    cases = [
        '',
        'a.b/c',
        'a.fi/x',
        'a.com/https://b.org/c',
        'a.com/b.org/c d.com/x/y/z punakyna/foo.py/bar',
        'a.com/x\n' + ('a' * 350) + '.fi/long',
        'a' * 64 + '.fi/exact64',
        'a' * 65 + '.fi/exact65',
        'a' * 320 + '.org/very/long/host',
        'ä.example.com/a äexample.com/b öa.fi/c',
        'x..foo.org/z -foo.com/a a--b.fi/x email@example.com/x',
        'a.com/b, c.net/d. e.org/f? g.fi/h! i.se/j; k.de/l:',
        'https://a.com/(b.org/c)',
    ]
    for text in cases:
        _, spans = mm.mask_markdown_with_spans(text)
        expected = _ref_bare_urls(text)
        assert list(spans) == expected, text[:80]


def test_footnote_def_gate_keeps_regex_bracket_caret():
    text = 'Sääntö [^regex]\n[^fn]: selitys\n    jatkorivi\n'
    masked, spans = mm.mask_markdown_with_spans(text)
    assert len(masked) == len(text)
    assert '[^regex]' not in masked
    assert 'selitys' not in masked
    assert 'jatkorivi' not in masked
    assert spans

    no_def = 'Sääntö [^regex] ilman kaksoispistettä.\n'
    masked2, spans2 = mm.mask_markdown_with_spans(no_def)
    assert '[^regex]' not in masked2
    assert 'ilman' in masked2
    assert spans2 == ((no_def.index('[^regex]'), no_def.index('[^regex]') + len('[^regex]')),)


def test_bare_url_gate_parity_repo_markdown():
    root = Path(__file__).resolve().parent.parent
    md_files = [root / 'README.md', root / 'TODO.md', root / 'CHANGELOG.md']
    md_files += sorted((root / 'docs').glob('*.md'))
    for path in md_files:
        if not path.exists():
            continue
        text = path.read_text(encoding='utf-8')
        masked, spans = mm.mask_markdown_with_spans(text)
        assert len(masked) == len(text), path.name
        assert masked.count('\n') == text.count('\n'), path.name
        for start, end in _ref_bare_urls(text):
            assert (start, end) in spans, f'{path.name}: missing {(start, end)}'
        step = max(1, len(text) // 100)
        suggs = [
            Suggestion('TYPO_PAREN_SPACE' if i % 2 else 'TYPO_UNIT_SPACE',
                       'style', 'warning', p, min(len(text), p + 3), 'm', [])
            for i, p in enumerate(range(0, len(text), step))
        ]
        # Merged/unmerged equivalence check via filter_masked_suggestions
        kept = mm.filter_masked_suggestions(suggs, spans)
        assert all(not (s.start < end and start < s.end) for s in kept for start, end in spans)


def _ref_scan_inline_code(text):
    """Reference implementation matching the pre-Bolt-#7 _scan_inline_code algorithm."""
    spans = []
    n = len(text)
    pos = 0
    while pos < n:
        nl = text.find('\n', pos)
        line_end = n if nl < 0 else nl
        first_bt = text.find('`', pos, line_end)
        if first_bt >= 0:
            runs = []
            by_len = {}
            p = first_bt
            while p < line_end:
                q = p
                while q < line_end and text[q] == '`':
                    q += 1
                rlen = q - p
                by_len.setdefault(rlen, []).append(len(runs))
                runs.append((p, rlen))
                p = text.find('`', q, line_end)
                if p < 0:
                    break
            next_ptr = {}
            i = 0
            while i < len(runs):
                rstart, rlen = runs[i]
                lst = by_len[rlen]
                pi = next_ptr.get(rlen, 0)
                while pi < len(lst) and lst[pi] <= i:
                    pi += 1
                if pi < len(lst):
                    close_idx = lst[pi]
                    spans.append((rstart, runs[close_idx][0] + rlen))
                    next_ptr[rlen] = pi + 1
                    i = close_idx + 1
                else:
                    next_ptr[rlen] = pi
                    i += 1
        pos = n if nl < 0 else nl + 1
    return spans


def test_inline_code_scanner_parity_edge_cases_and_repo():
    unclosed_100k = ''.join(('`' * k + 'x') for k in range(1, 455))[:102400]
    adv_line = ' '.join(('`x`', '``yy``', '```zzz```', '````w', '`a ', '``b ', '`````c````` ')) + '\n'
    backtick_runs_100k = (adv_line * ((102400 // len(adv_line)) + 1))[:102400]
    cases = [
        '',
        'no backticks here',
        '`',
        '``',
        '```',
        '`unclosed',
        '``unclosed',
        '```unclosed',
        '`a`',
        '`a` `b` `c',
        '`` `code` ``',
        '``` `` `x` `` ```',
        '````w `a ``b `````c````` ',
        '````w `a ``b `````c`````',
        '`a ``b ```c `b`` `a`',
        '``a `b` ``c`',
        '```a `b` ``c`` `d```',
        '`a\r\n`b`',
        'eka `koodi` \r\ntoka `` `sisällä` ``\r\n',
        'äöå 😀 `emoji 🚀 ja ääkköset` ✅ `` ``ä`` ``',
        backtick_runs_100k,
        unclosed_100k,
    ]
    root = Path(__file__).resolve().parent.parent
    cases.extend(p.read_text(encoding='utf-8') for p in sorted(root.rglob('*.md')) if '.git' not in p.parts)

    for text in cases:
        got = []
        mm._scan_inline_code(text, lambda a, b, out=got: out.append((a, b)))
        expected = _ref_scan_inline_code(text)
        assert got == expected, f'mismatch on len={len(text)} sample={text[:60]!r}'
        masked, spans = mm.mask_markdown_with_spans(text)
        assert len(masked) == len(text)
        assert masked.count('\n') == text.count('\n')
        assert masked.count('\r') == text.count('\r')
        for s, e in expected:
            assert (s, e) in spans
