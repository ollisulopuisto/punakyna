"""Yksikkötestit selainsovittimelle (adapters/browser/native_host.py).

Puhtaasti ilman verkkoa/soketteja: client.check ja client.rules korvataan
valefunktioilla ja wordlist ohjataan tmp_path-hakemistoon PUNAKYNA_CONFIG:lla.
"""
import importlib.util
import json
import re
import shutil
import struct
import subprocess
import sys
from pathlib import Path

import pytest

_HOST_PATH = Path(__file__).resolve().parents[1] / 'adapters' / 'browser' / 'native_host.py'
_BG_JS_PATH = Path(__file__).resolve().parents[1] / 'adapters' / 'browser' / 'extension' / 'background.js'


def _load_host():
    spec = importlib.util.spec_from_file_location('punakyna_native_host_test', _HOST_PATH)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture
def host():
    return _load_host()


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


def _frame_raw(data):
    return struct.pack('<I', len(data)) + data


def _decode_frames(raw):
    out, pos = [], 0
    while pos + 4 <= len(raw):
        (ln,) = struct.unpack('<I', raw[pos:pos + 4])
        out.append(json.loads(raw[pos + 4:pos + 4 + ln].decode('utf-8')))
        pos += 4 + ln
    return out


def _run_main(host, frames, monkeypatch, api_port=8377, token='tok-test'):
    monkeypatch.delenv('PUNAKYNA_APP', raising=False)
    monkeypatch.setattr(host.client, 'read_token', lambda path=None: token)
    fake_in, fake_out = _FakeStream(frames), _FakeStream()
    monkeypatch.setattr(sys, 'stdin', fake_in)
    monkeypatch.setattr(sys, 'stdout', fake_out)
    rc = host.main(api_port=api_port)
    return rc, _decode_frames(bytes(fake_out.buffer.data))


def test_backwards_compat_check_wraps_suggestions(host, monkeypatch):
    seen = {}

    def fake_check(text, **kwargs):
        seen['text'] = text
        seen['kwargs'] = kwargs
        return [{'rule': 'DOUBLE_WORD', 'severity': 'warning'}]

    monkeypatch.setattr(host.client, 'check', fake_check)
    rc, resps = _run_main(host, _frame({'text': 'Tämä on on testi.'}), monkeypatch, api_port=9123, token='t1')
    assert rc == 0
    assert resps == [{'suggestions': [{'rule': 'DOUBLE_WORD', 'severity': 'warning'}]}]
    assert seen['text'] == 'Tämä on on testi.'
    assert seen['kwargs'] == {
        'port': 9123,
        'token': 't1',
        'use_rules': True,
        'use_spelling': True,
        'style_profile': None,
        'ignore_words': None,
        'ignore_rules': None,
        'min_severity': None,
        'include_stats': False,
        'include_fixed': False,
    }


def test_check_forwards_all_optional_params(host, monkeypatch):
    seen = {}
    full_resp = {
        'suggestions': [{'rule': 'TYPO_SANAPARI'}],
        'stats': {'words': 3, 'sentences': 1, 'lix': 20.0},
        'fixed': 'Korjattu teksti.',
        'applied': 1,
        'skipped': 0,
    }

    def fake_check(text, **kwargs):
        seen['text'] = text
        seen['kwargs'] = kwargs
        return full_resp

    monkeypatch.setattr(host.client, 'check', fake_check)
    profile = {
        'prefer_active': True,
        'narrator': 'me',
        'reader': 'sina',
        'max_sentence_words': 15,
        'officialese': True,
        'detect_repetition': True,
    }
    msg = {
        'action': 'check',
        'text': 'Raaka teksti.',
        'use_rules': False,
        'use_spelling': True,
        'style_profile': profile,
        'ignore_words': ['Punakynä'],
        'ignore_rules': ['STYLE_SENTENCE_LENGTH'],
        'min_severity': 'warning',
        'include_stats': True,
        'include_fixed': True,
        # Yritys ohittaa palvelinasetukset viestistä ei saa mennä läpi:
        'host': 'evil.example',
        'port': 1234,
        'token': 'spoofed',
    }
    resp = host.handle_message(msg, api_port=8377, token='real-token')
    assert resp == full_resp
    assert seen['text'] == 'Raaka teksti.'
    assert seen['kwargs'] == {
        'port': 8377,
        'token': 'real-token',
        'use_rules': False,
        'use_spelling': True,
        'style_profile': profile,
        'ignore_words': ['Punakynä'],
        'ignore_rules': ['STYLE_SENTENCE_LENGTH'],
        'min_severity': 'warning',
        'include_stats': True,
        'include_fixed': True,
    }
    assert 'host' not in seen['kwargs']


