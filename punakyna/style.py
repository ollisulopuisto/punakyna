"""Optional Finnish style prompts, not grammar errors or automatic rewrites.

Sources and limits: docs/style-advice.md. No network/model calls.
"""
from dataclasses import dataclass
import re
from .rules import Suggestion, _analyze


@dataclass(frozen=True)
class StyleProfile:
    prefer_active: bool = False
    narrator: str = 'any'  # any | mina | me
    reader: str = 'any'    # any | sina | te
    max_sentence_words: int = 0  # 0 = off; Kotus/ohjepankki: yli 15 sanaa -> harkitse jakamista
    officialese: bool = False

    @classmethod
    def from_value(cls, value):
        if value is None:
            return cls()
        if isinstance(value, cls):
            value.validate()
            return value
        if isinstance(value, str):
            return cls.preset(value)
        if not isinstance(value, dict) or set(value) - {'prefer_active', 'narrator', 'reader', 'max_sentence_words', 'officialese'}:
            raise ValueError('invalid style profile')
        p = cls(**value)
        p.validate()
        return p

    def validate(self):
        if (type(self.prefer_active) is not bool
                or type(self.officialese) is not bool
                or self.narrator not in ('any', 'mina', 'me')
                or self.reader not in ('any', 'sina', 'te')
                or type(self.max_sentence_words) is not int
                or not 0 <= self.max_sentence_words <= 200):
            raise ValueError('invalid style profile')

    @property
    def enabled(self):
        return (self.prefer_active or self.officialese or self.narrator != 'any'
                or self.reader != 'any' or self.max_sentence_words > 0)

    @classmethod
    def preset(cls, name):
        """Nimetyt profiilit (docs/grammar-inventory.md). Oletus 'standard' = ei tyylivinkkeja."""
        if name in (None, 'standard'):
            return cls()
        if name == 'writing':
            return cls(max_sentence_words=22)
        if name == 'virkakieli':
            # Kielitoimiston ohjepankki: Pitkat virkkeet; Kotus virkakielivinkki
            return cls(prefer_active=True, max_sentence_words=15, officialese=True)
        if name == 'selkokieli':
            # Selkokeskus: lyhyet virkkeet, aktiivi, konkreettiset verbit
            return cls(prefer_active=True, max_sentence_words=12, officialese=True)
        raise ValueError('unknown style preset')


# Conservative exclusion: whole sentences containing quotation/code delimiters
# are skipped. A fragmentary quotation must not change the apparent narrator.
_QUOTED = re.compile(r'["“”«»`]|(?:^|\n)\s*[>–—]')
_PERSON_WORDS = {'minä': ('1', 'singular'), 'me': ('1', 'plural'),
                 'sinä': ('2', 'singular'), 'te': ('2', 'plural')}
