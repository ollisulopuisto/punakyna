"""Socket-less unit tests for punakyna/api.py.

Drives Handler directly through in-memory BytesIO streams and replaces
ThreadingHTTPServer with a stub that never creates or binds a socket, so every
HTTP route, security guard, and editing parameter can be exercised inside a
socket-less sandbox.
"""
import errno
import io
import json

import pytest

from punakyna import api
from punakyna.registry import REGISTRY


class _NoCloseBytesIO(io.BytesIO):
    def close(self):
        self.flush()


class _FakeSocket:
    """Minimal socket stand-in for BaseHTTPRequestHandler."""

    def __init__(self, raw_request: bytes):
        self._rfile = _NoCloseBytesIO(raw_request)
        self._wfile = _NoCloseBytesIO()
        self.sent = bytearray()
        self.timeout = None

    def settimeout(self, timeout):
        self.timeout = timeout

    def makefile(self, mode, bufsize=-1):
        if 'r' in mode:
            return self._rfile
        return self._wfile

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
    """Drop-in replacement for ThreadingHTTPServer without any socket I/O."""

    daemon_threads = False
    request_queue_size = 5

    def __init__(self, server_address, RequestHandlerClass):
        self.server_address = server_address
        self.RequestHandlerClass = RequestHandlerClass
        self.shutdown_called = []

    def process_request(self, request, client_address):
        self.process_request_thread(request, client_address)

    def process_request_thread(self, request, client_address):
        self.RequestHandlerClass(request, client_address, self)

    def shutdown_request(self, request):
        self.shutdown_called.append(request)


def _make_nosocket_server(monkeypatch, **kwargs):
    monkeypatch.setattr(api, 'ThreadingHTTPServer', _NoSocketServer)
    return api.make_server(**kwargs)


def _parse_response(raw: bytes):
    head, _, body = raw.partition(b'\r\n\r\n')
    lines = head.decode('latin-1').split('\r\n')
    status = int(lines[0].split(' ', 2)[1])
    headers = {}
    raw_header_names = []
    for line in lines[1:]:
        k, v = line.split(':', 1)
        raw_header_names.append(k.lower())
        headers[k.lower()] = v.strip()
    assert 'access-control-allow-origin' not in raw_header_names
    assert not any(h.startswith('access-control-') for h in raw_header_names)
    data = json.loads(body.decode('utf-8')) if body else None
    return status, headers, data


def _send(srv, method: str, path: str, *, headers=None, body: bytes = b'',
          add_content_length: bool = True, host: str = '127.0.0.1:8377'):
    hdrs = {}
    if host is not None:
        hdrs['Host'] = host
    if headers:
        hdrs.update(headers)
    if body and add_content_length and not any(k.lower() == 'content-length' for k in hdrs):
        hdrs['Content-Length'] = str(len(body))
    hdrs.setdefault('Connection', 'close')
    req_lines = [f'{method} {path} HTTP/1.1']
    req_lines.extend(f'{k}: {v}' for k, v in hdrs.items())
    raw = ('\r\n'.join(req_lines) + '\r\n\r\n').encode('latin-1') + body
    sock = _FakeSocket(raw)
    srv.process_request(sock, ('127.0.0.1', 50000))
    return _parse_response(sock.raw_response)


def _post_json(srv, path: str, payload, *, headers=None, host: str = '127.0.0.1:8377'):
    hdrs = {'Content-Type': 'application/json'}
    if headers:
        hdrs.update(headers)
    raw = json.dumps(payload, ensure_ascii=False).encode('utf-8')
    return _send(srv, 'POST', path, headers=hdrs, body=raw, host=host)


# ---------------------------------------------------------------------------
# _valid_host_header()
# ---------------------------------------------------------------------------

