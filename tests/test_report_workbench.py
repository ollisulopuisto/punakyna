"""Testit Punakynän interaktiiviselle offline-HTML-työpenkille."""
import json
import re
import shutil
import subprocess
import textwrap

import pytest

from punakyna.pipeline import Suggestion
from punakyna.report import render_html_report


def _extract_json_payload(html_out):
    m = re.search(
        r'<script type="application/json" id="pk-data">(.*?)</script>',
        html_out,
        re.S,
    )
    assert m is not None, 'Missing <script type="application/json" id="pk-data">'
    return m.group(1), json.loads(m.group(1))


def _extract_js(html_out):
    m = re.search(r'<script type="text/javascript">(.*?)</script>', html_out, re.S)
    assert m is not None, 'Missing <script type="text/javascript">'
    return m.group(1)


def _extract_print_css(html_out):
    m = re.search(r'@media print\s*\{(.*?)\n\}', html_out, re.S)
    assert m is not None, 'Missing @media print block'
    return m.group(1)


def test_json_payload_xss_and_line_separator_escaping():
    evil_text = 'Alku </script><img src=x onerror=alert(1)> & \u2028 \u2029 loppu 😀 10kg'
    suggs = [
        Suggestion(
            rule='R_XSS',
            category='typo',
            severity='warning',
            start=len(evil_text) - 4,
            end=len(evil_text),
            message='Viesti </script> & <b>x</b>',
            replacements=['10\u00a0kg', '</script><svg onload=alert(1)>'],
        ),
        # Invalid span must NOT enter pk-data suggestions
        Suggestion('R_BAD', 'typo', 'error', -1, 3, 'invalid', ['x']),
        Suggestion('R_BAD2', 'typo', 'error', 0, 999, 'oob', ['y']),
    ]
    html_out = render_html_report(evil_text, suggs, title='XSS-testi')
    raw_json, data = _extract_json_payload(html_out)

    # Raw payload inside <script type="application/json"> must neutralize dangerous sequences
    assert '<' not in raw_json
    assert '>' not in raw_json
    assert '&' not in raw_json
    assert '\u2028' not in raw_json
    assert '\u2029' not in raw_json
    assert '\\u003c' in raw_json
    assert '\\u003e' in raw_json
    assert '\\u0026' in raw_json
    assert '\\u2028' in raw_json
    assert '\\u2029' in raw_json

    # Parsed JSON round-trips exact Python text & valid-span codepoint offsets
    assert data['text'] == evil_text
    assert len(data['suggestions']) == 1
    item = data['suggestions'][0]
    assert item['id'] == 1
    assert item['rule'] == 'R_XSS'
    assert item['severity'] == 'warning'
    assert evil_text[item['start']:item['end']] == '10kg'
    assert item['replacements'] == ['10\u00a0kg', '</script><svg onload=alert(1)>']


def test_workbench_markup_controls_and_existing_contracts():
    text = '😀 Ostin 10kg omenaa ja kirjoitin virhee.'
    suggs = [
        Suggestion('TYPO_UNIT_SPACE', 'style', 'warning', 8, 12, 'Lisää väli', ['10 kg']),
        Suggestion('SPELL', 'spelling', 'error', 33, 39, 'Oikeinkirjoitus', ['virheen', 'virheitä']),
        Suggestion('STYLE_NOTE', 'style', 'info', 2, 7, 'Huomio ilman korvausta', []),
    ]
    html_out = render_html_report(text, suggs, title='Työpenkki')

    # Workbench toolbar controls
    assert 'Hyväksy kaikki' in html_out
    assert 'Tyhjennä' in html_out
    assert 'Alkuperäinen' in html_out
    assert 'Korjattu teksti' in html_out
    assert 'Kopioi korjattu teksti' in html_out
    assert 'Lataa .txt' in html_out
    assert 'Hyväksytty 0 / 2 · Ohitettu 0' in html_out

    # Per-issue controls
    assert 'data-action="accept"' in html_out
    assert 'data-action="ignore"' in html_out
    assert 'wb-repl-select' in html_out
    assert '<option value="0">virheen</option>' in html_out
    assert '<option value="1">virheitä</option>' in html_out

    # Zero-dependency / offline / no inline event handlers / no innerHTML
    assert not re.search(r'<script[^>]+src=', html_out, re.I)
    assert not re.search(r'<link[^>]+href=', html_out, re.I)
    assert '@import' not in html_out
    assert not re.search(r'\bonclick=', html_out, re.I)
    js = _extract_js(html_out)
    assert 'innerHTML' not in js
    assert 'http://' not in js and 'https://' not in js

    # Print CSS hides workbench interactive controls
    print_css = _extract_print_css(html_out)
    assert '.wb-bar' in print_css
    assert '.wb-controls' in print_css
    assert 'display: none' in print_css

    # Preserved legacy structures
    assert 'class="doc"' in html_out
    assert 'id="pk-issue-1"' in html_out
    assert 'class="sev-warning"' in html_out
    assert 'filter-btn' in html_out
    assert 'is-dim' in html_out
    assert 'is-hidden' in html_out


