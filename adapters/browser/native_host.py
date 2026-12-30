#!/usr/bin/env python3
"""Punakynä native messaging -isäntä (selainsovitin).

Arkkitehtuuri (valittu): selainlaajennos EI puhu HTTP:tä paikalliselle
rajapinnalle ollenkaan - ei CORS-ongelmia, ei Origin-kiertoja, tunnus ei
koskaan selaimen JavaScriptiin. Sen sijaan selain käynnistää tämän
isäntäprosessin ja puhuu kehystettyä JSON:ia stdio:lla (4-tavuinen LE-
pituus + UTF-8 JSON), kuten Chrome/Firefox native messaging määrittelee.

Enrollment: selaimen profiilihakemistoon rekisteröitävä isäntämanifesti
listaa sallitut laajennustunnukset (Chrome: allowed_origins,
Firefox: allowed_extensions) - se ON sovelluskohtainen valtuutus.
Peruutus = manifestin poisto (täysin palautettavissa, ei järjestelmämuutoksia).

Viestit (action voidaan jättää pois -> oletus "check"):
  {"text": "...", "use_rules": true, "use_spelling": true,
   "style_profile": {...}, "ignore_words": [...], "ignore_rules": [...],
   "min_severity": "warning", "include_stats": false, "include_fixed": false}
    -> {"suggestions": [...]} (tai koko API-vastaus jos stats/fixed)
  {"action": "rules"}        -> {"rules": [...]}
  {"action": "list_words"}   -> {"words": [...]}
  {"action": "add_word", "word": "..."}    -> {"added": bool, "word": "..."}
  {"action": "remove_word", "word": "..."} -> {"removed": bool, "word": "..."}
Virhe: {"error": "..."}
"""
import json
import os
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from punakyna import client
from punakyna import tokenfile
from punakyna import wordlist

MAX_MESSAGE = 2 * 1024 * 1024  # 2 MB
MAX_DRAIN = 4 * MAX_MESSAGE    # 8 MB; yli taman kehystys suljetaan
_DRAIN_CHUNK = 65536
MAX_IGNORE_WORDS = 500
MAX_IGNORE_RULES = 200
MAX_ITEM_LEN = 100
VALID_SEVERITIES = frozenset(('error', 'warning', 'style', 'info'))
VALID_ACTIONS = frozenset(('check', 'rules', 'add_word', 'remove_word', 'list_words'))
_STYLE_PROFILE_KEYS = frozenset((
    'prefer_active', 'narrator', 'reader', 'max_sentence_words',
    'officialese', 'detect_repetition',
))
_VALID_NARRATORS = frozenset(('any', 'mina', 'me'))
_VALID_READERS = frozenset(('any', 'sina', 'te'))


class _FrameDesync(ValueError):
    """Kehystys rikkoutui (ylisuuri runko typistetty tai ylittaa drain-rajan)."""


def _drain_message(stream, length):
    if length > MAX_DRAIN:
        raise _FrameDesync('liian suuri viesti')
    remaining = length
    while remaining > 0:
        chunk = stream.buffer.read(min(_DRAIN_CHUNK, remaining))
        if not chunk:
            raise _FrameDesync('typistetty ylisuuri viesti')
        remaining -= len(chunk)


def read_message(stream):
    """Lue yksi kehys. Palauttaa None EOF:ssa (katkaistu/typistetty otsake).

    Heittaa ValueErrorin liian suuresta tai typistetysta rungosta.
    """
    header = stream.buffer.read(4)
    if len(header) < 4:
        return None  # EOF tai typistetty otsake: lopeta siististi
    (length,) = struct.unpack('<I', header)
    if length > MAX_MESSAGE:
        _drain_message(stream, length)
        raise ValueError('liian suuri viesti')
    body = stream.buffer.read(length)
    if len(body) < length:
        raise ValueError('typistetty runko')
    return json.loads(body.decode('utf-8'))


def write_message(stream, obj):
    data = json.dumps(obj, ensure_ascii=False).encode('utf-8')
    stream.buffer.write(struct.pack('<I', len(data)) + data)
    stream.buffer.flush()


def _validate_bool(msg, key, default):
    if key not in msg:
        return default
    val = msg[key]
    if type(val) is not bool:
        raise ValueError(f'virheellinen {key}')
    return val


def _validate_str_list(msg, key, max_items):
    val = msg.get(key)
    if val is None:
        return None
    if (not isinstance(val, list)
            or len(val) > max_items
            or not all(isinstance(item, str) and len(item) <= MAX_ITEM_LEN for item in val)):
        raise ValueError(f'virheellinen {key}')
    return val


def _validate_style_profile(value):
    if value is None:
        return None
    if not isinstance(value, dict) or set(value) - _STYLE_PROFILE_KEYS:
        raise ValueError('virheellinen style_profile')
    for key in ('prefer_active', 'officialese', 'detect_repetition'):
        if key in value and type(value[key]) is not bool:
            raise ValueError('virheellinen style_profile')
    if 'narrator' in value and value['narrator'] not in _VALID_NARRATORS:
        raise ValueError('virheellinen style_profile')
    if 'reader' in value and value['reader'] not in _VALID_READERS:
        raise ValueError('virheellinen style_profile')
    if 'max_sentence_words' in value:
        msw = value['max_sentence_words']
        if type(msw) is not int or not 0 <= msw <= 200:
            raise ValueError('virheellinen style_profile')
    return value