@pytest.mark.parametrize('value', [
    '127.0.0.1',
    '127.0.0.1:8377',
    '127.0.0.1:1',
    '127.0.0.1:65535',
    'localhost',
    'LOCALHOST',
    'localhost:65535',
    '::1',
    '[::1]',
    '[::1]:8377',
    ' 127.0.0.1:8377 ',
])
def test_valid_host_header_accepts_loopback(value):
    assert api._valid_host_header(value) is True


@pytest.mark.parametrize('value', [
    'evil.com',
    'evil.com:8377',
    '127.0.0.1:0',
    '127.0.0.1:65536',
    '127.0.0.1:99999',
    '127.0.0.1.evil.com',
    'localhost.evil.com',
    '[::1]:0',
    '[::1]:65536',
    '::1:8377',
    '',
    '   ',
    None,
    12345,
])
def test_valid_host_header_rejects_invalid(value):
    assert api._valid_host_header(value) is False


# ---------------------------------------------------------------------------
# Server bind validation & HTTP routes
# ---------------------------------------------------------------------------

@pytest.mark.parametrize('host', ['0.0.0.0', '192.168.1.1', 'example.com', ''])
def test_make_server_refuses_non_loopback(monkeypatch, host):
    with pytest.raises(ValueError):
        _make_nosocket_server(monkeypatch, host=host)


def test_get_health_and_security_headers(monkeypatch):
    srv = _make_nosocket_server(monkeypatch)
    status, headers, body = _send(srv, 'GET', '/health')
    assert status == 200
    assert body == {'status': 'ok', 'service': 'punakyna'}
    assert headers['content-type'] == 'application/json; charset=utf-8'
    assert headers['x-content-type-options'] == 'nosniff'
    assert headers['x-frame-options'] == 'DENY'
    assert headers['server'] == 'Punakyna/0.5'


def test_head_health_has_no_body(monkeypatch):
    srv = _make_nosocket_server(monkeypatch)
    # BaseHTTPRequestHandler has no do_HEAD -> send_error(501) JSON, no CORS.
    status, headers, body = _send(srv, 'HEAD', '/health')
    assert status == 501
    assert body is None
    assert headers['x-content-type-options'] == 'nosniff'


def test_get_rules_returns_all_registered_rules(monkeypatch):
    srv = _make_nosocket_server(monkeypatch)
    status, _, body = _send(srv, 'GET', '/rules')
    assert status == 200
    rules = body['rules']
    assert len(rules) == len(REGISTRY)
    assert len(rules) == 81
    expected_keys = {
        'id', 'category', 'layer', 'severity',
        'default_on', 'source_status', 'sources', 'summary',
    }
    for item in rules:
        assert set(item.keys()) == expected_keys
        assert isinstance(item['sources'], list)
        assert isinstance(item['default_on'], bool)
    assert {r['id'] for r in rules} == {r.id for r in REGISTRY}


def test_get_check_405(monkeypatch):
    srv = _make_nosocket_server(monkeypatch)
    status, _, body = _send(srv, 'GET', '/check')
    assert status == 405
    assert 'error' in body


def test_get_unknown_404(monkeypatch):
    srv = _make_nosocket_server(monkeypatch)
    status, _, body = _send(srv, 'GET', '/unknown')
    assert status == 404
    assert 'error' in body


def test_options_check_404_no_cors(monkeypatch):
    srv = _make_nosocket_server(monkeypatch, allowed_origins=('moz-extension://abc',))
    status, _, body = _send(
        srv, 'OPTIONS', '/check',
        headers={'Origin': 'moz-extension://abc',
                 'Access-Control-Request-Method': 'POST'},
    )
    assert status == 404
    assert 'error' in body


@pytest.mark.parametrize('method', ['PUT', 'DELETE', 'PATCH'])
def test_other_methods_404(monkeypatch, method):
    srv = _make_nosocket_server(monkeypatch)
    status, _, body = _send(srv, method, '/check')
    assert status == 404
    assert 'error' in body


