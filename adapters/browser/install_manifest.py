#!/usr/bin/env python3
"""Luo ja valinnaisesti asenna Punakynän native messaging -isäntämanifesti.

Oletuksena tulostaa manifestin JSON-muodossa stdout:iin ilman levykirjoitusta.
Tiedosto kirjoitetaan vasta, kun --install annetaan nimenomaisesti.

Selainkohtaiset avaimet:
- chrome / chromium: vain allowed_origins (chrome-extension://<id>/)
- firefox: vain allowed_extensions (<addon-id>)
"""
import argparse
import json
import os
import re
import sys
import tempfile
from pathlib import Path

HOST_NAME = 'fi.punakyna.host'
HOST_DESCRIPTION = 'Punakynä-paikallisoikoluvun native messaging -isäntä'
MANIFEST_FILENAME = f'{HOST_NAME}.json'

_CHROME_ID_RE = re.compile(r'[a-p]{32}')
_FIREFOX_EMAIL_RE = re.compile(
    r'[A-Za-z0-9][A-Za-z0-9._+-]*@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+'
)
_FIREFOX_UUID_RE = re.compile(
    r'\{[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-'
    r'[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\}'
)
_MAX_FIREFOX_ID_LEN = 128

_DEFAULT_HOST = Path(__file__).resolve().parent / 'native_host.py'


def validate_extension_id(browser, raw_id):
    """Tarkista selaimen laajennustunnus tiukasti ja palauta se sellaisenaan."""
    if not isinstance(raw_id, str) or not raw_id:
        raise ValueError('laajennustunnus puuttuu')
    if browser in ('chrome', 'chromium'):
        if not _CHROME_ID_RE.fullmatch(raw_id):
            raise ValueError(
                'virheellinen Chrome/Chromium-laajennustunnus: '
                'vaaditaan tasan 32 pientä merkkiä väliltä a-p'
            )
        return raw_id
    if browser == 'firefox':
        if len(raw_id) > _MAX_FIREFOX_ID_LEN:
            raise ValueError('liian pitkä Firefox-laajennustunnus')
        if _FIREFOX_EMAIL_RE.fullmatch(raw_id) or _FIREFOX_UUID_RE.fullmatch(raw_id):
            return raw_id
        raise ValueError(
            'virheellinen Firefox-laajennustunnus: '
            'vaaditaan sähköpostimuotoinen tunnus (esim. nimi@esimerkki.invalid) tai {UUID}'
        )
    raise ValueError(f'tuntematon selain: {browser}')


def resolve_host_path(raw_path):
    """Ratkaise isäntäskriptin absoluuttinen polku ja varmista että se on olemassa."""
    path = Path(raw_path).expanduser().resolve() if raw_path else _DEFAULT_HOST.resolve()
    if not path.is_file():
        raise ValueError(f'isäntätiedostoa ei löydy: {path}')
    return path


def default_target_dir(browser):
    """Palauta käyttäjätason NativeMessagingHosts-oletushakemisto."""
    home = Path.home()
    if sys.platform == 'darwin':
        base = home / 'Library' / 'Application Support'
        mapping = {
            'chrome': base / 'Google' / 'Chrome' / 'NativeMessagingHosts',
            'chromium': base / 'Chromium' / 'NativeMessagingHosts',
            'firefox': base / 'Mozilla' / 'NativeMessagingHosts',
        }
    elif sys.platform.startswith('linux'):
        mapping = {
            'chrome': home / '.config' / 'google-chrome' / 'NativeMessagingHosts',
            'chromium': home / '.config' / 'chromium' / 'NativeMessagingHosts',
            'firefox': home / '.mozilla' / 'native-messaging-hosts',
        }
    else:
        raise ValueError(f'oletushakemistoa ei ole määritelty alustalle: {sys.platform}')
    if browser not in mapping:
        raise ValueError(f'tuntematon selain: {browser}')
    return mapping[browser]


def build_manifest(browser, extension_id, host_path):
    """Rakenna selainkohtainen native messaging -manifestisanakirja."""
    valid_id = validate_extension_id(browser, extension_id)
    resolved_host = resolve_host_path(host_path)
    manifest = {
        'name': HOST_NAME,
        'description': HOST_DESCRIPTION,
        'path': str(resolved_host),
        'type': 'stdio',
    }
    if browser in ('chrome', 'chromium'):
        manifest['allowed_origins'] = [f'chrome-extension://{valid_id}/']
    else:
        manifest['allowed_extensions'] = [valid_id]
    return manifest


def write_manifest(manifest, target_dir, force=False):
    """Kirjoita manifesti hakemistoon. Kieltäytyy ylikirjoituksesta ilman --force."""
    target_path = Path(target_dir).expanduser() / MANIFEST_FILENAME
    target_path.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(manifest, ensure_ascii=False, indent=2) + '\n'
    if not force:
        try:
            with open(target_path, 'x', encoding='utf-8') as fh:
                fh.write(payload)
        except FileExistsError as exc:
            raise FileExistsError(
                f'manifesti on jo olemassa: {target_path} (käytä --force ylikirjoittamiseen)'
            ) from exc
        return target_path

    fd, tmp_name = tempfile.mkstemp(
        prefix=f'.{MANIFEST_FILENAME}.',
        dir=str(target_path.parent),
    )
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as fh:
            fh.write(payload)
        os.chmod(tmp_name, 0o644)
        os.replace(tmp_name, target_path)
    except Exception:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise
    return target_path


def _build_parser():
    parser = argparse.ArgumentParser(
        description='Luo tai asenna Punakynän native messaging -isäntämanifesti.',
    )
    parser.add_argument(
        '--browser',
        required=True,
        choices=('chrome', 'chromium', 'firefox'),
        help='Kohdeselain (määrittää allowed_origins- tai allowed_extensions-avaimen).',
    )
    parser.add_argument(
        '--id',
        required=True,
        dest='extension_id',
        help='Chrome/Chromium: 32 merkkiä [a-p]. Firefox: esim. nimi@esimerkki.invalid tai {UUID}.',
    )
    parser.add_argument(
        '--host-path',
        default=None,
        help='Polku native_host.py-skriptiin (oletus: viereinen native_host.py).',
    )
    parser.add_argument(
        '--target-dir',
        default=None,
        help='Kohdehakemisto --install-asennukselle (ohittaa selaimen oletushakemiston).',
    )
    parser.add_argument(
        '--install',
        action='store_true',
        help=f'Kirjoita {MANIFEST_FILENAME} kohdehakemistoon (ilman lippua vain stdout-esikatselu).',
    )
    parser.add_argument(
        '--force',
        action='store_true',
        help='Salli olemassa olevan manifestin ylikirjoittaminen (--install).',
    )
    return parser


def main(argv=None):
    parser = _build_parser()
    args = parser.parse_args(argv)
    try:
        manifest = build_manifest(args.browser, args.extension_id, args.host_path)
        if not args.install:
            sys.stdout.write(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n')
            return 0
        target_dir = (
            Path(args.target_dir).expanduser()
            if args.target_dir
            else default_target_dir(args.browser)
        )
        written = write_manifest(manifest, target_dir, force=args.force)
    except (ValueError, FileExistsError, OSError) as exc:
        sys.stderr.write(f'Virhe: {exc}\n')
        return 1
    sys.stdout.write(f'{written}\n')
    return 0


if __name__ == '__main__':
    sys.exit(main())