def test_workbench_empty_suggestions_graceful():
    html_out = render_html_report('Täysin puhdas virke.', [], title='Puhdas')
    _, data = _extract_json_payload(html_out)
    assert data == {'text': 'Täysin puhdas virke.', 'suggestions': []}
    assert 'Ei havaittuja virheitä.' in html_out
    assert 'Hyväksytty 0 / 0 · Ohitettu 0' in html_out
    assert re.search(r'id="pk-accept-all"[^>]*\bdisabled\b', html_out)
    assert re.search(r'id="pk-clear-all"[^>]*\bdisabled\b', html_out)


def test_workbench_js_syntax_and_interactive_behavior():
    node = shutil.which('node')
    if not node:
        pytest.skip('node puuttuu')

    text = '😀🚀 10kg ja huono sana.'
    # Codepoint positions:
    # 0:'😀', 1:'🚀', 2:' ', 3:7 -> '10kg', 11:16 -> 'huono', 17:21 -> 'sana'
    assert text[3:7] == '10kg'
    assert text[11:16] == 'huono'
    assert text[17:21] == 'sana'
    suggs = [
        # Overlap pair: warning (id 1) vs higher-severity error (id 2)
        Suggestion('R_LOW', 'style', 'warning', 3, 7, 'alempi', ['10  kg']),
        Suggestion('R_HIGH', 'typo', 'error', 3, 7, 'korkeampi', ['10 kg']),
        # Multi-replacement suggestion (id 3)
        Suggestion('R_MULTI', 'style', 'style', 11, 16, 'tyyli', ['heikko', 'kehno']),
        # Info without replacement (id 4)
        Suggestion('R_INFO', 'style', 'info', 17, 21, 'info', []),
    ]
    html_out = render_html_report(text, suggs, title='JS-testi')
    raw_json, _ = _extract_json_payload(html_out)
    js = _extract_js(html_out)

    # 1. Pure syntax check with `node --check`
    chk = subprocess.run([node, '--check'], input=js, text=True, capture_output=True)
    assert chk.returncode == 0, f'JS syntax error:\n{chk.stderr}'

    # 2. Functional test harness for the workbench JS using a minimal DOM mock
    harness = textwrap.dedent(
        f"""
        const assert = require('assert');
        const RAW_JSON = {json.dumps(raw_json)};

        function makeClassList(initial = []) {{
          const s = new Set(initial.filter(Boolean));
          return {{
            add: (...xs) => xs.forEach((x) => s.add(x)),
            remove: (...xs) => xs.forEach((x) => s.delete(x)),
            contains: (x) => s.has(x),
            toggle: (x, force) => {{
              if (force === undefined) {{
                if (s.has(x)) {{ s.delete(x); return false; }}
                s.add(x); return true;
              }}
              if (force) s.add(x); else s.delete(x);
              return Boolean(force);
            }},
          }};
        }}

        function makeEl(tag, attrs = {{}}, classes = []) {{
          const listeners = {{}};
          const map = {{ ...attrs }};
          const el = {{
            tagName: tag.toUpperCase(),
            attrs: map,
            classList: makeClassList(classes),
            textContent: '',
            value: attrs.value || '0',
            disabled: false,
            hidden: false,
            focused: false,
            style: {{}},
            isContentEditable: false,
            children: [],
            getAttribute: (k) => (k in map ? map[k] : null),
            setAttribute: (k, v) => {{ map[k] = String(v); }},
            removeAttribute: (k) => {{ delete map[k]; }},
            addEventListener: (ev, fn) => {{ (listeners[ev] ||= []).push(fn); }},
            dispatch: (ev, evtObj = {{}}) => {{
              const e = {{
                target: el,
                preventDefault() {{ this.defaultPrevented = true; }},
                ...evtObj,
              }};
              (listeners[ev] || []).forEach((fn) => fn(e));
              return e;
            }},
            click() {{ if (!this.disabled) this.dispatch('click'); }},
            focus() {{ this.focused = true; document.activeElement = this; }},
            scrollIntoView() {{}},
            appendChild(c) {{ this.children.push(c); return c; }},
            removeChild(c) {{ this.children = this.children.filter((x) => x !== c); }},
            select() {{}},
            closest(sel) {{
              if (sel === '[contenteditable="true"]' && this.isContentEditable) return this;
              return null;
            }},
          }};
          return el;
        }}

        // Build elements matching report.py contract
        const pkData = makeEl('script', {{ id: 'pk-data', type: 'application/json' }});
        pkData.textContent = RAW_JSON;
        const counter = makeEl('span', {{ id: 'pk-counter' }});
        const status = makeEl('span', {{ id: 'pk-status' }});
        const acceptAllBtn = makeEl('button', {{ id: 'pk-accept-all' }});
        const clearAllBtn = makeEl('button', {{ id: 'pk-clear-all' }});
        const copyBtn = makeEl('button', {{ id: 'pk-copy-fixed' }});
        const downloadBtn = makeEl('button', {{ id: 'pk-download-txt' }});
        const docOriginal = makeEl('div', {{ id: 'pk-doc-original' }}, ['doc']);
        const docFixed = makeEl('div', {{ id: 'pk-doc-fixed' }}, ['doc', 'doc-fixed']);
        docFixed.hidden = true;
        const viewOrigBtn = makeEl('button', {{ 'data-view': 'original', 'aria-pressed': 'true' }}, ['wb-view-btn', 'active']);
        const viewFixedBtn = makeEl('button', {{ 'data-view': 'fixed', 'aria-pressed': 'false' }}, ['wb-view-btn']);

        const filterAll = makeEl('button', {{ 'data-sev': 'all', 'aria-pressed': 'true' }}, ['filter-btn', 'active']);
        const filterErr = makeEl('button', {{ 'data-sev': 'error', 'aria-pressed': 'false' }}, ['filter-btn', 'sev-error']);

        const issueEls = [
          makeEl('div', {{ 'data-sev': 'warning', 'data-issue-id': '1' }}, ['issue', 'sev-warning']),
          makeEl('div', {{ 'data-sev': 'error', 'data-issue-id': '2' }}, ['issue', 'sev-error']),
          makeEl('div', {{ 'data-sev': 'style', 'data-issue-id': '3' }}, ['issue', 'sev-style']),
          makeEl('div', {{ 'data-sev': 'info', 'data-issue-id': '4' }}, ['issue', 'sev-info']),
        ];
        const acceptBtns = [
          makeEl('button', {{ 'data-action': 'accept', 'data-issue-id': '1', 'aria-pressed': 'false' }}, ['wb-btn', 'wb-accept']),
          makeEl('button', {{ 'data-action': 'accept', 'data-issue-id': '2', 'aria-pressed': 'false' }}, ['wb-btn', 'wb-accept']),
          makeEl('button', {{ 'data-action': 'accept', 'data-issue-id': '3', 'aria-pressed': 'false' }}, ['wb-btn', 'wb-accept']),
        ];
        const ignoreBtns = [
          makeEl('button', {{ 'data-action': 'ignore', 'data-issue-id': '1', 'aria-pressed': 'false' }}, ['wb-btn', 'wb-ignore']),
          makeEl('button', {{ 'data-action': 'ignore', 'data-issue-id': '2', 'aria-pressed': 'false' }}, ['wb-btn', 'wb-ignore']),
          makeEl('button', {{ 'data-action': 'ignore', 'data-issue-id': '3', 'aria-pressed': 'false' }}, ['wb-btn', 'wb-ignore']),
          makeEl('button', {{ 'data-action': 'ignore', 'data-issue-id': '4', 'aria-pressed': 'false' }}, ['wb-btn', 'wb-ignore']),
        ];
        const replSelect3 = makeEl('select', {{ 'data-issue-id': '3', value: '0' }}, ['wb-repl-select']);
        const conflictNotes = [
          makeEl('span', {{ 'data-conflict-for': '1' }}, ['wb-conflict-note']),
          makeEl('span', {{ 'data-conflict-for': '2' }}, ['wb-conflict-note']),
          makeEl('span', {{ 'data-conflict-for': '3' }}, ['wb-conflict-note']),
        ];
        const marks = [
          makeEl('mark', {{ id: 'pk-issue-2', 'data-sev': 'error' }}, ['sev-error']),
          makeEl('mark', {{ id: 'pk-issue-3', 'data-sev': 'style' }}, ['sev-style']),
          makeEl('mark', {{ id: 'pk-issue-4', 'data-sev': 'info' }}, ['sev-info']),
        ];

        const byId = {{
          'pk-data': pkData,
          'pk-counter': counter,
          'pk-status': status,
          'pk-accept-all': acceptAllBtn,
          'pk-clear-all': clearAllBtn,
          'pk-copy-fixed': copyBtn,
          'pk-download-txt': downloadBtn,
          'pk-doc-original': docOriginal,
          'pk-doc-fixed': docFixed,
          'pk-issue-2': marks[0],
          'pk-issue-3': marks[1],
          'pk-issue-4': marks[2],
        }};

        const body = makeEl('body');
        let execCopyCalled = false;
        let clipboardText = null;
        let downloaded = null;
        let revokedUrl = null;
        const docListeners = {{}};

        global.document = {{
          activeElement: body,
          body,
          getElementById: (id) => byId[id] || null,
          createElement: (tag) => {{
            const e = makeEl(tag);
            if (tag === 'a') {{
              e.click = () => {{ downloaded = {{ href: e.href, download: e.download }}; }};
            }}
            return e;
          }},
          execCommand: (cmd) => {{
            if (cmd === 'copy') {{ execCopyCalled = true; return true; }}
            return false;
          }},
          addEventListener: (ev, fn) => {{ (docListeners[ev] ||= []).push(fn); }},
          querySelectorAll: (sel) => {{
            if (sel === '.filter-btn') return [filterAll, filterErr];
            if (sel === '.issue') return issueEls;
            if (sel === 'mark[data-sev]') return marks;
            if (sel === '.wb-accept') return acceptBtns;
            if (sel === '.wb-ignore') return ignoreBtns;
            if (sel === '.wb-repl-select') return [replSelect3];
            if (sel === '.wb-view-btn') return [viewOrigBtn, viewFixedBtn];
            if (sel === '.wb-conflict-note') return conflictNotes;
            return [];
          }},
        }};

        Object.defineProperty(global, 'navigator', {{
          value: {{
            clipboard: {{
              writeText: (txt) => {{
                clipboardText = txt;
                return Promise.resolve();
              }},
            }},
          }},
          configurable: true,
        }});

        global.Blob = class FakeBlob {{
          constructor(parts, opts) {{ this.parts = parts; this.opts = opts; }}
        }};
        global.URL = {{
          createObjectURL: (blob) => {{ global.__lastBlob = blob; return 'blob:fake-1'; }},
          revokeObjectURL: (u) => {{ revokedUrl = u; }},
        }};

        function keydown(key, target = body, extra = {{}}) {{
          const evt = {{ key, target, preventDefault() {{ this.defaultPrevented = true; }}, ...extra }};
          (docListeners.keydown || []).forEach((fn) => fn(evt));
          return evt;
        }}

        // Run generated workbench JS
        {js}

        // Initial counter
        assert.strictEqual(counter.textContent, 'Hyväksytty 0 / 3 · Ohitettu 0');

        // Accept overlapping id=1 -> blocks id=2
        acceptBtns[0].click();
        assert.strictEqual(counter.textContent, 'Hyväksytty 1 / 3 · Ohitettu 0');
        assert.strictEqual(acceptBtns[1].disabled, true);
        assert.strictEqual(issueEls[1].classList.contains('is-conflict'), true);
        assert.strictEqual(docFixed.textContent, '😀🚀 10  kg ja huono sana.');

        // Unaccept id=1 -> re-enables id=2
        acceptBtns[0].click();
        assert.strictEqual(counter.textContent, 'Hyväksytty 0 / 3 · Ohitettu 0');
        assert.strictEqual(acceptBtns[1].disabled, false);
        assert.strictEqual(issueEls[1].classList.contains('is-conflict'), false);

        // Accept All greedily picks highest-severity id=2 (error) over id=1 (warning), plus id=3
        acceptAllBtn.click();
        assert.strictEqual(counter.textContent, 'Hyväksytty 2 / 3 · Ohitettu 0');
        assert.strictEqual(acceptBtns[1].getAttribute('aria-pressed'), 'true');
        assert.strictEqual(acceptBtns[0].disabled, true);
        assert.strictEqual(issueEls[0].classList.contains('is-conflict'), true);
        assert.strictEqual(docFixed.textContent, '😀🚀 10 kg ja heikko sana.');

        // Changing alternative replacement updates live preview
        replSelect3.value = '1';
        replSelect3.dispatch('change');
        assert.strictEqual(docFixed.textContent, '😀🚀 10 kg ja kehno sana.');

        // Toggle Fixed view / Original view
        viewFixedBtn.click();
        assert.strictEqual(docOriginal.hidden, true);
        assert.strictEqual(docFixed.hidden, false);
        viewOrigBtn.click();
        assert.strictEqual(docOriginal.hidden, false);
        assert.strictEqual(docFixed.hidden, true);

        // Copy via clipboard API
        copyBtn.click();
        setImmediate(() => {{
          assert.strictEqual(clipboardText, '😀🚀 10 kg ja kehno sana.');

          // Test fallback copy when navigator.clipboard fails
          global.navigator.clipboard.writeText = () => Promise.reject(new Error('file:// blocked'));
          copyBtn.click();
          setImmediate(() => {{
            assert.strictEqual(execCopyCalled, true);

            // Download .txt
            downloadBtn.click();
            assert.strictEqual(downloaded.download, 'korjattu.txt');
            assert.strictEqual(global.__lastBlob.parts.join(''), '😀🚀 10 kg ja kehno sana.');
            assert.strictEqual(revokedUrl, 'blob:fake-1');

            // Clear resets everything
            clearAllBtn.click();
            assert.strictEqual(counter.textContent, 'Hyväksytty 0 / 3 · Ohitettu 0');
            assert.strictEqual(acceptBtns[0].disabled, false);
            assert.strictEqual(docFixed.textContent, '😀🚀 10kg ja huono sana.');

            // Keyboard shortcuts j/k/a/i + ignore in input/select/textarea/contenteditable
            const inputEl = makeEl('input');
            keydown('j', inputEl);
            assert.strictEqual(issueEls[0].classList.contains('is-focused'), false);
            const ceEl = makeEl('div');
            ceEl.isContentEditable = true;
            keydown('j', ceEl);
            assert.strictEqual(issueEls[0].classList.contains('is-focused'), false);
            keydown('j', replSelect3);
            assert.strictEqual(issueEls[0].classList.contains('is-focused'), false);
            keydown('j', makeEl('textarea'));
            assert.strictEqual(issueEls[0].classList.contains('is-focused'), false);

            // Real navigation: j -> issue 1, j -> issue 2, k -> issue 1, a -> accept issue 1, i -> ignore issue 1
            keydown('j');
            assert.strictEqual(issueEls[0].classList.contains('is-focused'), true);
            keydown('j');
            assert.strictEqual(issueEls[1].classList.contains('is-focused'), true);
            keydown('k');
            assert.strictEqual(issueEls[0].classList.contains('is-focused'), true);
            keydown('a');
            assert.strictEqual(counter.textContent, 'Hyväksytty 1 / 3 · Ohitettu 0');
            keydown('i');
            assert.strictEqual(counter.textContent, 'Hyväksytty 0 / 3 · Ohitettu 1');

            // Navigation skips .is-hidden issues when filtered
            filterErr.click();
            keydown('j');
            assert.strictEqual(issueEls[1].classList.contains('is-focused'), true);

            // Fokusoidulla painikkeella tai linkilla j/k/a/i eivat laukea
            filterAll.click();
            assert.strictEqual(issueEls[1].classList.contains('is-focused'), true);
            const focusedBtn = makeEl('button', {{ 'data-action': 'ignore', 'data-issue-id': '3' }});
            keydown('j', focusedBtn);
            assert.strictEqual(issueEls[2].classList.contains('is-focused'), false);
            assert.strictEqual(issueEls[1].classList.contains('is-focused'), true);
            const counterBefore = counter.textContent;
            keydown('a', focusedBtn);
            assert.strictEqual(counter.textContent, counterBefore);
            keydown('i', focusedBtn);
            assert.strictEqual(counter.textContent, counterBefore);
            const focusedLink = makeEl('a', {{ href: '#pk-issue-1' }});
            keydown('k', focusedLink);
            assert.strictEqual(issueEls[1].classList.contains('is-focused'), true);

            console.log('OK');
          }});
        }});
        """
    )

    run = subprocess.run([node, '-e', harness], text=True, capture_output=True)
    assert run.returncode == 0, f'Workbench JS test failed:\nSTDOUT:\n{run.stdout}\nSTDERR:\n{run.stderr}'
    assert run.stdout.strip() == 'OK'

