# -*- coding: utf-8 -*-
"""Punakynä sovelluksen sisäisenä palveluna (Postilaatikko käynnistää sen).

--serve --port 0 --token-stdin --exit-with-parent:
- vapaa portti, ensimmäinen stdout-rivi on JSON {"punakyna": "ready", "port": N}
- tunnus luetaan stdinistä; vain se kelpaa, tunnustiedostoa ei luoda
- palvelu sammuu, kun stdin sulkeutuu (emoprosessi lopetti tai kaatui)
Lisäksi: --serve ei kaadu tyyliprofiiliin (cli välitti style_profile-
argumentin, jota serve() ei hyväksynyt).
"""
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request

import pytest

from punakyna import backend_voikko


def _voikko_available():
    try:
        backend_voikko.get_voikko()
        return True
    except Exception:
        return False


pytestmark = pytest.mark.skipif(not _voikko_available(), reason='libvoikko puuttuu')

TOKEN = 'testitunnus-0123456789abcdef'


def _start(tmp_path, *extra):
    env = dict(os.environ, HOME=str(tmp_path), XDG_CONFIG_HOME=str(tmp_path / 'config'))
    proc = subprocess.Popen(
        [sys.executable, '-m', 'punakyna', '--serve', '--port', '0',
         '--token-stdin', '--exit-with-parent', *extra],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        env=env, text=True)
    proc.stdin.write(TOKEN + '\n')
    proc.stdin.flush()
    line = proc.stdout.readline()
    ready = json.loads(line)
    assert ready['punakyna'] == 'ready'
    return proc, ready['port']


def _post(port, text, token=TOKEN, extra=None):
    body = json.dumps({'text': text, **(extra or {})}).encode('utf-8')
    req = urllib.request.Request(f'http://127.0.0.1:{port}/check', data=body, method='POST', headers={
        'Content-Type': 'application/json', 'Authorization': f'Bearer {token}'})
    with urllib.request.urlopen(req, timeout=10) as resp:
        return json.loads(resp.read())


def test_ready_line_port_and_stdin_token(tmp_path):
    proc, port = _start(tmp_path)
    try:
        assert port > 0
        result = _post(port, 'Tämä on virhe virhe.')
        assert isinstance(result['suggestions'], list)
        with pytest.raises(urllib.error.HTTPError) as err:
            _post(port, 'Teksti.', token='wrong-token')
        assert err.value.code == 401
        # Per-run token only: nothing is written to the user's token file.
        assert not list(tmp_path.rglob('token'))
    finally:
        proc.kill()
        proc.wait()


def test_style_advice_can_be_requested(tmp_path):
    proc, port = _start(tmp_path, '--prefer-active')
    try:
        result = _post(port, 'Päätös tehtiin eilen.')
        assert isinstance(result['suggestions'], list)
    finally:
        proc.kill()
        proc.wait()


def test_exits_when_parent_closes_stdin(tmp_path):
    proc, _ = _start(tmp_path)
    proc.stdin.close()
    deadline = time.monotonic() + 5
    while proc.poll() is None and time.monotonic() < deadline:
        time.sleep(0.05)
    try:
        assert proc.poll() is not None, 'palvelu jäi käyntiin vaikka emoprosessi sulki yhteyden'
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait()
