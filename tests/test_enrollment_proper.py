"""Testit sovelluskohtaiselle rekisteröinnille ja peruutukselle (Roadmap #6)."""
import json
import os
from pathlib import Path

import pytest

import punakyna.api as api
import punakyna.client as client
import punakyna.tokenfile as tf
from punakyna.cli import main


class _FakeResp:
    def __init__(self, payload: bytes):
        self.payload = payload

    def read(self, size=-1):
        return self.payload if size is None or size < 0 else self.payload[:size]

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


class _FakeOpener:
    def __init__(self, payload: bytes = b'{"suggestions": []}'):
        self.payload = payload
        self.requests = []

    def open(self, req, timeout=None):
        self.requests.append(req)
        return _FakeResp(self.payload)


class _DummyServer:
    def __init__(self, port=8377):
        self.server_address = ('127.0.0.1', port)
        self.closed = False

    def serve_forever(self):
        pass

    def server_close(self):
        self.closed = True


def _write_token(path: Path, value: str, mode: int = 0o600):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(value + '\n', encoding='utf-8')
    os.chmod(path, mode)


# --- tokenfile.load_all_tokens(include_default=...) ---


def test_load_all_tokens_default_includes_default_and_apps(tmp_path, monkeypatch):
    tokens_dir = tmp_path / 'tokens'
    fallback = tmp_path / 'token'
    monkeypatch.setattr(tf, 'TOKENS_DIR', tokens_dir)
    monkeypatch.setattr(tf, 'TOKEN_PATH', fallback)

    default_tok = tf.load_or_create_token(fallback)
    app_tok = tf.load_or_create_app_token('libreoffice', tokens_dir=tokens_dir)

    all_toks = tf.load_all_tokens(tokens_dir=tokens_dir, fallback_path=fallback)
    assert all_toks == {'default': default_tok, 'libreoffice': app_tok}

    all_toks_explicit = tf.load_all_tokens(
        tokens_dir=tokens_dir, fallback_path=fallback, include_default=True)
    assert all_toks_explicit == {'default': default_tok, 'libreoffice': app_tok}


def test_load_all_tokens_exclude_default_returns_only_enrolled_apps(tmp_path, monkeypatch):
    tokens_dir = tmp_path / 'tokens'
    fallback = tmp_path / 'token'
    monkeypatch.setattr(tf, 'TOKENS_DIR', tokens_dir)
    monkeypatch.setattr(tf, 'TOKEN_PATH', fallback)

    tf.load_or_create_token(fallback)
    app_tok = tf.load_or_create_app_token('editor', tokens_dir=tokens_dir)

    only_apps = tf.load_all_tokens(
        tokens_dir=tokens_dir, fallback_path=fallback, include_default=False)
    assert only_apps == {'editor': app_tok}
    assert 'default' not in only_apps


def test_load_all_tokens_exclude_default_empty_when_no_apps(tmp_path, monkeypatch):
    tokens_dir = tmp_path / 'tokens'
    fallback = tmp_path / 'token'
    monkeypatch.setattr(tf, 'TOKENS_DIR', tokens_dir)
    monkeypatch.setattr(tf, 'TOKEN_PATH', fallback)

    tf.load_or_create_token(fallback)
    only_apps = tf.load_all_tokens(include_default=False)
    assert only_apps == {}


def test_load_all_tokens_exclude_default_skips_fallback_read(tmp_path, monkeypatch):
    tokens_dir = tmp_path / 'tokens'
    fallback = tmp_path / 'token'
    monkeypatch.setattr(tf, 'TOKENS_DIR', tokens_dir)
    monkeypatch.setattr(tf, 'TOKEN_PATH', fallback)

    _write_token(fallback, 'x' * 40, mode=0o644)  # bad perms
    called = []
    real_validate = tf._validate_and_read

    def spy(path):
        called.append(Path(path))
        return real_validate(path)

    monkeypatch.setattr(tf, '_validate_and_read', spy)
    assert tf.load_all_tokens(
        tokens_dir=tokens_dir, fallback_path=fallback, include_default=False) == {}
    assert fallback not in called


# --- client.check(..., app=...) ---


