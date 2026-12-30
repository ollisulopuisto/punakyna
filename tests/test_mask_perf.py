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
