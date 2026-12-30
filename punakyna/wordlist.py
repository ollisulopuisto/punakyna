"""Paikallinen käyttäjän oma sanalista (ohitettavat erikois- ja brändisanat).

Peilaa style_settings.py-mallia: käyttää PUNAKYNA_CONFIG-ympäristömuuttujaa
ja kirjoittaa atomisesti väliaikaistiedoston kautta. Ei koskaan verkkoa.
"""
import os
import re
import tempfile
from contextlib import contextmanager
from pathlib import Path

try:
    import fcntl
except ImportError:  # pragma: no cover - Windows fallback
    fcntl = None

_COMMENT_RE = re.compile(r'\s#')


def wordlist_path():
    return Path(os.path.expanduser(os.environ.get('PUNAKYNA_CONFIG', '~/.config/punakyna'))) / 'wordlist.txt'


def _strip_comment(line):
    stripped = line.lstrip()
    if not stripped or stripped.startswith('#'):
        return ''
    m = _COMMENT_RE.search(stripped)
    if m:
        return stripped[:m.start()].strip()
    return stripped.strip()


@contextmanager
def _file_lock(path):
    if fcntl is None:  # pragma: no cover
        yield
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    lock_path = path.parent / (path.name + '.lock')
    with open(lock_path, 'a+', encoding='utf-8') as lock_file:
        fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(lock_file.fileno(), fcntl.LOCK_UN)


def load_user_words(path=None, strict=False):
    """Lataa käyttäjän sanalista (yksi sana rivillä, #-kommentit ohitetaan)."""
    target = Path(path) if path is not None else wordlist_path()
    try:
        raw = target.read_text(encoding='utf-8')
    except FileNotFoundError:
        return set()
    except OSError:
        if strict:
            raise
        return set()
    words = set()
    for line in raw.splitlines():
        w = _strip_comment(line)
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
    with _file_lock(target):
        words = load_user_words(target, strict=True)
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
    with _file_lock(target):
        words = load_user_words(target, strict=True)
        remaining = {w for w in words if w.lower() != clean}
        if len(remaining) == len(words):
            return False
        _write_words(remaining, target)
    return True