def test_rules_action(host, monkeypatch):
    monkeypatch.setattr(host.client, 'rules', lambda port=8377: [{'id': 'DOUBLE_WORD'}])
    resp = host.handle_message({'action': 'rules'}, api_port=9001, token='tok')
    assert resp == {'rules': [{'id': 'DOUBLE_WORD'}]}


def test_wordlist_actions_roundtrip(host, tmp_path, monkeypatch):
    monkeypatch.setenv('PUNAKYNA_CONFIG', str(tmp_path))

    assert host.handle_message({'action': 'list_words'}) == {'words': []}
    assert host.handle_message({'action': 'add_word', 'word': '  Punakynä  '}) == {
        'added': True, 'word': 'Punakynä',
    }
    assert host.handle_message({'action': 'add_word', 'word': 'punakynä'}) == {
        'added': False, 'word': 'punakynä',
    }
    assert host.handle_message({'action': 'add_word', 'word': 'aakkoset'}) == {
        'added': True, 'word': 'aakkoset',
    }
    assert host.handle_message({'action': 'list_words'}) == {
        'words': ['aakkoset', 'Punakynä'],
    }
    assert host.handle_message({'action': 'remove_word', 'word': 'PUNAKYNÄ'}) == {
        'removed': True, 'word': 'PUNAKYNÄ',
    }
    assert host.handle_message({'action': 'remove_word', 'word': 'puuttuu'}) == {
        'removed': False, 'word': 'puuttuu',
    }
    assert host.handle_message({'action': 'list_words'}) == {'words': ['aakkoset']}


@pytest.mark.parametrize('bad_msg', [
    ['lista'],
    'teksti',
    123,
    {'action': 'unknown'},
    {'action': 42},
    {'ei': 'tekstia'},
    {'text': 123},
    {'text': 'ok', 'use_rules': 'yes'},
    {'text': 'ok', 'use_spelling': 1},
    {'text': 'ok', 'include_stats': 1},
    {'text': 'ok', 'include_fixed': 'true'},
    {'text': 'ok', 'style_profile': 'virkakieli'},
    {'text': 'ok', 'style_profile': {'unknown': True}},
    {'text': 'ok', 'style_profile': {'prefer_active': 'yes'}},
    {'text': 'ok', 'style_profile': {'officialese': 0}},
    {'text': 'ok', 'style_profile': {'detect_repetition': 'yes'}},
    {'text': 'ok', 'style_profile': {'detect_repetition': 1}},
    {'text': 'ok', 'style_profile': {'narrator': 'han'}},
    {'text': 'ok', 'style_profile': {'reader': 'he'}},
    {'text': 'ok', 'style_profile': {'max_sentence_words': True}},
    {'text': 'ok', 'style_profile': {'max_sentence_words': -1}},
    {'text': 'ok', 'style_profile': {'max_sentence_words': 201}},
    {'text': 'ok', 'ignore_words': 'ei-lista'},
    {'text': 'ok', 'ignore_words': [123]},
    {'text': 'ok', 'ignore_words': ['x' * 101]},
    {'text': 'ok', 'ignore_words': ['w'] * 501},
    {'text': 'ok', 'ignore_rules': 'ei-lista'},
    {'text': 'ok', 'ignore_rules': [None]},
    {'text': 'ok', 'ignore_rules': ['R' * 101]},
    {'text': 'ok', 'ignore_rules': ['R'] * 201},
    {'text': 'ok', 'min_severity': 'critical'},
    {'text': 'ok', 'min_severity': 3},
    {'action': 'add_word'},
    {'action': 'add_word', 'word': 123},
    {'action': 'add_word', 'word': '   '},
    {'action': 'add_word', 'word': '#kommentti'},
    {'action': 'add_word', 'word': 'rivi1\nrivi2'},
    {'action': 'add_word', 'word': 'a' * 101},
    {'action': 'remove_word'},
    {'action': 'remove_word', 'word': '  '},
    {'action': 'remove_word', 'word': 'a\rb'},
    {'action': 'remove_word', 'word': 'a' * 101},
])
def test_validation_errors(host, bad_msg, tmp_path, monkeypatch):
    monkeypatch.setenv('PUNAKYNA_CONFIG', str(tmp_path))
    monkeypatch.setattr(host.client, 'check', lambda *a, **kw: pytest.fail('check ei saa kutsua'))
    resp = host.handle_message(bad_msg)
    assert list(resp.keys()) == ['error']


