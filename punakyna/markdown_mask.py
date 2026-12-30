"""Markdown-maskeri: peittää koodilohkot, URL:t, alaviitteet, taulukon
erotinrivit, HTML-kommentit ja YAML-otsakkeen samanpituisilla välilyönneillä,
jotta kaikki merkkisijainnit alkuperäiseen tekstiin säilyvät täsmälleen ennallaan."""
from bisect import bisect_left
import re

_RE_FRONTMATTER = re.compile(r'\A---[ \t]*\r?\n(?:.*?\r?\n)?---[ \t]*(?:\r?\n|\Z)', re.S)
_RE_LIST_MARKER = re.compile(r'^[ ]{0,3}(?:[-*+][ \t]+|\d+[.)][ \t]+|[-*+]$|\d+[.)]$)')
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


def _scan_html_comments(text, add):
    """O(n) HTML-kommenttien (<!-- ... -->) skanneri ilman regex-backtrackingiä."""
    pos = 0
    while True:
        start = text.find('<!--', pos)
        if start < 0:
            break
        end = text.find('-->', start + 4)
        if end < 0:
            break
        add(start, end + 3)
        pos = end + 3


def _scan_fences(text, add):
    """O(n) koodiaitojen (``` / ~~~) skanneri; peittää myös sulkemattomat lohkot loppuun."""
    fenced_ranges = []
    n = len(text)
    pos = 0
    fence_char = None
    fence_len = 0
    fence_start = 0
    while pos < n:
        nl = text.find('\n', pos)
        line_end = n if nl < 0 else nl
        next_pos = n if nl < 0 else nl + 1
        # CommonMark: 0-3 johtavaa välilyöntiä ennen koodiaitaa (4+ on sisennetty koodilohko).
        p = pos
        while p < line_end and p - pos < 3 and text[p] == ' ':
            p += 1
        if fence_char is None:
            if p < line_end and text[p] in ('`', '~'):
                ch = text[p]
                q = p
                while q < line_end and text[q] == ch:
                    q += 1
                run_len = q - p
                if run_len >= 3 and (ch == '~' or '`' not in text[q:line_end]):
                    fence_char = ch
                    fence_len = run_len
                    fence_start = pos
        else:
            if p < line_end and text[p] == fence_char:
                q = p
                while q < line_end and text[q] == fence_char:
                    q += 1
                if q - p >= fence_len and not text[q:line_end].strip(' \t\r'):
                    add(fence_start, line_end)
                    fenced_ranges.append((fence_start, line_end))
                    fence_char = None
        pos = next_pos
    if fence_char is not None:
        add(fence_start, n)
        fenced_ranges.append((fence_start, n))
    return fenced_ranges


def _scan_inline_code(text, add):
    """O(n) rivikohtainen inline-koodiskanneri (tukee sisäkkäisiä backtick-pituuksia)."""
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
                ridx = len(runs)
                runs.append((p, rlen))
                lst = by_len.get(rlen)
                if lst is None:
                    by_len[rlen] = [ridx]
                else:
                    lst.append(ridx)
                p = text.find('`', q, line_end)
                if p < 0:
                    break
            if len(runs) >= 2:
                next_ptr = {}
                i = 0
                nr = len(runs)
                while i < nr:
                    rstart, rlen = runs[i]
                    lst = by_len[rlen]
                    pi = next_ptr.get(rlen, 0)
                    ll = len(lst)
                    while pi < ll and lst[pi] <= i:
                        pi += 1
                    next_ptr[rlen] = pi
                    if pi < ll:
                        close_idx = lst[pi]
                        cstart, _ = runs[close_idx]
                        add(rstart, cstart + rlen)
                        next_ptr[rlen] = pi + 1
                        i = close_idx + 1
                    else:
                        i += 1
        pos = n if nl < 0 else nl + 1


def _scan_indented_code(text, add, fenced_ranges):
    """O(n) sisennettyjen koodilohkojen skanneri (4 välilyöntiä tai tab tyhjän rivin jälkeen).

    Säilyttää listakohtien sisennetyt jatkokappaleet peittämättä.
    """
    n = len(text)
    pos = 0
    prev_was_blank = True
    in_list_item = False
    code_start = -1
    code_end = -1
    fi = 0
    nf = len(fenced_ranges)
    while pos < n:
        nl = text.find('\n', pos)
        line_end = n if nl < 0 else nl
        next_pos = n if nl < 0 else nl + 1
        while fi < nf and fenced_ranges[fi][1] < pos:
            fi += 1
        if fi < nf and fenced_ranges[fi][0] <= pos <= fenced_ranges[fi][1]:
            if code_start >= 0:
                add(code_start, code_end)
                code_start = -1
            prev_was_blank = False
            in_list_item = False
            pos = next_pos
            continue
        content_end = line_end - 1 if line_end > pos and text[line_end - 1] == '\r' else line_end
        is_blank = (content_end == pos) or not text[pos:content_end].strip(' \t')
        is_indented = (
            (content_end - pos >= 4 and text[pos:pos + 4] == '    ')
            or (content_end > pos and text[pos] == '\t')
        )
        if code_start >= 0:
            if is_blank:
                # Tyhjä rivi voi kuulua koodilohkoon vain, jos sitä seuraa lisää sisennettyjä rivejä.
                prev_was_blank = True
                pos = next_pos
                continue
            if is_indented:
                code_end = content_end
                prev_was_blank = False
                pos = next_pos
                continue
            add(code_start, code_end)
            code_start = -1
        if is_blank:
            prev_was_blank = True
            pos = next_pos
            continue
        if is_indented and prev_was_blank and not in_list_item:
            code_start = pos
            code_end = content_end
            prev_was_blank = False
            pos = next_pos
            continue
        line = text[pos:content_end]
        if _RE_LIST_MARKER.match(line):
            in_list_item = True
        elif prev_was_blank and not is_indented:
            in_list_item = False
        prev_was_blank = False
        pos = next_pos
    if code_start >= 0:
        add(code_start, code_end)


def _blank_segment(seg):
    if '\n' not in seg and '\r' not in seg:
        return ' ' * len(seg)
    return '\n'.join(
        '\r'.join(' ' * len(part) for part in ln.split('\r'))
        if '\r' in ln else ' ' * len(ln)
        for ln in seg.split('\n')
    )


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
    fenced_ranges = _scan_fences(text, add) if ('```' in text or '~~~' in text) else ()
    if '<!--' in text:
        _scan_html_comments(text, add)
    if '`' in text:
        _scan_inline_code(text, add)
    if '    ' in text or '\t' in text:
        _scan_indented_code(text, add, fenced_ranges)
    for trig, pat in (
        ('<http' in text, _RE_AUTOLINK),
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
        parts.append(_blank_segment(text[a:e]))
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
