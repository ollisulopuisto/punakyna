"""Red-first tests for CLI --kotus/--kotus-splits/--kotus-dir, --no-suggest, API & client use_suggest.

Uses only tiny synthetic Kotus TSV fixtures in tmp_path — zero network,
zero third-party wordlist data, and socket-less API helpers matching
tests/test_api_logic.py.
"""
import errno
import io
import json

import pytest

from punakyna import api, cli, client, kotus
from punakyna.pipeline import Suggestion

SYNTH_TSV = '\n'.join([
    'Hakusana\tHomonymia\tSanaluokka\tTaivutustiedot',
    'suomen kieli\t\t\t',
    'englannin kieli\t\t\t',
    'alun perin\t\t\t',
    'tieto\t\tsubstantiivi\t1',
    'kone\t\tsubstantiivi\t48',
    'tietokone\t\tsubstantiivi\t',
    'auto\t\tsubstantiivi\t1',
    'tie\t\tsubstantiivi\t18',
    'autotie\t\tsubstantiivi\t',
]) + '\n'


def _build_kotus_dir(tmp_path):
    src = tmp_path / 'sample_kotus.tsv'
    src.write_text(SYNTH_TSV, encoding='utf-8')
    out_dir = tmp_path / 'kotus_idx'
    kotus.import_kotus(
        target_dir=out_dir,
        source_file=src,
        verify_sha256=False,
    )
    return out_dir


# ---------------------------------------------------------------------------
# Socket-less HTTP helpers (same pattern as tests/test_api_logic.py)
# ---------------------------------------------------------------------------

class _NoCloseBytesIO(io.BytesIO):
    def close(self):
        self.flush()


class _FakeSocket:
    def __init__(self, raw_request: bytes):
        self._rfile = _NoCloseBytesIO(raw_request)
        self._wfile = _NoCloseBytesIO()
        self.sent = bytearray()
        self.timeout = None

    def settimeout(self, timeout):
        self.timeout = timeout

    def makefile(self, mode, bufsize=-1):
        return self._rfile if 'r' in mode else self._wfile

    def sendall(self, data):
        self.sent.extend(data)

    def recv(self, size):
        return b''

    def fileno(self):
        raise OSError(errno.EBADF, 'fake socket has no fd')

    @property
    def raw_response(self) -> bytes:
        return self._wfile.getvalue() or bytes(self.sent)


class _NoSocketServer:
    daemon_threads = False
    request_queue_size = 5

    def __init__(self, server_address, RequestHandlerClass):
        self.server_address = server_address
        self.RequestHandlerClass = RequestHandlerClass

    def process_request(self, request, client_address):
        self.process_request_thread(request, client_address)

    def process_request_thread(self, request, client_address):
        self.RequestHandlerClass(request, client_address, self)

    def shutdown_request(self, request):
        pass


def _make_nosocket_server(monkeypatch, **kwargs):
    monkeypatch.setattr(api, 'ThreadingHTTPServer', _NoSocketServer)
    return api.make_server(**kwargs)


def _post_json(srv, path: str, payload):
    body = json.dumps(payload, ensure_ascii=False).encode('utf-8')
    raw = (
        f'POST {path} HTTP/1.1\r\n'
        f'Host: 127.0.0.1:8377\r\n'
        f'Content-Type: application/json\r\n'
        f'Content-Length: {len(body)}\r\n'
        f'Connection: close\r\n\r\n'
    ).encode('latin-1') + body
    sock = _FakeSocket(raw)
    srv.process_request(sock, ('127.0.0.1', 50000))
    head, _, resp_body = sock.raw_response.partition(b'\r\n\r\n')
    status = int(head.decode('latin-1').split('\r\n')[0].split(' ', 2)[1])
    data = json.loads(resp_body.decode('utf-8')) if resp_body else None
    return status, data


# ---------------------------------------------------------------------------
# Client fake opener
# ---------------------------------------------------------------------------

class _FakeResp:
    def __init__(self, payload: bytes):
        self.payload = payload

    def read(self, size=-1):
        return self.payload if (size is None or size < 0) else self.payload[:size]

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


class _FakeOpener:
    def __init__(self, payload: bytes):
        self.payload = payload
        self.requests = []

    def open(self, req, timeout=None):
        self.requests.append(req)
        return _FakeResp(self.payload)


# ---------------------------------------------------------------------------
# CLI --kotus, --kotus-splits, --kotus-dir
# ---------------------------------------------------------------------------

