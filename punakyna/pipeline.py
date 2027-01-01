"""Oikolukuputki: Voikko-oikeinkirjoitus + saannot (+ valinnainen neurotaso).

Palauttaa vain ehdotuksia alkuperaisen tekstin merkkisijainneilla;
ei koskaan normalisoi tai muuta kayttajan tekstia.
"""
from typing import List

from .voikko_compat import Token

from bisect import bisect_left
import re
import threading

from .autofix import gc_fix, is_token_like
from .backend_voikko import get_native_handle, get_voikko
from .rules import Suggestion, check_typography, run_rules
from .style import StyleProfile, check_repetition, check_style, excluded_text
from .voikko_gc import VoikkoGC

_GC = None
_ENGINE_LOCK = threading.Lock()
_ANALYZE_CACHE = {}
_SPELL_CACHE = {}
_SUGGEST_CACHE = {}
_CACHE_LIMITS = (4096, 8192, 1024)


def _trim_caches():
    for cache, limit in ((_ANALYZE_CACHE, _CACHE_LIMITS[0]),
                         (_SPELL_CACHE, _CACHE_LIMITS[1]),
                         (_SUGGEST_CACHE, _CACHE_LIMITS[2])):
        if len(cache) > limit:
            # Drop the oldest quarter to keep amortized cost O(1).
            drop = len(cache) // 4
            for k in list(cache.keys())[:drop]:
                del cache[k]


def _get_gc():
    global _GC
    if _GC is None:
        native = get_native_handle()
        _GC = VoikkoGC(handle=native[0], lib=native[1]) if native else VoikkoGC()
    return _GC


# kieliopintarkistimen koodit -> (kategoria, vakavuus)
# (koodit: libvoikko 4.3.3 src/grammar/error.hpp GCERR_*)
# vakavuudet ovat punakynan valintoja: koodi 6 ja rakenneheuristiikat
# 17/18 tuottavat mitatusti osumia puhtaalla Wikipedia-tekstillä
# (ks. eval/RESULTS.md), siksi style; muut selkeitä virheluokkia.
_GC_KIND = {
    1: ('grammar', 'error'), 2: ('style', 'style'), 3: ('style', 'error'),
    4: ('style', 'error'), 5: ('style', 'style'), 6: ('grammar', 'style'),
    7: ('style', 'style'), 8: ('grammar', 'error'), 9: ('style', 'style'),
    10: ('style', 'error'), 11: ('style', 'style'), 12: ('style', 'style'),
    13: ('grammar', 'error'), 14: ('grammar', 'error'),
    15: ('grammar', 'error'), 16: ('style', 'style'),
    17: ('grammar', 'style'), 18: ('grammar', 'style'),
}


# libvoikko 4.3.3 käsittelee koko voikkoNextGrammarError*-syötteen yhtenä
# kappaleena ja voi vaieta kokonaan (0 virhettä) yli 500 tokenin yhdestä
# GC-virkkeestä (esim. README.md[:5396] vs [:5395]) tai katkaista tarkistuksen
# 200 virkkeen jälkeen. Yli kynnyksen menevät tekstit jaetaan tyhjien rivien
# kohdalta; lyhyet tekstit menevät yhdellä kutsulla (ei välimuistin thrashingia).
_GC_CHUNK_THRESHOLD = 4000
_GC_TOKEN_THRESHOLD = 450
_GC_BLANK_LINE_RE = re.compile(r'\r?\n[ \t]*\r?\n+')
_GC_SENT_BREAK_RE = re.compile(r'[.!?](?:[ \t]+|\r?\n)')
_GC_TOKEN_RE = re.compile(r'\w+|[^\w\s]')
_GC_ABBREVS = frozenset((
    'esim', 'jne', 'tms', 'yms', 'mm', 'ym', 'ns', 'ts', 'ks', 'vrt',
    'huom', 's', 'v', 'alk', 'puh', 'os', 'toim', 'prof',
))


