"""External CC BY 4.0 Kotus Nykysuomen sanalista importer & compound prototype.

This module downloads/parses Kotus's modern Finnish wordlist outside the git
repository with explicit CC BY 4.0 attribution, and provides an opt-in
prototype checker for compound errors (`yhdyssanavirhe`). No third-party
wordlist data is bundled or committed in this repo.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile
import urllib.request

from .rules import Suggestion

KOTUS_2024_URL = 'https://kaino.kotus.fi/lataa/nykysuomensanalista2024.txt'
KOTUS_2024_SHA256 = 'bfa3d6a630fdff100d7765ee057f55f9b5b0c25045dbdfa809d3e4d1b4473cb3'
MAX_KOTUS_BYTES = 64 * 1024 * 1024
KOTUS_LICENSE = 'CC BY 4.0'
KOTUS_ATTRIBUTION = (
    'Nykysuomen sanalista 2024, Kotimaisten kielten keskus (Kotus), '
    f'{KOTUS_2024_URL}, lisenssi: {KOTUS_LICENSE}.\n'
)

_EXPECTED_HEADER = ('Hakusana', 'Homonymia', 'Sanaluokka', 'Taivutustiedot')
_WORD_RE = re.compile(r"[A-Za-zÅÄÖåäö]+")
_NON_COMPOUND_WORDS = frozenset({
    'ja', 'tai', 'sekä', 'eli', 'mutta', 'vaan', 'että', 'jotta', 'koska',
    'kun', 'jos', 'vaikka', 'kuin', 'niin', 'siis', 'sillä', 'myös', 'vain',
    'on', 'ovat', 'oli', 'olivat', 'ei', 'en', 'et', 'emme', 'ette', 'eivät',
    'ole', 'olla', 'se', 'ne', 'tämä', 'nämä', 'tuo', 'nuo', 'hän', 'he',
    'me', 'te', 'minä', 'sinä', 'joka', 'jotka', 'mikä', 'mitkä', 'mitä',
    'sitä', 'sen', 'tätä', 'tämän', 'yksi', 'kaksi', 'kolme', 'iso', 'pieni',
    'hyvä', 'huono', 'uusi', 'vanha', 'oma', 'eri', 'moni', 'usea', 'koko',
    'ensi', 'viime', 'nyt', 'jo', 'vielä', 'sitten', 'aina', 'usein',
    'alla', 'yli', 'alle', 'ennen', 'jälkeen', 'kanssa', 'ilman', 'kohti',
})


@dataclass(frozen=True)
class KotusLexicon:
    headwords: frozenset[str]
    apart_from_joined: dict[str, str]
    metadata: dict[str, object]


def default_kotus_dir() -> Path:
    base = os.environ.get('PUNAKYNA_DATA')
    if base:
        return Path(base).expanduser() / 'kotus'
    return Path.home() / '.cache' / 'punakyna' / 'kotus'


def _inside_git_repo(path: Path) -> bool:
    cur = path.resolve()
    for candidate in (cur, *cur.parents):
        if (candidate / '.git').exists():
            return True
    return False


def _atomic_write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(dir=str(path.parent), prefix=f'.{path.name}-')
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            f.write(text)
        os.replace(tmp_name, path)
    finally:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)


def parse_kotus_tsv(text: str, metadata: dict[str, object] | None = None) -> KotusLexicon:
    """Parse Kotus Nykysuomen sanalista TSV into a headword set & apart-pair map."""
    clean = text.lstrip('\ufeff')
    lines = [line for line in clean.splitlines() if line.strip()]
    if not lines:
        raise ValueError('Kotus-tiedosto on tyhjä (otsake puuttuu).')
    header = tuple(col.strip() for col in lines[0].split('\t'))
    if header[:len(_EXPECTED_HEADER)] != _EXPECTED_HEADER:
        raise ValueError(
            f'Odottamaton Kotus-otsake: {header!r}; odotettiin {_EXPECTED_HEADER!r}'
        )

    headwords: set[str] = set()
    two_word: set[str] = set()
    for line in lines[1:]:
        cols = line.split('\t')
        word = cols[0].strip()
        if not word:
            continue
        low = word.lower()
        headwords.add(low)
        if (
            low.count(' ') == 1
            and '-' not in low
            and '\u2011' not in low
            and '\u2013' not in low
        ):
            a, b = low.split(' ', 1)
            if a.isalpha() and b.isalpha():
                two_word.add(low)

    apart_from_joined: dict[str, str] = {}
    for mw in sorted(two_word):
        joined = mw.replace(' ', '')
        # Skip if the closed form itself is a valid Kotus headword.
        if joined not in headwords:
            apart_from_joined[joined] = mw

    meta = dict(metadata or {})
    meta.setdefault('source_url', KOTUS_2024_URL)
    meta.setdefault('license', KOTUS_LICENSE)
    meta.setdefault('attribution', KOTUS_ATTRIBUTION.strip())
    meta['headword_count'] = len(headwords)
    meta['apart_pair_count'] = len(apart_from_joined)
    return KotusLexicon(
        headwords=frozenset(headwords),
        apart_from_joined=apart_from_joined,
        metadata=meta,
    )


def import_kotus(
    target_dir: Path | str | None = None,
    *,
    source_file: Path | str | None = None,
    url: str = KOTUS_2024_URL,
    expected_sha256: str = KOTUS_2024_SHA256,
    verify_sha256: bool = True,
    allow_repo_path: bool = False,
) -> dict[str, object]:
    """Download (or read local file) and build external kotus_index.json + ATTRIBUTION.txt."""
    out_dir = Path(target_dir).expanduser() if target_dir else default_kotus_dir()
    if not allow_repo_path and _inside_git_repo(out_dir):
        raise ValueError(
            f'Kieltäydytään kirjoittamasta Kotus-aineistoa git-repositorion sisään: {out_dir}'
        )

    if source_file is not None:
        raw_bytes = Path(source_file).read_bytes()
        source_desc = str(Path(source_file))
    else:
        req = urllib.request.Request(
            url,
            headers={'User-Agent': 'punakyna-kotus-importer/0.1 (github.com/ollisulopuisto/punakyna)'},
        )
        with urllib.request.urlopen(req, timeout=60) as resp:
            raw_bytes = resp.read(MAX_KOTUS_BYTES + 1)
        if len(raw_bytes) > MAX_KOTUS_BYTES:
            raise ValueError(
                f'Kotus-lataus ylittää kokorajan ({MAX_KOTUS_BYTES} tavua)'
            )
        source_desc = url

    digest = hashlib.sha256(raw_bytes).hexdigest()
    if verify_sha256 and digest != expected_sha256:
        raise ValueError(
            f'SHA-256 ei täsmää: saatiin {digest}, odotettiin {expected_sha256}'
        )

    text = raw_bytes.decode('utf-8')
    lex = parse_kotus_tsv(
        text,
        metadata={
            'source': source_desc,
            'source_url': url,
            'sha256': digest,
            'license': KOTUS_LICENSE,
            'attribution': KOTUS_ATTRIBUTION.strip(),
        },
    )

    payload = {
        'metadata': lex.metadata,
        'headwords': sorted(lex.headwords),
        'apart_from_joined': dict(sorted(lex.apart_from_joined.items())),
    }
    _atomic_write_text(out_dir / 'ATTRIBUTION.txt', KOTUS_ATTRIBUTION)
    _atomic_write_text(
        out_dir / 'kotus_index.json',
        json.dumps(payload, ensure_ascii=False, separators=(',', ':')),
    )
    return lex.metadata


def load_kotus_index(target_dir: Path | str | None = None) -> KotusLexicon:
    """Load pre-imported external kotus_index.json."""
    out_dir = Path(target_dir).expanduser() if target_dir else default_kotus_dir()
    idx_path = out_dir / 'kotus_index.json'
    if not idx_path.is_file():
        raise FileNotFoundError(
            f'Kotus-hakemistoa ei löydy ({idx_path}). '
            'Lataa aineisto ensin: uv run python scripts/import_kotus.py'
        )
    data = json.loads(idx_path.read_text(encoding='utf-8'))
    return KotusLexicon(
        headwords=frozenset(data['headwords']),
        apart_from_joined=dict(data['apart_from_joined']),
        metadata=dict(data.get('metadata', {})),
    )


def _match_case(original: str, replacement: str) -> str:
    if original.isupper():
        return replacement.upper()
    if original[:1].isupper():
        return replacement[:1].upper() + replacement[1:]
    return replacement


def check_compounds_kotus(
    text: str,
    lexicon: KotusLexicon,
    *,
    include_splits: bool = False,
) -> list[Suggestion]:
    """Opt-in compound-error prototype backed by Kotus Nykysuomen sanalista (CC BY 4.0)."""
    words = [(m.group(0), m.start(), m.end()) for m in _WORD_RE.finditer(text)]
    out: list[Suggestion] = []
    apart = lexicon.apart_from_joined
    hw = lexicon.headwords

    for w, start, end in words:
        low = w.lower()
        target = apart.get(low)
        if target is not None:
            fix = _match_case(w, target)
            out.append(Suggestion(
                rule='COMPOUND_KOTUS_APART',
                category='style',
                severity='info',
                start=start,
                end=end,
                message=(
                    f'Kotus-sanaston mukaan ilmaus kirjoitetaan erilleen: "{target}" '
                    f'(Nykysuomen sanalista 2024, CC BY 4.0).'
                ),
                replacements=[fix],
            ))

    if include_splits:
        for i in range(len(words) - 1):
            w1, s1, e1 = words[i]
            w2, s2, e2 = words[i + 1]
            # Require exactly one inline space between words (no punctuation/newlines).
            if text[e1:s2] not in (' ', '\u00a0'):
                continue
            l1, l2 = w1.lower(), w2.lower()
            if len(l1) < 3 or len(l2) < 3:
                continue
            if l1 in _NON_COMPOUND_WORDS or l2 in _NON_COMPOUND_WORDS:
                continue
            if f'{l1} {l2}' in hw:
                continue
            joined = l1 + l2
            if joined in hw:
                fix = _match_case(w1, joined)
                out.append(Suggestion(
                    rule='COMPOUND_KOTUS_JOIN',
                    category='style',
                    severity='info',
                    start=s1,
                    end=e2,
                    message=(
                        f'Kotus-sanastosta löytyy yhdyssana "{joined}" — tarkista, '
                        f'kuuluuko sanat kirjoittaa yhteen (CC BY 4.0).'
                    ),
                    replacements=[fix],
                ))

    out.sort(key=lambda s: (s.start, s.end, s.rule))
    return out
