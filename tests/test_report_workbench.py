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



def test_rule_filter_search_and_shortcut_hint_markup():
    text = 'Ostin 10kg, 20kg, 30kg omenaa. Kirjoitin virhe1 ja virhe2 sekä tyyli. Lopuksi paha.'
    # Check slices cleanly
    suggs = [
        Suggestion('STYLE_NOTE', 'style', 'style', text.index('tyyli'), text.index('tyyli') + 5, 'Tyylihuomio', ['tapa']),
        Suggestion('SPELL', 'spelling', 'error', text.index('virhe1'), text.index('virhe1') + 6, 'Oikeinkirjoitus', ['virheen']),
        Suggestion('TYPO_UNIT_SPACE', 'style', 'warning', text.index('10kg'), text.index('10kg') + 4, 'Lisää väli', ['10 kg']),
        Suggestion('TYPO_UNIT_SPACE', 'style', 'warning', text.index('20kg'), text.index('20kg') + 4, 'Lisää väli', ['20 kg']),
        Suggestion('TYPO_UNIT_SPACE', 'style', 'warning', text.index('30kg'), text.index('30kg') + 4, 'Lisää väli', ['30 kg']),
        Suggestion('SPELL', 'spelling', 'error', text.index('virhe2'), text.index('virhe2') + 6, 'Oikeinkirjoitus', ['virheen2']),
        Suggestion('R"><script>alert(1)</script>', 'typo', 'info', text.index('paha'), text.index('paha') + 4, 'XSS <b>viesti</b>', ['<img src=x>']),
    ]
    html_out = render_html_report(text, suggs, title='Suodattimet')

    # Rule filter select & frequency-sorted options
    assert '<select id="pk-rule-filter" aria-label="Suodata säännön mukaan">' in html_out
    sel_m = re.search(r'<select id="pk-rule-filter"[^>]*>(.*?)</select>', html_out, re.S)
    assert sel_m is not None
    options = re.findall(r'<option value="([^"]*)">([^<]*)</option>', sel_m.group(1))
    assert options[0] == ('all', 'Kaikki säännöt')
    # Sorted by frequency desc, tie-break alphabetically
    assert options[1][1] == 'TYPO_UNIT_SPACE (3)'
    assert options[2][1] == 'SPELL (2)'
    # Ties of count 1
    tail_values = {v for v, _ in options[3:]}
    assert 'STYLE_NOTE' in tail_values
    assert 'R&quot;&gt;&lt;script&gt;alert(1)&lt;/script&gt;' in tail_values
    assert [lbl for _, lbl in options[3:]] == [
        'R&quot;&gt;&lt;script&gt;alert(1)&lt;/script&gt; (1)',
        'STYLE_NOTE (1)',
    ]

    # Live search input inside .filters
    filters_m = re.search(r'<div class="filters"[^>]*>(.*?)</div>', html_out, re.S)
    assert filters_m is not None
    filters_block = filters_m.group(1)
    assert 'id="pk-rule-filter"' in filters_block
    assert '<input type="search" id="pk-search" placeholder="Hae havainnoista..." aria-label="Hae havainnoista">' in filters_block

    # Keyboard shortcut hint (muted, hidden in @media print)
    assert 'class="wb-shortcuts"' in html_out
    assert 'Näppäimet: j/k seuraava/edellinen · a hyväksy · i ohita · / haku' in html_out
    print_css = _extract_print_css(html_out)
    assert '.wb-shortcuts' in print_css
    assert '.filters' in print_css

    # Every <mark> carries escaped data-rule and 1-based data-idx
    marks = re.findall(r'<mark id="pk-issue-(\d+)"([^>]*)>', html_out)
    assert len(marks) == len(suggs)
    for idx_str, attrs in marks:
        assert f'data-idx="{idx_str}"' in attrs
        assert 'data-rule="' in attrs
    # Escaped XSS rule id on mark and issue
    assert 'data-rule="R&quot;&gt;&lt;script&gt;alert(1)&lt;/script&gt;"' in html_out
    assert '<script>alert(1)</script>' not in html_out
    assert '<img src=x>' not in html_out
    assert 'innerHTML' not in _extract_js(html_out)

    # Empty state keeps filter controls clean
    empty_html = render_html_report('Puhdas.', [], title='Tyhjä')
    assert '<select id="pk-rule-filter" aria-label="Suodata säännön mukaan">' in empty_html
    assert 'Kaikki säännöt' in empty_html
    assert 'id="pk-search"' in empty_html
    assert 'class="wb-shortcuts"' in empty_html