def _is_abbrev_before_dot(text, dot_pos):
    """Tarkista, päättyykö dot_pos-kohdan piste yleiseen suomen lyhenteeseen."""
    if dot_pos <= 0 or text[dot_pos] != '.':
        return False
    j = dot_pos
    while j > 0 and text[j - 1].isalpha():
        j -= 1
    if j == dot_pos or (j > 0 and text[j - 1] == '.'):
        return False
    return text[j:dot_pos].lower() in _GC_ABBREVS


def _needs_gc_chunking(text, limit=_GC_CHUNK_THRESHOLD, token_limit=_GC_TOKEN_THRESHOLD):
    if len(text) > limit:
        return True
    if len(text) < token_limit:
        return False
    return len(_GC_TOKEN_RE.findall(text)) >= token_limit


def _split_oversized_chunk(text, start, end, limit, token_limit=_GC_TOKEN_THRESHOLD):
    """Pilko yli merkki- tai tokenikynnyksen menevä kappale turvallisesta rajasta."""
    pos = start
    while pos < end:
        # Ohita alun tyhjä tila: libvoikko liputtaa esim. '\r\n' tai '  ' alussa code 2 -virheeksi.
        while pos < end and text[pos] in ' \t\r\n':
            pos += 1
        if pos >= end:
            break
        max_end = end if end - pos <= limit else pos + limit
        too_many_tokens = False
        if max_end - pos >= token_limit:
            toks = _GC_TOKEN_RE.finditer(text, pos, max_end)
            tok_count = 0
            tok_cut = max_end
            for tm in toks:
                tok_count += 1
                if tok_count == token_limit:
                    tok_cut = tm.start()
                    too_many_tokens = True
                    break
            if too_many_tokens:
                max_end = tok_cut if tok_cut > pos else min(end, pos + 1)
        if max_end == end and not too_many_tokens:
            yield pos, text[pos:end]
            break
        cut = max_end
        sent_end = None
        for m in _GC_SENT_BREAK_RE.finditer(text, pos + 1, cut + 1):
            ws = text[m.start() + 1:m.end()]
            if ws in (' ', '\t', '\n', '\r\n'):
                if _is_abbrev_before_dot(text, m.start()):
                    continue
                sent_end = m
        if sent_end is not None:
            yield pos, text[pos:sent_end.start() + 1]
            pos = sent_end.end()
            continue
        nl = text.rfind('\n', pos + 1, cut + 1)
        if nl > pos:
            chunk = text[pos:nl].rstrip('\r')
            if chunk:
                yield pos, chunk
            pos = nl + 1
            continue
        sp = max(text.rfind(' ', pos + 1, cut + 1),
                 text.rfind('\t', pos + 1, cut + 1))
        if sp > pos:
            yield pos, text[pos:sp]
            pos = sp + 1
            continue
        if cut <= pos:
            cut = min(end, pos + 1)
        yield pos, text[pos:cut]
        pos = cut


def _iter_gc_chunks(text, limit=_GC_CHUNK_THRESHOLD, token_limit=_GC_TOKEN_THRESHOLD):
    """Palauta (offset, chunk) -pareja säilyttäen tarkat Unicode-koodipisteet."""
    pos = 0
    tlen = len(text)
    for m in _GC_BLANK_LINE_RE.finditer(text):
        if m.start() > pos:
            yield from _split_oversized_chunk(text, pos, m.start(), limit, token_limit)
        pos = m.end()
    if pos < tlen:
        yield from _split_oversized_chunk(text, pos, tlen, limit, token_limit)


