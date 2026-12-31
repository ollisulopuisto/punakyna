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
    detect_repetition: bool = False

    @classmethod
    def from_value(cls, value):
        if value is None:
            return cls()
        if isinstance(value, cls):
            value.validate()
            return value
        if isinstance(value, str):
            return cls.preset(value)
        if not isinstance(value, dict) or set(value) - {'prefer_active', 'narrator', 'reader', 'max_sentence_words', 'officialese', 'detect_repetition'}:
            raise ValueError('invalid style profile')
        p = cls(**value)
        p.validate()
        return p

    def validate(self):
        if (type(self.prefer_active) is not bool
                or type(self.officialese) is not bool
                or type(self.detect_repetition) is not bool
                or self.narrator not in ('any', 'mina', 'me')
                or self.reader not in ('any', 'sina', 'te')
                or type(self.max_sentence_words) is not int
                or not 0 <= self.max_sentence_words <= 200):
            raise ValueError('invalid style profile')

    @property
    def enabled(self):
        return (self.prefer_active or self.officialese or self.detect_repetition
                or self.narrator != 'any' or self.reader != 'any'
                or self.max_sentence_words > 0)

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
    'tarkastelu': 'tarkastella', 'tarkastelun': 'tarkastella',
    'käsittely': 'käsitellä', 'käsittelyn': 'käsitellä',
    'siivous': 'siivota', 'siivouksen': 'siivota',
    'toteutus': 'toteuttaa', 'toteutuksen': 'toteuttaa',
    'tiedotus': 'tiedottaa', 'tiedotuksen': 'tiedottaa',
    'lajittelu': 'lajitella', 'lajittelun': 'lajitella',
    'kilpailutus': 'kilpailuttaa', 'kilpailutuksen': 'kilpailuttaa',
    'rekisteröinti': 'rekisteröidä', 'rekisteröinnin': 'rekisteröidä',
    'peruutus': 'perua', 'peruutuksen': 'perua',
    'testaus': 'testata', 'testauksen': 'testata',
    'valmistelu': 'valmistella', 'valmistelun': 'valmistella',
    'kuljetus': 'kuljettaa', 'kuljetuksen': 'kuljettaa',
    'purku': 'purkaa', 'purun': 'purkaa',
    'säilytys': 'säilyttää', 'säilytyksen': 'säilyttää',
    'seulonta': 'seuloa', 'seulonnan': 'seuloa',
    'haastattelu': 'haastatella', 'haastattelun': 'haastatella',
    'tunnistus': 'tunnistaa', 'tunnistuksen': 'tunnistaa',
    'varmistus': 'varmistaa', 'varmistuksen': 'varmistaa',
    'oikaisu': 'oikaista', 'oikaisun': 'oikaista',
    'jakelu': 'jakaa', 'jakelun': 'jakaa',
    'tilastointi': 'tilastoida', 'tilastoinnin': 'tilastoida',
    'arkistointi': 'arkistoida', 'arkistoinnin': 'arkistoida',
    'analysointi': 'analysoida', 'analysoinnin': 'analysoida',
    'hyväksyntä': 'hyväksyä', 'hyväksynnän': 'hyväksyä',
    'puhdistus': 'puhdistaa', 'puhdistuksen': 'puhdistaa',
    'tallennus': 'tallentaa', 'tallennuksen': 'tallentaa',
    'tarkennus': 'tarkentaa', 'tarkennuksen': 'tarkentaa',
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
    ('tehdä', 'ilmoitus'): 'ilmoittaa', ('tehdä', 'ilmoituksen'): 'ilmoittaa',
    ('tehdä', 'varaus'): 'varata', ('tehdä', 'varauksen'): 'varata',
    ('tehdä', 'tilaus'): 'tilata', ('tehdä', 'tilauksen'): 'tilata',
    ('tehdä', 'valitus'): 'valittaa', ('tehdä', 'valituksen'): 'valittaa',
    ('tehdä', 'vertailu'): 'vertailla', ('tehdä', 'vertailun'): 'vertailla',
    ('antaa', 'ohje'): 'ohjeistaa', ('antaa', 'ohjeen'): 'ohjeistaa',
    ('antaa', 'varoitus'): 'varoittaa', ('antaa', 'varoituksen'): 'varoittaa',
    ('antaa', 'kehotus'): 'kehottaa', ('antaa', 'kehotuksen'): 'kehottaa',
    ('antaa', 'selitys'): 'selittää', ('antaa', 'selityksen'): 'selittää',
    ('asettaa', 'rajoitus'): 'rajoittaa', ('asettaa', 'rajoituksen'): 'rajoittaa',
    ('asettaa', 'kielto'): 'kieltää', ('asettaa', 'kiellon'): 'kieltää',
    ('tehdä', 'tarkastus'): 'tarkastaa', ('tehdä', 'tarkastuksen'): 'tarkastaa',
    ('tehdä', 'tarkistus'): 'tarkistaa', ('tehdä', 'tarkistuksen'): 'tarkistaa',
    ('tehdä', 'selvitys'): 'selvittää', ('tehdä', 'selvityksen'): 'selvittää',
    ('tehdä', 'valinta'): 'valita', ('tehdä', 'valinnan'): 'valita',
    ('tehdä', 'korjaus'): 'korjata', ('tehdä', 'korjauksen'): 'korjata',
    ('tehdä', 'arviointi'): 'arvioida', ('tehdä', 'arvioinnin'): 'arvioida',
    ('tehdä', 'hankinta'): 'hankkia', ('tehdä', 'hankinnan'): 'hankkia',
    ('tehdä', 'kartoitus'): 'kartoittaa', ('tehdä', 'kartoituksen'): 'kartoittaa',
    ('antaa', 'arvio'): 'arvioida', ('antaa', 'arvion'): 'arvioida',
    ('antaa', 'lupaus'): 'luvata', ('antaa', 'lupauksen'): 'luvata',
    ('antaa', 'kommentti'): 'kommentoida', ('antaa', 'kommentin'): 'kommentoida',
    ('asettaa', 'vaatimus'): 'vaatia', ('asettaa', 'vaatimuksen'): 'vaatia',
    ('toteuttaa', 'arviointi'): 'arvioida', ('toteuttaa', 'arvioinnin'): 'arvioida',
    ('toteuttaa', 'kilpailutus'): 'kilpailuttaa', ('toteuttaa', 'kilpailutuksen'): 'kilpailuttaa',
}
_LIGHT_VERB_NOUNS = frozenset(noun for _, noun in _LIGHT_VERB_NOUN)
_OFFICIALESE_POSTP = {
    'puitteissa': 'Harkitse ilmauksen "puitteissa" korvaamista selkeämmällä ilmauksella (esim. "aikana", "avulla", "mukaan").',
    'toimesta': 'Harkitse paperisen "toimesta"-ilmauksen korvaamista aktiivilla (kuka tekee?).',
}
# Idiomaattiset virasta/tehtävästä vapauttamisen ilmaukset ("vapautettiin toimesta").
_IDIOMATIC_TOIMESTA_VERBS = frozenset(('vapauttaa', 'erottaa', 'erota', 'luopua', 'pidättää', 'irtisanoa'))
_BLANK_LINE_RE = re.compile(r'\r?\n[ \t]*\r?\n')
_REPETITION_STOPWORDS = frozenset((
    'ja', 'mutta', 'sekä', 'kun', 'jos', 'että', 'jotta', 'koska', 'eli', 'tai',
    'vaan', 'sillä', 'se', 'ne', 'tämä', 'nämä', 'tuo', 'nuo', 'hän', 'he', 'me',
    'te', 'minä', 'sinä', 'on', 'ovat', 'oli', 'olivat', 'ei', 'en', 'et', 'emme',
    'ette', 'eivät', 'myös', 'nyt', 'sitten', 'kuitenkin', 'lisäksi', 'siksi',
    'siis', 'vain', 'jo', 'vielä', 'kuin', 'kuten', 'esim', 'mm', 'kaikki',
    'moni', 'usea', 'muu', 'joka', 'mikä', 'mitä', 'sitä',
))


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