_DOM_MOCK_HELPERS = """
function makeClassList(initial = []) {
  const s = new Set(initial.filter(Boolean));
  return {
    add: (...xs) => xs.forEach((x) => s.add(x)),
    remove: (...xs) => xs.forEach((x) => s.delete(x)),
    contains: (x) => s.has(x),
    toggle: (x, force) => {
      if (force === undefined) {
        if (s.has(x)) { s.delete(x); return false; }
        s.add(x); return true;
      }
      if (force) s.add(x); else s.delete(x);
      return Boolean(force);
    },
  };
}

function makeEl(tag, attrs = {}, classes = []) {
  const listeners = {};
  const map = { ...attrs };
  const el = {
    tagName: tag.toUpperCase(),
    attrs: map,
    classList: makeClassList(classes),
    textContent: '',
    value: attrs.value || '0',
    disabled: false,
    hidden: false,
    focused: false,
    style: {},
    isContentEditable: false,
    children: [],
    getAttribute: (k) => (k in map ? map[k] : null),
    setAttribute: (k, v) => { map[k] = String(v); },
    removeAttribute: (k) => { delete map[k]; },
    addEventListener: (ev, fn) => { (listeners[ev] ||= []).push(fn); },
    dispatch: (ev, evtObj = {}) => {
      const e = {
        target: el,
        preventDefault() { this.defaultPrevented = true; },
        ...evtObj,
      };
      (listeners[ev] || []).forEach((fn) => fn(e));
      return e;
    },
    click() { if (!this.disabled) this.dispatch('click'); },
    focus() { this.focused = true; },
    scrollIntoView() {},
    appendChild(c) { this.children.push(c); return c; },
    removeChild(c) { this.children = this.children.filter((x) => x !== c); },
    select() {},
    closest(sel) {
      if (sel === '[contenteditable="true"]' && this.isContentEditable) return this;
      return null;
    },
  };
  return el;
}
"""