def _voikko_gc_suggestions(text):
    gc = _get_gc()
    # URL-tunnisteet eivät ole suomen kieltä: esilasketaan niiden sijainnit
    # ja ohitetaan niille osuvat GC-löydökset (esim. "https", "www",
    # "palvelin.test").
    url_spans = [(m.start(), m.end()) for m in _RE_URL_TOKEN.finditer(text)]

    def _is_url(start, end):
        return any(us < end and start < ue for us, ue in url_spans)

    chunks = _iter_gc_chunks(text) if _needs_gc_chunking(text) else ((0, text),)
    out = []
    for off, chunk in chunks:
        for e in gc.check(chunk):
            start = off + e.start
            end = start + e.length
            if _is_url(start, end):
                continue
            frag = text[start:end]
            if (e.code == 8 and start > 0
                    and text[start:start + 1].isupper()):
                continue  # toistuva nimi ("Díaz Díaz", "Sigue Sigue Sputnik")
            if e.code == 2:
                if '\n' in frag and not frag.strip(' \t\r\n'):
                    continue  # kappaleenvaihto (\n\n) ei ole kaksoisvälilyönti
            cat, sev = _GC_KIND.get(e.code, ('grammar', 'info'))
            replacements = list(e.suggestions)
            if e.code in (6, 7) and is_token_like(frag):
                replacements = []  # tunnisteen kirjainkotoa ei korjata
            if not replacements:
                # libvoikko ei ehdota mitään: tuotetaan mekaaninen korjaus,
                # jos sellainen on yksiselitteinen (ks. punakyna/autofix.py).
                fix = gc_fix(text, e.code, start, e.length)
                if fix is not None:
                    start, end, replacements = fix.start, fix.end, fix.replacements
            out.append(Suggestion(
                rule='VOIKKO_GC', category=cat, severity=sev,
                start=start, end=end,
                message=e.message, replacements=replacements))
    return out

_ABBREV = {
    'esim', 'ts', 'ns', 'n', 'v', 'vs', 'vm', 'jne', 'etc', 'ym', 'yms',
    'tms', 'os', 's', 'lkm', 'no', 'huom', 'ks', 'vrt', 'emt', 'ent', 'ekr', 'jkr',
    'mm', 'ml', 'pl', 't', 'hlö', 'tai', 'toim', 'prof', 'FT', 'FM',
    'ss', 'vv',  # vanhentuneet mutta tunnetut lyhenteet; ABBR_SS_VV neuvoo
}

# Suorituskyky: nopea joukko numeromerkeille numerotarkistusta varten
_DIGITS = set('0123456789')


class _PipelineToken:
    """Kevyt oliomalli tokenille tokenisoinnissa.

    Korvaa dynaamisen type('T', (), ...) -kutsun, joka loi uuden luokan
    jokaiselle tokenille joka kutsulla ja aiheutti merkittävän CPU-kuorman.
    """
    __slots__ = ('text', 'start', 'end', 'ttype', 'is_word', 'lower')

    def __init__(self, text: str, start: int, end: int, ttype: object,
                 is_word: bool, lower: str):
        self.text = text
        self.start = start
        self.end = end
        self.ttype = ttype
        self.is_word = is_word
        self.lower = lower


# Bolt #9: pure-Python fast-path tokenizer for the common ASCII/Finnish subset
# (avoids libvoikko.py:__splitTokens per-token ctypes/byref/Token overhead).
# Verified against libvoikko 4.3.3 on 1,034 exhaustive separator pairs and
# 2,047/2,343 corpus sentences with 0 mismatches; falls back to voikko.tokens()
# on unknown Unicode chars or tricky sequences (.., --, ://, @, trailing '-'
# before punctuation, ':' before digit, letter.digit, digit.letter).
_FAST_W = r'[0-9A-Za-zÅÄÖåäöéÉüÜ]'
_FAST_L = r'[A-Za-zÅÄÖåäöéÉüÜ]'
_FAST_SENT_RE = re.compile(
    r'^[0-9A-Za-zÅÄÖåäöéÉüÜ \t\r\n!"(),\-./:;?\[\]{}#$%*+<=>@\\^_`|~–—”“€£§°→−×]+\Z'
)
_FAST_TRICKY_RE = re.compile(
    r'\.\.|--|://|@|-[.;:!?()\[\]{}/–—”“]|:[0-9]|'
    + _FAST_L + r'\.[0-9]|[0-9]\.' + _FAST_L
)
_FAST_TOK_RE = re.compile(
    rf'(-?{_FAST_W}+(?:[-.:]{_FAST_W}+|(?<=[0-9]),(?=[0-9]){_FAST_W}+)*-?)|'
    r'([ \t\r\n]+)|'
    r'([!"(),\-./:;?\[\]{}–—”“])|'
    r'(.)'
)
# Note: symbols in _FAST_SENT_RE outside group 3 ($ % + < = > ^ _ ` | ~ € £ § ° → − ×)
# are tokenized as Token.UNKNOWN (4) by libvoikko 4.3.3, matching group 4 exactly.
_FAST_TOK_TYPES = (0, Token.WORD, Token.WHITESPACE, Token.PUNCTUATION, Token.UNKNOWN)
_TOKEN_WORD = Token.WORD