_LABELS = {'mina': 'minä', 'me': 'me', 'sina': 'sinä', 'te': 'te'}
# Hyvän virkakielen ohjeet / substantiivityyli: yleisverbi "suorittaa" + teonnimi -> suora verbi.
_SUORITTAA_VERB = {
    'maksu': 'maksaa', 'maksun': 'maksaa', 'tarkastus': 'tarkastaa', 'tarkastuksen': 'tarkastaa',
    'tarkistus': 'tarkistaa', 'tarkistuksen': 'tarkistaa',
    'arviointi': 'arvioida', 'arvioinnin': 'arvioida', 'korjaus': 'korjata', 'korjauksen': 'korjata',
    'hankinta': 'hankkia', 'hankinnan': 'hankkia', 'tutkimus': 'tutkia', 'tutkimuksen': 'tutkia',
    'vertailu': 'vertailla', 'vertailun': 'vertailla', 'päivitys': 'päivittää', 'päivityksen': 'päivittää',
    'siirto': 'siirtää', 'siirron': 'siirtää', 'valinta': 'valita', 'valinnan': 'valita',
    'laskenta': 'laskea', 'laskennan': 'laskea', 'mittaus': 'mitata', 'mittauksen': 'mitata',
    'valvonta': 'valvoa', 'valvontaa': 'valvoa', 'valvonnan': 'valvoa',
    'laskutus': 'laskuttaa', 'laskutuksen': 'laskuttaa', 'asennus': 'asentaa', 'asennuksen': 'asentaa',
    'palautus': 'palauttaa', 'palautuksen': 'palauttaa', 'muutos': 'muuttaa', 'muutoksen': 'muuttaa',
    'kartoitus': 'kartoittaa', 'kartoituksen': 'kartoittaa', 'selvitys': 'selvittää', 'selvityksen': 'selvittää',
    'huolto': 'huoltaa', 'huollon': 'huoltaa', 'päätös': 'päättää', 'päätöksen': 'päättää',
}
_LIGHT_VERB_NOUN = {
    ('tehdä', 'päätös'): 'päättää', ('tehdä', 'päätöksen'): 'päättää',
    ('tehdä', 'havainto'): 'havaita', ('tehdä', 'havainnon'): 'havaita',
    ('tehdä', 'arvio'): 'arvioida', ('tehdä', 'arvion'): 'arvioida',
    ('tehdä', 'muutos'): 'muuttaa', ('tehdä', 'muutoksen'): 'muuttaa',
    ('tehdä', 'ehdotus'): 'ehdottaa', ('tehdä', 'ehdotuksen'): 'ehdottaa',
    ('tehdä', 'päätelmä'): 'päätellä', ('tehdä', 'päätelmän'): 'päätellä',
    ('antaa', 'vastaus'): 'vastata', ('antaa', 'vastauksen'): 'vastata',
    ('antaa', 'suositus'): 'suositella', ('antaa', 'suosituksen'): 'suositella',
    ('antaa', 'hyväksyntä'): 'hyväksyä', ('antaa', 'hyväksynnän'): 'hyväksyä',
    ('antaa', 'määräys'): 'määrätä', ('antaa', 'määräyksen'): 'määrätä',
    ('antaa', 'lupa'): 'sallia', ('antaa', 'luvan'): 'sallia',
    ('antaa', 'lausunto'): 'lausua', ('antaa', 'lausunnon'): 'lausua',
    ('asettaa', 'tavoite'): 'tavoitella', ('asettaa', 'tavoitteen'): 'tavoitella',
    ('toteuttaa', 'muutos'): 'muuttaa', ('toteuttaa', 'muutoksen'): 'muuttaa',
    ('toteuttaa', 'uudistus'): 'uudistaa', ('toteuttaa', 'uudistuksen'): 'uudistaa',
    ('toteuttaa', 'kysely'): 'kysyä', ('toteuttaa', 'kyselyn'): 'kysyä',
    ('toteuttaa', 'selvitys'): 'selvittää', ('toteuttaa', 'selvityksen'): 'selvittää',
}
_LIGHT_VERB_NOUNS = frozenset(noun for _, noun in _LIGHT_VERB_NOUN)
_OFFICIALESE_POSTP = {
    'puitteissa': 'Harkitse ilmauksen "puitteissa" korvaamista selkeämmällä ilmauksella (esim. "aikana", "avulla", "mukaan").',
    'toimesta': 'Harkitse paperisen "toimesta"-ilmauksen korvaamista aktiivilla (kuka tekee?).',
}
# Idiomaattiset virasta/tehtävästä vapauttamisen ilmaukset ("vapautettiin toimesta").
_IDIOMATIC_TOIMESTA_VERBS = frozenset(('vapauttaa', 'erottaa', 'pidättää', 'irtisanoa'))


def excluded_text(text):
    return bool(_QUOTED.search(text) or re.search(r"[{}]|https?://|www\.", text))


