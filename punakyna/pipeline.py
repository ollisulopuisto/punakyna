"""Oikolukuputki: Voikko-oikeinkirjoitus + saannot (+ valinnainen neurotaso).

Palauttaa vain ehdotuksia alkuperaisen tekstin merkkisijainneilla;
ei koskaan normalisoi tai muuta kayttajan tekstia.
"""
from typing import List

from .voikko_compat import Token

from bisect import bisect_right
import re
import threading

from .backend_voikko import get_native_handle, get_voikko
from .rules import Suggestion, check_typography, run_rules
from .style import StyleProfile, check_style, excluded_text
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
_GC_BLANK_LINE_RE = re.compile(r'\r?\n[ \t]*\r?\n+')
_GC_SENT_BREAK_RE = re.compile(r'[.!?](?:[ \t]+|\r?\n)')


def _split_oversized_chunk(text, start, end, limit):
    """Pilko yli kynnyksen menevä kappale turvallisesta rajasta tarkoin sijainnein."""
    pos = start
    while pos < end:
        # Ohita alun tyhjä tila: libvoikko liputtaa esim. '\r\n' tai '  ' alussa code 2 -virheeksi.
        while pos < end and text[pos] in ' \t\r\n':
            pos += 1
        if pos >= end:
            break
        if end - pos <= limit:
            yield pos, text[pos:end]
            break
        cut = pos + limit
        sent_end = None
        for m in _GC_SENT_BREAK_RE.finditer(text, pos + 1, cut + 1):
            ws = text[m.start() + 1:m.end()]
            if ws in (' ', '\t', '\n', '\r\n'):
                sent_end = m
        if sent_end is not None:
            yield pos, text[pos:sent_end.start() + 1]
            pos = sent_end.end()
            continue
        nl = text.rfind('\n', pos + 1, cut + 1)
        if nl > pos:
            yield pos, text[pos:nl].rstrip('\r')
            pos = nl + 1
            continue
        sp = max(text.rfind(' ', pos + 1, cut + 1),
                 text.rfind('\t', pos + 1, cut + 1))
        if sp > pos:
            yield pos, text[pos:sp]
            pos = sp + 1
            continue
        yield pos, text[pos:cut]
        pos = cut


def _iter_gc_chunks(text, limit=_GC_CHUNK_THRESHOLD):
    """Palauta (offset, chunk) -pareja säilyttäen tarkat Unicode-koodipisteet."""
    pos = 0
    tlen = len(text)
    for m in _GC_BLANK_LINE_RE.finditer(text):
        if m.start() > pos:
            yield from _split_oversized_chunk(text, pos, m.start(), limit)
        pos = m.end()
    if pos < tlen:
        yield from _split_oversized_chunk(text, pos, tlen, limit)


def _voikko_gc_suggestions(text):
    gc = _get_gc()
    chunks = ((0, text),) if len(text) <= _GC_CHUNK_THRESHOLD else _iter_gc_chunks(text)
    out = []
    for off, chunk in chunks:
        for e in gc.check(chunk):
            start = off + e.start
            if (e.code == 8 and start > 0
                    and text[start:start + 1].isupper()):
                continue  # toistuva nimi ("Díaz Díaz", "Sigue Sigue Sputnik")
            if e.code == 2:
                frag = text[start:start + e.length]
                if '\n' in frag and not frag.strip(' \t\r\n'):
                    continue  # kappaleenvaihto (\n\n) ei ole kaksoisvälilyönti
            cat, sev = _GC_KIND.get(e.code, ('grammar', 'info'))
            out.append(Suggestion(
                rule='VOIKKO_GC', category=cat, severity=sev,
                start=start, end=start + e.length,
                message=e.message, replacements=e.suggestions))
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

def _is_probably_name(tok):
    return tok.text[:1].isupper()


def _spelling_suggestions(sent_text, offset, tokens, voikko, spell_cache=None,
                          suggestion_cache=None):
    out = []
    for tok in tokens:
        if not tok.is_word:
            continue
        w = tok.text
        # Suorituskyky: 'not _DIGITS.isdisjoint(w)' välttää generaattoriallokoinnin
        # ja any()-kutsujen kuorman jokaiselle sanalle.
        if len(w) < 2 or not _DIGITS.isdisjoint(w):
            continue
        if '@' in w or ':/' in w:
            continue
        # Suorituskyky: käytetään tok.lower (_PipelineToken:in laskema arvo)
        # toistuvan w.lower()-kutsun sijasta.
        if tok.lower in _ABBREV:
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
        if suggestion_cache is not None:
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