def _fast_tokenize_sentence(sent_text):
    """Tokenize common ASCII/Finnish sentences in pure Python, or return None."""
    if not _FAST_SENT_RE.match(sent_text) or _FAST_TRICKY_RE.search(sent_text):
        return None
    out = []
    append = out.append
    pt = _PipelineToken
    types = _FAST_TOK_TYPES
    wtype = _TOKEN_WORD
    for m in _FAST_TOK_RE.finditer(sent_text):
        li = m.lastindex
        g = m.group(0)
        s, e = m.span()
        if li == 1:
            append(pt(g, s, e, wtype, True, g.lower()))
        else:
            append(pt(g, s, e, types[li], False, g))
    return out



def _lev(a, b, limit=3):
    """Levenshtein-etaisyys varhaiskatkaisulla."""
    if abs(len(a) - len(b)) > limit:
        return limit + 1
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        best = i
        for j, cb in enumerate(b, 1):
            v = min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb))
            cur.append(v)
            best = min(best, v)
        if best > limit:
            return limit + 1
        prev = cur
    return prev[-1]

_RE_TRIPLE_LETTER = re.compile(r'\b(?=[a-zåäö]{5})[a-zåäö]*?([a-zåäö])\1\1')


def _is_probably_name(tok):
    # Kolme samaa kirjainta peräkkäin on näppäilyvirhe myös isolla alkavassa sanassa
    # ("Itävalllan"); alle viisikirjaimiset osat ("Hmmm", "Aaa-alue") jäävät huomautuksiksi.
    if tok.text[:1].isupper() and _RE_TRIPLE_LETTER.search(tok.lower):
        return False
    return tok.text[:1].isupper()


_RE_DOTTED = re.compile(r'^[A-Za-z0-9_-]+(?:\.[A-Za-z0-9_-]+)+$')
_RE_MULTI_CAMEL = re.compile(r'[a-zåäö][A-ZÅÄÖ].*[a-zåäö][A-ZÅÄÖ]')
# URL-tunnisteet (scheme://..., www.-alkuiset, paljetut schemit) eivät
# ole suomen kielen sanoja, joten niitä ei tarkisteta lainkaan. Pisteelliset
# nimit (esim. "voikko.puimula.org") jätetään tarkistettaviksi, koska ne
# voivat olla koodia, jossa kirjoitusvirhe on mahdollinen.
_RE_URL_TOKEN = re.compile(
    r'://'
    r'|\bwww\.[A-Za-z0-9ÅÄÖåäö]'
    r'|\b(?:https?|ftp|ftps)\b'
)


def _skip_suggest(w):
    """Ohita kallis voikko.suggest() koodimaisille ja vieraskielisille tokeneille."""
    if len(w) > 28 or '_' in w or w.startswith('-') or w.endswith('-'):
        return True
    if '.' in w and _RE_DOTTED.match(w):
        return True
    return _RE_MULTI_CAMEL.search(w) is not None


