"""Paikallinen käyttäjän oma sanalista (ohitettavat erikois- ja brändisanat).

Peilaa style_settings.py-mallia: käyttää PUNAKYNA_CONFIG-ympäristömuuttujaa
ja kirjoittaa atomisesti väliaikaistiedoston kautta. Ei koskaan verkkoa.
"""
import os
import tempfile
from pathlib import Path


def wordlist_path():
    return Path(os.path.expanduser(os.environ.get('PUNAKYNA_CONFIG', '~/.config/punakyna'))) / 'wordlist.txt'


def load_user_words(path=None):
    """Lataa käyttäjän sanalista (yksi sana rivillä, #-kommentit ohitetaan)."""
    target = Path(path) if path is not None else wordlist_path()
    try:
        raw = target.read_text(encoding='utf-8')
    except OSError:
        return set()
    words = set()
    for line in raw.splitlines():
        w = line.split('#', 1)[0].strip()
        if w:
            words.add(w)
    return words


def _write_words(words, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(dir=str(path.parent), prefix='.wordlist-')
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as out:
            if words:
                out.write('\n'.join(sorted(words, key=str.lower)) + '\n')
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def add_user_word(word, path=None):
    """Lisää sana käyttäjän sanalistaan. Palauttaa True jos lisättiin uutena."""
    clean = (word or '').strip()
    if not clean or '\n' in clean or '\r' in clean or len(clean) > 100 or clean.startswith('#'):
        raise ValueError(f'virheellinen sana: {word!r}')
    target = Path(path) if path is not None else wordlist_path()
    words = load_user_words(target)
    if any(w.lower() == clean.lower() for w in words):
        return False
    words.add(clean)
    _write_words(words, target)
    return True


def remove_user_word(word, path=None):
    """Poista sana käyttäjän sanalistasta (kirjainkoosta riippumatta)."""
    clean = (word or '').strip().lower()
    if not clean:
        return False
    target = Path(path) if path is not None else wordlist_path()
    words = load_user_words(target)
    remaining = {w for w in words if w.lower() != clean}
    if len(remaining) == len(words):
        return False
    _write_words(remaining, target)
    return True
