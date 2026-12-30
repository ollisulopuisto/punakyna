"""Markdown-maskeri: peittää koodilohkot, URL:t, alaviitteet, taulukon
erotinrivit, HTML-kommentit ja YAML-otsakkeen samanpituisilla välilyönneillä,
jotta kaikki merkkisijainnit alkuperäiseen tekstiin säilyvät täsmälleen ennallaan."""
from bisect import bisect_left
import re

_RE_FRONTMATTER = re.compile(r'\A---[ \t]*\n.*?\n---[ \t]*(?:\n|\Z)', re.S)
_RE_FENCE = re.compile(r'^[ \t]*(`{3,}|~{3,})[^\n]*\n.*?^[ \t]*\1[ \t]*$', re.M | re.S)
_RE_HTML_COMMENT = re.compile(r'<!--.*?-->', re.S)
_RE_INLINE_CODE = re.compile(r'(`+)([^`\n]+?)\1')
_RE_MD_LINK_TARGET = re.compile(r'(!?\[[^\]\n]*\])\(([^)\n]+)\)')
_RE_HTML_TAG = re.compile(r'</?[A-Za-z][^>\n]*>')
_RE_AUTOLINK = re.compile(r'<https?://[^>\s]+>')
_RE_FOOTNOTE_DEF = re.compile(
    r'^[ ]{0,3}\[\^[^\]\s]+\]:[^\n]*(?:\n(?:[ ]{4}|\t)[ \t]*\S[^\n]*)*', re.M
)
_RE_FOOTNOTE_REF = re.compile(r'\[\^[^\]\s]+\]')
_RE_TABLE_DELIM = re.compile(
    r'^[ \t]*(?:\|[ \t]*:?-{1,}:?[ \t]*(?:\|[ \t]*:?-{1,}:?[ \t]*)*\|'
    r'|(?:\|[ \t]*)?:?-{1,}:?[ \t]*(?:\|[ \t]*:?-{1,}:?[ \t]*)+\|?)[ \t]*$',
    re.M,
)
_RE_BARE_URL = re.compile(
    r'(?<!//)(?<![\w.@/-])'
    r'(?:[a-zA-Z0-9](?:[a-zA-Z0-9-]*[a-zA-Z0-9])?\.)+[a-zA-Z]{2,}'
    r'/[^\s<>"\'()\[\]`]*'
)
_RE_BARE_URL_GATE = re.compile(r'\.[a-zA-Z]{2,}/')
_HOST_CHARS = 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789.-'


_MASK_BORDER_RULES = frozenset((
    'TYPO_PAREN_SPACE', 'TYPO_SPACE_BEFORE_PUNCT', 'TYPO_PUNCT_SPACE',
    'PUNCT_COMMA_SPACE', 'TYPO_DASH_HYPHEN', 'TYPO_QUOTE_MARK', 'VOIKKO_GC',
))


def _merge_sorted(spans):
    ordered = sorted(spans)
    starts = [ordered[0][0]]
    ends = [ordered[0][1]]
    for a, e in ordered[1:]:
        if a <= ends[-1]:
            if e > ends[-1]:
                ends[-1] = e
        else:
            starts.append(a)
            ends.append(e)
    return starts, ends


def mask_markdown_with_spans(text):
    """Palauta (maskattu_teksti, peitetyt_alueet)."""
    if not text:
        return text, ()
    spans = []

    def add(start, end):
        if end > start:
            spans.append((start, end))

    if text.startswith('---'):
        for m in _RE_FRONTMATTER.finditer(text):
            add(m.start(), m.end())
    for trig, pat in (
        ('```' in text or '~~~' in text, _RE_FENCE),
        ('<!--' in text, _RE_HTML_COMMENT),
        ('<http' in text, _RE_AUTOLINK),
        ('`' in text, _RE_INLINE_CODE),
        ('[^' in text and ']:' in text, _RE_FOOTNOTE_DEF),
        ('[^' in text, _RE_FOOTNOTE_REF),
        ('|' in text and '-' in text, _RE_TABLE_DELIM),
    ):
        if trig:
            for m in pat.finditer(text):
                add(m.start(), m.end())
    # Peitä vain linkin/kuvan URL-osa (...), jotta itse linkkiteksti tarkistetaan.
    if '](' in text:
        for m in _RE_MD_LINK_TARGET.finditer(text):
            add(m.start(2), m.end(2))
    if '<' in text and '>' in text:
        for m in _RE_HTML_TAG.finditer(text):
            add(m.start(), m.end())
    # Anchor bare-URL matching on the rare `.tld/` gate (C-level rstrip walks back to host start).
    if '/' in text and '.' in text:
        last_end = 0
        for gm in _RE_BARE_URL_GATE.finditer(text):
            g = gm.start()
            if g < last_end:
                continue
            lo = last_end if g - 64 < last_end else g - 64
            pos = lo + len(text[lo:g].rstrip(_HOST_CHARS))
            while pos == lo and pos > last_end:
                lo = last_end if pos - 255 < last_end else pos - 255
                pos = lo + len(text[lo:pos].rstrip(_HOST_CHARS))
            m = _RE_BARE_URL.match(text, pos)
            if m is None:
                continue
            end = m.end()
            last_end = end
            while end > pos and text[end - 1] in '.,;:!?':
                end -= 1
            add(pos, end)
    if not spans:
        return text, ()
    starts, ends = _merge_sorted(spans)
    parts = []
    cur = 0
    for a, e in zip(starts, ends):
        parts.append(text[cur:a])
        seg = text[a:e]
        parts.append(
            ' ' * len(seg)
            if '\n' not in seg
            else '\n'.join(' ' * len(ln) for ln in seg.split('\n'))
        )
        cur = e
    parts.append(text[cur:])
    return ''.join(parts), tuple(spans)


def mask_markdown(text):
    """Palauta samanpituinen kopio tekstistä, jossa Markdown-syntaksi ja koodi
    on peitetty välilyönneillä (rivinvaihdot säilyttäen)."""
    masked, _ = mask_markdown_with_spans(text)
    return masked


def filter_masked_suggestions(suggestions, spans):
    """Suodata maskattuihin kohtiin tai niiden rajoihin osuvat välimerkki-/välihälytykset."""
    if not spans or not suggestions:
        return suggestions
    starts, ends = _merge_sorted(spans)
    out = []
    for s in suggestions:
        pad = 1 if s.rule in _MASK_BORDER_RULES else 0
        idx = bisect_left(starts, s.end + pad) - 1
        if idx >= 0 and ends[idx] > s.start - pad:
            continue
        out.append(s)
    return out