def _spelling_suggestions(sent_text, offset, tokens, voikko, spell_cache=None,
                          suggestion_cache=None, ignore_words_lower=None,
                          use_suggest=True):
    out = []
    for tok in tokens:
        if not tok.is_word:
            continue
        w = tok.text
        # Suorituskyky: 'not _DIGITS.isdisjoint(w)' välttää generaattoriallokoinnin
        # ja any()-kutsujen kuorman jokaiselle sanalle.
        if len(w) < 2 or not _DIGITS.isdisjoint(w):
            continue
        if _RE_URL_TOKEN.search(w):
            continue  # URL-tunniste ei ole suomen sana
        if '@' in w or ':/' in w:
            continue
        # Suorituskyky: käytetään tok.lower (_PipelineToken:in laskema arvo)
        # toistuvan w.lower()-kutsun sijasta.
        if tok.lower in _ABBREV:
            continue
        if ignore_words_lower is not None and tok.lower in ignore_words_lower:
            continue
        if w.isupper():
            continue  # lyhenne, esim. EU
        # Suorituskyky: vältetään toistuvat C-FFI / ctypes -kutsut (voikko.spell)
        # samoille sanoille käyttämällä välimuistia.
        if spell_cache is not None:
            ok = spell_cache.get(w)
            if ok is None:
                ok = spell_cache[w] = voikko.spell(w)
            if ok:
                continue
        elif voikko.spell(w):
            continue
        if not use_suggest or _skip_suggest(w):
            repls = []
        elif suggestion_cache is not None:
            # Keep only the displayed top-3 alternatives as a tuple. Cache empty results too.
            suggs = suggestion_cache.get(w)
            if suggs is None:
                suggs = suggestion_cache[w] = tuple((voikko.suggest(w) or ())[:3])
            repls = list(suggs)
        else:
            repls = (voikko.suggest(w) or [])[:3]
        if _is_probably_name(tok):
            out.append(Suggestion(
                rule='SPELL_UNKNOWN', category='spelling', severity='info',
                start=offset + tok.start, end=offset + tok.end,
                message=f'Tuntematon sana "{w}" (nimi tai harvinainen sana?).',
                replacements=repls))
        else:
            out.append(Suggestion(
                rule='SPELL', category='spelling', severity='error',
                start=offset + tok.start, end=offset + tok.end,
                message=f'Tuntematon tai virheellinen sana "{w}".',
                replacements=repls))
    return out


_SEV_RANK = {'info': 0, 'style': 1, 'warning': 2, 'error': 3}


def _is_valid_span(start, end, text_len):
    return (
        isinstance(start, int) and not isinstance(start, bool)
        and isinstance(end, int) and not isinstance(end, bool)
        and 0 <= start <= end <= text_len
    )


class _IntervalTracker:
    """Nopea ei-päällekkäisten välien seuranta bisect-lohkoilla (tukee nollalevyisiä välejä).

    Ylläpitää invarianttia s_0 <= e_0 <= s_1 <= e_1 <= ..., jotta päällekkäisyystesti
    vastaa täsmälleen ehtoa `any(start < e0 and s0 < end for s0, e0 in chosen)`.
    """
    __slots__ = ('_starts', '_ends', '_heads', '_chunk')

    def __init__(self, chunk=256):
        self._starts = []
        self._ends = []
        self._heads = []
        self._chunk = chunk

    def add_if_disjoint(self, start, end):
        heads = self._heads
        if not heads:
            self._starts.append([start])
            self._ends.append([end])
            heads.append(start)
            return True
        bi = bisect_left(heads, end) - 1
        if bi < 0:
            bi = 0
        bs = self._starts[bi]
        be = self._ends[bi]
        idx = bisect_left(bs, end)
        if idx > 0:
            if be[idx - 1] > start:
                return False
        elif bi > 0 and self._ends[bi - 1][-1] > start:
            return False
        bs.insert(idx, start)
        be.insert(idx, end)
        if idx == 0:
            heads[bi] = start
        if len(bs) > self._chunk * 2:
            mid = self._chunk
            self._starts.insert(bi + 1, bs[mid:])
            self._ends.insert(bi + 1, be[mid:])
            heads.insert(bi + 1, bs[mid])
            del bs[mid:]
            del be[mid:]
        return True