def test_cli_kotus_off_by_default_zero_loads(monkeypatch, tmp_path, capsys):
    doc = tmp_path / 'plain.txt'
    doc.write_text('Suomenkieli ja tieto kone.\n', encoding='utf-8')

    calls = []

    def boom_load(*args, **kwargs):
        calls.append((args, kwargs))
        raise AssertionError('load_kotus_index must not be called by default')

    monkeypatch.setattr(kotus, 'load_kotus_index', boom_load)
    assert cli.main([str(doc), '--no-user-wordlist', '--json']) == 0
    data = json.loads(capsys.readouterr().out)
    assert calls == []
    assert not any(d['rule'].startswith('COMPOUND_KOTUS_') for d in data)


def test_cli_kotus_loads_once_and_flags_apart_only(monkeypatch, tmp_path, capsys):
    kotus_dir = _build_kotus_dir(tmp_path)
    f1 = tmp_path / 'a.txt'
    f2 = tmp_path / 'b.txt'
    f1.write_text('Opiskelen englanninkieli ja uusi tieto kone toimii.\n', encoding='utf-8')
    f2.write_text('Hän opiskelee englanninkieli hyvin.\n', encoding='utf-8')

    real_load = kotus.load_kotus_index
    load_count = []

    def spy_load(target_dir=None):
        load_count.append(target_dir)
        return real_load(target_dir)

    monkeypatch.setattr(kotus, 'load_kotus_index', spy_load)
    assert cli.main([
        str(f1), str(f2),
        '--no-user-wordlist',
        '--kotus',
        '--kotus-dir', str(kotus_dir),
        '--json',
    ]) == 0
    out = json.loads(capsys.readouterr().out)
    assert load_count == [str(kotus_dir)]

    f1_rules = [d['rule'] for d in out['files'][str(f1)]]
    f2_rules = [d['rule'] for d in out['files'][str(f2)]]
    assert 'COMPOUND_KOTUS_APART' in f1_rules
    assert 'COMPOUND_KOTUS_JOIN' not in f1_rules
    assert 'COMPOUND_KOTUS_APART' in f2_rules


def test_cli_kotus_splits_implies_kotus(tmp_path, capsys):
    kotus_dir = _build_kotus_dir(tmp_path)
    doc = tmp_path / 'splits.txt'
    text = 'Opiskelen englanninkieli ja uusi tieto kone toimii. Punainen auto tie johtaa metsään.\n'
    doc.write_text(text, encoding='utf-8')

    assert cli.main([
        str(doc),
        '--no-user-wordlist',
        '--kotus-splits',
        '--kotus-dir', str(kotus_dir),
        '--json',
    ]) == 0
    data = json.loads(capsys.readouterr().out)
    kotus_hits = [
        (d['rule'], text[d['start']:d['end']], d['replacements'])
        for d in data
        if d['rule'].startswith('COMPOUND_KOTUS_')
    ]
    assert ('COMPOUND_KOTUS_APART', 'englanninkieli', ['englannin kieli']) in kotus_hits
    assert ('COMPOUND_KOTUS_JOIN', 'tieto kone', ['tietokone']) in kotus_hits
    assert ('COMPOUND_KOTUS_JOIN', 'auto tie', ['autotie']) in kotus_hits


@pytest.mark.parametrize('kind', ['missing', 'corrupt_json', 'oserror'])
def test_cli_kotus_load_errors_exit_2_without_traceback(monkeypatch, tmp_path, capsys, kind):
    doc = tmp_path / 'sample.txt'
    doc.write_text('Hei maailma.\n', encoding='utf-8')
    bad_dir = tmp_path / f'bad_{kind}'

    if kind == 'corrupt_json':
        bad_dir.mkdir()
        (bad_dir / 'kotus_index.json').write_text('{not valid json', encoding='utf-8')
    elif kind == 'oserror':
        def raise_oserror(target_dir=None):
            raise OSError('lupa evätty')

        monkeypatch.setattr(kotus, 'load_kotus_index', raise_oserror)

    code = cli.main([
        str(doc),
        '--no-user-wordlist',
        '--kotus',
        '--kotus-dir', str(bad_dir),
    ])
    io_out = capsys.readouterr()
    assert code == 2
    assert io_out.err.startswith('Virhe: ')
    assert 'Traceback' not in io_out.err