def test_post_unknown_path_404(monkeypatch):
    srv = _make_nosocket_server(monkeypatch, token='secret')
    status, _, body = _post_json(srv, '/unknown', {'text': 'Hei.'})
    assert status == 404
    assert 'error' in body


# ---------------------------------------------------------------------------
# Security guards
# ---------------------------------------------------------------------------

def test_bad_host_header_403(monkeypatch):
    srv = _make_nosocket_server(monkeypatch)
    assert _send(srv, 'GET', '/health', host='evil.com')[0] == 403
    assert _send(srv, 'GET', '/rules', host='127.0.0.1.evil.com')[0] == 403
    assert _send(srv, 'GET', '/health', host=None)[0] == 403
    assert _post_json(srv, '/check', {'text': 'Hei.'}, host='evil.com')[0] == 403


def test_origin_guard(monkeypatch):
    allowed = 'chrome-extension://abcdefghijklmnop'
    srv = _make_nosocket_server(monkeypatch, allowed_origins=(allowed,))

    # Disallowed Origin rejected on GET and POST.
    assert _send(srv, 'GET', '/health', headers={'Origin': 'https://evil.example'})[0] == 403
    assert _post_json(
        srv, '/check', {'text': 'Hei.'},
        headers={'Origin': 'https://evil.example'},
    )[0] == 403

    # Allowed Origin succeeds, still with NO Access-Control-Allow-Origin header.
    status, headers, body = _post_json(
        srv, '/check', {'text': 'Tämä on testi.'},
        headers={'Origin': allowed},
    )
    assert status == 200
    assert 'access-control-allow-origin' not in headers
    assert list(body.keys()) == ['suggestions']


def test_bearer_token_auth(monkeypatch):
    srv = _make_nosocket_server(monkeypatch, token='tok-123')
    # Missing token.
    assert _post_json(srv, '/check', {'text': 'Hei.'})[0] == 401
    # Wrong token / wrong scheme.
    assert _post_json(
        srv, '/check', {'text': 'Hei.'},
        headers={'Authorization': 'Bearer wrong'},
    )[0] == 401
    assert _post_json(
        srv, '/check', {'text': 'Hei.'},
        headers={'Authorization': 'Basic tok-123'},
    )[0] == 401
    # Valid token.
    status, _, _ = _post_json(
        srv, '/check', {'text': 'Tämä on testi.'},
        headers={'Authorization': 'Bearer tok-123'},
    )
    assert status == 200


def test_tokens_provider_dynamic_revocation_and_error(monkeypatch):
    store = {'app': 'live-tok'}
    srv = _make_nosocket_server(monkeypatch, tokens_provider=lambda: store)
    assert _post_json(
        srv, '/check', {'text': 'Hei.'},
        headers={'Authorization': 'Bearer live-tok'},
    )[0] == 200
    store.clear()
    assert _post_json(
        srv, '/check', {'text': 'Hei.'},
        headers={'Authorization': 'Bearer live-tok'},
    )[0] == 401

    def broken():
        raise RuntimeError('disk error')

    srv_broken = _make_nosocket_server(monkeypatch, tokens_provider=broken)
    assert _post_json(
        srv_broken, '/check', {'text': 'Hei.'},
        headers={'Authorization': 'Bearer live-tok'},
    )[0] == 401


@pytest.mark.parametrize('ctype', [
    'text/plain',
    'application/x-www-form-urlencoded',
    'multipart/form-data',
    '',
])
def test_wrong_content_type_415(monkeypatch, ctype):
    srv = _make_nosocket_server(monkeypatch)
    headers = {'Content-Type': ctype} if ctype else {}
    status, _, _ = _send(srv, 'POST', '/check', headers=headers, body=b'{"text":"a"}')
    assert status == 415


def test_content_type_with_charset_accepted(monkeypatch):
    srv = _make_nosocket_server(monkeypatch)
    status, _, _ = _send(
        srv, 'POST', '/check',
        headers={'Content-Type': 'application/json; charset=utf-8'},
        body=b'{"text":"Hei."}',
    )
    assert status == 200