def test_errors_do_not_leak_exception_text(host, monkeypatch):
    def boom_check(*a, **kw):
        raise RuntimeError('salainen käyttäjäteksti')

    def boom_rules(**kw):
        raise ConnectionError('sisäinen yksityiskohta')

    def boom_words():
        raise OSError('/salainen/polku')

    monkeypatch.setattr(host.client, 'check', boom_check)
    monkeypatch.setattr(host.client, 'rules', boom_rules)
    monkeypatch.setattr(host.wordlist, 'load_user_words', boom_words)

    r1 = host.handle_message({'text': 'salainen käyttäjäteksti'})
    r2 = host.handle_message({'action': 'rules'})
    r3 = host.handle_message({'action': 'list_words'})
    assert 'salainen' not in r1['error']
    assert 'sisäinen' not in r2['error']
    assert '/salainen' not in r3['error']


def test_framing_and_missing_token(host, monkeypatch):
    assert _run_main(host, b'', monkeypatch) == (0, [])
    assert _run_main(host, b'\x05\x00', monkeypatch) == (0, [])

    frames = (
        _frame_raw(b'ei-jsonia')
        + _frame_raw(b'\xff\xfe')
        + struct.pack('<I', host.MAX_MESSAGE + 1) + b'{}'
    )
    rc, resps = _run_main(host, frames, monkeypatch)
    assert rc == 0
    assert len(resps) == 3
    assert all('error' in r for r in resps)

    def no_token(path=None):
        raise FileNotFoundError('missing')

    monkeypatch.delenv('PUNAKYNA_APP', raising=False)
    monkeypatch.setattr(host.client, 'read_token', no_token)
    fake_in, fake_out = _FakeStream(b''), _FakeStream()
    monkeypatch.setattr(sys, 'stdin', fake_in)
    monkeypatch.setattr(sys, 'stdout', fake_out)
    assert host.main() == 1
    out = _decode_frames(bytes(fake_out.buffer.data))
    assert len(out) == 1 and 'error' in out[0]


def test_multi_frame_continues_after_error(host, monkeypatch):
    monkeypatch.setattr(host.client, 'check', lambda text, **kw: [])
    monkeypatch.setattr(host.client, 'rules', lambda port=8377: [{'id': 'R1'}])
    frames = (
        _frame({'text': 'ok'})
        + _frame({'action': 'bad'})
        + _frame({'action': 'rules'})
    )
    rc, resps = _run_main(host, frames, monkeypatch)
    assert rc == 0
    assert resps == [
        {'suggestions': []},
        {'error': 'tuntematon toiminto'},
        {'rules': [{'id': 'R1'}]},
    ]