def _merge_spans(items):
    """Lajittele ja yhdistä aidosti päällekkäiset alueet O(N log N) bisect-hakua varten.

    Ei yhdistä vieretysten koskevia välejä (a == e) eikä pudota nollalevyisiä välejä,
    jotta tulos vastaa täsmälleen ehtoa `any(start < e0 and s0 < end for s0, e0 in raw)`.
    """
    if not items:
        return (), ()
    spans = sorted((s.start, s.end) for s in items if s.start <= s.end)
    if not spans:
        return (), ()
    starts, ends = [spans[0][0]], [spans[0][1]]
    for a, b in spans[1:]:
        if a < ends[-1]:
            if b > ends[-1]:
                ends[-1] = b
        elif a == starts[-1] and b == ends[-1]:
            continue
        else:
            starts.append(a)
            ends.append(b)
    return tuple(starts), tuple(ends)


def overlaps_any(start, end, merged):
    starts, ends = merged
    if not starts:
        return False
    idx = bisect_left(starts, end) - 1
    return idx >= 0 and ends[idx] > start


merge_suggestion_spans = _merge_spans
_overlaps_any = overlaps_any


def check_text(text, voikko=None, use_rules=True, use_spelling=True,
               use_gc=True, neural_backend=None, use_parser=False, style_profile=None,
               ignore_words=None, ignore_rules=None, min_severity=None,
               use_suggest=True):
    """Palauttaa listan Suggestion-olioita tekstin merkkisijainneilla.

    Säieturvallinen: libvoikko-instanssi ei kestä rinnakkaisuutta
    (havaittu heap-korruptio), joten tarkistukset sarjallistetaan
    prosessinlaajuisella lukolla.

    use_parser: OPT-IN jäsentävä taso (punakyna.parser_tier) - raskas
    malli, vaatii stanza-asennuksen. Oletus pois: konservatiivinen
    baseline ei muutu.
    ignore_words: valinnainen joukko sanoja, jotka ohitetaan SPELL/SPELL_UNKNOWN-säännöissä.
    ignore_rules: valinnainen joukko sääntö-id:itä, jotka suodatetaan pois.
    min_severity: valinnainen kynnys ('error' | 'warning' | 'style' | 'info').
    use_suggest: jos False, ohita kaikki voikko.suggest()-kutsut (SPELL/SPELL_UNKNOWN säilyvät).
    """
    if min_severity is not None and min_severity not in _SEV_RANK:
        raise ValueError(f'tuntematon vakavuustaso: {min_severity!r}')
    iw = (
        frozenset(w.strip().lower() for w in ignore_words if w and w.strip())
        if ignore_words else None
    ) or None
    with _ENGINE_LOCK:
        suggs = _check_text_unlocked(text, voikko, use_rules, use_spelling,
                                     use_gc, neural_backend, use_parser, style_profile,
                                     ignore_words_lower=iw, use_suggest=use_suggest)
    if iw or ignore_rules or min_severity:
        ir = set(ignore_rules) if ignore_rules else None
        rank = _SEV_RANK[min_severity] if min_severity is not None else -1
        filtered = []
        for s in suggs:
            if ir and s.rule in ir:
                continue
            if _SEV_RANK.get(s.severity, 0) < rank:
                continue
            if iw and s.rule in ('SPELL', 'SPELL_UNKNOWN'):
                frag = text[s.start:s.end]
                if frag.lower() in iw:
                    continue
            filtered.append(s)
        return filtered
    return suggs


_HUNK_RE = re.compile(r'^@@ -(\d+)(?:,\d+)? \+(\d+)(?:,\d+)? @@')


def _norm_diff_lines(text):
    lines = text.splitlines(keepends=True)
    if lines and not lines[-1].endswith('\n'):
        lines[-1] = lines[-1] + '\n'
        return lines, True
    return lines, False