def test_missing_content_length_411(monkeypatch):
    srv = _make_nosocket_server(monkeypatch)
    status, _, _ = _send(
        srv, 'POST', '/check',
        headers={'Content-Type': 'application/json'},
        body=b'{"text":"Hei."}',
        add_content_length=False,
    )
    assert status == 411


def test_invalid_content_length_400(monkeypatch):
    srv = _make_nosocket_server(monkeypatch)
    status, headers, _ = _send(
        srv, 'POST', '/check',
        headers={'Content-Type': 'application/json', 'Content-Length': 'abc'},
        body=b'{"text":"Hei."}',
    )
    assert status == 400
    assert headers.get('connection') == 'close'


def test_oversized_content_length_413(monkeypatch):
    srv = _make_nosocket_server(monkeypatch)
    status, _, _ = _send(
        srv, 'POST', '/check',
        headers={'Content-Type': 'application/json', 'Content-Length': str(api.MAX_BODY + 1)},
    )
    assert status == 413


def test_negative_content_length_returns_413_current_behavior(monkeypatch):
    # api.py checks `length < 0 or length > MAX_BODY` and returns 413
    # (instead of 400) and omits the `Connection: close` header even though
    # self.close_connection = True is set.
    srv = _make_nosocket_server(monkeypatch)
    status, headers, body = _send(
        srv, 'POST', '/check',
        headers={'Content-Type': 'application/json', 'Content-Length': '-1'},
    )
    assert status == 400
    assert body == {'error': 'virheellinen Content-Length'}
    assert headers.get('connection') == 'close'


@pytest.mark.parametrize('raw', [
    b'{not json',
    b'',
    b'{}',
    b'[]',
    b'"just a string"',
    b'{"text": 123}',
    b'{"text": null}',
    b'{"text": ["a"]}',
])
def test_malformed_or_non_string_text_400(monkeypatch, raw):
    srv = _make_nosocket_server(monkeypatch)
    status, _, _ = _send(
        srv, 'POST', '/check',
        headers={'Content-Type': 'application/json', 'Content-Length': str(len(raw))},
        body=raw,
    )
    assert status == 400


def test_oversized_text_413(monkeypatch):
    srv = _make_nosocket_server(monkeypatch, max_text=20)
    status, _, _ = _post_json(srv, '/check', {'text': 'a' * 21})
    assert status == 413

    srv_default = _make_nosocket_server(monkeypatch)
    status, _, _ = _post_json(srv_default, '/check', {'text': 'a' * (api.MAX_TEXT + 1)})
    assert status == 413


def test_connection_limit_returns_503(monkeypatch):
    srv = _make_nosocket_server(monkeypatch, max_connections=1)
    held = _FakeSocket(b'')
    # Simulate an active connection exhausting conn_sem via an inner server call.
    real_check = api.check_text

    def reentrant_check(*args, **kwargs):
        status, _, body = _parse_response(
            _send_raw_return_sock(srv, 'GET', '/health').raw_response
        )
        assert status == 503
        assert 'error' in body
        return real_check(*args, **kwargs)

    monkeypatch.setattr(api, 'check_text', reentrant_check)
    status, _, _ = _post_json(srv, '/check', {'text': 'Hei.'})
    assert status == 200
    assert len(srv.shutdown_called) == 1
    assert held not in srv.shutdown_called


def _send_raw_return_sock(srv, method, path):
    raw = f'{method} {path} HTTP/1.1\r\nHost: 127.0.0.1:8377\r\nConnection: close\r\n\r\n'.encode('latin-1')
    sock = _FakeSocket(raw)
    srv.process_request(sock, ('127.0.0.1', 50001))
    return sock


# ---------------------------------------------------------------------------
# Editing parameters on POST /check
# ---------------------------------------------------------------------------

