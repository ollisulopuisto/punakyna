# -*- coding: utf-8 -*-
"""Regression tests for PR #79 review findings #13, #14, #21, #22, #23."""
import errno
import importlib.util
import io
import json
import struct
import subprocess
import sys
import types
import urllib.error
import urllib.request
from pathlib import Path

import pytest

from punakyna import api, wordlist

REPO = Path(__file__).resolve().parents[1]
NATIVE_HOST_PATH = REPO / 'adapters' / 'browser' / 'native_host.py'
LO_XP_DIR = REPO / 'adapters' / 'libreoffice' / 'xproofreader'


class _NoCloseBytesIO(io.BytesIO):
    def close(self):
        self.flush()


class _FakeSocket:
    def __init__(self, raw_request: bytes):
        self._rfile = _NoCloseBytesIO(raw_request)
        self._wfile = _NoCloseBytesIO()
        self.timeout = None

    def settimeout(self, timeout):
        self.timeout = timeout

    def makefile(self, mode, bufsize=-1):
        return self._rfile if 'r' in mode else self._wfile

    def sendall(self, data):
        self._wfile.write(data)

    def recv(self, size):
        return b''

    def fileno(self):
        raise OSError(errno.EBADF, 'fake socket has no fd')

    @property
    def raw_response(self) -> bytes:
        return self._wfile.getvalue()


class _NoSocketServer:
    daemon_threads = False
    request_queue_size = 5

    def __init__(self, server_address, RequestHandlerClass):
        self.server_address = server_address
        self.RequestHandlerClass = RequestHandlerClass
        self.last_handler = None

    def process_request(self, request, client_address):
        self.last_handler = self.RequestHandlerClass(request, client_address, self)

    def shutdown_request(self, request):
        pass


def _make_server(monkeypatch, **kwargs):
    monkeypatch.setattr(api, 'ThreadingHTTPServer', _NoSocketServer)
    return api.make_server(**kwargs)


def _parse_single_response(raw: bytes):
    assert raw.count(b'HTTP/1.1 ') == 1, f'Expected 1 HTTP response, got {raw!r}'
    head, _, body = raw.partition(b'\r\n\r\n')
    lines = head.decode('latin-1').split('\r\n')
    status = int(lines[0].split(' ', 2)[1])
    headers = {}
    for line in lines[1:]:
        k, v = line.split(':', 1)
        headers[k.lower()] = v.strip()
    data = json.loads(body.decode('utf-8')) if body else None
    return status, headers, data


def _send_raw(srv, raw: bytes):
    sock = _FakeSocket(raw)
    srv.process_request(sock, ('127.0.0.1', 50000))
    return srv.last_handler, sock.raw_response


def _build_req(method, path, headers, body=b''):
    lines = [f'{method} {path} HTTP/1.1']
    lines.extend(f'{k}: {v}' for k, v in headers.items())
    return ('\r\n'.join(lines) + '\r\n\r\n').encode('latin-1') + body


# ---------------------------------------------------------------------------
# #13 API keep-alive desync
# ---------------------------------------------------------------------------