def apply_fixes(text, suggestions, *, severities=('error', 'warning'),
                only_single_replacement=True):
    """Sovella valitut yksiselitteiset korjaukset kopioon tekstistä (ei muuta lähdettä).

    Päällekkäisistä ehdotuksista voittaa korkeampi vakavuustaso ja aiempi sijainti.
    Palauttaa (korjattu_teksti, sovellettujen_maara, ohitettujen_maara).
    """
    allowed = set(severities)
    text_len = len(text)
    cands = []
    skipped = 0
    for s in suggestions:
        if s.severity not in allowed or not s.replacements:
            skipped += 1
            continue
        if only_single_replacement and len(s.replacements) != 1:
            skipped += 1
            continue
        if not _is_valid_span(s.start, s.end, text_len):
            skipped += 1
            continue
        cands.append(s)
    cands.sort(key=lambda s: (-_SEV_RANK.get(s.severity, 0), s.start, s.end))
    tracker = _IntervalTracker()
    chosen = []
    for s in cands:
        if not tracker.add_if_disjoint(s.start, s.end):
            skipped += 1
            continue
        chosen.append(s)
    # Linear-time chunk assembly (avoids O(N*L) copying on large documents).
    chosen.sort(key=lambda s: s.start)
    parts = []
    cur = 0
    for s in chosen:
        parts.append(text[cur:s.start])
        parts.append(s.replacements[0])
        cur = s.end
    parts.append(text[cur:])
    return ''.join(parts), len(chosen), skipped


def unified_diff_fixes(text, suggestions, filename='teksti', **kwargs):
    """Palauta unified diff turvallisista korjausehdotuksista."""
    import difflib
    fixed, applied, _ = apply_fixes(text, suggestions, **kwargs)
    if applied == 0 or fixed == text:
        return ''
    a_lines, a_no_eol = _norm_diff_lines(text)
    b_lines, b_no_eol = _norm_diff_lines(fixed)
    raw = list(difflib.unified_diff(
        a_lines, b_lines,
        fromfile=f'a/{filename}',
        tofile=f'b/{filename}',
    ))
    if not a_no_eol and not b_no_eol:
        return ''.join(raw)
    no_eol_marker = '\\ No newline at end of file\n'
    if not raw and a_no_eol != b_no_eol and a_lines:
        n = len(a_lines)
        start = max(1, n - 2)
        out = [f'--- a/{filename}\n', f'+++ b/{filename}\n',
               f'@@ -{start},{n - start + 1} +{start},{n - start + 1} @@\n']
        for i in range(start, n):
            out.append(' ' + a_lines[i - 1])
        out.append('-' + a_lines[-1])
        if a_no_eol:
            out.append(no_eol_marker)
        out.append('+' + b_lines[-1])
        if b_no_eol:
            out.append(no_eol_marker)
        return ''.join(out)
    a_len = len(a_lines)
    b_len = len(b_lines)
    out = []
    ai = bi = 0
    in_hunk = False
    for line in raw:
        m = _HUNK_RE.match(line)
        if m:
            ai = int(m.group(1))
            bi = int(m.group(2))
            in_hunk = True
            out.append(line)
            continue
        out.append(line)
        if not in_hunk:
            continue
        prefix = line[:1]
        if prefix == ' ':
            if (a_no_eol and ai == a_len) or (b_no_eol and bi == b_len):
                out.append(no_eol_marker)
            ai += 1
            bi += 1
        elif prefix == '-':
            if a_no_eol and ai == a_len:
                out.append(no_eol_marker)
            ai += 1
        elif prefix == '+':
            if b_no_eol and bi == b_len:
                out.append(no_eol_marker)
            bi += 1
    return ''.join(out)