def test_backwards_compat_plain_text_keys(monkeypatch):
    srv = _make_nosocket_server(monkeypatch)
    status, _, body = _post_json(srv, '/check', {'text': 'Tämä on on testi.'})
    assert status == 200
    assert list(body.keys()) == ['suggestions']
    assert 'DOUBLE_WORD' in {s['rule'] for s in body['suggestions']}


def test_ignore_words_valid_and_invalid(monkeypatch):
    srv = _make_nosocket_server(monkeypatch)
    text = 'Tuntematon xqzwpk sana.'
    _, _, base = _post_json(srv, '/check', {'text': text})
    assert any(text[s['start']:s['end']] == 'xqzwpk' for s in base['suggestions'])

    status, _, filtered = _post_json(
        srv, '/check', {'text': text, 'ignore_words': ['xqzwpk']},
    )
    assert status == 200
    assert not any(text[s['start']:s['end']] == 'xqzwpk' for s in filtered['suggestions'])

    for bad in ('xqzwpk', 123, ['a'] * (api.MAX_IGNORE_WORDS + 1), ['a' * 101], [42]):
        status, _, _ = _post_json(srv, '/check', {'text': 'Hei.', 'ignore_words': bad})
        assert status == 400


def test_ignore_rules_valid_and_invalid(monkeypatch):
    srv = _make_nosocket_server(monkeypatch)
    text = 'Tämä on on testi.'
    _, _, base = _post_json(srv, '/check', {'text': text})
    assert 'DOUBLE_WORD' in {s['rule'] for s in base['suggestions']}

    status, _, filtered = _post_json(
        srv, '/check', {'text': text, 'ignore_rules': ['DOUBLE_WORD']},
    )
    assert status == 200
    assert 'DOUBLE_WORD' not in {s['rule'] for s in filtered['suggestions']}

    for bad in ('DOUBLE_WORD', {}, ['R'] * (api.MAX_IGNORE_RULES + 1), ['R' * 101], [None]):
        status, _, _ = _post_json(srv, '/check', {'text': 'Hei.', 'ignore_rules': bad})
        assert status == 400


def test_min_severity_valid_and_invalid(monkeypatch):
    srv = _make_nosocket_server(monkeypatch)
    text = 'Tämä on on testi ja 10% alennus.'
    for sev in ('error', 'warning', 'style', 'info'):
        status, _, body = _post_json(srv, '/check', {'text': text, 'min_severity': sev})
        assert status == 200
        assert isinstance(body['suggestions'], list)

    # error excludes warning-level TYPO_PERCENT_SPACE
    _, _, errs = _post_json(srv, '/check', {'text': text, 'min_severity': 'error'})
    assert all(s['severity'] == 'error' for s in errs['suggestions'])

    for bad in ('critical', 'warn', '', 1, True):
        status, _, _ = _post_json(srv, '/check', {'text': 'Hei.', 'min_severity': bad})
        assert status == 400


@pytest.mark.parametrize('bad', [['error'], {'level': 'error'}])
def test_min_severity_unhashable_returns_400(monkeypatch, bad):
    srv = _make_nosocket_server(monkeypatch)
    status, _, _ = _post_json(srv, '/check', {'text': 'Hei.', 'min_severity': bad})
    assert status == 400


def test_include_stats(monkeypatch):
    srv = _make_nosocket_server(monkeypatch)
    status, _, body = _post_json(
        srv, '/check',
        {'text': 'Tämä on on testi.', 'include_stats': True},
    )
    assert status == 200
    assert set(body.keys()) == {'suggestions', 'stats'}
    assert body['stats']['words'] == 4
    assert body['stats']['total_suggestions'] == len(body['suggestions'])