def test_api_error_statuses_close_connection(monkeypatch):
    srv = _make_server(monkeypatch, token='secret-token', allowed_origins=('chrome-extension://ok',))
    cases = [
        # 401 bad auth
        ('POST', '/check', {'Host': '127.0.0.1:8377', 'Connection': 'keep-alive',
                            'Content-Type': 'application/json', 'Content-Length': '14',
                            'Authorization': 'Bearer wrong'}, b'{"text":"hi."}', 401),
        # 403 bad Host
        ('POST', '/check', {'Host': 'evil.example:8377', 'Connection': 'keep-alive',
                            'Content-Type': 'application/json', 'Content-Length': '14',
                            'Authorization': 'Bearer secret-token'}, b'{"text":"hi."}', 403),
        # 403 bad Origin
        ('GET', '/health', {'Host': '127.0.0.1:8377', 'Connection': 'keep-alive',
                            'Origin': 'https://evil.example'}, b'', 403),
        # 404 GET unknown
        ('GET', '/nope', {'Host': '127.0.0.1:8377', 'Connection': 'keep-alive'}, b'', 404),
        # 404 POST unknown
        ('POST', '/nope', {'Host': '127.0.0.1:8377', 'Connection': 'keep-alive',
                           'Content-Length': '5'}, b'hello', 404),
        # 404 OPTIONS
        ('OPTIONS', '/check', {'Host': '127.0.0.1:8377', 'Connection': 'keep-alive'}, b'', 404),
        # 405 GET /check
        ('GET', '/check', {'Host': '127.0.0.1:8377', 'Connection': 'keep-alive'}, b'', 405),
        # 411 missing Content-Length
        ('POST', '/check', {'Host': '127.0.0.1:8377', 'Connection': 'keep-alive',
                            'Content-Type': 'application/json',
                            'Authorization': 'Bearer secret-token'}, b'{"text":"hi."}', 411),
        # 413 oversized Content-Length
        ('POST', '/check', {'Host': '127.0.0.1:8377', 'Connection': 'keep-alive',
                            'Content-Type': 'application/json',
                            'Content-Length': str(api.MAX_BODY + 1),
                            'Authorization': 'Bearer secret-token'}, b'', 413),
        # 415 bad Content-Type
        ('POST', '/check', {'Host': '127.0.0.1:8377', 'Connection': 'keep-alive',
                            'Content-Type': 'text/plain', 'Content-Length': '5',
                            'Authorization': 'Bearer secret-token'}, b'hello', 415),
        # Transfer-Encoding: chunked (alone)
        ('POST', '/check', {'Host': '127.0.0.1:8377', 'Connection': 'keep-alive',
                            'Content-Type': 'application/json',
                            'Transfer-Encoding': 'chunked',
                            'Authorization': 'Bearer secret-token'}, b'0\r\n\r\n', 411),
        # Transfer-Encoding: chunked smuggled with Content-Length
        ('POST', '/check', {'Host': '127.0.0.1:8377', 'Connection': 'keep-alive',
                            'Content-Type': 'application/json',
                            'Transfer-Encoding': 'chunked', 'Content-Length': '10',
                            'Authorization': 'Bearer secret-token'}, b'0\r\n\r\n', 411),
    ]
    for method, path, headers, body, expected_status in cases:
        handler, raw = _send_raw(srv, _build_req(method, path, headers, body))
        status, resp_headers, _ = _parse_single_response(raw)
        assert status == expected_status, f'{method} {path} {headers}: got {status}'
        assert resp_headers.get('connection') == 'close', f'{method} {path} {headers}'
        assert handler.close_connection is True, f'{method} {path} {headers}'


@pytest.mark.parametrize('extra_headers,expected_status', [
    ({'Authorization': 'Bearer wrong', 'Content-Type': 'application/json'}, 401),
    ({'Authorization': 'Bearer secret-token', 'Content-Type': 'text/plain'}, 415),
    ({'Authorization': 'Bearer secret-token', 'Content-Type': 'application/json',
      'Transfer-Encoding': 'chunked'}, 411),
])
def test_api_pipelined_unread_body_never_parsed_as_next_request(monkeypatch, extra_headers, expected_status):
    srv = _make_server(monkeypatch, token='secret-token')
    smuggled = b'GET /health HTTP/1.1\r\nHost: 127.0.0.1:8377\r\nConnection: close\r\n\r\n'
    headers = {
        'Host': '127.0.0.1:8377',
        'Connection': 'keep-alive',
        'Content-Length': str(len(smuggled)),
    }
    headers.update(extra_headers)
    if 'Transfer-Encoding' in extra_headers:
        headers.pop('Content-Length', None)
    handler, raw = _send_raw(srv, _build_req('POST', '/check', headers, smuggled))
    status, resp_headers, _ = _parse_single_response(raw)
    assert status == expected_status
    assert resp_headers.get('connection') == 'close'
    assert handler.close_connection is True


# ---------------------------------------------------------------------------
# #14 API crashes
# ---------------------------------------------------------------------------

