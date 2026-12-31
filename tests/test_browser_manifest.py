"""Yksikkö- ja CLI-testit native messaging -manifestin asennusskriptille."""
import json
import os
import stat
import subprocess
import sys
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[1]
_BROWSER_DIR = _ROOT / 'adapters' / 'browser'
_SCRIPT = _BROWSER_DIR / 'install_manifest.py'
_HOST = _BROWSER_DIR / 'native_host.py'

_VALID_CHROME_ID = 'abcdefghijklmnopabcdefghijklmnop'
_VALID_FIREFOX_ID = 'punakyna@esimerkki.invalid'
_VALID_FIREFOX_UUID = '{12345678-1234-4abc-8def-1234567890ab}'


def _run_cli(*args):
    return subprocess.run(
        [sys.executable, str(_SCRIPT), *args],
        capture_output=True,
        text=True,
        check=False,
    )


def test_native_host_is_executable():
    mode = _HOST.stat().st_mode
    assert mode & stat.S_IXUSR, f'{_HOST} missing user execute bit'
    assert os.access(_HOST, os.X_OK), f'{_HOST} is not executable'


def test_chrome_dry_run_emits_only_allowed_origins(tmp_path):
    target_dir = tmp_path / 'nmh'
    res = _run_cli(
        '--browser', 'chrome',
        '--id', _VALID_CHROME_ID,
        '--target-dir', str(target_dir),
    )
    assert res.returncode == 0, res.stderr
    assert res.stderr == ''
    assert not target_dir.exists()

    data = json.loads(res.stdout)
    assert data['name'] == 'fi.punakyna.host'
    assert data['type'] == 'stdio'
    assert data['path'] == str(_HOST.resolve())
    assert data['allowed_origins'] == [f'chrome-extension://{_VALID_CHROME_ID}/']
    assert 'allowed_extensions' not in data


def test_chromium_dry_run_emits_only_allowed_origins():
    res = _run_cli('--browser', 'chromium', '--id', _VALID_CHROME_ID)
    assert res.returncode == 0, res.stderr
    data = json.loads(res.stdout)
    assert data['allowed_origins'] == [f'chrome-extension://{_VALID_CHROME_ID}/']
    assert 'allowed_extensions' not in data


def test_firefox_dry_run_emits_only_allowed_extensions(tmp_path):
    target_dir = tmp_path / 'nmh'
    res = _run_cli(
        '--browser', 'firefox',
        '--id', _VALID_FIREFOX_ID,
        '--target-dir', str(target_dir),
    )
    assert res.returncode == 0, res.stderr
    assert not target_dir.exists()

    data = json.loads(res.stdout)
    assert data['name'] == 'fi.punakyna.host'
    assert data['type'] == 'stdio'
    assert data['path'] == str(_HOST.resolve())
    assert data['allowed_extensions'] == [_VALID_FIREFOX_ID]
    assert 'allowed_origins' not in data


def test_firefox_accepts_uuid_addon_id():
    res = _run_cli('--browser', 'firefox', '--id', _VALID_FIREFOX_UUID)
    assert res.returncode == 0, res.stderr
    data = json.loads(res.stdout)
    assert data['allowed_extensions'] == [_VALID_FIREFOX_UUID]
    assert 'allowed_origins' not in data


@pytest.mark.parametrize('bad_id', [
    '',
    '   ',
    'a' * 31,
    'a' * 33,
    'A' * 32,
    'a' * 31 + 'q',
    'a' * 31 + '0',
    f'chrome-extension://{_VALID_CHROME_ID}/',
    f'{_VALID_CHROME_ID}\n',
    'punakyna@esimerkki.invalid',
    '*',
])
def test_chrome_rejects_invalid_id(bad_id):
    res = _run_cli('--browser', 'chrome', '--id', bad_id)
    assert res.returncode != 0
    assert res.stdout == ''
    assert res.stderr.strip() != ''


@pytest.mark.parametrize('bad_id', [
    '',
    '   ',
    _VALID_CHROME_ID,
    'not-an-addon-id',
    '@esimerkki.invalid',
    'punakyna@',
    'punakyna@localhost',
    'punakyna@esimerkki..invalid',
    'punakyna@esimerkki.invalid ',
    'punakyna@esimerkki.invalid\n',
    'a@b.c' + 'x' * 130,
    '{not-a-uuid}',
    'https://esimerkki.invalid/*',
    '*',
])
def test_firefox_rejects_invalid_id(bad_id):
    res = _run_cli('--browser', 'firefox', '--id', bad_id)
    assert res.returncode != 0
    assert res.stdout == ''
    assert res.stderr.strip() != ''


def test_missing_host_path_is_rejected(tmp_path):
    missing = tmp_path / 'does_not_exist.py'
    res = _run_cli(
        '--browser', 'chrome',
        '--id', _VALID_CHROME_ID,
        '--host-path', str(missing),
    )
    assert res.returncode != 0
    assert res.stdout == ''
    assert res.stderr.strip() != ''


def test_install_writes_manifest_and_refuses_overwrite_without_force(tmp_path):
    target_dir = tmp_path / 'nested' / 'NativeMessagingHosts'
    custom_host = tmp_path / 'custom_host.py'
    custom_host.write_text('#!/usr/bin/env python3\n', encoding='utf-8')

    first = _run_cli(
        '--browser', 'chrome',
        '--id', _VALID_CHROME_ID,
        '--host-path', str(custom_host),
        '--target-dir', str(target_dir),
        '--install',
    )
    assert first.returncode == 0, first.stderr

    manifest_path = target_dir / 'fi.punakyna.host.json'
    assert manifest_path.is_file()
    written = json.loads(manifest_path.read_text(encoding='utf-8'))
    assert written['path'] == str(custom_host.resolve())
    assert written['allowed_origins'] == [f'chrome-extension://{_VALID_CHROME_ID}/']
    assert 'allowed_extensions' not in written

    original_text = manifest_path.read_text(encoding='utf-8')
    second = _run_cli(
        '--browser', 'firefox',
        '--id', _VALID_FIREFOX_ID,
        '--host-path', str(custom_host),
        '--target-dir', str(target_dir),
        '--install',
    )
    assert second.returncode != 0
    assert second.stderr.strip() != ''
    assert manifest_path.read_text(encoding='utf-8') == original_text

    third = _run_cli(
        '--browser', 'firefox',
        '--id', _VALID_FIREFOX_ID,
        '--host-path', str(custom_host),
        '--target-dir', str(target_dir),
        '--install',
        '--force',
    )
    assert third.returncode == 0, third.stderr
    overwritten = json.loads(manifest_path.read_text(encoding='utf-8'))
    assert overwritten['allowed_extensions'] == [_VALID_FIREFOX_ID]
    assert 'allowed_origins' not in overwritten


def test_host_path_is_resolved_absolute(tmp_path):
    target_dir = tmp_path / 'nmh'
    rel_host = os.path.relpath(_HOST, start=_ROOT)
    res = subprocess.run(
        [
            sys.executable, str(_SCRIPT),
            '--browser', 'firefox',
            '--id', _VALID_FIREFOX_ID,
            '--host-path', rel_host,
            '--target-dir', str(target_dir),
        ],
        cwd=_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert res.returncode == 0, res.stderr
    data = json.loads(res.stdout)
    assert Path(data['path']).is_absolute()
    assert data['path'] == str(_HOST.resolve())
    assert not target_dir.exists()