def test_include_fixed(monkeypatch):
    srv = _make_nosocket_server(monkeypatch)
    status, _, body = _post_json(
        srv, '/check',
        {'text': 'Alennus on 10%.', 'include_fixed': True},
    )
    assert status == 200
    assert set(body.keys()) == {'suggestions', 'fixed', 'applied', 'skipped'}
    assert body['fixed'] == 'Alennus on 10\xa0%.'
    assert body['applied'] >= 1
    assert isinstance(body['skipped'], int)


def test_style_profile_dict_valid_and_invalid(monkeypatch):
    srv = _make_nosocket_server(monkeypatch)
    text = 'Suoritamme maksun asian puitteissa.'
    status, _, body = _post_json(
        srv, '/check',
        {'text': text, 'style_profile': {'officialese': True}},
    )
    assert status == 200
    assert 'STYLE_OFFICIALESE' in {s['rule'] for s in body['suggestions']}

    # Equivalent dict to the 'virkakieli' preset
    status, _, body = _post_json(
        srv, '/check',
        {'text': 'Hakemus lähetetään asian puitteissa.',
         'style_profile': {'prefer_active': True, 'max_sentence_words': 15, 'officialese': True}},
    )
    assert status == 200
    rules = {s['rule'] for s in body['suggestions']}
    assert 'STYLE_OFFICIALESE' in rules
    assert 'STYLE_ACTOR' in rules

    for bad in ({'unknown': True}, {'reader': 'invalid'}, {'officialese': 'yes'}, 123):
        status, _, _ = _post_json(srv, '/check', {'text': 'Hei.', 'style_profile': bad})
        assert status == 400


def test_style_profile_string_presets(monkeypatch):
    srv = _make_nosocket_server(monkeypatch)
    text_14 = (
        'Hakemus lähetetään nopeasti huomenna aamulla ja maksu suoritetaan '
        'asian puitteissa heti seuraavan viikon alussa.'
    )
    text_16 = (
        'Hakemus lähetetään nopeasti huomenna aamulla ja maksu suoritetaan '
        'asian puitteissa heti seuraavan viikon alussa uudessa toimipisteessä.'
    )

    status, _, body = _post_json(
        srv, '/check',
        {'text': text_16, 'style_profile': 'virkakieli'},
    )
    assert status == 200
    rules = {s['rule'] for s in body['suggestions']}
    assert {'STYLE_OFFICIALESE', 'STYLE_ACTOR', 'STYLE_SENTENCE_LENGTH'} <= rules

    status, _, body = _post_json(
        srv, '/check',
        {'text': text_14, 'style_profile': 'selkokieli'},
    )
    assert status == 200
    rules = {s['rule'] for s in body['suggestions']}
    assert {'STYLE_OFFICIALESE', 'STYLE_ACTOR', 'STYLE_SENTENCE_LENGTH'} <= rules

    status, _, body = _post_json(
        srv, '/check',
        {'text': text_14, 'style_profile': 'virkakieli'},
    )
    assert status == 200
    assert 'STYLE_SENTENCE_LENGTH' not in {s['rule'] for s in body['suggestions']}

    for bad in ('bogus', 'officialese'):
        status, _, body = _post_json(
            srv, '/check',
            {'text': 'Hakemus lähetetään.', 'style_profile': bad},
        )
        assert status == 400
        assert body == {'error': 'unknown style preset'}


def test_check_text_errors_mapped_cleanly(monkeypatch):
    srv = _make_nosocket_server(monkeypatch)

    def raise_runtime(*args, **kwargs):
        raise RuntimeError('stanza missing')

    monkeypatch.setattr(api, 'check_text', raise_runtime)
    status, _, body = _post_json(srv, '/check', {'text': 'Hei.'})
    assert status == 400
    assert 'stanza missing' in body['error']

    def raise_boom(*args, **kwargs):
        raise KeyError('internal secret')

    monkeypatch.setattr(api, 'check_text', raise_boom)
    status, _, body = _post_json(srv, '/check', {'text': 'Hei.'})
    assert status == 500
    assert body == {'error': 'tarkistus epäonnistui: KeyError'}