def test_api_non_ascii_bearer_returns_401(monkeypatch):
    srv = _make_server(monkeypatch, token='ascii-secret')
    raw_req = (
        b'POST /check HTTP/1.1\r\n'
        b'Host: 127.0.0.1:8377\r\n'
        b'Connection: keep-alive\r\n'
        b'Content-Type: application/json\r\n'
        b'Authorization: Bearer \xe4l\xe4-kaadu\r\n'
        b'Content-Length: 14\r\n\r\n'
        b'{"text":"hi."}'
    )
    handler, raw = _send_raw(srv, raw_req)
    status, headers, data = _parse_single_response(raw)
    assert status == 401
    assert 'error' in data
    assert headers.get('connection') == 'close'
    assert handler.close_connection is True


@pytest.mark.parametrize('payload', [
    b'[' * 40 + b']' * 40,
    b'[' * 60000 + b']' * 60000,
    b'{"a":' * 60000 + b'1' + b'}' * 60000,
])
def test_api_deeply_nested_json_returns_400_close(monkeypatch, payload):
    srv = _make_server(monkeypatch)
    req = _build_req(
        'POST', '/check',
        {'Host': '127.0.0.1:8377', 'Connection': 'keep-alive',
         'Content-Type': 'application/json', 'Content-Length': str(len(payload))},
        payload,
    )
    handler, raw = _send_raw(srv, req)
    status, headers, data = _parse_single_response(raw)
    assert status == 400
    assert data == {'error': 'liian syvä JSON'}
    assert headers.get('connection') == 'close'
    assert handler.close_connection is True


def test_api_brackets_inside_text_string_are_allowed(monkeypatch):
    srv = _make_server(monkeypatch)
    import json as _json
    # Escaped quote + 60 brackets inside string value must not trip depth guard.
    payload = _json.dumps({'text': 'heippa \\"' + '[' * 60 + ']' * 60}).encode('utf-8')
    req = _build_req(
        'POST', '/check',
        {'Host': '127.0.0.1:8377', 'Connection': 'close',
         'Content-Type': 'application/json', 'Content-Length': str(len(payload))},
        payload,
    )
    _handler, raw = _send_raw(srv, req)
    status, _headers, data = _parse_single_response(raw)
    assert status == 200
    assert 'suggestions' in data


# ---------------------------------------------------------------------------
# #21 Wordlist
# ---------------------------------------------------------------------------

def test_wordlist_concurrent_processes_keep_all_180_words(tmp_path):
    wl = tmp_path / 'wordlist.txt'
    worker = (
        'import sys\n'
        'from punakyna.wordlist import add_user_word\n'
        'path, pid = sys.argv[1], sys.argv[2]\n'
        'for i in range(30):\n'
        '    add_user_word(f"sana_{pid}_{i}", path=path)\n'
    )
    procs = [
        subprocess.Popen([sys.executable, '-c', worker, str(wl), str(p)])
        for p in range(6)
    ]
    for proc in procs:
        assert proc.wait(timeout=30) == 0
    words = wordlist.load_user_words(wl)
    assert len(words) == 180


def test_wordlist_hash_inside_word_and_comments(tmp_path):
    wl = tmp_path / 'wordlist.txt'
    assert wordlist.add_user_word('a#b', path=wl) is True
    assert wordlist.add_user_word('C#', path=wl) is True
    assert 'a#b' in wordlist.load_user_words(wl)
    assert 'C#' in wordlist.load_user_words(wl)
    assert wordlist.remove_user_word('a#b', path=wl) is True
    assert 'a#b' not in wordlist.load_user_words(wl)
    assert 'C#' in wordlist.load_user_words(wl)

    # Full-line comments and whitespace-preceded trailing comments are stripped.
    wl.write_text(
        '# full comment\n'
        '  # indented comment\n'
        'a#b # trailing comment\n'
        'tabword\t# tab comment\n'
        'plain\n',
        encoding='utf-8',
    )
    assert wordlist.load_user_words(wl) == {'a#b', 'tabword', 'plain'}


