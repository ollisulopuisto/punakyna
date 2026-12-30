"""Suomenkielisen tekstin luettavuus- ja oikolukutilastot (puhdas, ei verkkoa)."""
import re
from collections import Counter

_WORD_RE = re.compile(
    r'\d+(?:[.,]\d+)+(?:[\'-][A-Za-zÅÄÖåäö0-9]+)*'
    r'|[A-Za-zÅÄÖåäö0-9]+(?:[\'-][A-Za-zÅÄÖåäö0-9]+)*'
)
_SENT_SPLIT_RE = re.compile(r'([.!?…]+)(?:\s+|$)|\n[ \t\r]*\n+')
_PARA_SPLIT_RE = re.compile(r'\n\s*\n')
_WS_RE = re.compile(r'\s+')
_BLANK_LINE_RE = re.compile(r'\n[ \t\r]*\n')
_SEV_ORDER = ('error', 'warning', 'style', 'info')

# Suomenkieliset lyhenteet, joiden piste ei pääsääntöisesti päätä virkettä.
_ABBREV_NON_END = frozenset({
    'esim', 'mm', 'ns', 'ts', 'ks', 'vrt', 'huom', 's', 'v', 'alk',
    'puh', 'os', 'toim', 'prof', 'n', 'no', 'lkm', 'pl', 'ml', 'hlö',
    'vs', 'vm', 'tri', 'lis', 'ekr', 'jkr',
})
# Luettelon päättävät lyhenteet: ei rajaa pienen kirjaimen/numeron edellä,
# mutta päättävät virkkeen ison kirjaimen edellä (esim. "...jne. Seuraava.").
_ABBREV_LIST_END = frozenset({'jne', 'tms', 'yms', 'ym', 'etc'})
_MONTH_PREFIXES = (
    'tammik', 'helmik', 'maalisk', 'huhtik', 'toukok', 'kesäk',
    'heinäk', 'elok', 'syysk', 'lokak', 'marrask', 'jouluk',
)


def _is_sentence_break(text, punct, start, end):
    """Päätä lineaarisesti (ilman backtrackingia), onko osuma virkeraja."""
    if punct is None:
        return True
    n = len(text)
    if end >= n:
        return True
    if punct != '.':
        return True
    # Tyhjä rivi välimerkin jälkeen (kappaleenvaihto) päättää virkkeen aina.
    if text.find('\n', start + 1, end) != -1 and _BLANK_LINE_RE.search(text, start + 1, end):
        return True
    # Hae edeltävä sana tai numero (skannaa taaksepäin vain lyhyen matkan).
    i = start - 1
    while i >= 0 and text[i].isalnum():
        i -= 1
    prev = text[i + 1:start]
    if not prev:
        return True
    next_ch = text[end]
    low = prev.lower()
    if low in _ABBREV_NON_END:
        # Yksikirjaiminen iso kirjain + iso kirjain (esim. "...osa S. Seuraava").
        if len(low) == 1 and prev.isupper() and next_ch.isupper():
            return True
        return False
    if low in _ABBREV_LIST_END:
        return next_ch.isupper()
    if prev.isdigit():
        # Päivämäärän jälkiosa ("3.4. 2025", "10.4. – 21.4.") tai kellonaika ("9.15.").
        if i >= 1 and text[i] == '.' and text[i - 1].isdigit():
            return next_ch.isupper()
        # Järjestysluku ennen kuukauden nimeä ("15. tammikuuta").
        if len(prev) <= 2 and 1 <= int(prev) <= 31:
            k = end
            while k < n and text[k].isalpha():
                k += 1
            if text[end:k].lower().startswith(_MONTH_PREFIXES):
                return False
        # Pieni kirjain luvun pisteen jälkeen on järjestysluku ("2. kerros").
        if next_ch.islower():
            return False
    return True


def _sentence_bounds(text):
    """Palauta virkerajojen pääteindeksit yhdellä O(n)-läpikäynnillä."""
    bounds = []
    for m in _SENT_SPLIT_RE.finditer(text):
        if _is_sentence_break(text, m.group(1), m.start(), m.end()):
            bounds.append(m.end())
    return bounds