def test_cli_kotus_respects_markdown_masking(tmp_path, capsys):
    kotus_dir = _build_kotus_dir(tmp_path)
    doc = tmp_path / 'note.md'
    text = (
        '```text\n'
        'englanninkieli\n'
        '```\n\n'
        'Koodi `englanninkieli` ei hälytä.\n\n'
        'Opiskelen englanninkieli hyvin.\n'
    )
    doc.write_text(text, encoding='utf-8')

    assert cli.main([
        str(doc),
        '--no-user-wordlist',
        '--kotus',
        '--kotus-dir', str(kotus_dir),
        '--json',
    ]) == 0
    data = json.loads(capsys.readouterr().out)
    hits = [d for d in data if d['rule'] == 'COMPOUND_KOTUS_APART']
    assert len(hits) == 1
    assert text[hits[0]['start']:hits[0]['end']] == 'englanninkieli'
    assert hits[0]['start'] == text.rfind('englanninkieli')


def test_cli_kotus_deduplicates_overlapping_spans(monkeypatch, tmp_path, capsys):
    kotus_dir = _build_kotus_dir(tmp_path)
    doc = tmp_path / 'overlap.txt'
    text = 'Suomenkieli ja alunperin toimivat.\n'
    doc.write_text(text, encoding='utf-8')

    # Mock check_text to already report an overlapping finding on "Suomenkieli" (0..11)
    monkeypatch.setattr(
        cli,
        'check_text',
        lambda *a, **kw: [
            Suggestion('EXISTING_RULE', 'style', 'warning', 0, 11, 'already flagged', ['Suomen kieli']),
        ],
    )
    assert cli.main([
        str(doc),
        '--no-user-wordlist',
        '--kotus',
        '--kotus-dir', str(kotus_dir),
        '--json',
    ]) == 0
    data = json.loads(capsys.readouterr().out)
    assert [(d['rule'], text[d['start']:d['end']]) for d in data] == [
        ('EXISTING_RULE', 'Suomenkieli'),
        ('COMPOUND_KOTUS_APART', 'alunperin'),
    ]


def test_cli_kotus_flows_through_filters_and_output_modes(monkeypatch, tmp_path, capsys):
    kotus_dir = _build_kotus_dir(tmp_path)
    doc = tmp_path / 'flow.txt'
    text = 'Suomenkieli ja alunperin ja tieto kone.\n'
    doc.write_text(text, encoding='utf-8')

    monkeypatch.setattr(cli, 'check_text', lambda *a, **kw: [])
    base = [str(doc), '--no-user-wordlist', '--kotus-splits', '--kotus-dir', str(kotus_dir)]

    # --only-rules
    assert cli.main([*base, '--only-rules', 'COMPOUND_KOTUS_JOIN', '--json']) == 0
    only_data = json.loads(capsys.readouterr().out)
    assert [d['rule'] for d in only_data] == ['COMPOUND_KOTUS_JOIN']

    # --ignore-rules
    assert cli.main([*base, '--ignore-rules', 'COMPOUND_KOTUS_APART', '--json']) == 0
    ign_data = json.loads(capsys.readouterr().out)
    assert [d['rule'] for d in ign_data] == ['COMPOUND_KOTUS_JOIN']

    # --min-severity (COMPOUND_KOTUS_* are info)
    assert cli.main([*base, '--min-severity', 'warning', '--json']) == 0
    assert json.loads(capsys.readouterr().out) == []

    # --fail-on info exits 1; --fail-on warning exits 0
    assert cli.main([*base, '--fail-on', 'info']) == 1
    capsys.readouterr()
    assert cli.main([*base, '--fail-on', 'warning']) == 0
    capsys.readouterr()

    # --max-issues limits displayed kotus findings
    assert cli.main([*base, '--max-issues', '1']) == 0
    max_out = capsys.readouterr().out
    assert '... (näytettiin 1/3 havaintoa)' in max_out

    # --stats counts kotus findings
    assert cli.main([*base, '--stats', '--json']) == 0
    stats_out = json.loads(capsys.readouterr().out)
    assert stats_out['stats']['total_suggestions'] == 3

    # --html renders kotus findings
    assert cli.main([*base, '--html']) == 0
    html_out = capsys.readouterr().out
    assert 'COMPOUND_KOTUS_APART' in html_out
    assert 'COMPOUND_KOTUS_JOIN' in html_out

    # --diff and --apply succeed cleanly (info findings aren't auto-applied)
    assert cli.main([*base, '--diff']) == 0
    assert 'Ei automaattisesti korjattavia' in capsys.readouterr().out
    assert cli.main([*base, '--apply']) == 0
    assert capsys.readouterr().out == text