def test_client_check_uses_enrolled_app_token_without_creating_default(tmp_path, monkeypatch):
    tokens_dir = tmp_path / 'tokens'
    fallback = tmp_path / 'token'
    monkeypatch.setattr(tf, 'TOKENS_DIR', tokens_dir)
    monkeypatch.setattr(tf, 'TOKEN_PATH', fallback)
    monkeypatch.setattr(client, 'TOKEN_PATH', fallback)

    app_tok = tf.load_or_create_app_token('libreoffice', tokens_dir=tokens_dir)
    opener = _FakeOpener(json.dumps({'suggestions': []}).encode('utf-8'))
    monkeypatch.setattr(client, '_OPENER', opener)

    assert client.check('hei', app='libreoffice') == []
    assert not fallback.exists()
    assert opener.requests[0].get_header('Authorization') == f'Bearer {app_tok}'


def test_client_check_unenrolled_app_raises_clear_error_without_creating(tmp_path, monkeypatch):
    tokens_dir = tmp_path / 'tokens'
    fallback = tmp_path / 'token'
    monkeypatch.setattr(tf, 'TOKENS_DIR', tokens_dir)
    monkeypatch.setattr(tf, 'TOKEN_PATH', fallback)

    opener = _FakeOpener()
    monkeypatch.setattr(client, '_OPENER', opener)

    with pytest.raises(FileNotFoundError, match=r'punakyna --enroll-app uusi-sov'):
        client.check('hei', app='uusi-sov')

    assert not (tokens_dir / 'uusi-sov').exists()
    assert not fallback.exists()
    assert opener.requests == []


def test_client_check_bad_app_token_perms_raises_clear_token_error(tmp_path, monkeypatch):
    tokens_dir = tmp_path / 'tokens'
    monkeypatch.setattr(tf, 'TOKENS_DIR', tokens_dir)
    _write_token(tokens_dir / 'badapp', 'a' * 40, mode=0o644)

    opener = _FakeOpener()
    monkeypatch.setattr(client, '_OPENER', opener)

    with pytest.raises(tf.TokenError, match=r'punakyna --enroll-app badapp'):
        client.check('hei', app='badapp')
    assert opener.requests == []


@pytest.mark.parametrize('bad_app', ['', '../evil', 'a/b'])
def test_client_check_invalid_app_name_raises_token_error(tmp_path, monkeypatch, bad_app):
    monkeypatch.setattr(tf, 'TOKENS_DIR', tmp_path / 'tokens')
    opener = _FakeOpener()
    monkeypatch.setattr(client, '_OPENER', opener)

    with pytest.raises(tf.TokenError, match=r'punakyna --enroll-app'):
        client.check('hei', app=bad_app)
    assert opener.requests == []


def test_client_check_explicit_token_wins_over_app(tmp_path, monkeypatch):
    monkeypatch.setattr(tf, 'TOKENS_DIR', tmp_path / 'tokens')
    opener = _FakeOpener(json.dumps({'suggestions': []}).encode('utf-8'))
    monkeypatch.setattr(client, '_OPENER', opener)

    assert client.check('hei', token='override-tok', app='missing-app') == []
    assert opener.requests[0].get_header('Authorization') == 'Bearer override-tok'


@pytest.mark.parametrize('bad_token', ['', '   ', 123])
def test_client_check_invalid_explicit_token_raises_value_error(monkeypatch, bad_token):
    opener = _FakeOpener()
    monkeypatch.setattr(client, '_OPENER', opener)

    with pytest.raises(ValueError, match=r'virheellinen tunnus'):
        client.check('hei', token=bad_token)
    assert opener.requests == []


# --- api.HUOM_TURVAMALLI & api.serve(allow_default_token=...) ---


def test_api_huom_turvamalli_updated():
    text = api.HUOM_TURVAMALLI
    assert 'on tekemättä' not in text
    assert '--enroll-app' in text
    assert '--revoke-app' in text
    assert '--list-apps' in text
    assert '--no-default-token' in text


def test_api_serve_allow_default_token_false_skips_default_creation_and_provider(
        tmp_path, monkeypatch, capsys):
    tokens_dir = tmp_path / 'tokens'
    token_path = tmp_path / 'token'
    monkeypatch.setattr(tf, 'TOKENS_DIR', tokens_dir)
    monkeypatch.setattr(tf, 'TOKEN_PATH', token_path)
    monkeypatch.setattr(api, 'preflight_engine', lambda: None)

    app_tok = tf.load_or_create_app_token('myapp', tokens_dir=tokens_dir)
    captured = {}

    def fake_make_server(**kwargs):
        captured.update(kwargs)
        return _DummyServer(kwargs.get('port', 8377))

    monkeypatch.setattr(api, 'make_server', fake_make_server)
    api.serve(port=0, token_path=token_path, allow_default_token=False)

    assert not token_path.exists()
    assert captured['tokens_provider']() == {'myapp': app_tok}
    out = capsys.readouterr().out
    assert '--no-default-token' in out


