"""text_stats(): sanahaku erissä (findall) ja pariteetti sanakohtaiseen viitelaskentaan."""
import random

from punakyna import stats


class _BatchOnly:
    """Sallii vain erähaun: sanakohtainen finditer-silmukka kaataa testin."""

    def __init__(self, pattern):
        self.findall = pattern.findall


def _reference(text):
    stripped = text.strip()
    bounds = stats._sentence_bounds(stripped)
    per_sentence = {}
    words = []
    for m in stats._WORD_RE.finditer(stripped):
        idx = sum(1 for b in bounds if b <= m.start())
        per_sentence[idx] = per_sentence.get(idx, 0) + 1
        words.append(m.group(0))
    counts = list(per_sentence.values())
    return {
        'chars_no_spaces': sum(1 for ch in text if not ch.isspace()),
        'words': len(words),
        'unique_words': len({w.lower() for w in words}),
        'sentences': len(counts),
        'max_sentence_words': max(counts, default=0),
        'long_sentences_gt15': sum(c > 15 for c in counts),
        'long_sentences_gt22': sum(c > 22 for c in counts),
        'long_words_gt12': sum(len(w) > 12 for w in words),
        'avg_word_len': round(sum(map(len, words)) / len(words), 1) if words else 0.0,
    }


def _assert_parity(text):
    got = stats.text_stats(text)
    want = _reference(text)
    assert {k: got[k] for k in want} == want, repr(text)


def test_words_are_scanned_in_batches(monkeypatch):
    monkeypatch.setattr(stats, '_WORD_RE', _BatchOnly(stats._WORD_RE))
    st = stats.text_stats('Kissa istuu. Koira juoksee nopeasti!')
    assert (st['words'], st['sentences'], st['max_sentence_words']) == (5, 2, 3)


def test_parity_on_boundary_edge_cases():
    for text in (
        'Hinta on 3,5 euroa. 2. kerros on auki.',
        'Ks. esim. sivu 3. Seuraava alkaa 15. tammikuuta 2025.',
        'Otsikko ilman pistettä\n\nKappale alkaa... ja jatkuu',
        '...!? ... ???', '\x1c\x85\u00a0Sana\u2003toinen.\u3000Kolmas\x1f',
        'Loppu.\n', 'linja-auto ja vaa\'an 1.2.3-osa', '😀 emoji. Ja toinen 😀.',
    ):
        _assert_parity(text)


def test_parity_on_random_texts():
    rng = random.Random(20261231)
    atoms = ['sana', 'Yhdyssanamainen', 'esim', 'jne', 'A', '3', '3,5', '15', 'tammikuuta',
             '.', '!', '…', ',', '-', "'", ' ', ' ', ' ', '\n', '\n\n', '\t', '\u00a0', 'é', '😀']
    for _ in range(3000):
        _assert_parity(''.join(rng.choices(atoms, k=rng.randint(0, 60))))
