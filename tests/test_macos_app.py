# -*- coding: utf-8 -*-
"""Punakynä.app on itsenäinen (macOS).

Ajetaan vain, kun PUNAKYNA_APP osoittaa rakennettuun sovellukseen
(packaging/macos/build_app.py). Tarkistaa, että sovellus toimii ilman
Homebrew'ta, käyttäjän Pythonia tai ympäristömuuttujia, ettei yksikään
mukana tuleva kirjasto viittaa sovelluksen ulkopuolelle, ja että
Postilaatikon käynnistyskättely toimii.
"""
import json
import os
import subprocess
import sys
import urllib.request

import pytest

APP = os.environ.get('PUNAKYNA_APP', '')
pytestmark = pytest.mark.skipif(sys.platform != 'darwin' or not APP, reason='PUNAKYNA_APP ei asetettu')

LAUNCHER = os.path.join(APP, 'Contents', 'MacOS', 'punakyna')


def _clean_env(tmp_path):
    # No Homebrew, no user Python, no Punakynä variables.
    return {'HOME': str(tmp_path), 'PATH': '/usr/bin:/bin', 'LANG': 'fi_FI.UTF-8'}


def test_checks_text_with_nothing_but_the_app(tmp_path):
    result = subprocess.run([LAUNCHER, '--json'], input='Tämä on virhe virhe. Kirjotin väärin.',
                            capture_output=True, text=True, env=_clean_env(tmp_path), timeout=60)
    assert result.returncode == 0, result.stderr
    rules = {s['rule'] for s in json.loads(result.stdout)}
    assert 'DOUBLE_WORD' in rules
    assert 'SPELL_UNKNOWN' in rules, 'the bundled dictionary must be found'


def test_no_library_points_outside_the_app():
    outside = []
    for dirpath, _, files in os.walk(APP):
        for name in files:
            path = os.path.join(dirpath, name)
            if os.path.islink(path):
                continue
            with open(path, 'rb') as f:
                if f.read(4) not in (b'\xcf\xfa\xed\xfe', b'\xca\xfe\xba\xbe'):
                    continue
            deps = subprocess.run(['otool', '-L', path], capture_output=True, text=True).stdout
            for line in deps.splitlines()[1:]:
                dep = line.strip().split(' ', 1)[0]
                if dep.startswith(('/opt/homebrew', '/usr/local', '/Users/')):
                    outside.append(f'{os.path.relpath(path, APP)} -> {dep}')
    assert outside == []


def test_signature_is_valid():
    result = subprocess.run(['codesign', '--verify', '--deep', '--strict', APP], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr


def test_postilaatikko_handshake(tmp_path):
    proc = subprocess.Popen([LAUNCHER, '--serve', '--port', '0', '--token-stdin', '--exit-with-parent'],
                            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            env=_clean_env(tmp_path), text=True)
    try:
        proc.stdin.write('apptoken-0123456789\n')
        proc.stdin.flush()
        port = json.loads(proc.stdout.readline())['port']
        req = urllib.request.Request(f'http://127.0.0.1:{port}/check', method='POST',
                                     data=json.dumps({'text': 'Tämä on virhe virhe.'}).encode(),
                                     headers={'Content-Type': 'application/json', 'Authorization': 'Bearer apptoken-0123456789'})
        with urllib.request.urlopen(req, timeout=20) as resp:
            assert any(s['rule'] == 'DOUBLE_WORD' for s in json.loads(resp.read())['suggestions'])
        proc.stdin.close()
        assert proc.wait(timeout=10) == 0
    finally:
        if proc.poll() is None:
            proc.kill()