def text_stats(text, suggestions=()):
    """Laske suomenkielisen tekstin luettavuus- ja diagnostiikkatilastot.

    Huom: klassinen LIX (sanapituus > 6) on suunniteltu ruotsiin/englantiin;
    suomessa taivutuspäätteet ja yhdyssanat tekevät sanoista pidempiä, joten
    rinnalla raportoidaan myös yli 12-merkkisten sanojen osuus.
    """
    stripped = text.strip()
    chars_no_spaces = len(_WS_RE.sub('', text)) if text else 0
    if not stripped:
        return {
            'chars': len(text),
            'chars_no_spaces': chars_no_spaces,
            'words': 0,
            'unique_words': 0,
            'type_token_ratio': 0.0,
            'sentences': 0,
            'paragraphs': 0,
            'avg_words_per_sentence': 0.0,
            'max_sentence_words': 0,
            'long_sentences_gt15': 0,
            'long_sentences_gt22': 0,
            'long_sentence_pct_gt15': 0.0,
            'avg_word_len': 0.0,
            'long_words_gt12': 0,
            'long_word_pct_gt12': 0.0,
            'lix': 0.0,
            'reading_time_sec': 0,
            'total_suggestions': len(suggestions),
            'counts_by_severity': {s: 0 for s in _SEV_ORDER},
            'counts_by_rule': {},
        }

    bounds = _sentence_bounds(stripped)
    n_bounds = len(bounds)
    bi = 0
    n_words = 0
    total_wlen = 0
    long_gt6 = 0
    long_gt12 = 0
    unique_set = set()
    cur_sent_words = 0
    n_sents = 0
    max_wps = 0
    long_sent_gt15 = 0
    long_sent_gt22 = 0

    for m in _WORD_RE.finditer(stripped):
        pos = m.start()
        while bi < n_bounds and pos >= bounds[bi]:
            if cur_sent_words:
                n_sents += 1
                if cur_sent_words > max_wps:
                    max_wps = cur_sent_words
                if cur_sent_words > 15:
                    long_sent_gt15 += 1
                    if cur_sent_words > 22:
                        long_sent_gt22 += 1
                cur_sent_words = 0
            bi += 1
        w = m.group(0)
        wl = len(w)
        n_words += 1
        total_wlen += wl
        if wl > 6:
            long_gt6 += 1
            if wl > 12:
                long_gt12 += 1
        unique_set.add(w.lower())
        cur_sent_words += 1

    if cur_sent_words:
        n_sents += 1
        if cur_sent_words > max_wps:
            max_wps = cur_sent_words
        if cur_sent_words > 15:
            long_sent_gt15 += 1
            if cur_sent_words > 22:
                long_sent_gt22 += 1

    paras = [p for p in _PARA_SPLIT_RE.split(stripped) if p.strip()]
    n_paras = len(paras)
    n_unique = len(unique_set)
    ttr = round(n_unique / n_words, 3) if n_words else 0.0

    avg_wps = round(n_words / n_sents, 1) if n_sents else 0.0
    long_sent_pct_gt15 = round(long_sent_gt15 * 100.0 / n_sents, 1) if n_sents else 0.0
    avg_wlen = round(total_wlen / n_words, 1) if n_words else 0.0
    pct_gt12 = round(long_gt12 * 100.0 / n_words, 1) if n_words else 0.0
    lix = round(avg_wps + (long_gt6 * 100.0 / n_words), 1) if n_words else 0.0
    reading_sec = int(round(n_words * 60.0 / 200.0)) if n_words else 0

    sev_counts = {s: 0 for s in _SEV_ORDER}
    rule_counts = Counter()
    for sg in suggestions:
        if sg.severity in sev_counts:
            sev_counts[sg.severity] += 1
        rule_counts[sg.rule] += 1

    return {
        'chars': len(text),
        'chars_no_spaces': chars_no_spaces,
        'words': n_words,
        'unique_words': n_unique,
        'type_token_ratio': ttr,
        'sentences': n_sents,
        'paragraphs': n_paras,
        'avg_words_per_sentence': avg_wps,
        'max_sentence_words': max_wps,
        'long_sentences_gt15': long_sent_gt15,
        'long_sentences_gt22': long_sent_gt22,
        'long_sentence_pct_gt15': long_sent_pct_gt15,
        'avg_word_len': avg_wlen,
        'long_words_gt12': long_gt12,
        'long_word_pct_gt12': pct_gt12,
        'lix': lix,
        'reading_time_sec': reading_sec,
        'total_suggestions': len(suggestions),
        'counts_by_severity': sev_counts,
        'counts_by_rule': dict(rule_counts.most_common()),
    }


def format_stats(stats):
    """Muotoile tilastot tiiviiksi suomenkieliseksi yhteenvedoksi."""
    sev = stats['counts_by_severity']
    mins, secs = divmod(stats['reading_time_sec'], 60)
    read_str = f'{mins} min {secs} s' if mins else f'{secs} s'
    ttr_pct = round(stats['type_token_ratio'] * 100.0, 1)
    lines = [
        f'Sanat: {stats["words"]} | Virkkeet: {stats["sentences"]} | Kappaleet: {stats["paragraphs"]} | Lukuaika: ~{read_str}',
        f'Virke keskim.: {stats["avg_words_per_sentence"]} sanaa (pisin {stats["max_sentence_words"]})',
        f'Pitkät virkkeet (>15 sanaa): {stats["long_sentences_gt15"]} ({stats["long_sentence_pct_gt15"]} %); >22 sanaa: {stats["long_sentences_gt22"]}',
        f'Sanan keskipituus: {stats["avg_word_len"]} merkkiä | Pitkät sanat (>12): {stats["long_word_pct_gt12"]} % | LIX: {stats["lix"]}',
        f'Sanasto: {stats["unique_words"]} uniikkia (vaihtelevuus {ttr_pct} %)',
        f'Havainnot: {stats["total_suggestions"]} (virhe: {sev["error"]}, varoitus: {sev["warning"]}, tyyli: {sev["style"]}, info: {sev["info"]})',
    ]
    if stats['counts_by_rule']:
        top = ', '.join(f'{k}: {v}' for k, v in list(stats['counts_by_rule'].items())[:8])
        lines.append(f'Yleisimmät säännöt: {top}')
    return '\n'.join(lines)