def check_style(sentence, offset, tokens, voikko, cache, profile):
    profile = StyleProfile.from_value(profile)
    if not profile.enabled or excluded_text(sentence):
        return []
    out = []
    flagged_roles = set()
    if profile.max_sentence_words:
        # Lahteet: https://kotus.fi/valta-pitkia-virkkeita/ ja
        # https://kielitoimistonohjepankki.fi/vk/ohjeita-saadoskieleen/pitkat-virkkeet/
        # (yli 15 sanaa: harkitse jakamista; ehdotonta rajaa ei ole).
        words = [t for t in tokens if t.is_word]
        if len(words) > profile.max_sentence_words:
            first_over = words[profile.max_sentence_words]
            out.append(Suggestion('STYLE_SENTENCE_LENGTH', 'style', 'style',
                offset + first_over.start, offset + first_over.end,
                'Tyylivinkki: virkkeessä on %d sanaa (raja %d). Pitkä virke voi olla '
                'hankala lukijalle; harkitse jakamista kahteen virkkeeseen. Ehdotonta '
                'pituusrajaa ei ole, ja pitkäkin virke voi olla selkeä.'
                % (len(words), profile.max_sentence_words), []))
    for tok in tokens:
        if not tok.is_word:
            continue
        analyses = _analyze(voikko, tok.text, cache)
        verbs = [a for a in analyses if a.get('CLASS') == 'teonsana'
                 and a.get('PERSON') and a.get('MOOD') not in ('A-infinitive', 'E-infinitive', 'MA-infinitive')]
        # Only morphologically unanimous passive finite forms. Ambiguous
        # imperative/passive homographs (e.g. lähetä) are intentionally skipped.
        if (profile.prefer_active and verbs and len(verbs) == len(analyses)
                and all(a.get('PERSON') == '4' for a in verbs)):
            out.append(Suggestion('STYLE_ACTOR', 'style', 'style',
                offset + tok.start, offset + tok.end,
                'Tyylivinkki: harkitse tekijän ilmaisemista aktiivimuodolla, jos lukijan pitää tietää, kuka toimii. Passiivi voi olla tässä tarkoituksenmukainen.', []))
        person = _PERSON_WORDS.get(tok.lower)
        if person is None and verbs and len(verbs) == len(analyses):
            values = {(a.get('PERSON'), a.get('NUMBER')) for a in verbs}
            if len(values) == 1:
                person = next(iter(values))
        if person is None:
            # Possessive suffixes only when every analysis agrees. Do not
            # infer a narrator from noun/verb ambiguities such as voimme.
            suffixes = {a.get('POSSESSIVE') for a in analyses}
            if len(suffixes) == 1:
                suffix = next(iter(suffixes))
                person = {'1s': ('1','singular'), '1p': ('1','plural'),
                          '2s': ('2','singular'), '2p': ('2','plural')}.get(suffix)
        choice = profile.narrator if person and person[0] == '1' else profile.reader if person and person[0] == '2' else 'any'
        expected = {'mina': 'singular', 'me': 'plural', 'sina': 'singular', 'te': 'plural'}.get(choice)
        if expected and person[1] != expected and person[0] not in flagged_roles:
            flagged_roles.add(person[0])
            role = 'kertojan' if person[0] == '1' else 'lukijan puhuttelun'
            out.append(Suggestion('STYLE_PERSON', 'style', 'style',
                offset + tok.start, offset + tok.end,
                'Tyylivinkki: valittu %s muoto on %s. Tarkista, viittaako tämä ilmaus samaan henkilöön tai ryhmään. Kyse voi olla tarkoituksellisesta näkökulman vaihdosta.' % (role, _LABELS[choice]), []))
    if profile.officialese:
        words = [t for t in tokens if t.is_word]
        for idx, tok in enumerate(words):
            low = tok.lower
            if hint := _OFFICIALESE_POSTP.get(low):
                if low == 'toimesta' and any(
                    a.get('CLASS') == 'teonsana' and a.get('BASEFORM') in _IDIOMATIC_TOIMESTA_VERBS
                    for pw in words[max(0, idx - 3):idx]
                    for a in _analyze(voikko, pw.text, cache)
                ):
                    continue
                out.append(Suggestion('STYLE_OFFICIALESE', 'style', 'style',
                    offset + tok.start, offset + tok.end,
                    f'Tyylivinkki: {hint}', []))
            elif idx + 1 < len(words):
                nlow = words[idx + 1].lower
                direct = _SUORITTAA_VERB.get(nlow)
                an = _analyze(voikko, tok.text, cache) if (direct or nlow in _LIGHT_VERB_NOUNS) else ()
                if direct and any(a.get('CLASS') == 'teonsana' and a.get('BASEFORM') == 'suorittaa' for a in an):
                    nxt = words[idx + 1]
                    out.append(Suggestion('STYLE_OFFICIALESE', 'style', 'style',
                        offset + tok.start, offset + nxt.end,
                        f'Tyylivinkki: substantiivityylin "{tok.text} {nxt.text}" sijaan voi käyttää suoraa verbiä (perusmuoto: "{direct}").', []))
                elif an:
                    for a in an:
                        if a.get('CLASS') == 'teonsana' and (lv := _LIGHT_VERB_NOUN.get((a.get('BASEFORM'), nlow))):
                            nxt = words[idx + 1]
                            out.append(Suggestion('STYLE_OFFICIALESE', 'style', 'style',
                                offset + tok.start, offset + nxt.end,
                                f'Tyylivinkki: ilmauksen "{tok.text} {nxt.text}" sijaan voi käyttää suoraa verbiä (perusmuoto: "{lv}").', []))
                            break
    return out
