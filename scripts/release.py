#!/usr/bin/env python3
"""Julkaisun apuri: versionumerot ja muutosloki yhdestä paikasta.

  python3 scripts/release.py prepare 0.1.34   päivitä versiot, nimeä Unreleased-osio
  python3 scripts/release.py check            tarkista, että kaikki versiot täsmäävät
  python3 scripts/release.py notes 0.1.34     tulosta version muutosloki

Versionvaihdon yhdistäminen main-haaraan julkaisee version
(.github/workflows/release.yml).
"""
import argparse
import datetime
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
_V = r'(\d+\.\d+\.\d+)'
VERSION_FILES = {
    'pyproject.toml': r'(?m)^version = "' + _V + '"',
    'punakyna/__init__.py': r"(?m)^__version__ = '" + _V + "'",
    'adapters/libreoffice/xproofreader/description.xml': r'<version value="' + _V + '"',
    'adapters/browser/extension/manifest.json': r'"version": "' + _V + '"',
    'uv.lock': r'name = "punakyna"\nversion = "' + _V + '"',
}


def _match(root, rel):
    text = (Path(root) / rel).read_text(encoding='utf-8')
    m = re.search(VERSION_FILES[rel], text)
    if not m:
        sys.exit(f'{rel}: versionumeroa ei löydy')
    return text, m


def check(root=ROOT):
    found = {rel: _match(root, rel)[1].group(1) for rel in VERSION_FILES}
    version = found['pyproject.toml']
    wrong = [f'{rel} ({v})' for rel, v in found.items() if v != version]
    if wrong:
        sys.exit(f'Versio ei ole {version}: ' + ', '.join(wrong))
    return version


def notes(root, version):
    text = (Path(root) / 'CHANGELOG.md').read_text(encoding='utf-8')
    m = re.search(rf'(?ms)^## {re.escape(version)} \([^\n]*\n(.*?)(?=^## |\Z)', text)
    if not m or not m.group(1).strip():
        sys.exit(f'CHANGELOG.md: versiolla {version} ei ole muutoslokia')
    return m.group(1).strip() + '\n'


def prepare(root, version, date):
    if not re.fullmatch(_V, version):
        sys.exit(f'Virheellinen versio: {version}')
    current = check(root)
    if tuple(map(int, version.split('.'))) <= tuple(map(int, current.split('.'))):
        sys.exit(f'Uuden version pitää olla suurempi kuin {current}')
    log = Path(root) / 'CHANGELOG.md'
    text = log.read_text(encoding='utf-8')
    if not re.search(r'(?m)^## Unreleased\n+(?!## )\S', text):
        sys.exit('CHANGELOG.md: kirjaa muutokset ensin osioon "## Unreleased"')
    log.write_text(text.replace('## Unreleased\n', f'## {version} ({date})\n', 1), encoding='utf-8')
    for rel in VERSION_FILES:
        text, m = _match(root, rel)
        (Path(root) / rel).write_text(text[:m.start(1)] + version + text[m.end(1):], encoding='utf-8')


def main(argv=None):
    p = argparse.ArgumentParser(description='Punakynän julkaisun apuri.')
    sub = p.add_subparsers(dest='cmd', required=True)
    sub.add_parser('check')
    for name in ('notes', 'prepare'):
        sub.add_parser(name).add_argument('version')
    args = p.parse_args(argv)
    if args.cmd == 'check':
        print(check())
    elif args.cmd == 'notes':
        print(notes(ROOT, args.version), end='')
    else:
        prepare(ROOT, args.version, datetime.date.today().isoformat())
        print(f'Versio {args.version} valmis. Avaa PR; sen yhdistäminen julkaisee version.')


if __name__ == '__main__':
    main()