def test_background_render_summary_dom_and_xss():
    node = shutil.which('node')
    if not node:
        pytest.skip('node puuttuu')

    syntax = subprocess.run(
        [node, '--check', str(_BG_JS_PATH)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert syntax.returncode == 0, syntax.stderr

    src = _BG_JS_PATH.read_text(encoding='utf-8')
    assert not re.search(r'\b(?:innerHTML|outerHTML|insertAdjacentHTML|document\.write)\b', src)

    harness = r"""
const fs = require('node:fs');
const vm = require('node:vm');
const assert = require('node:assert/strict');

const bgPath = process.argv[1];
const code = fs.readFileSync(bgPath, 'utf8');

function makeElement(tag) {
  const el = {
    tagName: tag.toUpperCase(),
    id: '',
    type: '',
    textContent: '',
    style: {},
    attrs: {},
    children: [],
    listeners: {},
    setAttribute(k, v) { this.attrs[k] = String(v); },
    appendChild(child) { this.children.push(child); return child; },
    addEventListener(ev, fn) { this.listeners[ev] = fn; },
    remove() {
      const idx = body.children.indexOf(this);
      if (idx >= 0) body.children.splice(idx, 1);
    },
    insertAdjacentHTML() { throw new Error('insertAdjacentHTML forbidden'); },
  };
  for (const prop of ['innerHTML', 'outerHTML']) {
    Object.defineProperty(el, prop, {
      get() { throw new Error(`${prop} forbidden`); },
      set() { throw new Error(`${prop} forbidden`); },
    });
  }
  return el;
}

const body = makeElement('body');
const sandbox = {
  console: { log() {}, error() {} },
  document: {
    body,
    getElementById(id) {
      return body.children.find((c) => c.id === id) || null;
    },
    createElement: makeElement,
    write() { throw new Error('document.write forbidden'); },
  },
  chrome: {
    action: { onClicked: { addListener() {} } },
    scripting: { executeScript() {} },
    runtime: { sendNativeMessage() {} },
  },
};

vm.runInNewContext(code, sandbox, { filename: bgPath });
const renderSummary = sandbox.renderSummary;
assert.equal(typeof renderSummary, 'function');

function collectText(node) {
  return (node.textContent || '') + node.children.map(collectText).join('');
}

function findAll(node, pred, out = []) {
  if (pred(node)) out.push(node);
  for (const c of node.children) findAll(c, pred, out);
  return out;
}

// 1. Replacement chips (capped at 3, invalid skipped), long sentences > 0, XSS safety
const xss = '<img src=x onerror=alert(1)>';
renderSummary({
  stats: { words: 25, sentences: 2, lix: 42, reading_time_sec: 10, long_sentences_gt15: 2 },
  suggestions: [
    {
      severity: 'error',
      rule: `RULE_${xss}`,
      message: `Viesti ${xss}`,
      replacements: ['', '   ', null, 42, `korjaus1 ${xss}`, 'korjaus2', 'korjaus3', 'korjaus4'],
    },
    { severity: 'warning', rule: 'NO_ARRAY', message: 'Ei listaa', replacements: 'ei-lista' },
    { severity: 'style', rule: 'EMPTY_LIST', message: 'Tyhjä', replacements: ['', null, 123] },
    { severity: 'info', rule: 'MISSING', message: 'Puuttuu' },
  ],
});
assert.equal(body.children.length, 1);
const panel = body.children[0];
const fullText = collectText(panel);
assert.match(fullText, /Sanat: 25 · Virkkeet: 2 · LIX: 42 · Lukuaika: ~10 s · Pitkät \(>15\): 2/);
assert.ok(fullText.includes(`korjaus1 ${xss}`));
assert.ok(!fullText.includes('korjaus4'));
assert.ok(fullText.includes('→ '));

const items = findAll(panel, (n) => n.tagName === 'LI');
assert.equal(items.length, 4);
const firstChips = findAll(items[0], (n) => n.tagName === 'SPAN' && n.style.fontFamily);
assert.deepEqual(
  firstChips.map((c) => c.textContent),
  [`korjaus1 ${xss}`, 'korjaus2', 'korjaus3'],
);
assert.ok(firstChips.every((c) => c.style.color && c.style.fontFamily.includes('monospace')));
for (const idx of [1, 2, 3]) {
  assert.ok(!collectText(items[idx]).includes('→ '));
}

// 2. long_sentences_gt15 omitted when 0 / missing / non-positive
renderSummary({
  stats: { words: 5, sentences: 1, lix: 12, reading_time_sec: 2, long_sentences_gt15: 0 },
  suggestions: [],
});
const okText = collectText(body.children[0]);
assert.ok(!okText.includes('Pitkät (>15)'));
assert.ok(okText.includes('Ei huomautuksia.'));

// 3. Error state (with XSS payload) and empty/null state preserved
renderSummary({ error: `<script>alert(1)</script>` });
const errText = collectText(body.children[0]);
assert.equal(errText, 'Punakynä×Virhe: <script>alert(1)</script>');

renderSummary(null);
assert.equal(collectText(body.children[0]), 'Punakynä×Ei vastausta isännältä.');
"""
    res = subprocess.run(
        [node, '-e', harness, str(_BG_JS_PATH)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert res.returncode == 0, f'stdout={res.stdout}\nstderr={res.stderr}'