def _validate_word(msg):
    word = msg.get('word')
    if not isinstance(word, str):
        raise ValueError('odotettiin {"word": "..."}')
    clean = word.strip()
    if (not clean or '\n' in clean or '\r' in clean
            or len(clean) > MAX_ITEM_LEN or clean.startswith('#')):
        raise ValueError('virheellinen sana')
    return clean


def _handle_check(msg, api_port, token):
    if not isinstance(msg.get('text'), str):
        return {'error': 'odotettiin {"text": "..."}'}
    try:
        use_rules = _validate_bool(msg, 'use_rules', True)
        use_spelling = _validate_bool(msg, 'use_spelling', True)
        include_stats = _validate_bool(msg, 'include_stats', False)
        include_fixed = _validate_bool(msg, 'include_fixed', False)
        style_profile = _validate_style_profile(msg.get('style_profile'))
        ignore_words = _validate_str_list(msg, 'ignore_words', MAX_IGNORE_WORDS)
        ignore_rules = _validate_str_list(msg, 'ignore_rules', MAX_IGNORE_RULES)
        min_severity = msg.get('min_severity')
        if min_severity is not None and (
            not isinstance(min_severity, str) or min_severity not in VALID_SEVERITIES
        ):
            raise ValueError('virheellinen min_severity')
    except ValueError as e:
        return {'error': str(e)}
    try:
        result = client.check(
            msg['text'],
            port=api_port,
            token=token,
            use_rules=use_rules,
            use_spelling=use_spelling,
            style_profile=style_profile,
            ignore_words=ignore_words,
            ignore_rules=ignore_rules,
            min_severity=min_severity,
            include_stats=include_stats,
            include_fixed=include_fixed,
        )
    except Exception:
        # Ei poikkeustekstia ulos: saattaisi sisaltaa tekstikatkelmia.
        return {'error': 'tarkistus epaonnistui'}
    if include_stats or include_fixed:
        return result if isinstance(result, dict) else {'suggestions': result}
    return {'suggestions': result}


def handle_message(msg, api_port=8377, token=None):
    """Kasittele yksi dekoodattu protokollaviesti ja palauta vastaussanakirja."""
    if not isinstance(msg, dict):
        return {'error': 'odotettiin JSON-objekti'}
    action = msg.get('action')
    if action is None:
        action = 'check'
    elif not isinstance(action, str) or action not in VALID_ACTIONS:
        return {'error': 'tuntematon toiminto'}

    if action == 'check':
        return _handle_check(msg, api_port, token)

    if action == 'rules':
        try:
            return {'rules': client.rules(port=api_port)}
        except Exception:
            return {'error': 'saantojen haku epaonnistui'}

    if action == 'list_words':
        try:
            return {'words': sorted(wordlist.load_user_words(), key=str.lower)}
        except Exception:
            return {'error': 'sanalistan luku epaonnistui'}

    try:
        word = _validate_word(msg)
    except ValueError as e:
        return {'error': str(e)}

    if action == 'add_word':
        try:
            return {'added': bool(wordlist.add_user_word(word)), 'word': word}
        except ValueError:
            return {'error': 'virheellinen sana'}
        except Exception:
            return {'error': 'sanalistan kasittely epaonnistui'}

    # action == 'remove_word'
    try:
        return {'removed': bool(wordlist.remove_user_word(word)), 'word': word}
    except Exception:
        return {'error': 'sanalistan kasittely epaonnistui'}


def main(api_port=8377):
    """Silmukka. stdout:hin kirjoitetaan VAIN protokollakehyksia -
    ei tracebackia, ei logitusta (stdout on selaimen kanava)."""
    # Sovelluskohtainen enrollment: PUNAKYNA_APP -> tokens/<app>
    # (luotu erikseen: python -m punakyna --enroll-app <app>). Ilman
    # muuttujaa kaytetaan perus-tunnusta taaksepain yhteensopivasti.
    app = os.environ.get('PUNAKYNA_APP')
    try:
        token = (tokenfile.read_app_token(app) if app
                 else client.read_token())
    except (FileNotFoundError, tokenfile.TokenError):
        # Ei tracebackia stdoutiin: se on selaimen protokollakanava.
        write_message(sys.stdout, {'error': 'ei rekisteroity: suorita '
                                   'python -m punakyna --enroll-app ' +
                                   (app or 'selain')})
        return 1
    while True:
        try:
            msg = read_message(sys.stdin)
        except _FrameDesync:
            write_message(sys.stdout, {'error': 'virheellinen viesti'})
            return 0
        except (ValueError, json.JSONDecodeError, UnicodeDecodeError):
            write_message(sys.stdout, {'error': 'virheellinen viesti'})
            continue
        if msg is None:
            return 0
        write_message(sys.stdout, handle_message(msg, api_port=api_port, token=token))


if __name__ == '__main__':
    sys.exit(main())