def test_wordlist_mutators_do_not_wipe_unreadable_file(tmp_path):
    wl_dir = tmp_path / 'wordlist.txt'
    wl_dir.mkdir()
    assert wordlist.load_user_words(tmp_path / 'missing.txt') == set()
    with pytest.raises(OSError):
        wordlist.add_user_word('uusi', path=wl_dir)
    with pytest.raises(OSError):
        wordlist.remove_user_word('uusi', path=wl_dir)
    assert wl_dir.is_dir()

    # Also test PermissionError on a regular file (works even under root).
    wl_file = tmp_path / 'real.txt'
    wl_file.write_text('sailyta\n', encoding='utf-8')
    orig_read = Path.read_text

    def deny_read(self, *args, **kwargs):
        if self == wl_file:
            raise PermissionError(errno.EACCES, 'denied', str(self))
        return orig_read(self, *args, **kwargs)

    mp = pytest.MonkeyPatch()
    try:
        mp.setattr(Path, 'read_text', deny_read)
        with pytest.raises(PermissionError):
            wordlist.add_user_word('uusi', path=wl_file)
        with pytest.raises(PermissionError):
            wordlist.remove_user_word('sailyta', path=wl_file)
    finally:
        mp.undo()
    assert wl_file.read_text(encoding='utf-8') == 'sailyta\n'


# ---------------------------------------------------------------------------
# #22 Native host desync
# ---------------------------------------------------------------------------

def _load_native_host():
    spec = importlib.util.spec_from_file_location('punakyna_native_host_pr79', NATIVE_HOST_PATH)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class _FakeStream:
    class _Buf:
        def __init__(self, data=b''):
            self.data = bytearray(data)
            self.pos = 0

        def read(self, n=-1):
            if n < 0:
                n = len(self.data) - self.pos
            out = bytes(self.data[self.pos:self.pos + n])
            self.pos += n
            return out

        def write(self, b):
            self.data.extend(b)

        def flush(self):
            pass

    def __init__(self, data=b''):
        self.buffer = self._Buf(data)


def _frame(obj):
    data = json.dumps(obj, ensure_ascii=False).encode('utf-8')
    return struct.pack('<I', len(data)) + data


def _decode_frames(raw):
    out, pos = [], 0
    while pos + 4 <= len(raw):
        (ln,) = struct.unpack('<I', raw[pos:pos + 4])
        out.append(json.loads(raw[pos + 4:pos + 4 + ln].decode('utf-8')))
        pos += 4 + ln
    return out


def test_native_host_drains_oversized_message_without_desync(monkeypatch):
    host = _load_native_host()
    monkeypatch.delenv('PUNAKYNA_APP', raising=False)
    monkeypatch.setattr(host.client, 'read_token', lambda path=None: 'tok')
    monkeypatch.setattr(host.client, 'rules', lambda port=8377: [{'id': 'OK'}])

    embedded = _frame({'action': 'rules'})
    oversized_body = embedded + b'x' * (host.MAX_MESSAGE + 100 - len(embedded))
    assert len(oversized_body) == host.MAX_MESSAGE + 100
    frames = (
        struct.pack('<I', len(oversized_body)) + oversized_body
        + _frame({'action': 'rules'})
    )
    fake_in, fake_out = _FakeStream(frames), _FakeStream()
    monkeypatch.setattr(sys, 'stdin', fake_in)
    monkeypatch.setattr(sys, 'stdout', fake_out)
    rc = host.main()
    resps = _decode_frames(bytes(fake_out.buffer.data))
    assert rc == 0
    assert len(resps) == 2
    assert 'error' in resps[0]
    assert resps[1] == {'rules': [{'id': 'OK'}]}


def test_native_host_huge_frame_exits_cleanly_without_parsing_payload(monkeypatch):
    host = _load_native_host()
    monkeypatch.delenv('PUNAKYNA_APP', raising=False)
    monkeypatch.setattr(host.client, 'read_token', lambda path=None: 'tok')
    monkeypatch.setattr(host.client, 'rules', lambda port=8377: [{'id': 'BAD'}])

    embedded = _frame({'action': 'rules'})
    frames = struct.pack('<I', 100_000_000) + embedded
    fake_in, fake_out = _FakeStream(frames), _FakeStream()
    monkeypatch.setattr(sys, 'stdin', fake_in)
    monkeypatch.setattr(sys, 'stdout', fake_out)
    rc = host.main()
    resps = _decode_frames(bytes(fake_out.buffer.data))
    assert rc == 0
    assert len(resps) == 1
    assert 'error' in resps[0]