def _merge_spans(items):
    """Lajittele ja yhdistä päällekkäiset alueet O(N log N) bisect-hakua varten."""
    if not items:
        return (), ()
    spans = sorted((s.start, s.end) for s in items)
    starts, ends = [spans[0][0]], [spans[0][1]]
    for a, b in spans[1:]:
        if a <= ends[-1]:
            if b > ends[-1]:
                ends[-1] = b
        else:
            starts.append(a)
            ends.append(b)
    return tuple(starts), tuple(ends)


def _overlaps_any(start, end, merged):
    starts, ends = merged
    if not starts:
        return False
    idx = bisect_right(starts, end) - 1
    while idx >= 0 and starts[idx] >= end:
        idx -= 1
    return idx >= 0 and ends[idx] > start


def check_text(text, voikko=None, use_rules=True, use_spelling=True,
               use_gc=True, neural_backend=None, use_parser=False, style_profile=None,
               ignore_words=None, ignore_rules=None, min_severity=None):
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
    """
    if min_severity is not None and min_severity not in _SEV_RANK:
        raise ValueError(f'tuntematon vakavuustaso: {min_severity!r}')
    with _ENGINE_LOCK:
        suggs = _check_text_unlocked(text, voikko, use_rules, use_spelling,
                                     use_gc, neural_backend, use_parser, style_profile)
    if ignore_words or ignore_rules or min_severity:
        iw = {w.strip().lower() for w in ignore_words if w and w.strip()} if ignore_words else None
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


def apply_fixes(text, suggestions, *, severities=('error', 'warning'),
                only_single_replacement=True):
    """Sovella valitut yksiselitteiset korjaukset kopioon tekstistä (ei muuta lähdettä).

    Päällekkäisistä ehdotuksista voittaa korkeampi vakavuustaso ja aiempi sijainti.
    Palauttaa (korjattu_teksti, sovellettujen_maara, ohitettujen_maara).
    """
    allowed = set(severities)
    cands = []
    skipped = 0
    for s in suggestions:
        if s.severity not in allowed or not s.replacements:
            skipped += 1
            continue
        if only_single_replacement and len(s.replacements) != 1:
            skipped += 1
            continue
        cands.append(s)
    cands.sort(key=lambda s: (-_SEV_RANK.get(s.severity, 0), s.start, s.end))
    chosen = []
    for s in cands:
        if any(s.start < e.end and e.start < s.end for e in chosen):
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
    return ''.join(difflib.unified_diff(
        text.splitlines(keepends=True),
        fixed.splitlines(keepends=True),
        fromfile=f'a/{filename}',
        tofile=f'b/{filename}',
    ))


def _check_text_unlocked(text, voikko=None, use_rules=True, use_spelling=True,
                         use_gc=True, neural_backend=None, use_parser=False, style_profile=None):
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
    pos = 0
    for s in voikko.sentences(text):
        sent_text = s.sentenceText
        slen = len(sent_text)
        s_off = pos if text.startswith(sent_text, pos) else text.find(sent_text, pos)
        if s_off < 0:
            s_off = pos
        pos = s_off + slen
        toks = []
        tpos = 0
        for t in voikko.tokens(sent_text):
            tt = t.tokenText
            tlen = len(tt)
            tidx = tpos if sent_text.startswith(tt, tpos) else sent_text.find(tt, tpos)
            if tidx < 0:
                tidx = tpos
            toks.append(_PipelineToken(tt, tidx, tidx + tlen, t.tokenType,
                                       t.tokenType == Token.WORD, tt.lower()))
            tpos = tidx + tlen
        if use_spelling:
            out += _spelling_suggestions(sent_text, s_off, toks, voikko,
                                         spell_cache, suggestion_cache)
        if use_rules:
            out += run_rules(sent_text, s_off, toks, voikko, cache,
                             before=text[max(0, s_off - 40):s_off])
        if style_allowed:
            style_out += check_style(sent_text, s_off, toks, voikko, cache, profile)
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