def test_rule_filter_and_live_search_js_behavior():
    node = shutil.which('node')
    if not node:
        pytest.skip('node puuttuu')

    text = 'Ostin 10kg omenaa. Kirjoitin virhe1 ja huono sana.'
    suggs = [
        Suggestion('TYPO_UNIT_SPACE', 'style', 'warning', text.index('10kg'), text.index('10kg') + 4, 'Lisää sitova välilyönti', ['10\u00a0kg']),
        Suggestion('SPELL', 'spelling', 'error', text.index('virhe1'), text.index('virhe1') + 6, 'Tuntematon sana', ['virheen', 'oikeaMuoto']),
        Suggestion('TYPO_UNIT_SPACE', 'style', 'error', text.index('omenaa'), text.index('omenaa') + 6, 'Yksikköesimerkki', ['omenaa']),
        Suggestion('STYLE_NOTE', 'style', 'style', text.index('huono'), text.index('huono') + 5, 'Tyylihuomautus', ['heikko']),
    ]
    html_out = render_html_report(text, suggs, title='Suodatin-JS')
    raw_json, _ = _extract_json_payload(html_out)
    js = _extract_js(html_out)

    chk = subprocess.run([node, '--check'], input=js, text=True, capture_output=True)
    assert chk.returncode == 0, f'JS syntax error:\n{chk.stderr}'

    # Extract data-search values generated by report.py for exact parity
    issue_attrs = re.findall(
        r'<div class="issue [^"]*" data-sev="([^"]*)" data-rule="([^"]*)" data-issue-id="(\d+)" data-search="([^"]*)"',
        html_out,
    )
    assert len(issue_attrs) == 4
    import html as _html
    issue_specs = [
        {
            'sev': _html.unescape(sev),
            'rule': _html.unescape(rule),
            'id': idx,
            'search': _html.unescape(ds),
        }
        for sev, rule, idx, ds in issue_attrs
    ]

    harness = textwrap.dedent(
        f"""
        const assert = require('assert');
        const RAW_JSON = {json.dumps(raw_json)};
        const ISSUE_SPECS = {json.dumps(issue_specs)};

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
            value: attrs.value !== undefined ? attrs.value : '',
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
            blur() {{ this.focused = false; if (document.activeElement === this) document.activeElement = body; }},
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

        const filterAll = makeEl('button', {{ 'data-sev': 'all', 'aria-pressed': 'true' }}, ['filter-btn', 'active']);
        const filterErr = makeEl('button', {{ 'data-sev': 'error', 'aria-pressed': 'false' }}, ['filter-btn', 'sev-error']);
        const filterWarn = makeEl('button', {{ 'data-sev': 'warning', 'aria-pressed': 'false' }}, ['filter-btn', 'sev-warning']);
        const ruleSelect = makeEl('select', {{ id: 'pk-rule-filter', value: 'all' }});
        const searchInput = makeEl('input', {{ id: 'pk-search', type: 'search', value: '' }});

        const issueEls = ISSUE_SPECS.map((sp) => {{
          const el = makeEl('div', {{
            'data-sev': sp.sev,
            'data-rule': sp.rule,
            'data-issue-id': sp.id,
            'data-search': sp.search,
          }}, ['issue', 'sev-' + sp.sev]);
          // Simulate noisy card UI text that must NOT match search
          el.textContent = sp.rule + ' Hyväksy Ohita Merkit Näytä tekstissä';
          return el;
        }});
        const marks = ISSUE_SPECS.map((sp) =>
          makeEl('mark', {{
            id: 'pk-issue-' + sp.id,
            'data-sev': sp.sev,
            'data-rule': sp.rule,
            'data-idx': sp.id,
          }}, ['sev-' + sp.sev])
        );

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
          'pk-rule-filter': ruleSelect,
          'pk-search': searchInput,
        }};
        marks.forEach((m) => {{ byId[m.getAttribute('id')] = m; }});

        const body = makeEl('body');
        const docListeners = {{}};
        global.document = {{
          activeElement: body,
          body,
          getElementById: (id) => byId[id] || null,
          createElement: (tag) => makeEl(tag),
          addEventListener: (ev, fn) => {{ (docListeners[ev] ||= []).push(fn); }},
          querySelectorAll: (sel) => {{
            if (sel === '.filter-btn') return [filterAll, filterErr, filterWarn];
            if (sel === '.issue') return issueEls;
            if (sel === 'mark[data-sev]') return marks;
            return [];
          }},
        }};

        function keydown(key, target = body, extra = {{}}) {{
          const evt = {{ key, target, preventDefault() {{ this.defaultPrevented = true; }}, ...extra }};
          (docListeners.keydown || []).forEach((fn) => fn(evt));
          return evt;
        }}
        function visibleIds() {{
          return issueEls.filter((e) => !e.classList.contains('is-hidden')).map((e) => e.getAttribute('data-issue-id'));
        }}
        function litMarkIds() {{
          return marks.filter((m) => !m.classList.contains('is-dim')).map((m) => m.getAttribute('data-idx'));
        }}

        {js}

        // Initially all visible and all marks lit
        assert.deepStrictEqual(visibleIds(), ['1', '2', '3', '4']);
        assert.deepStrictEqual(litMarkIds(), ['1', '2', '3', '4']);

        // Rule filter alone
        ruleSelect.value = 'TYPO_UNIT_SPACE';
        ruleSelect.dispatch('change');
        assert.deepStrictEqual(visibleIds(), ['1', '3']);
        assert.deepStrictEqual(litMarkIds(), ['1', '3']);

        // Compose with severity filter (AND logic)
        filterErr.click();
        assert.deepStrictEqual(visibleIds(), ['3']);
        assert.deepStrictEqual(litMarkIds(), ['3']);

        // Compose with search (mismatch -> none)
        searchInput.value = '10kg';
        searchInput.dispatch('input');
        assert.deepStrictEqual(visibleIds(), []);
        assert.deepStrictEqual(litMarkIds(), []);

        // Relax severity to all while keeping rule=TYPO_UNIT_SPACE & search=10kg
        filterAll.click();
        assert.deepStrictEqual(visibleIds(), ['1']);
        assert.deepStrictEqual(litMarkIds(), ['1']);

        // Clear rule filter, search case-insensitively by suggestion replacement
        ruleSelect.value = 'all';
        ruleSelect.dispatch('change');
        searchInput.value = 'OIKEAMUOTO';
        searchInput.dispatch('input');
        assert.deepStrictEqual(visibleIds(), ['2']);
        assert.deepStrictEqual(litMarkIds(), ['2']);

        // Search by message
        searchInput.value = 'tyylihuomautus';
        searchInput.dispatch('input');
        assert.deepStrictEqual(visibleIds(), ['4']);
        assert.deepStrictEqual(litMarkIds(), ['4']);

        // Search by rule ID
        searchInput.value = 'spell';
        searchInput.dispatch('input');
        assert.deepStrictEqual(visibleIds(), ['2']);
        assert.deepStrictEqual(litMarkIds(), ['2']);

        // Search by fragment
        searchInput.value = 'OMENAA';
        searchInput.dispatch('input');
        assert.deepStrictEqual(visibleIds(), ['3']);
        assert.deepStrictEqual(litMarkIds(), ['3']);

        // UI chrome text ("hyväksy") must NOT match
        searchInput.value = 'hyväksy';
        searchInput.dispatch('input');
        assert.deepStrictEqual(visibleIds(), []);
        assert.deepStrictEqual(litMarkIds(), []);

        // Focus issue 3 when visible, then hide via search -> clears focus
        searchInput.value = '';
        searchInput.dispatch('search');
        assert.deepStrictEqual(visibleIds(), ['1', '2', '3', '4']);
        keydown('j');
        assert.strictEqual(issueEls[0].classList.contains('is-focused'), true);
        ruleSelect.value = 'STYLE_NOTE';
        ruleSelect.dispatch('change');
        assert.strictEqual(issueEls[0].classList.contains('is-focused'), false);
        keydown('j');
        assert.strictEqual(issueEls[3].classList.contains('is-focused'), true);

        // '/' focuses search when outside editable elements
        const evIgnored1 = keydown('/', makeEl('input'));
        assert.strictEqual(searchInput.focused, false);
        assert.strictEqual(Boolean(evIgnored1.defaultPrevented), false);
        const evIgnored2 = keydown('/', ruleSelect);
        assert.strictEqual(searchInput.focused, false);
        const evIgnored3 = keydown('/', makeEl('textarea'));
        assert.strictEqual(searchInput.focused, false);

        const evFocus = keydown('/');
        assert.strictEqual(searchInput.focused, true);
        assert.strictEqual(document.activeElement, searchInput);
        assert.strictEqual(evFocus.defaultPrevented, true);

        // Typing inside search updates filter, Escape clears and blurs
        ruleSelect.value = 'all';
        ruleSelect.dispatch('change');
        searchInput.value = 'huono';
        searchInput.dispatch('input');
        assert.deepStrictEqual(visibleIds(), ['4']);
        const evEsc = searchInput.dispatch('keydown', {{ key: 'Escape' }});
        assert.strictEqual(searchInput.value, '');
        assert.strictEqual(searchInput.focused, false);
        assert.strictEqual(evEsc.defaultPrevented, true);
        assert.deepStrictEqual(visibleIds(), ['1', '2', '3', '4']);
        assert.deepStrictEqual(litMarkIds(), ['1', '2', '3', '4']);

        console.log('OK');
        """
    )

    run = subprocess.run([node, '-e', harness], text=True, capture_output=True)
    assert run.returncode == 0, f'Filter/search JS test failed:\nSTDOUT:\n{run.stdout}\nSTDERR:\n{run.stderr}'
    assert run.stdout.strip() == 'OK'