def check_repetition(text, sentences_with_tokens, profile):
    """Kappalekohtainen virkkeiden aloitustoiston tarkistus (opt-in tyylivinkki)."""
    profile = StyleProfile.from_value(profile)
    if not profile.detect_repetition or not sentences_with_tokens:
        return []
    out = []
    prev_end = None
    prev_tail = ''
    run_word = None
    run_count = 0
    for offset, sent_text, tokens in sentences_with_tokens:
        stripped = sent_text.rstrip()
        tail = sent_text[len(stripped):]
        head_len = len(sent_text) - len(sent_text.lstrip())
        head = sent_text[:head_len]
        if prev_end is not None:
            gap = text[prev_end:offset] if 0 <= prev_end <= offset <= len(text) else ''
            if _BLANK_LINE_RE.search(prev_tail + gap + head):
                run_word = None
                run_count = 0
        prev_end = offset + len(sent_text)
        prev_tail = tail
        if excluded_text(sent_text):
            run_word = None
            run_count = 0
            continue
        first = next((t for t in tokens if t.is_word), None)
        if first is None:
            run_word = None
            run_count = 0
            continue
        low = first.lower
        if (len(low) < 3 or low in _REPETITION_STOPWORDS
                or any(ch.isdigit() for ch in low)):
            run_word = None
            run_count = 0
            continue
        if low == run_word:
            run_count += 1
        else:
            run_word = low
            run_count = 1
        if run_count >= 3:
            out.append(Suggestion('STYLE_REPETITION', 'style', 'style',
                offset + first.start, offset + first.end,
                f'Tyylivinkki: {run_count}. peräkkäinen virke alkaa sanalla "{low}". '
                'Harkitse virkkeen aloituksen vaihtelemista; toisto voi olla myös '
                'harkittu tehokeino.',
                [],
            ))
    return out