def test_api_serve_allow_default_token_true_creates_and_includes_default(
        tmp_path, monkeypatch):
    tokens_dir = tmp_path / 'tokens'
    token_path = tmp_path / 'token'
    monkeypatch.setattr(tf, 'TOKENS_DIR', tokens_dir)
    monkeypatch.setattr(tf, 'TOKEN_PATH', token_path)
    monkeypatch.setattr(api, 'preflight_engine', lambda: None)

    app_tok = tf.load_or_create_app_token('myapp', tokens_dir=tokens_dir)
    captured = {}

    def fake_make_server(**kwargs):
        captured.update(kwargs)
        return _DummyServer(kwargs.get('port', 8377))

    monkeypatch.setattr(api, 'make_server', fake_make_server)
    api.serve(port=0, token_path=token_path, allow_default_token=True)

    assert token_path.exists()
    toks = captured['tokens_provider']()
    assert 'default' in toks
    assert toks['myapp'] == app_tok


# --- cli error handling & --no-default-token ---


@pytest.mark.parametrize('argv', [
    ['--enroll-app', '../evil'],
    ['--enroll-app', 'bad/name'],
    ['--revoke-app', '../evil'],
    ['--revoke-app', '.hidden'],
])
def test_cli_enroll_revoke_invalid_name_returns_2_without_traceback(
        tmp_path, monkeypatch, capsys, argv):
    monkeypatch.setattr(tf, 'TOKENS_DIR', tmp_path / 'tokens')
    monkeypatch.setattr(tf, 'TOKEN_PATH', tmp_path / 'token')

    rc = main(argv)
    captured = capsys.readouterr()
    assert rc == 2
    assert 'Virhe:' in captured.err
    assert 'Traceback' not in captured.err


def test_cli_enroll_bad_existing_file_returns_2(tmp_path, monkeypatch, capsys):
    tokens_dir = tmp_path / 'tokens'
    monkeypatch.setattr(tf, 'TOKENS_DIR', tokens_dir)
    _write_token(tokens_dir / 'weak', 'a' * 40, mode=0o644)

    rc = main(['--enroll-app', 'weak'])
    captured = capsys.readouterr()
    assert rc == 2
    assert 'Virhe:' in captured.err
    assert 'Traceback' not in captured.err


def test_cli_list_apps_catches_token_error_returns_2(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(tf, 'TOKENS_DIR', tmp_path / 'tokens')
    monkeypatch.setattr(tf, 'TOKEN_PATH', tmp_path / 'token')

    def boom(**kwargs):
        raise tf.TokenError('lukuvirhe testissä')

    monkeypatch.setattr(tf, 'load_all_tokens', boom)
    rc = main(['--list-apps'])
    captured = capsys.readouterr()
    assert rc == 2
    assert 'Virhe:' in captured.err
    assert 'lukuvirhe testissä' in captured.err


def test_cli_list_apps_respects_no_default_token(tmp_path, monkeypatch, capsys):
    tokens_dir = tmp_path / 'tokens'
    token_path = tmp_path / 'token'
    monkeypatch.setattr(tf, 'TOKENS_DIR', tokens_dir)
    monkeypatch.setattr(tf, 'TOKEN_PATH', token_path)

    tf.load_or_create_token(token_path)
    tf.load_or_create_app_token('myapp', tokens_dir=tokens_dir)

    assert main(['--list-apps']) == 0
    out_default = capsys.readouterr().out
    assert 'default' in out_default
    assert 'myapp' in out_default

    assert main(['--list-apps', '--no-default-token']) == 0
    out_strict = capsys.readouterr().out
    assert 'default' not in out_strict
    assert 'myapp' in out_strict


def test_cli_serve_no_default_token_wired(monkeypatch):
    calls = []

    def fake_serve(**kwargs):
        calls.append(kwargs)

    monkeypatch.setattr(api, 'serve', fake_serve)

    assert main(['--serve']) == 0
    assert calls[-1]['allow_default_token'] is True

    assert main(['--serve', '--no-default-token']) == 0
    assert calls[-1]['allow_default_token'] is False


# --- ROADMAP.md ---


def test_roadmap_updated_for_enrollment():
    text = Path('ROADMAP.md').read_text(encoding='utf-8')
    assert 'enrollment + peruutus tekemättä' not in text
    assert '--enroll-app' in text
    assert '--no-default-token' in text