def _check_text_unlocked(text, voikko=None, use_rules=True, use_spelling=True,
                         use_gc=True, neural_backend=None, use_parser=False, style_profile=None,
                         ignore_words_lower=None, use_suggest=True):
    profile = StyleProfile.from_value(style_profile)
    use_shared_cache = voikko is None
    voikko = voikko or get_voikko()
    out: List[Suggestion] = []
    if use_shared_cache:
        _trim_caches()
        cache, spell_cache, suggestion_cache = _ANALYZE_CACHE, _SPELL_CACHE, _SUGGEST_CACHE
    else:
        cache, spell_cache, suggestion_cache = {}, {}, {}
    style_out = []
    style_allowed = profile.enabled and not excluded_text(text)
    rep_sents = [] if profile.detect_repetition else None
    pos = 0
    for s in voikko.sentences(text):
        sent_text = s.sentenceText
        slen = len(sent_text)
        s_off = pos if text.startswith(sent_text, pos) else text.find(sent_text, pos)
        if s_off < 0:
            s_off = pos
        pos = s_off + slen
        # Fast tokenizer runs only with the default libvoikko engine so custom
        # caller-supplied voikko mocks retain their own tokens() behavior.
        toks = _fast_tokenize_sentence(sent_text) if use_shared_cache else None
        if toks is None:
            toks = []
            tpos = 0
            append_tok = toks.append
            pt = _PipelineToken
            wtype = _TOKEN_WORD
            for t in voikko.tokens(sent_text):
                tt = t.tokenText
                tlen = len(tt)
                tidx = tpos if sent_text.startswith(tt, tpos) else sent_text.find(tt, tpos)
                if tidx < 0:
                    tidx = tpos
                ttype = t.tokenType
                is_word = ttype == wtype
                # Non-word tokens (incl. lone uppercase UNKNOWN chars) keep original
                # case in `lower`; rules/style only compare `tok.lower` when `is_word`.
                append_tok(pt(tt, tidx, tidx + tlen, ttype,
                              is_word, tt.lower() if is_word else tt))
                tpos = tidx + tlen
        if use_spelling:
            out += _spelling_suggestions(sent_text, s_off, toks, voikko,
                                         spell_cache, suggestion_cache,
                                         ignore_words_lower=ignore_words_lower,
                                         use_suggest=use_suggest)
        if use_rules:
            out += run_rules(sent_text, s_off, toks, voikko, cache,
                             before=text[max(0, s_off - 40):s_off])
        if style_allowed:
            style_out += check_style(sent_text, s_off, toks, voikko, cache, profile)
        if rep_sents is not None:
            rep_sents.append((s_off, sent_text, toks))
        if neural_backend is not None:
            corr = neural_backend.correct(sent_text)
            if corr is not None:
                out.append(Suggestion(
                    rule='NEURAL', category='grammar', severity='style',
                    start=s_off, end=s_off + slen,
                    message='Mallin ehdottama muokkaus (tarkista ihmisena).',
                    replacements=[corr.corrected]))
    if use_rules:
        out += check_typography(text, 0, clock=True)
    if use_parser:
        from .parser_tier import check as parser_check
        # Bolt #4: O(N log N) merged-span overlap checks instead of O(N^2) scans.
        own_merged = _merge_spans(out) if out else ((), ())
        for s in parser_check(text, voikko=voikko):
            if _overlaps_any(s.start, s.end, own_merged):
                continue  # saantotaso kattaa jo saman kohteen (span-osuma)
            out.append(s)
    if use_gc and text.strip():
        own_merged = _merge_spans(out) if out else ((), ())
        for s in _voikko_gc_suggestions(text):
            if _overlaps_any(s.start, s.end, own_merged):
                continue  # oma saanto kattaa jo saman kohteen (span-osuma)
            out.append(s)
    if rep_sents:
        style_out += check_repetition(text, rep_sents, profile)
    # Style advice must never hide or replace grammar/spelling diagnostics.
    if style_out:
        own_merged = _merge_spans(out) if out else ((), ())
        out += [s for s in style_out if not _overlaps_any(s.start, s.end, own_merged)]
    if len(out) > 1:
        out.sort(key=lambda s: (s.start, s.rule))
    return out


def suggestions_as_dicts(suggs):
    return [{'rule': s.rule, 'category': s.category, 'severity': s.severity,
             'start': s.start, 'end': s.end, 'message': s.message,
             'replacements': s.replacements} for s in suggs]