def test_workbench_clear_all_reachable_when_every_span_is_invalid():
    """Tyhjenna ei saa jumittua, vaikka payloadissa ei ole yhtaan kelvollista ehdotusta."""
    text = 'Teksti ilman kelvollisia jaksoja.'
    suggs = [Suggestion('R_BAD', 'typo', 'error', -1, 5, 'virheellinen jaksotus', ['x'])]
    html_out = render_html_report(text, suggs, title='Jaksotus')
    raw_json, data = _extract_json_payload(html_out)

    # Ei hyvaksyttavia ehdotuksia, mutta rivi ja Ohita-painike nakyy silti
    assert data['suggestions'] == []
    assert 'id="pk-issue-1"' not in html_out
    assert 'data-issue-id="1"' in html_out

    node = shutil.which('node')
    if not node:
        pytest.skip('node puuttuu')

    harness = (
        textwrap.dedent(
            """
        const assert = require('assert');
        const RAW_JSON = __RAW_JSON__;

        """
        )
        + _DOM_MOCK_HELPERS
        + textwrap.dedent(
            """
        const pkData = makeEl('script', { id: 'pk-data', type: 'application/json' });
        pkData.textContent = RAW_JSON;
        const counter = makeEl('span', { id: 'pk-counter' });
        const status = makeEl('span', { id: 'pk-status' });
        const acceptAllBtn = makeEl('button', { id: 'pk-accept-all' });
        const clearAllBtn = makeEl('button', { id: 'pk-clear-all' });
        const copyBtn = makeEl('button', { id: 'pk-copy-fixed' });
        const downloadBtn = makeEl('button', { id: 'pk-download-txt' });
        const docOriginal = makeEl('div', { id: 'pk-doc-original' }, ['doc']);
        const docFixed = makeEl('div', { id: 'pk-doc-fixed' }, ['doc', 'doc-fixed']);
        const filterAll = makeEl('button', { 'data-sev': 'all', 'aria-pressed': 'true' }, ['filter-btn', 'active']);
        const issue1 = makeEl('div', { 'data-sev': 'error', 'data-issue-id': '1' }, ['issue', 'sev-error']);
        const ignoreBtn1 = makeEl('button', { 'data-action': 'ignore', 'data-issue-id': '1', 'aria-pressed': 'false' }, ['wb-btn', 'wb-ignore']);
        const byId = {
          'pk-data': pkData,
          'pk-counter': counter,
          'pk-status': status,
          'pk-accept-all': acceptAllBtn,
          'pk-clear-all': clearAllBtn,
          'pk-copy-fixed': copyBtn,
          'pk-download-txt': downloadBtn,
          'pk-doc-original': docOriginal,
          'pk-doc-fixed': docFixed,
        };
        const docListeners = {};
        global.document = {
          activeElement: makeEl('body'),
          body: makeEl('body'),
          getElementById: (id) => byId[id] || null,
          createElement: (tag) => makeEl(tag),
          addEventListener: (ev, fn) => { (docListeners[ev] ||= []).push(fn); },
          querySelectorAll: (sel) => {
            if (sel === '.filter-btn') return [filterAll];
            if (sel === '.issue') return [issue1];
            if (sel === '.wb-ignore') return [ignoreBtn1];
            return [];
          },
        };

        """
        )
        + _extract_js(html_out)
        + textwrap.dedent(
            """

        // Alussa ei ole mitaan tyhjennettavaa
        assert.strictEqual(counter.textContent, 'Hyväksytty 0 / 0 · Ohitettu 0');
        assert.strictEqual(clearAllBtn.disabled, true);
        assert.strictEqual(acceptAllBtn.disabled, true);

        // Ohita toimii myos rivilla, jolla ei ole kelvollista jaksotusta
        ignoreBtn1.click();
        assert.strictEqual(counter.textContent, 'Hyväksytty 0 / 0 · Ohitettu 1');
        assert.strictEqual(issue1.classList.contains('is-ignored'), true);
        assert.strictEqual(clearAllBtn.disabled, false);

        // ...ja Tyhjenna nollaa sen
        clearAllBtn.click();
        assert.strictEqual(counter.textContent, 'Hyväksytty 0 / 0 · Ohitettu 0');
        assert.strictEqual(issue1.classList.contains('is-ignored'), false);
        assert.strictEqual(clearAllBtn.disabled, true);
        console.log('OK');
        """
        )
    ).replace('__RAW_JSON__', json.dumps(raw_json))

    run = subprocess.run([node, '-e', harness], text=True, capture_output=True)
    assert run.returncode == 0, f'Workbench JS test failed:\nSTDOUT:\n{run.stdout}\nSTDERR:\n{run.stderr}'
    assert run.stdout.strip() == 'OK'
