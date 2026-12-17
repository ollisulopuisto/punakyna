import re
from types import SimpleNamespace

from punakyna.pipeline import check_text
from punakyna.voikko_compat import Token


class RecordingVoikko:
    def __init__(self):
        self.calls = []

    def sentences(self, text):
        return [SimpleNamespace(sentenceText=m.group()) for m in re.finditer(r'[^.]*\.', text)]

    def tokens(self, sentence):
        for piece in re.findall(r'\w+|[^\w]+', sentence):
            yield SimpleNamespace(tokenText=piece, tokenType=Token.WORD if piece.isalpha() else None)

    def spell(self, word):
        return False

    def suggest(self, word):
        self.calls.append(word)
        return ['koira', 'koirat', 'koiran', 'koiralle'] if word == 'koirra' else None


def test_repeated_typos_reuse_suggestions_within_one_document():
    voikko = RecordingVoikko()
    text = 'koirra koirra. Koirra koirra Koirra.'
    flags = dict(voikko=voikko, use_rules=False, use_gc=False)
    suggestions = check_text(text, **flags)
    assert [text[s.start:s.end] for s in suggestions] == ['koirra', 'koirra', 'Koirra', 'koirra', 'Koirra']
    assert [s.replacements for s in suggestions] == [
        ['koira', 'koirat', 'koiran'], ['koira', 'koirat', 'koiran'], [], ['koira', 'koirat', 'koiran'], [],
    ]
    assert suggestions[0].replacements is not suggestions[1].replacements
    assert voikko.calls == ['koirra', 'Koirra']
    check_text('koirra.', **flags)
    assert voikko.calls == ['koirra', 'Koirra', 'koirra']