def test_new_workbench_ux_markup_and_css():
    text = '😀 Ostin 10kg omenaa.'
    suggs = [Suggestion('TYPO_UNIT_SPACE', 'style', 'warning', 8, 12, 'Lisää väli', ['10 kg'])]
    html_out = render_html_report(text, suggs, title='UX-parannukset')

    # Toolbar buttons & view IDs
    assert 'id="pk-accept-visible"' in html_out
    assert 'Hyväksy näkyvät' in html_out
    assert 'id="pk-view-orig"' in html_out
    assert 'id="pk-view-fixed"' in html_out
    assert 'id="pk-view-diff"' in html_out
    assert 'Vertaa muutoksia' in html_out
    assert 'id="pk-doc-diff"' in html_out
    assert re.search(r'<div[^>]*id="pk-doc-diff"[^>]*\bhidden\b', html_out)

    # Disabled when no replaceable suggestions exist
    empty_html = render_html_report('Puhdas.', [], title='Tyhjä')
    assert re.search(r'id="pk-accept-visible"[^>]*\bdisabled\b', empty_html)

    # <mark> uses cursor: pointer for bidirectional navigation
    assert re.search(r'mark\s*\{[^}]*cursor:\s*pointer', html_out)

    # Light/dark + print CSS for diff elements
    assert 'del.wb-del' in html_out
    assert 'ins.wb-ins' in html_out
    print_css = _extract_print_css(html_out)
    assert '.wb-bar' in print_css
    assert 'del.wb-del' in print_css
    assert 'ins.wb-ins' in print_css

    # Strictly zero innerHTML
    assert 'innerHTML' not in _extract_js(html_out)