# ---------------------------------------------------------------------------
# CLI --no-suggest
# ---------------------------------------------------------------------------

def test_cli_no_suggest_forwards_flag_and_omits_replacements(monkeypatch, tmp_path, capsys):
    doc = tmp_path / 'typo.txt'
    doc.write_text('Tämä on virheelinen sana.\n', encoding='utf-8')

    seen = []
    real_check = cli.check_text

    def spy_check(text, **kw):
        seen.append(kw.get('use_suggest'))
        return real_check(text, **kw)

    monkeypatch.setattr(cli, 'check_text', spy_check)

    assert cli.main([str(doc), '--no-user-wordlist', '--json']) == 0
    with_suggs = json.loads(capsys.readouterr().out)
    assert seen[-1] is True
    spell_on = [d for d in with_suggs if d['rule'] == 'SPELL']
    assert spell_on and spell_on[0]['replacements']

    assert cli.main([str(doc), '--no-user-wordlist', '--no-suggest', '--json']) == 0
    no_suggs = json.loads(capsys.readouterr().out)
    assert seen[-1] is False
    spell_off = [d for d in no_suggs if d['rule'] == 'SPELL']
    assert spell_off
    assert all(d['replacements'] == [] for d in spell_off)


# ---------------------------------------------------------------------------
# API POST /check use_suggest
# ---------------------------------------------------------------------------

def test_api_use_suggest_default_true_false_and_server_default(monkeypatch):
    srv = _make_nosocket_server(monkeypatch)
    seen = []
    real_check = api.check_text

    def spy_check(text, **kw):
        seen.append(kw.get('use_suggest'))
        return real_check(text, **kw)

    monkeypatch.setattr(api, 'check_text', spy_check)

    # Omitted -> True
    status, body = _post_json(srv, '/check', {'text': 'Tämä on virheelinen sana.'})
    assert status == 200
    assert seen[-1] is True
    spell_default = [s for s in body['suggestions'] if s['rule'] == 'SPELL']
    assert spell_default and spell_default[0]['replacements']

    # Explicit True
    status, _ = _post_json(srv, '/check', {'text': 'Hei.', 'use_suggest': True})
    assert status == 200
    assert seen[-1] is True

    # Explicit False -> SPELL retained with empty replacements
    status, body = _post_json(
        srv, '/check', {'text': 'Tämä on virheelinen sana.', 'use_suggest': False},
    )
    assert status == 200
    assert seen[-1] is False
    spell_off = [s for s in body['suggestions'] if s['rule'] == 'SPELL']
    assert spell_off
    assert all(s['replacements'] == [] for s in spell_off)

    # Server-level default respected when omitted
    srv_fast = _make_nosocket_server(monkeypatch, use_suggest=False)
    status, _ = _post_json(srv_fast, '/check', {'text': 'Hei.'})
    assert status == 200
    assert seen[-1] is False


@pytest.mark.parametrize('bad', ['false', 'true', 0, 1, None, [], {}])
def test_api_use_suggest_invalid_returns_400(monkeypatch, bad):
    srv = _make_nosocket_server(monkeypatch)
    status, body = _post_json(srv, '/check', {'text': 'Hei.', 'use_suggest': bad})
    assert status == 400
    assert 'use_suggest' in body['error']


# ---------------------------------------------------------------------------
# Client check(..., use_suggest=...)
# ---------------------------------------------------------------------------

def test_client_check_includes_use_suggest_only_when_false(monkeypatch):
    opener = _FakeOpener(json.dumps({'suggestions': []}).encode('utf-8'))
    monkeypatch.setattr(client, '_OPENER', opener)

    client.check('Hei.', token='t')
    payload_default = json.loads(opener.requests[0].data.decode('utf-8'))
    assert 'use_suggest' not in payload_default

    client.check('Hei.', token='t', use_suggest=True)
    payload_true = json.loads(opener.requests[1].data.decode('utf-8'))
    assert 'use_suggest' not in payload_true

    client.check('Hei.', token='t', use_suggest=False)
    payload_false = json.loads(opener.requests[2].data.decode('utf-8'))
    assert payload_false['use_suggest'] is False
