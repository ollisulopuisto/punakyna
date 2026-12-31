"""Yksikkötestit punakyna.client-kirjaston kovennuksille (vastausraja, IPv6-URL, loopback)."""
import json
import urllib.request

import pytest

from punakyna import client


class _FakeResp:
    """Rajoitetun lukemisen tallentava vastausobjekti."""

    def __init__(self, payload: bytes):
        self.payload = payload
        self.read_sizes = []

    def read(self, size=-1):
        self.read_sizes.append(size)
        if size is None or size < 0:
            return self.payload
        return self.payload[:size]

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


class _FakeOpener:
    """Korvaa _OPENER:n ilman verkkoa ja tallentaa Request-oliot."""

    def __init__(self, payload: bytes):
        self.payload = payload
        self.requests = []
        self.responses = []

    def open(self, req, timeout=None):
        self.requests.append((req, timeout))
        resp = _FakeResp(self.payload)
        self.responses.append(resp)
        return resp


def test_max_response_constant_is_4_mib():
    assert client.MAX_RESPONSE == 4 * 1024 * 1024


def test_read_json_reads_bounded_and_parses():
    body = json.dumps({'suggestions': [{'rule': 'R'}]}).encode('utf-8')
    resp = _FakeResp(body)
    assert client._read_json(resp) == {'suggestions': [{'rule': 'R'}]}
    assert resp.read_sizes == [client.MAX_RESPONSE + 1]


def test_read_json_accepts_exact_max_response_bytes():
    prefix = b'{"suggestions":[],"pad":"'
    suffix = b'"}'
    pad_len = client.MAX_RESPONSE - len(prefix) - len(suffix)
    assert pad_len > 0
    payload = prefix + (b'a' * pad_len) + suffix
    assert len(payload) == client.MAX_RESPONSE

    resp = _FakeResp(payload)
    data = client._read_json(resp)
    assert data['suggestions'] == []
    assert len(data['pad']) == pad_len
    assert resp.read_sizes == [client.MAX_RESPONSE + 1]


def test_read_json_rejects_oversized_response():
    payload = b' ' * (client.MAX_RESPONSE + 100)
    resp = _FakeResp(payload)
    with pytest.raises(ValueError, match='liian suuri vastaus'):
        client._read_json(resp)
    assert resp.read_sizes == [client.MAX_RESPONSE + 1]


def test_check_rejects_oversized_response(monkeypatch):
    opener = _FakeOpener(b'x' * (client.MAX_RESPONSE + 1))
    monkeypatch.setattr(client, '_OPENER', opener)
    with pytest.raises(ValueError, match='liian suuri vastaus'):
        client.check('hei', token='t')
    assert opener.responses[0].read_sizes == [client.MAX_RESPONSE + 1]


def test_rules_rejects_oversized_response(monkeypatch):
    opener = _FakeOpener(b'x' * (client.MAX_RESPONSE + 1))
    monkeypatch.setattr(client, '_OPENER', opener)
    with pytest.raises(ValueError, match='liian suuri vastaus'):
        client.rules()
    assert opener.responses[0].read_sizes == [client.MAX_RESPONSE + 1]


def test_check_uses_bounded_read_and_returns_suggestions_or_full_data(monkeypatch):
    payload = json.dumps({'suggestions': [{'rule': 'DOUBLE_WORD'}], 'stats': {'words': 2}}).encode('utf-8')
    opener = _FakeOpener(payload)
    monkeypatch.setattr(client, '_OPENER', opener)

    assert client.check('on on', token='t') == [{'rule': 'DOUBLE_WORD'}]
    assert opener.responses[0].read_sizes == [client.MAX_RESPONSE + 1]

    full = client.check('on on', token='t', include_stats=True)
    assert full == {'suggestions': [{'rule': 'DOUBLE_WORD'}], 'stats': {'words': 2}}
    assert opener.responses[1].read_sizes == [client.MAX_RESPONSE + 1]


def test_rules_uses_bounded_read_and_returns_rules_list(monkeypatch):
    payload = json.dumps({'rules': [{'id': 'DOUBLE_WORD'}]}).encode('utf-8')
    opener = _FakeOpener(payload)
    monkeypatch.setattr(client, '_OPENER', opener)

    assert client.rules() == [{'id': 'DOUBLE_WORD'}]
    assert opener.responses[0].read_sizes == [client.MAX_RESPONSE + 1]


@pytest.mark.parametrize(('host', 'port', 'expected'), [
    ('127.0.0.1', 8377, 'http://127.0.0.1:8377'),
    ('localhost', 9000, 'http://localhost:9000'),
    ('::1', 8377, 'http://[::1]:8377'),
    ('[::1]', 8377, 'http://[::1]:8377'),
])
def test_base_url_formats_loopback_hosts(host, port, expected):
    assert client._base_url(host, port) == expected


@pytest.mark.parametrize(('host', 'expected_base'), [
    ('127.0.0.1', 'http://127.0.0.1:8123'),
    ('localhost', 'http://localhost:8123'),
    ('::1', 'http://[::1]:8123'),
    ('[::1]', 'http://[::1]:8123'),
])
def test_check_and_rules_use_bracketed_ipv6_url(monkeypatch, host, expected_base):
    payload = json.dumps({'suggestions': [], 'rules': []}).encode('utf-8')
    opener = _FakeOpener(payload)
    monkeypatch.setattr(client, '_OPENER', opener)

    client.check('hei', port=8123, host=host, token='t')
    client.rules(port=8123, host=host)

    assert opener.requests[0][0].full_url == f'{expected_base}/check'
    assert opener.requests[1][0].full_url == f'{expected_base}/rules'


@pytest.mark.parametrize('bad_host', [
    'evil.com',
    '192.168.1.1',
    '127.0.0.2',
    '0.0.0.0',
    '::1.evil.com',
    '[::1].evil.com',
    '[::1]:80',
])
def test_check_and_rules_refuse_non_loopback_before_open(monkeypatch, bad_host):
    opener = _FakeOpener(b'{}')
    monkeypatch.setattr(client, '_OPENER', opener)

    with pytest.raises(ValueError, match='vain loopback sallittu'):
        client.check('hei', host=bad_host, token='t')
    with pytest.raises(ValueError, match='vain loopback sallittu'):
        client.rules(host=bad_host)

    assert opener.requests == []


def test_opener_keeps_empty_proxy_and_no_redirect_handlers():
    handlers = client._OPENER.handlers
    assert not any(isinstance(h, urllib.request.ProxyHandler) for h in handlers)
    assert any(isinstance(h, client._NoRedirect) for h in handlers)