def test_bidirectional_mark_click_accept_visible_and_diff_js():
    node = shutil.which('node')
    if not node:
        pytest.skip('node puuttuu')

    text = '😀🚀 10kg ja huono <b>x</b> sekä 20kg.'
    suggs = [
        Suggestion('R_LOW', 'style', 'warning', text.index('10kg'), text.index('10kg') + 4, 'alempi', ['10  kg']),
        Suggestion('R_HIGH', 'typo', 'error', text.index('10kg'), text.index('10kg') + 4, 'korkeampi', ['10 kg']),
        Suggestion('R_STYLE', 'style', 'style', text.index('huono'), text.index('huono') + 5, 'tyyli', ['heikko', 'kehno']),
        Suggestion('R_XSS', 'typo', 'warning', text.index('<b>x</b>'), text.index('<b>x</b>') + 8, 'xss', ['<img src=x>']),
        Suggestion('R_INFO', 'style', 'info', text.index('20kg'), text.index('20kg') + 4, 'info', []),
        Suggestion('R_DEL', 'typo', 'warning', text.index('20kg'), text.index('20kg') + 4, 'poisto', ['']),
    ]
    html_out = render_html_report(text, suggs, title='Diff-ja-nav')
    raw_json, _ = _extract_json_payload(html_out)
    js = _extract_js(html_out)

    chk = subprocess.run([node, '--check'], input=js, text=True, capture_output=True)
    assert chk.returncode == 0, f'JS syntax error:\n{chk.stderr}'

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
            toArray: () => Array.from(s),
          }};
        }}

        function makeTextNode(text) {{
          return {{ nodeType: 3, textContent: String(text) }};
        }}

        function makeEl(tag, attrs = {{}}, classes = []) {{
          const listeners = {{}};
          const map = {{ ...attrs }};
          let _classList = makeClassList(classes);
          const el = {{
            nodeType: 1,
            tagName: tag.toUpperCase(),
            attrs: map,
            classList: _classList,
            textContent: '',
            value: attrs.value !== undefined ? attrs.value : '0',
            disabled: false,
            hidden: false,
            focused: false,
            scrollCalls: [],
            style: {{}},
            isContentEditable: false,
            children: [],
            get firstChild() {{ return this.children.length > 0 ? this.children[0] : null; }},
            get className() {{ return _classList.toArray().join(' '); }},
            set className(v) {{ _classList = makeClassList(String(v).split(/\\s+/)); this.classList = _classList; }},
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
            scrollIntoView(opts) {{ this.scrollCalls.push(opts); }},
            appendChild(c) {{ this.children.push(c); return c; }},
            removeChild(c) {{ this.children = this.children.filter((x) => x !== c); return c; }},
            select() {{}},
            closest(sel) {{
              if (sel === '[contenteditable="true"]' && this.isContentEditable) return this;
              return null;
            }},
          }};
          return el;
        }}

        const pkData = makeEl('script', {{ id: 'pk-data', type: 'application/json' }});
        pkData.textContent = RAW_JSON;
        const counter = makeEl('span', {{ id: 'pk-counter' }});
        const status = makeEl('span', {{ id: 'pk-status' }});
        const acceptAllBtn = makeEl('button', {{ id: 'pk-accept-all' }});
        const acceptVisibleBtn = makeEl('button', {{ id: 'pk-accept-visible' }});
        const clearAllBtn = makeEl('button', {{ id: 'pk-clear-all' }});
        const docOriginal = makeEl('div', {{ id: 'pk-doc-original' }}, ['doc']);
        const docFixed = makeEl('div', {{ id: 'pk-doc-fixed' }}, ['doc', 'doc-fixed']);
        docFixed.hidden = true;
        const docDiff = makeEl('div', {{ id: 'pk-doc-diff' }}, ['doc', 'doc-diff']);
        docDiff.hidden = true;

        const viewOrigBtn = makeEl('button', {{ id: 'pk-view-orig', 'data-view': 'original', 'aria-pressed': 'true' }}, ['wb-view-btn', 'active']);
        const viewFixedBtn = makeEl('button', {{ id: 'pk-view-fixed', 'data-view': 'fixed', 'aria-pressed': 'false' }}, ['wb-view-btn']);
        const viewDiffBtn = makeEl('button', {{ id: 'pk-view-diff', 'data-view': 'diff', 'aria-pressed': 'false' }}, ['wb-view-btn']);

        const filterAll = makeEl('button', {{ 'data-sev': 'all', 'aria-pressed': 'true' }}, ['filter-btn', 'active']);
        const filterErr = makeEl('button', {{ 'data-sev': 'error', 'aria-pressed': 'false' }}, ['filter-btn', 'sev-error']);
        const filterWarn = makeEl('button', {{ 'data-sev': 'warning', 'aria-pressed': 'false' }}, ['filter-btn', 'sev-warning']);
        const filterStyle = makeEl('button', {{ 'data-sev': 'style', 'aria-pressed': 'false' }}, ['filter-btn', 'sev-style']);

        const issueEls = [
          makeEl('div', {{ 'data-sev': 'warning', 'data-issue-id': '1' }}, ['issue', 'sev-warning']),
          makeEl('div', {{ 'data-sev': 'error', 'data-issue-id': '2' }}, ['issue', 'sev-error']),
          makeEl('div', {{ 'data-sev': 'style', 'data-issue-id': '3' }}, ['issue', 'sev-style']),
          makeEl('div', {{ 'data-sev': 'warning', 'data-issue-id': '4' }}, ['issue', 'sev-warning']),
          makeEl('div', {{ 'data-sev': 'info', 'data-issue-id': '5' }}, ['issue', 'sev-info']),
          makeEl('div', {{ 'data-sev': 'warning', 'data-issue-id': '6' }}, ['issue', 'sev-warning']),
        ];
        const acceptBtns = [1, 2, 3, 4, 6].map((id) =>
          makeEl('button', {{ 'data-action': 'accept', 'data-issue-id': String(id), 'aria-pressed': 'false' }}, ['wb-btn', 'wb-accept'])
        );
        const ignoreBtns = [1, 2, 3, 4, 5, 6].map((id) =>
          makeEl('button', {{ 'data-action': 'ignore', 'data-issue-id': String(id), 'aria-pressed': 'false' }}, ['wb-btn', 'wb-ignore'])
        );
        const replSelect3 = makeEl('select', {{ 'data-issue-id': '3', value: '0' }}, ['wb-repl-select']);
        const marks = [
          makeEl('mark', {{ id: 'pk-issue-2', 'data-sev': 'error', 'data-idx': '2' }}, ['sev-error']),
          makeEl('mark', {{ id: 'pk-issue-3', 'data-sev': 'style', 'data-idx': '3' }}, ['sev-style']),
          makeEl('mark', {{ id: 'pk-issue-4', 'data-sev': 'warning', 'data-idx': '4' }}, ['sev-warning']),
          makeEl('mark', {{ id: 'pk-issue-6', 'data-sev': 'warning', 'data-idx': '6' }}, ['sev-warning']),
        ];

        const byId = {{
          'pk-data': pkData,
          'pk-counter': counter,
          'pk-status': status,
          'pk-accept-all': acceptAllBtn,
          'pk-accept-visible': acceptVisibleBtn,
          'pk-clear-all': clearAllBtn,
          'pk-doc-original': docOriginal,
          'pk-doc-fixed': docFixed,
          'pk-doc-diff': docDiff,
          'pk-view-orig': viewOrigBtn,
          'pk-view-fixed': viewFixedBtn,
          'pk-view-diff': viewDiffBtn,
          'pk-issue-2': marks[0],
          'pk-issue-3': marks[1],
          'pk-issue-4': marks[2],
          'pk-issue-6': marks[3],
        }};

        const body = makeEl('body');
        global.document = {{
          activeElement: body,
          body,
          getElementById: (id) => byId[id] || null,
          createElement: (tag) => makeEl(tag),
          createTextNode: (t) => makeTextNode(t),
          addEventListener: () => {{}},
          querySelectorAll: (sel) => {{
            if (sel === '.filter-btn') return [filterAll, filterErr, filterWarn, filterStyle];
            if (sel === '.issue') return issueEls;
            if (sel === 'mark[data-sev]') return marks;
            if (sel === '.wb-accept') return acceptBtns;
            if (sel === '.wb-ignore') return ignoreBtns;
            if (sel === '.wb-repl-select') return [replSelect3];
            if (sel === '.wb-view-btn') return [viewOrigBtn, viewFixedBtn, viewDiffBtn];
            return [];
          }},
        }};

        {js}

        // 1. Bidirectional <mark> -> .issue navigation
        marks[1].click(); // data-idx="3"
        assert.strictEqual(issueEls[2].classList.contains('is-focused'), true);
        assert.strictEqual(issueEls[2].focused, true);
        assert.deepStrictEqual(issueEls[2].scrollCalls, [{{ behavior: 'smooth', block: 'center' }}]);

        marks[0].click(); // data-idx="2" moves focus away from issue 3
        assert.strictEqual(issueEls[2].classList.contains('is-focused'), false);
        assert.strictEqual(issueEls[1].classList.contains('is-focused'), true);
        assert.deepStrictEqual(issueEls[1].scrollCalls, [{{ behavior: 'smooth', block: 'center' }}]);

        // Clicking a mark whose issue is hidden does NOT focus it
        filterWarn.click();
        marks[0].click(); // issue 2 is hidden under warning filter
        assert.strictEqual(issueEls[1].classList.contains('is-focused'), false);

        // 2. "Hyväksy näkyvät": accepts only visible warnings (1, 4, 6), not error (2) or style (3)
        assert.strictEqual(acceptVisibleBtn.disabled, false);
        acceptVisibleBtn.click();
        assert.strictEqual(counter.textContent, 'Hyväksytty 3 / 5 · Ohitettu 0');
        assert.strictEqual(acceptBtns[0].getAttribute('aria-pressed'), 'true'); // id=1
        assert.strictEqual(acceptBtns[1].getAttribute('aria-pressed'), 'false'); // id=2 hidden error
        assert.strictEqual(acceptBtns[2].getAttribute('aria-pressed'), 'false'); // id=3 hidden style
        assert.strictEqual(acceptBtns[3].getAttribute('aria-pressed'), 'true'); // id=4
        assert.strictEqual(acceptBtns[4].getAttribute('aria-pressed'), 'true'); // id=6
        assert.strictEqual(acceptVisibleBtn.disabled, true);

        // Relax to all -> id=3 still visible & non-conflicting so button re-enables
        filterAll.click();
        assert.strictEqual(acceptVisibleBtn.disabled, false);
        acceptVisibleBtn.click(); // adds id=3 WITHOUT clearing 1,4,6 and skips conflicting id=2
        assert.strictEqual(counter.textContent, 'Hyväksytty 4 / 5 · Ohitettu 0');
        assert.strictEqual(acceptBtns[0].getAttribute('aria-pressed'), 'true'); // id=1 kept
        assert.strictEqual(acceptBtns[1].disabled, true); // id=2 conflicts with id=1
        assert.strictEqual(acceptBtns[2].getAttribute('aria-pressed'), 'true'); // id=3 added
        assert.strictEqual(acceptVisibleBtn.disabled, true);

        // 3. Inline diff view using strictly text nodes, <del class="wb-del">, <ins class="wb-ins">
        viewDiffBtn.click();
        assert.strictEqual(docOriginal.hidden, true);
        assert.strictEqual(docFixed.hidden, true);
        assert.strictEqual(docDiff.hidden, false);
        assert.strictEqual(viewDiffBtn.classList.contains('active'), true);
        assert.strictEqual(viewDiffBtn.getAttribute('aria-pressed'), 'true');
        assert.strictEqual(viewOrigBtn.getAttribute('aria-pressed'), 'false');
        assert.strictEqual(viewFixedBtn.getAttribute('aria-pressed'), 'false');

        // Change replacement of id=3 while diff is visible -> live update
        replSelect3.value = '1';
        replSelect3.dispatch('change');

        const summary = docDiff.children.map((n) =>
          n.nodeType === 3
            ? {{ t: 'text', v: n.textContent }}
            : {{ t: n.tagName.toLowerCase(), cls: n.className, v: n.textContent }}
        );
        assert.deepStrictEqual(summary, [
          {{ t: 'text', v: '😀🚀 ' }},
          {{ t: 'del', cls: 'wb-del', v: '10kg' }},
          {{ t: 'ins', cls: 'wb-ins', v: '10  kg' }},
          {{ t: 'text', v: ' ja ' }},
          {{ t: 'del', cls: 'wb-del', v: 'huono' }},
          {{ t: 'ins', cls: 'wb-ins', v: 'kehno' }},
          {{ t: 'text', v: ' ' }},
          {{ t: 'del', cls: 'wb-del', v: '<b>x</b>' }},
          {{ t: 'ins', cls: 'wb-ins', v: '<img src=x>' }},
          {{ t: 'text', v: ' sekä ' }},
          {{ t: 'del', cls: 'wb-del', v: '20kg' }},
          {{ t: 'text', v: '.' }},
        ]);

        // Clearing resets diff to plain original text node
        clearAllBtn.click();
        assert.strictEqual(docDiff.children.length, 1);
        assert.strictEqual(docDiff.children[0].nodeType, 3);
        assert.strictEqual(docDiff.children[0].textContent, '😀🚀 10kg ja huono <b>x</b> sekä 20kg.');

        // Ignoring all visible items under a filter disables #pk-accept-visible
        filterStyle.click();
        assert.strictEqual(acceptVisibleBtn.disabled, false);
        ignoreBtns[2].click(); // ignore id=3
        assert.strictEqual(acceptVisibleBtn.disabled, true);

        // Switching back to original and fixed hides diff
        viewFixedBtn.click();
        assert.strictEqual(docDiff.hidden, true);
        assert.strictEqual(docFixed.hidden, false);
        viewOrigBtn.click();
        assert.strictEqual(docDiff.hidden, true);
        assert.strictEqual(docFixed.hidden, true);
        assert.strictEqual(docOriginal.hidden, false);

        console.log('OK');
        """
    )

    run = subprocess.run([node, '-e', harness], text=True, capture_output=True)
    assert run.returncode == 0, f'New UX JS test failed:\nSTDOUT:\n{run.stdout}\nSTDERR:\n{run.stderr}'
    assert run.stdout.strip() == 'OK'


def test_stats_long_sentence_readability_chip():
    def _extract_stats_html(doc_text):
        html_out = render_html_report(doc_text, [], title='Tilastot')
        m = re.search(r'<div class="stats">(.*?)</div>', html_out, re.S)
        assert m is not None, 'Missing <div class="stats"> block'
        return m.group(1)

    # Empty and short documents report 0 (0.0 %) and >22: 0
    for sample in ('', 'Lyhyt virke.'):
        stats_html = _extract_stats_html(sample)
        assert (
            '<span><strong>Pitkät virkkeet (&gt;15):</strong> 0 (0.0 %)'
            ' · <strong>&gt;22:</strong> 0</span>'
        ) in stats_html

    # Exact counts: 5-word, 16-word (>15), and 23-word (>15 and >22) sentences
    sent_5 = ' '.join(['sana'] * 5) + '.'
    sent_16 = ' '.join(['sana'] * 16) + '.'
    sent_23 = ' '.join(['sana'] * 23) + '.'
    stats_html = _extract_stats_html(f'{sent_5} {sent_16} {sent_23}')
    assert (
        '<span><strong>Pitkät virkkeet (&gt;15):</strong> 2 (66.7 %)'
        ' · <strong>&gt;22:</strong> 1</span>'
    ) in stats_html

    # Boundary values: 15 words is not >15; 22 words is >15 but not >22
    sent_15 = ' '.join(['sana'] * 15) + '.'
    sent_22 = ' '.join(['sana'] * 22) + '.'
    boundary_html = _extract_stats_html(f'{sent_15} {sent_22}')
    assert (
        '<span><strong>Pitkät virkkeet (&gt;15):</strong> 1 (50.0 %)'
        ' · <strong>&gt;22:</strong> 0</span>'
    ) in boundary_html


def test_filter_count_and_no_matches_markup_and_css():
    text = 'Ostin 10kg omenaa. Kirjoitin virhe1 ja huono sana.'
    suggs = [
        Suggestion('TYPO_UNIT_SPACE', 'style', 'warning', text.index('10kg'), text.index('10kg') + 4, 'Lisää väli', ['10 kg']),
        Suggestion('SPELL', 'spelling', 'error', text.index('virhe1'), text.index('virhe1') + 6, 'Oikeinkirjoitus', ['virheen']),
        Suggestion('STYLE_NOTE', 'style', 'style', text.index('huono'), text.index('huono') + 5, 'Tyylihuomio', ['heikko']),
    ]
    html_out = render_html_report(text, suggs, title='Suodatinlaskuri')

    # Visible-issue counter with aria-live="polite"
    fc_m = re.search(
        r'<span[^>]*id="pk-filter-count"[^>]*>([^<]*)</span>',
        html_out,
    )
    assert fc_m is not None, 'Missing #pk-filter-count'
    assert 'aria-live="polite"' in fc_m.group(0)
    assert fc_m.group(1) == 'Näytetään 3 / 3 havaintoa'

    # Empty-filter recovery container hidden by default
    nm_m = re.search(
        r'<div[^>]*id="pk-no-matches"[^>]*>(.*?)</div>',
        html_out,
        re.S,
    )
    assert nm_m is not None, 'Missing #pk-no-matches'
    assert re.search(r'\bhidden\b', nm_m.group(0).split('>')[0])
    assert 'Ei osumia nykyisillä suodattimilla.' in nm_m.group(1)
    assert re.search(
        r'<button[^>]*type="button"[^>]*id="pk-reset-filters"[^>]*>Näytä kaikki</button>',
        nm_m.group(1),
    )

    # Empty suggestions show 0 / 0 and keep #pk-no-matches hidden
    empty_html = render_html_report('Puhdas virke.', [], title='Tyhjä')
    empty_fc = re.search(
        r'<span[^>]*id="pk-filter-count"[^>]*>([^<]*)</span>',
        empty_html,
    )
    assert empty_fc is not None
    assert empty_fc.group(1) == 'Näytetään 0 / 0 havaintoa'
    assert 'Ei havaittuja virheitä.' in empty_html
    empty_nm = re.search(r'<div[^>]*id="pk-no-matches"[^>]*>', empty_html)
    assert empty_nm is not None
    assert re.search(r'\bhidden\b', empty_nm.group(0))

    # CSS safeguards: [hidden] overrides display:flex; print hides both elements
    assert '.wb-no-matches[hidden]' in html_out
    print_css = _extract_print_css(html_out)
    assert '.wb-filter-count' in print_css
    assert '.wb-no-matches' in print_css

    # Strictly zero innerHTML and offline
    assert 'innerHTML' not in _extract_js(html_out)


def test_filter_count_and_no_matches_recovery_js():
    node = shutil.which('node')
    if not node:
        pytest.skip('node puuttuu')

    text = 'Ostin 10kg omenaa. Kirjoitin virhe1 ja huono sana.'
    suggs = [
        Suggestion('TYPO_UNIT_SPACE', 'style', 'warning', text.index('10kg'), text.index('10kg') + 4, 'Lisää väli', ['10 kg']),
        Suggestion('SPELL', 'spelling', 'error', text.index('virhe1'), text.index('virhe1') + 6, 'Oikeinkirjoitus', ['virheen']),
        Suggestion('STYLE_NOTE', 'style', 'style', text.index('huono'), text.index('huono') + 5, 'Tyylihuomio', ['heikko']),
    ]
    html_out = render_html_report(text, suggs, title='Palautus-JS')
    raw_json, _ = _extract_json_payload(html_out)
    empty_html = render_html_report('Puhdas virke.', [], title='Tyhjä-JS')
    empty_raw_json, _ = _extract_json_payload(empty_html)
    js = _extract_js(html_out)

    chk = subprocess.run([node, '--check'], input=js, text=True, capture_output=True)
    assert chk.returncode == 0, f'JS syntax error:\n{chk.stderr}'

    import html as _html
    issue_attrs = re.findall(
        r'<div class="issue [^"]*" data-sev="([^"]*)" data-rule="([^"]*)" data-issue-id="(\d+)" data-search="([^"]*)"',
        html_out,
    )
    issue_specs = [
        {
            'sev': _html.unescape(sev),
            'rule': _html.unescape(rule),
            'id': idx,
            'search': _html.unescape(ds),
        }
        for sev, rule, idx, ds in issue_attrs
    ]

    harness = (
        (
            textwrap.dedent(
                """
            const assert = require('assert');
            const RAW_JSON = __RAW_JSON__;
            const EMPTY_RAW_JSON = __EMPTY_RAW_JSON__;
            const ISSUE_SPECS = __ISSUE_SPECS__;
            """
            )
            + _DOM_MOCK_HELPERS
            + textwrap.dedent(
                """
            function runCase(rawJson, specs) {
          const pkData = makeEl('script', { id: 'pk-data', type: 'application/json' });
          pkData.textContent = rawJson;
          const counter = makeEl('span', { id: 'pk-counter' });
          const filterCount = makeEl('span', { id: 'pk-filter-count', 'aria-live': 'polite' });
          const noMatches = makeEl('div', { id: 'pk-no-matches' }, ['wb-no-matches']);
          noMatches.hidden = true;
          const resetBtn = makeEl('button', { id: 'pk-reset-filters', type: 'button' }, ['wb-btn']);
          const acceptVisibleBtn = makeEl('button', { id: 'pk-accept-visible' });
          const filterAll = makeEl('button', { 'data-sev': 'all', 'aria-pressed': 'true' }, ['filter-btn', 'active']);
          const filterErr = makeEl('button', { 'data-sev': 'error', 'aria-pressed': 'false' }, ['filter-btn', 'sev-error']);
          const filterWarn = makeEl('button', { 'data-sev': 'warning', 'aria-pressed': 'false' }, ['filter-btn', 'sev-warning']);
          const ruleSelect = makeEl('select', { id: 'pk-rule-filter', value: 'all' });
          const searchInput = makeEl('input', { id: 'pk-search', type: 'search', value: '' });
          searchInput.value = '';

          const issueEls = specs.map((sp) => {
            const el = makeEl('div', {
              'data-sev': sp.sev,
              'data-rule': sp.rule,
              'data-issue-id': sp.id,
              'data-search': sp.search,
            }, ['issue', 'sev-' + sp.sev]);
            return el;
          });
          const marks = specs.map((sp) =>
            makeEl('mark', {
              id: 'pk-issue-' + sp.id,
              'data-sev': sp.sev,
              'data-rule': sp.rule,
              'data-idx': sp.id,
            }, ['sev-' + sp.sev])
          );
          const byId = {
            'pk-data': pkData,
            'pk-counter': counter,
            'pk-filter-count': filterCount,
            'pk-no-matches': noMatches,
            'pk-reset-filters': resetBtn,
            'pk-accept-visible': acceptVisibleBtn,
            'pk-rule-filter': ruleSelect,
            'pk-search': searchInput,
          };
          marks.forEach((m) => { byId[m.getAttribute('id')] = m; });

          const body = makeEl('body');
          global.document = {
            activeElement: body,
            body,
            getElementById: (id) => byId[id] || null,
            createElement: (tag) => makeEl(tag),
            addEventListener: () => {},
            querySelectorAll: (sel) => {
              if (sel === '.filter-btn') return [filterAll, filterErr, filterWarn];
              if (sel === '.issue') return issueEls;
              if (sel === 'mark[data-sev]') return marks;
              return [];
            },
          };

          __WORKBENCH_JS__

          return {
            filterCount,
            noMatches,
            resetBtn,
            acceptVisibleBtn,
            filterAll,
            filterErr,
            filterWarn,
            ruleSelect,
            searchInput,
            issueEls,
            marks,
          };
        }

        // Case 1: non-empty report
        const ctx = runCase(RAW_JSON, ISSUE_SPECS);
        assert.strictEqual(ctx.filterCount.textContent, 'Näytetään 3 / 3 havaintoa');
        assert.strictEqual(ctx.noMatches.hidden, true);
        assert.strictEqual(ctx.acceptVisibleBtn.disabled, false);

        // Severity filter narrows count
        ctx.filterErr.click();
        assert.strictEqual(ctx.filterCount.textContent, 'Näytetään 1 / 3 havaintoa');
        assert.strictEqual(ctx.noMatches.hidden, true);

        // Incompatible rule + severity -> 0 visible -> recovery shown
        ctx.ruleSelect.value = 'TYPO_UNIT_SPACE';
        ctx.ruleSelect.dispatch('change');
        assert.strictEqual(ctx.filterCount.textContent, 'Näytetään 0 / 3 havaintoa');
        assert.strictEqual(ctx.noMatches.hidden, false);
        assert.strictEqual(ctx.acceptVisibleBtn.disabled, true);

        // Add search term as well
        ctx.searchInput.value = 'olematon';
        ctx.searchInput.dispatch('input');
        assert.strictEqual(ctx.filterCount.textContent, 'Näytetään 0 / 3 havaintoa');
        assert.strictEqual(ctx.noMatches.hidden, false);

        // Clicking Näytä kaikki resets everything
        ctx.resetBtn.click();
        assert.strictEqual(ctx.ruleSelect.value, 'all');
        assert.strictEqual(ctx.searchInput.value, '');
        assert.strictEqual(ctx.filterAll.classList.contains('active'), true);
        assert.strictEqual(ctx.filterAll.getAttribute('aria-pressed'), 'true');
        assert.strictEqual(ctx.filterErr.classList.contains('active'), false);
        assert.strictEqual(ctx.filterErr.getAttribute('aria-pressed'), 'false');
        assert.strictEqual(ctx.filterWarn.classList.contains('active'), false);
        assert.strictEqual(ctx.filterWarn.getAttribute('aria-pressed'), 'false');
        assert.strictEqual(ctx.filterCount.textContent, 'Näytetään 3 / 3 havaintoa');
        assert.strictEqual(ctx.noMatches.hidden, true);
        assert.strictEqual(ctx.issueEls.every((e) => !e.classList.contains('is-hidden')), true);
        assert.strictEqual(ctx.marks.every((m) => !m.classList.contains('is-dim')), true);
        assert.strictEqual(ctx.acceptVisibleBtn.disabled, false);

        // Search-only mismatch also triggers recovery
        ctx.searchInput.value = 'zzz-no-hit';
        ctx.searchInput.dispatch('input');
        assert.strictEqual(ctx.filterCount.textContent, 'Näytetään 0 / 3 havaintoa');
        assert.strictEqual(ctx.noMatches.hidden, false);
        ctx.resetBtn.click();
        assert.strictEqual(ctx.filterCount.textContent, 'Näytetään 3 / 3 havaintoa');
        assert.strictEqual(ctx.noMatches.hidden, true);

        // Case 2: empty report never displays #pk-no-matches
        const emptyCtx = runCase(EMPTY_RAW_JSON, []);
        assert.strictEqual(emptyCtx.filterCount.textContent, 'Näytetään 0 / 0 havaintoa');
        assert.strictEqual(emptyCtx.noMatches.hidden, true);
        emptyCtx.filterErr.click();
        emptyCtx.searchInput.value = 'jotain';
        emptyCtx.searchInput.dispatch('input');
        assert.strictEqual(emptyCtx.filterCount.textContent, 'Näytetään 0 / 0 havaintoa');
        assert.strictEqual(emptyCtx.noMatches.hidden, true);

        console.log('OK');
        """
            )
        )
        .replace('__RAW_JSON__', json.dumps(raw_json))
        .replace('__EMPTY_RAW_JSON__', json.dumps(empty_raw_json))
        .replace('__ISSUE_SPECS__', json.dumps(issue_specs))
        .replace('__WORKBENCH_JS__', js)
    )

    run = subprocess.run([node, '-e', harness], text=True, capture_output=True)
    assert run.returncode == 0, f'Filter recovery JS test failed:\nSTDOUT:\n{run.stdout}\nSTDERR:\n{run.stderr}'
    assert run.stdout.strip() == 'OK'