# ---------------------------------------------------------------------------
# #23 LibreOffice adapter
# ---------------------------------------------------------------------------

def _load_lo_proofreader(monkeypatch):
    uno = types.ModuleType('uno')
    uno.createUnoStruct = lambda name: types.SimpleNamespace()
    uno.getComponentContext = lambda: None
    unohelper = types.ModuleType('unohelper')
    unohelper.Base = type('Base', (), {})
    unohelper.ImplementationHelper = type(
        'ImplementationHelper', (), {'addImplementation': lambda *a, **kw: None})

    class Locale:
        def __init__(self, lang='', country='', variant=''):
            self.Language = lang
            self.Country = country
            self.Variant = variant

    com = types.ModuleType('com')
    sun = types.ModuleType('com.sun')
    star = types.ModuleType('com.sun.star')
    ling = types.ModuleType('com.sun.star.linguistic2')
    ling.XProofreader = type('XProofreader', (), {})
    ling.XSupportedLocales = type('XSupportedLocales', (), {})
    lang = types.ModuleType('com.sun.star.lang')
    lang.XServiceInfo = type('XServiceInfo', (), {})
    lang.XServiceDisplayName = type('XServiceDisplayName', (), {})
    lang.Locale = Locale
    text = types.ModuleType('com.sun.star.text')
    markup = types.ModuleType('com.sun.star.text.TextMarkupType')
    markup.PROOFREADING = 1

    for name, mod in [
        ('uno', uno), ('unohelper', unohelper), ('com', com), ('com.sun', sun),
        ('com.sun.star', star), ('com.sun.star.linguistic2', ling),
        ('com.sun.star.lang', lang), ('com.sun.star.text', text),
        ('com.sun.star.text.TextMarkupType', markup),
    ]:
        monkeypatch.setitem(sys.modules, name, mod)

    spec = importlib.util.spec_from_file_location(
        'punakyna_lo_pr79', LO_XP_DIR / 'punakyna_proofreader.py')
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_lo_proofreader_hardened_opener_and_no_redirect(monkeypatch):
    monkeypatch.setenv('http_proxy', 'http://127.0.0.1:9999')
    mod = _load_lo_proofreader(monkeypatch)
    handlers = mod._OPENER.handlers
    assert not any(isinstance(h, urllib.request.ProxyHandler) and h.proxies for h in handlers)
    redir_handlers = [h for h in handlers if isinstance(h, urllib.request.HTTPRedirectHandler)]
    assert redir_handlers
    req = urllib.request.Request('http://127.0.0.1:8377/check')
    for rh in redir_handlers:
        assert rh.redirect_request(req, None, 302, 'Found', {}, 'http://evil.example/') is None


def test_lo_proofreader_uses_opener_and_bounds_response(monkeypatch):
    mod = _load_lo_proofreader(monkeypatch)

    def forbid_urlopen(*args, **kwargs):
        raise AssertionError('default urllib.request.urlopen must not be used')

    monkeypatch.setattr(urllib.request, 'urlopen', forbid_urlopen)

    class FakeResp:
        def __init__(self, body):
            self._body = body
            self.read_sizes = []

        def read(self, n=-1):
            self.read_sizes.append(n)
            return self._body if n < 0 else self._body[:n]

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    # Normal bounded response
    good_resp = FakeResp(json.dumps({'suggestions': [{'rule': 'R1'}]}).encode('utf-8'))
    monkeypatch.setattr(mod._OPENER, 'open', lambda req, timeout=10: good_resp)
    assert mod._post_check({'text': 'Hei.'}, 't' * 40) == [{'rule': 'R1'}]
    assert good_resp.read_sizes == [mod.MAX_RESPONSE + 1]

    # Oversized response raises
    big_resp = FakeResp(b'x' * (mod.MAX_RESPONSE + 1))
    monkeypatch.setattr(mod._OPENER, 'open', lambda req, timeout=10: big_resp)
    with pytest.raises(ValueError):
        mod._post_check({'text': 'Hei.'}, 't' * 40)
