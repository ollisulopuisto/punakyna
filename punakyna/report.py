"""Itseensä sisältyvä offline-HTML-raportti ja interaktiivinen muokkaustyöpenkki.

Ei ulkoisia riippuvuuksia, fontteja tai verkko-osoitteita. Kaikki teksti
suojataan html.escape()-funktiolla ja JSON-data merkkiturvallisilla
Unicode-pakosarjoilla (XSS-turvallinen).
"""
from collections import Counter
import html
import json

from .pipeline import _IntervalTracker, _is_valid_span
from .registry import BY_ID
from .stats import text_stats

_SEV_RANK = {'info': 0, 'style': 1, 'warning': 2, 'error': 3}
_SEV_LABEL = {'error': 'Virhe', 'warning': 'Varoitus', 'style': 'Tyyli', 'info': 'Info'}

_CSS = """
:root { --bg: #ffffff; --fg: #1d232a; --muted: #5c6670; --card: #f6f8fa; --border: #d8dee4; --accent: #2563eb; --ok: #15803d; --warn-fg: #b45309; --del-bg: rgba(220, 38, 38, .16); --del-fg: #991b1b; --ins-bg: rgba(21, 128, 61, .16); --ins-fg: #166534; }
@media (prefers-color-scheme: dark) {
  :root { --bg: #12161b; --fg: #e6edf3; --muted: #9aa5b1; --card: #1b222a; --border: #303843; --accent: #60a5fa; --ok: #4ade80; --warn-fg: #fbbf24; --del-bg: rgba(248, 113, 113, .22); --del-fg: #fca5a5; --ins-bg: rgba(74, 222, 128, .20); --ins-fg: #86efac; }
}
body { font: 16px/1.6 system-ui, -apple-system, sans-serif; background: var(--bg); color: var(--fg); max-width: 920px; margin: 2rem auto; padding: 0 1.25rem; }
h1 { font-size: 1.5rem; margin: 0 0 .5rem; }
.stats { display: flex; flex-wrap: wrap; gap: .75rem 1.25rem; background: var(--card); border: 1px solid var(--border); border-radius: 10px; padding: .9rem 1.1rem; margin: 1rem 0 1.1rem; font-size: .92rem; }
.wb-bar { display: flex; flex-wrap: wrap; align-items: center; gap: .5rem .75rem; background: var(--card); border: 1px solid var(--border); border-radius: 10px; padding: .6rem .85rem; margin: 0 0 .9rem; font-size: .88rem; }
.wb-group { display: inline-flex; flex-wrap: wrap; align-items: center; gap: .35rem; }
.wb-btn { font: inherit; font-size: .84rem; padding: .28rem .68rem; border-radius: 6px; border: 1px solid var(--border); background: var(--bg); color: var(--fg); cursor: pointer; }
.wb-btn:hover:not(:disabled) { border-color: var(--accent); }
.wb-btn:disabled { opacity: .48; cursor: not-allowed; }
.wb-btn.active, .wb-view-btn.active { background: var(--accent); border-color: var(--accent); color: #fff; font-weight: 600; }
.wb-accept.active { background: #15803d; border-color: #15803d; color: #fff; }
.wb-ignore.active { background: #4b5563; border-color: #4b5563; color: #fff; }
.wb-counter { margin-left: auto; font-size: .84rem; color: var(--muted); font-variant-numeric: tabular-nums; }
.wb-status { font-size: .82rem; color: var(--ok); }
.doc { white-space: pre-wrap; background: var(--card); border: 1px solid var(--border); border-radius: 10px; padding: 1.1rem 1.25rem; margin-bottom: 1.5rem; }
.doc[hidden] { display: none; }
mark { padding: 0 1px; border-radius: 3px; color: inherit; cursor: pointer; scroll-margin-top: 2rem; transition: opacity .15s ease, background-color .15s ease; }
del.wb-del { background: var(--del-bg); color: var(--del-fg); text-decoration: line-through; padding: 0 2px; border-radius: 3px; }
ins.wb-ins { background: var(--ins-bg); color: var(--ins-fg); text-decoration: underline; text-decoration-thickness: 1.5px; padding: 0 2px; border-radius: 3px; }
mark.sev-error { background: rgba(220, 38, 38, .22); border-bottom: 2px solid #dc2626; }
mark.sev-warning { background: rgba(217, 119, 6, .22); border-bottom: 2px solid #d97706; }
mark.sev-style { background: rgba(37, 99, 235, .18); border-bottom: 2px solid #2563eb; }
mark.sev-info { background: rgba(107, 114, 128, .20); border-bottom: 2px solid #6b7280; }
mark.is-accepted { background: rgba(21, 128, 61, .22); border-bottom-color: #15803d; }
mark.is-ignored { opacity: .45; border-bottom-style: dashed; }
mark.is-dim { background: transparent; border-bottom-color: transparent; }
mark:target { outline: 2px solid var(--accent); outline-offset: 2px; animation: pk-pulse 1.1s ease-out 2; }
@keyframes pk-pulse {
  0%, 100% { box-shadow: 0 0 0 0 rgba(37, 99, 235, 0); }
  50% { box-shadow: 0 0 0 5px rgba(37, 99, 235, .35); }
}
.filters { display: flex; flex-wrap: wrap; align-items: center; gap: .45rem; margin: 0 0 .5rem; }
#pk-rule-filter, #pk-search { font: inherit; font-size: .86rem; padding: .28rem .65rem; border-radius: 999px; border: 1px solid var(--border); background: var(--card); color: var(--fg); }
#pk-search { min-width: 11rem; flex: 1 1 11rem; max-width: 18rem; }
#pk-rule-filter:focus, #pk-search:focus { outline: 2px solid var(--accent); outline-offset: 1px; border-color: var(--accent); }
.wb-shortcuts { font-size: .8rem; color: var(--muted); margin: 0 0 .85rem; }
.wb-filter-count { font-size: .82rem; color: var(--muted); font-variant-numeric: tabular-nums; margin-left: auto; }
.wb-no-matches { display: flex; flex-wrap: wrap; align-items: center; gap: .6rem; background: var(--card); border: 1px dashed var(--border); border-radius: 8px; padding: .9rem 1.1rem; margin: .5rem 0 .85rem; font-size: .9rem; color: var(--muted); }
.wb-no-matches[hidden] { display: none; }
.filter-btn { font: inherit; font-size: .86rem; padding: .28rem .75rem; border-radius: 999px; border: 1px solid var(--border); background: var(--card); color: var(--fg); cursor: pointer; }
.filter-btn:hover { border-color: var(--accent); }
.filter-btn.active { background: var(--accent); border-color: var(--accent); color: #fff; font-weight: 600; }
.filter-btn.sev-error.active { background: #dc2626; border-color: #dc2626; }
.filter-btn.sev-warning.active { background: #d97706; border-color: #d97706; }
.filter-btn.sev-style.active { background: #2563eb; border-color: #2563eb; }
.filter-btn.sev-info.active { background: #6b7280; border-color: #6b7280; }
.issue { border: 1px solid var(--border); border-left: 4px solid #6b7280; border-radius: 8px; padding: .7rem .95rem; margin-bottom: .65rem; background: var(--card); }
.issue.sev-error { border-left-color: #dc2626; }
.issue.sev-warning { border-left-color: #d97706; }
.issue.sev-style { border-left-color: #2563eb; }
.issue.is-accepted { border-left-color: #15803d; background: rgba(21, 128, 61, .08); }
.issue.is-ignored { opacity: .58; }
.issue.is-conflict { border-color: #d97706; }
.issue.is-focused { outline: 2px solid var(--accent); outline-offset: 2px; }
.issue.is-hidden { display: none; }
.wb-controls { display: flex; flex-wrap: wrap; align-items: center; gap: .4rem; margin-top: .45rem; }
.wb-repl-select { font: inherit; font-family: ui-monospace, monospace; font-size: .82rem; padding: .22rem .4rem; border-radius: 6px; border: 1px solid var(--border); background: var(--bg); color: var(--fg); }
.wb-conflict-note { font-size: .78rem; color: var(--warn-fg); }
.wb-conflict-note[hidden] { display: none; }
.meta { font-size: .84rem; color: var(--muted); }
.jump { color: var(--accent); text-decoration: none; }
.jump:hover { text-decoration: underline; }
.repl { font-family: ui-monospace, monospace; background: rgba(16, 185, 129, .15); padding: .1rem .35rem; border-radius: 4px; }
@media print {
  :root { --bg: #ffffff; --fg: #000000; --muted: #444444; --card: #ffffff; --border: #cccccc; --del-bg: #fee2e2; --del-fg: #7f1d1d; --ins-bg: #dcfce7; --ins-fg: #14532d; }
  body { max-width: none; margin: 0; padding: 0; font-size: 11pt; color: #000; background: #fff; }
  .filters, .jump, .wb-bar, .wb-controls, .wb-status, .wb-conflict-note, .wb-shortcuts, .wb-filter-count, .wb-no-matches { display: none !important; }
  .stats, .doc, .issue { background: #fff; break-inside: avoid; }
  .issue.is-hidden { display: block; }
  .issue.is-focused { outline: none; }
  mark, del.wb-del, ins.wb-ins { -webkit-print-color-adjust: exact; print-color-adjust: exact; }
  mark { border-bottom-width: 1.5px; }
  mark.is-dim { background: transparent; border-bottom-color: transparent; }
  a { color: #000; text-decoration: none; }
  @page { margin: 1.5cm; }
}
"""

_WORKBENCH_JS = """
(function () {
  var btns = document.querySelectorAll('.filter-btn');
  var ruleSelect = document.getElementById('pk-rule-filter');
  var searchInput = document.getElementById('pk-search');
  var filterCountEl = document.getElementById('pk-filter-count');
  var noMatchesEl = document.getElementById('pk-no-matches');
  var resetFiltersBtn = document.getElementById('pk-reset-filters');
  var issues = document.querySelectorAll('.issue');
  var marks = document.querySelectorAll('mark[data-sev]');
  var activeSev = 'all';
  var activeRule = ruleSelect ? (ruleSelect.value || 'all') : 'all';
  var focusedIssueId = null;

  var issueById = new Map();
  issues.forEach(function (el) {
    var id = parseInt(el.getAttribute('data-issue-id'), 10);
    if (!isNaN(id)) issueById.set(id, el);
  });
  var markById = new Map();
  marks.forEach(function (m) {
    var match = /^pk-issue-(\\d+)$/.exec(m.getAttribute('id') || '');
    if (match) markById.set(parseInt(match[1], 10), m);
  });

  function setFocused(id, scrollOpts) {
    if (focusedIssueId !== null && issueById.has(focusedIssueId)) {
      issueById.get(focusedIssueId).classList.remove('is-focused');
    }
    focusedIssueId = id;
    if (id !== null && issueById.has(id)) {
      var el = issueById.get(id);
      el.classList.add('is-focused');
      if (typeof el.focus === 'function') el.focus();
      if (typeof el.scrollIntoView === 'function') el.scrollIntoView(scrollOpts || { block: 'nearest' });
    }
  }

  marks.forEach(function (m) {
    m.addEventListener('click', function () {
      var idx = parseInt(m.getAttribute('data-idx'), 10);
      if (isNaN(idx)) return;
      var el = issueById.get(idx);
      if (!el || el.classList.contains('is-hidden')) return;
      setFocused(idx, { behavior: 'smooth', block: 'center' });
    });
  });

  function getSearchText(el) {
    var ds = el.getAttribute('data-search');
    return (ds !== null ? ds : (el.textContent || '')).toLowerCase();
  }

  function applyFilters() {
    var q = searchInput ? (searchInput.value || '').trim().toLowerCase() : '';
    var visibleCount = 0;
    issues.forEach(function (el) {
      var sevOk = activeSev === 'all' || el.getAttribute('data-sev') === activeSev;
      var ruleOk = activeRule === 'all' || el.getAttribute('data-rule') === activeRule;
      var searchOk = !q || getSearchText(el).indexOf(q) !== -1;
      var show = sevOk && ruleOk && searchOk;
      if (show) visibleCount += 1;
      el.classList.toggle('is-hidden', !show);
    });
    marks.forEach(function (m) {
      var mSevOk = activeSev === 'all' || m.getAttribute('data-sev') === activeSev;
      var mRuleOk = activeRule === 'all' || m.getAttribute('data-rule') === activeRule;
      var mIdx = parseInt(m.getAttribute('data-idx'), 10);
      var mIssue = !isNaN(mIdx) ? issueById.get(mIdx) : null;
      var mSearchOk = !q || (mIssue
        ? (getSearchText(mIssue).indexOf(q) !== -1)
        : ((m.textContent || '').toLowerCase().indexOf(q) !== -1));
      m.classList.toggle('is-dim', !(mSevOk && mRuleOk && mSearchOk));
    });
    if (filterCountEl) {
      filterCountEl.textContent = 'Näytetään ' + visibleCount + ' / ' + issues.length + ' havaintoa';
    }
    if (noMatchesEl) {
      noMatchesEl.hidden = !(issues.length > 0 && visibleCount === 0);
    }
    if (focusedIssueId !== null && issueById.has(focusedIssueId) &&
        issueById.get(focusedIssueId).classList.contains('is-hidden')) {
      setFocused(null);
    }
    if (typeof updateAcceptVisibleBtn === 'function') updateAcceptVisibleBtn();
  }

  btns.forEach(function (btn) {
    btn.addEventListener('click', function () {
      activeSev = btn.getAttribute('data-sev') || 'all';
      btns.forEach(function (b) {
        var on = b === btn;
        b.classList.toggle('active', on);
        b.setAttribute('aria-pressed', on ? 'true' : 'false');
      });
      applyFilters();
    });
  });

  if (ruleSelect) {
    ruleSelect.addEventListener('change', function () {
      activeRule = ruleSelect.value || 'all';
      applyFilters();
    });
  }

  if (searchInput) {
    searchInput.addEventListener('input', applyFilters);
    searchInput.addEventListener('search', applyFilters);
    searchInput.addEventListener('keydown', function (evt) {
      if (evt && evt.key === 'Escape') {
        searchInput.value = '';
        applyFilters();
        if (typeof searchInput.blur === 'function') searchInput.blur();
        if (typeof evt.preventDefault === 'function') evt.preventDefault();
      }
    });
  }

  if (resetFiltersBtn) {
    resetFiltersBtn.addEventListener('click', function () {
      activeSev = 'all';
      activeRule = 'all';
      if (ruleSelect) ruleSelect.value = 'all';
      if (searchInput) searchInput.value = '';
      btns.forEach(function (b) {
        var on = b.getAttribute('data-sev') === 'all';
        b.classList.toggle('active', on);
        b.setAttribute('aria-pressed', on ? 'true' : 'false');
      });
      applyFilters();
    });
  }

  var dataEl = document.getElementById('pk-data');
  if (!dataEl) return;
  var data;
  try {
    data = JSON.parse(dataEl.textContent || '{}');
  } catch (e) {
    return;
  }
  var rawText = typeof data.text === 'string' ? data.text : '';
  var codepoints = Array.from(rawText);
  var suggestions = Array.isArray(data.suggestions) ? data.suggestions : [];
  var sevRank = { info: 0, style: 1, warning: 2, error: 3 };
  var byId = new Map();
  var replaceable = [];
  suggestions.forEach(function (item) {
    byId.set(item.id, item);
    if (Array.isArray(item.replacements) && item.replacements.length > 0) {
      replaceable.push(item);
    }
  });
  var sortedReplaceable = replaceable.slice().sort(function (a, b) {
    var ra = Object.prototype.hasOwnProperty.call(sevRank, a.severity) ? sevRank[a.severity] : 0;
    var rb = Object.prototype.hasOwnProperty.call(sevRank, b.severity) ? sevRank[b.severity] : 0;
    return (rb - ra) || (a.start - b.start) || (a.end - b.end) || (a.id - b.id);
  });

  var accepted = new Map();
  var ignored = new Set();
  var selectedRepl = new Map();

  var counterEl = document.getElementById('pk-counter');
  var statusEl = document.getElementById('pk-status');
  var acceptAllBtn = document.getElementById('pk-accept-all');
  var acceptVisibleBtn = document.getElementById('pk-accept-visible');
  var clearAllBtn = document.getElementById('pk-clear-all');
  var copyBtn = document.getElementById('pk-copy-fixed');
  var downloadBtn = document.getElementById('pk-download-txt');
  var docOriginal = document.getElementById('pk-doc-original');
  var docFixed = document.getElementById('pk-doc-fixed');
  var docDiff = document.getElementById('pk-doc-diff');
  var viewBtns = document.querySelectorAll('.wb-view-btn');

  var acceptBtnById = new Map();
  document.querySelectorAll('.wb-accept').forEach(function (btn) {
    var id = parseInt(btn.getAttribute('data-issue-id'), 10);
    if (!isNaN(id)) acceptBtnById.set(id, btn);
  });
  var ignoreBtnById = new Map();
  document.querySelectorAll('.wb-ignore').forEach(function (btn) {
    var id = parseInt(btn.getAttribute('data-issue-id'), 10);
    if (!isNaN(id)) ignoreBtnById.set(id, btn);
  });
  var conflictNoteById = new Map();
  document.querySelectorAll('.wb-conflict-note').forEach(function (el) {
    var id = parseInt(el.getAttribute('data-conflict-for'), 10);
    if (!isNaN(id)) conflictNoteById.set(id, el);
  });

  function overlaps(a, b) {
    return a.start < b.end && b.start < a.end;
  }

  function hasAcceptedConflict(item) {
    var conflict = false;
    accepted.forEach(function (_replIdx, accId) {
      if (conflict || accId === item.id) return;
      var other = byId.get(accId);
      if (other && overlaps(item, other)) conflict = true;
    });
    return conflict;
  }

  function isItemVisible(item) {
    var el = issueById.get(item.id);
    return Boolean(el) && !el.classList.contains('is-hidden');
  }

  function canAcceptVisible() {
    for (var i = 0; i < sortedReplaceable.length; i++) {
      var item = sortedReplaceable[i];
      if (accepted.has(item.id) || ignored.has(item.id)) continue;
      if (!isItemVisible(item)) continue;
      if (!hasAcceptedConflict(item)) return true;
    }
    return false;
  }

  function updateAcceptVisibleBtn() {
    if (acceptVisibleBtn) {
      acceptVisibleBtn.disabled = (replaceable.length === 0 || !canAcceptVisible());
    }
  }

  function getActiveAccepted() {
    if (accepted.size === 0) return [];
    var active = [];
    accepted.forEach(function (replIdx, id) {
      var item = byId.get(id);
      if (!item || !Array.isArray(item.replacements) || item.replacements.length === 0) return;
      var repl = item.replacements[replIdx] !== undefined ? item.replacements[replIdx] : item.replacements[0];
      active.push({ item: item, repl: repl });
    });
    active.sort(function (a, b) {
      return (a.item.start - b.item.start) || (a.item.end - b.item.end) || (a.item.id - b.item.id);
    });
    return active;
  }

  function buildFixedText() {
    var active = getActiveAccepted();
    if (active.length === 0) return rawText;
    var out = [];
    var cur = 0;
    for (var i = 0; i < active.length; i++) {
      var s = active[i].item;
      if (s.start < cur) continue;
      if (s.start > cur) out.push(codepoints.slice(cur, s.start).join(''));
      out.push(active[i].repl);
      cur = s.end;
    }
    if (cur < codepoints.length) out.push(codepoints.slice(cur).join(''));
    return out.join('');
  }

  function renderDiff() {
    if (!docDiff) return;
    while (docDiff.firstChild) docDiff.removeChild(docDiff.firstChild);
    var active = getActiveAccepted();
    if (active.length === 0) {
      docDiff.appendChild(document.createTextNode(rawText));
      return;
    }
    var cur = 0;
    for (var i = 0; i < active.length; i++) {
      var s = active[i].item;
      if (s.start < cur) continue;
      if (s.start > cur) {
        docDiff.appendChild(document.createTextNode(codepoints.slice(cur, s.start).join('')));
      }
      var origFrag = codepoints.slice(s.start, s.end).join('');
      var replText = active[i].repl;
      if (origFrag !== replText) {
        if (origFrag.length > 0) {
          var delEl = document.createElement('del');
          delEl.className = 'wb-del';
          delEl.textContent = origFrag;
          docDiff.appendChild(delEl);
        }
        if (replText.length > 0) {
          var insEl = document.createElement('ins');
          insEl.className = 'wb-ins';
          insEl.textContent = replText;
          docDiff.appendChild(insEl);
        }
      } else {
        docDiff.appendChild(document.createTextNode(origFrag));
      }
      cur = s.end;
    }
    if (cur < codepoints.length) {
      docDiff.appendChild(document.createTextNode(codepoints.slice(cur).join('')));
    }
  }

  function setStatus(msg) {
    if (statusEl) statusEl.textContent = msg;
  }

  function syncUI() {
    if (counterEl) {
      counterEl.textContent = 'Hyväksytty ' + accepted.size + ' / ' + replaceable.length + ' · Ohitettu ' + ignored.size;
    }
    if (acceptAllBtn) acceptAllBtn.disabled = replaceable.length === 0;
    updateAcceptVisibleBtn();
    // Tyhjennä on käytettävissä aina kun nollattavaa on: myös rivit, joilla ei ole
    // kelvollista jaksotusta, voi ohittaa, eikä payload silloin kanna yhtään ehdotusta.
    if (clearAllBtn) clearAllBtn.disabled = (accepted.size === 0 && ignored.size === 0);

    acceptBtnById.forEach(function (btn, id) {
      var item = byId.get(id);
      var isAcc = accepted.has(id);
      var isConf = !isAcc && item ? hasAcceptedConflict(item) : false;
      btn.classList.toggle('active', isAcc);
      btn.setAttribute('aria-pressed', isAcc ? 'true' : 'false');
      btn.disabled = isConf;
      if (isConf) {
        btn.setAttribute('title', 'Päällekkäinen hyväksytyn korjauksen kanssa');
        btn.setAttribute('aria-disabled', 'true');
      } else {
        btn.removeAttribute('title');
        btn.removeAttribute('aria-disabled');
      }
      var el = issueById.get(id);
      if (el) {
        el.classList.toggle('is-accepted', isAcc);
        el.classList.toggle('is-conflict', isConf);
      }
      var note = conflictNoteById.get(id);
      if (note) note.hidden = !isConf;
    });

    ignoreBtnById.forEach(function (btn, id) {
      var isIgn = ignored.has(id);
      btn.classList.toggle('active', isIgn);
      btn.setAttribute('aria-pressed', isIgn ? 'true' : 'false');
      var el = issueById.get(id);
      if (el) el.classList.toggle('is-ignored', isIgn);
    });

    markById.forEach(function (m, id) {
      m.classList.toggle('is-accepted', accepted.has(id));
      m.classList.toggle('is-ignored', ignored.has(id));
    });

    if (docFixed) docFixed.textContent = buildFixedText();
    if (docDiff) renderDiff();
  }

  function toggleAccept(id) {
    var item = byId.get(id);
    if (!item || !Array.isArray(item.replacements) || item.replacements.length === 0) return;
    if (accepted.has(id)) {
      accepted.delete(id);
    } else {
      if (hasAcceptedConflict(item)) return;
      ignored.delete(id);
      accepted.set(id, selectedRepl.has(id) ? selectedRepl.get(id) : 0);
    }
    syncUI();
  }

  function toggleIgnore(id) {
    if (ignored.has(id)) {
      ignored.delete(id);
    } else {
      accepted.delete(id);
      ignored.add(id);
    }
    syncUI();
  }

  acceptBtnById.forEach(function (btn, id) {
    btn.addEventListener('click', function () {
      toggleAccept(id);
    });
  });

  ignoreBtnById.forEach(function (btn, id) {
    btn.addEventListener('click', function () {
      toggleIgnore(id);
    });
  });

  document.querySelectorAll('.wb-repl-select').forEach(function (sel) {
    var id = parseInt(sel.getAttribute('data-issue-id'), 10);
    if (isNaN(id)) return;
    sel.addEventListener('change', function () {
      var rIdx = parseInt(sel.value, 10);
      if (isNaN(rIdx) || rIdx < 0) rIdx = 0;
      selectedRepl.set(id, rIdx);
      if (accepted.has(id)) {
        accepted.set(id, rIdx);
      }
      syncUI();
    });
  });

  if (acceptAllBtn) {
    acceptAllBtn.addEventListener('click', function () {
      accepted.clear();
      sortedReplaceable.forEach(function (item) {
        if (ignored.has(item.id)) return;
        if (hasAcceptedConflict(item)) return;
        accepted.set(item.id, selectedRepl.has(item.id) ? selectedRepl.get(item.id) : 0);
      });
      setStatus('');
      syncUI();
    });
  }

  if (acceptVisibleBtn) {
    acceptVisibleBtn.addEventListener('click', function () {
      sortedReplaceable.forEach(function (item) {
        if (accepted.has(item.id) || ignored.has(item.id)) return;
        if (!isItemVisible(item)) return;
        if (hasAcceptedConflict(item)) return;
        accepted.set(item.id, selectedRepl.has(item.id) ? selectedRepl.get(item.id) : 0);
      });
      setStatus('');
      syncUI();
    });
  }

  if (clearAllBtn) {
    clearAllBtn.addEventListener('click', function () {
      accepted.clear();
      ignored.clear();
      setStatus('');
      syncUI();
    });
  }

  viewBtns.forEach(function (btn) {
    btn.addEventListener('click', function () {
      var view = btn.getAttribute('data-view');
      var showOrig = view === 'original';
      var showFixed = view === 'fixed';
      var showDiff = view === 'diff';
      viewBtns.forEach(function (b) {
        var on = b === btn;
        b.classList.toggle('active', on);
        b.setAttribute('aria-pressed', on ? 'true' : 'false');
      });
      if (docOriginal) docOriginal.hidden = !showOrig;
      if (docFixed) {
        if (showFixed) docFixed.textContent = buildFixedText();
        docFixed.hidden = !showFixed;
      }
      if (docDiff) {
        if (showDiff) renderDiff();
        docDiff.hidden = !showDiff;
      }
    });
  });

  function fallbackCopy(text) {
    var ta = document.createElement('textarea');
    ta.value = text;
    ta.setAttribute('readonly', 'readonly');
    ta.style.position = 'fixed';
    ta.style.top = '-9999px';
    ta.style.opacity = '0';
    document.body.appendChild(ta);
    if (typeof ta.select === 'function') ta.select();
    var ok = false;
    try {
      ok = document.execCommand('copy');
    } catch (e) {
      ok = false;
    }
    document.body.removeChild(ta);
    setStatus(ok ? 'Kopioitu leikepöydälle.' : 'Kopiointi epäonnistui.');
  }

  if (copyBtn) {
    copyBtn.addEventListener('click', function () {
      var fixed = buildFixedText();
      if (typeof navigator !== 'undefined' && navigator.clipboard &&
          typeof navigator.clipboard.writeText === 'function') {
        navigator.clipboard.writeText(fixed).then(function () {
          setStatus('Kopioitu leikepöydälle.');
        }, function () {
          fallbackCopy(fixed);
        });
      } else {
        fallbackCopy(fixed);
      }
    });
  }

  if (downloadBtn) {
    downloadBtn.addEventListener('click', function () {
      var fixed = buildFixedText();
      var blob = new Blob([fixed], { type: 'text/plain;charset=utf-8' });
      var url = URL.createObjectURL(blob);
      var a = document.createElement('a');
      a.href = url;
      a.download = 'korjattu.txt';
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      URL.revokeObjectURL(url);
      setStatus('Tiedosto ladattu.');
    });
  }

  issueById.forEach(function (el, id) {
    el.addEventListener('click', function () {
      if (focusedIssueId !== id) {
        if (focusedIssueId !== null && issueById.has(focusedIssueId)) {
          issueById.get(focusedIssueId).classList.remove('is-focused');
        }
        focusedIssueId = id;
        el.classList.add('is-focused');
      }
    });
  });

  function isEditableTarget(el) {
    if (!el) return false;
    var tag = el.tagName ? el.tagName.toUpperCase() : '';
    if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT') return true;
    // Painikkeella tai linkilla fokusoituna näppäimet kuuluvat kontrollille:
    // j/k/a/i eivät saa kaapata niitä (esim. Enter tai välilyönti).
    if (tag === 'BUTTON' || tag === 'A' || tag === 'SUMMARY') return true;
    if (el.isContentEditable) return true;
    if (typeof el.closest !== 'function') return false;
    if (el.closest('[contenteditable="true"]')) return true;
    if (el.closest('button, a, [role="button"]')) return true;
    return false;
  }

  document.addEventListener('keydown', function (evt) {
    if (!evt || evt.ctrlKey || evt.metaKey || evt.altKey) return;
    if (isEditableTarget(evt.target)) return;
    var key = evt.key;
    if (key === 'j' || key === 'k') {
      var vis = [];
      issues.forEach(function (el) {
        if (!el.classList.contains('is-hidden')) vis.push(el);
      });
      if (vis.length === 0) return;
      var curIdx = -1;
      for (var i = 0; i < vis.length; i++) {
        if (parseInt(vis[i].getAttribute('data-issue-id'), 10) === focusedIssueId) {
          curIdx = i;
          break;
        }
      }
      var nextIdx;
      if (key === 'j') nextIdx = curIdx < 0 ? 0 : (curIdx + 1) % vis.length;
      else nextIdx = curIdx < 0 ? vis.length - 1 : (curIdx - 1 + vis.length) % vis.length;
      var nextId = parseInt(vis[nextIdx].getAttribute('data-issue-id'), 10);
      if (!isNaN(nextId)) {
        setFocused(nextId);
        if (typeof evt.preventDefault === 'function') evt.preventDefault();
      }
    } else if (key === 'a') {
      if (focusedIssueId === null) return;
      toggleAccept(focusedIssueId);
      if (typeof evt.preventDefault === 'function') evt.preventDefault();
    } else if (key === 'i') {
      if (focusedIssueId === null) return;
      toggleIgnore(focusedIssueId);
      if (typeof evt.preventDefault === 'function') evt.preventDefault();
    } else if (key === '/') {
      if (!searchInput) return;
      if (typeof searchInput.focus === 'function') searchInput.focus();
      if (typeof evt.preventDefault === 'function') evt.preventDefault();
    }
  });

  syncUI();
  applyFilters();
})();
"""


def _safe_json_for_script(obj):
    """Sarjoita JSON turvallisesti inline <script type="application/json"> -tagiin."""
    return (
        json.dumps(obj, ensure_ascii=False)
        .replace('<', '\\u003c')
        .replace('>', '\\u003e')
        .replace('&', '\\u0026')
        .replace('\u2028', '\\u2028')
        .replace('\u2029', '\\u2029')
    )


class _EscapeMemo(dict):
    """html.escape() muistilla: säännöt, viestit ja lähteet toistuvat joka havainnossa.

    Elää yhden raportin ajan, joten asiakirjan tekstiä ei jää muistiin.
    """

    def __missing__(self, s):
        res = self[s] = html.escape(s)
        return res


def _render_highlighted_text(text, suggestions, esc=None):
    # Valitse päällekkäisistä tärkein korostus merkkitasolle ja palauta sen indeksit.
    if not suggestions:
        return html.escape(text), set()
    text_len = len(text)
    indexed = [
        (idx, s) for idx, s in enumerate(suggestions, 1)
        if _is_valid_span(s.start, s.end, text_len)
    ]
    if not indexed:
        return html.escape(text), set()
    events = sorted(indexed, key=lambda p: (-_SEV_RANK.get(p[1].severity, 0), p[1].start, p[1].end, p[0]))
    tracker = _IntervalTracker()
    chosen = []
    for idx, s in events:
        if not tracker.add_if_disjoint(s.start, s.end):
            continue
        chosen.append((idx, s))
    chosen.sort(key=lambda p: p[1].start)
    chosen_ids = {idx for idx, _ in chosen}
    if esc is None:
        esc = _EscapeMemo()
    parts = []
    cur = 0
    for idx, s in chosen:
        if s.start > cur:
            parts.append(html.escape(text[cur:s.start]))
        frag = esc[text[s.start:s.end]]
        tip = f'[{esc[s.rule]}] {esc[s.message]}'
        sev = esc[s.severity]
        rule = esc[s.rule]
        parts.append(
            f'<mark id="pk-issue-{idx}" class="sev-{sev}" data-sev="{sev}" '
            f'data-rule="{rule}" data-idx="{idx}" title="{tip}">{frag}</mark>'
        )
        cur = s.end
    parts.append(html.escape(text[cur:]))
    return ''.join(parts), chosen_ids


def render_html_report(text, suggestions, title='Punakynä-tarkistus'):
    """Palauta kokonainen, turvallisesti escapoitu interaktiivinen HTML-dokumentti."""
    st = text_stats(text, suggestions)
    sev = st['counts_by_severity']
    mins, secs = divmod(st['reading_time_sec'], 60)
    read_str = f'{mins} min {secs} s' if mins else f'{secs} s'
    ttr_pct = round(st['type_token_ratio'] * 100.0, 1)
    esc = _EscapeMemo()
    highlighted, chosen_ids = _render_highlighted_text(text, suggestions, esc)
    text_len = len(text)
    payload_suggestions = []
    replaceable_total = 0
    rule_counts = Counter()
    items = []
    for idx, s in enumerate(suggestions, 1):
        spec = BY_ID.get(s.rule)
        rule_counts[s.rule] += 1
        valid_span = _is_valid_span(s.start, s.end, text_len)
        repls = list(s.replacements) if s.replacements else []
        if valid_span:
            payload_suggestions.append({
                'id': idx,
                'rule': s.rule,
                'severity': s.severity,
                'start': s.start,
                'end': s.end,
                'replacements': repls,
            })
            if repls:
                replaceable_total += 1
        raw_frag = text[s.start:s.end] if valid_span else ''
        frag = esc[raw_frag]
        search_text = html.escape(' '.join([s.rule, raw_frag, s.message, *repls]).lower())
        msg = esc[s.message]
        rule_id = esc[s.rule]
        esc_sev = esc[s.severity]
        label = esc[_SEV_LABEL.get(s.severity, s.severity)]
        repl_html = ''
        if repls:
            chips = ', '.join(f'<span class="repl">{esc[r]}</span>' for r in repls)
            repl_html = f'<div class="meta">Ehdotus: {chips}</div>'
        jump_html = ''
        if idx in chosen_ids:
            jump_html = f' · <a class="jump" href="#pk-issue-{idx}">Näytä tekstissä</a>'
        src_html = ''
        if spec and spec.sources:
            src_url = esc[spec.sources[0]]
            src_html = f' · <a href="{src_url}" rel="noopener noreferrer">Lähde</a>'
        ctrl_parts = []
        if valid_span and repls:
            if len(repls) > 1:
                opts = ''.join(
                    f'<option value="{r_idx}">{esc[r]}</option>'
                    for r_idx, r in enumerate(repls)
                )
                ctrl_parts.append(
                    f'<select class="wb-repl-select" data-issue-id="{idx}" '
                    f'aria-label="Valitse korvausehdotus">{opts}</select>'
                )
            ctrl_parts.append(
                f'<button type="button" class="wb-btn wb-accept" data-action="accept" '
                f'data-issue-id="{idx}" aria-pressed="false">Hyväksy</button>'
            )
        ctrl_parts.append(
            f'<button type="button" class="wb-btn wb-ignore" data-action="ignore" '
            f'data-issue-id="{idx}" aria-pressed="false">Ohita</button>'
        )
        if valid_span and repls:
            ctrl_parts.append(
                f'<span class="wb-conflict-note" data-conflict-for="{idx}" hidden>'
                'Päällekkäinen hyväksytyn kanssa</span>'
            )
        controls_html = f'<div class="wb-controls">{" ".join(ctrl_parts)}</div>'
        items.append(
            f'<div class="issue sev-{esc_sev}" data-sev="{esc_sev}" data-rule="{rule_id}" '
            f'data-issue-id="{idx}" data-search="{search_text}" tabindex="-1">'
            f'<div><strong>{label}</strong> · <code>{rule_id}</code> · "{frag}"</div>'
            f'<div>{msg}</div>{repl_html}'
            f'<div class="meta">Merkit {s.start}–{s.end}{jump_html}{src_html}</div>'
            f'{controls_html}'
            f'</div>'
        )
    issues_html = '\n'.join(items) if items else '<p class="meta">Ei havaittuja virheitä.</p>'
    rule_opts = ['<option value="all">Kaikki säännöt</option>']
    for r_id, r_cnt in sorted(rule_counts.items(), key=lambda p: (-p[1], p[0])):
        esc_r = esc[r_id]
        rule_opts.append(f'<option value="{esc_r}">{esc_r} ({r_cnt})</option>')
    filters_html = (
        '<div class="filters" role="group" aria-label="Suodata vakavuuden mukaan">\n'
        f'  <button type="button" class="filter-btn active" data-sev="all" aria-pressed="true">Kaikki ({st["total_suggestions"]})</button>\n'
        f'  <button type="button" class="filter-btn sev-error" data-sev="error" aria-pressed="false">Virhe ({sev["error"]})</button>\n'
        f'  <button type="button" class="filter-btn sev-warning" data-sev="warning" aria-pressed="false">Varoitus ({sev["warning"]})</button>\n'
        f'  <button type="button" class="filter-btn sev-style" data-sev="style" aria-pressed="false">Tyyli ({sev["style"]})</button>\n'
        f'  <button type="button" class="filter-btn sev-info" data-sev="info" aria-pressed="false">Info ({sev["info"]})</button>\n'
        f'  <select id="pk-rule-filter" aria-label="Suodata säännön mukaan">{"".join(rule_opts)}</select>\n'
        '  <input type="search" id="pk-search" placeholder="Hae havainnoista..." aria-label="Hae havainnoista">\n'
        f'  <span class="wb-filter-count" id="pk-filter-count" aria-live="polite">Näytetään {len(suggestions)} / {len(suggestions)} havaintoa</span>\n'
        '</div>\n'
        '<div class="wb-shortcuts">Näppäimet: j/k seuraava/edellinen · a hyväksy · i ohita · / haku</div>\n'
        '<div class="wb-no-matches" id="pk-no-matches" role="status" aria-live="polite" hidden>'
        '<span>Ei osumia nykyisillä suodattimilla.</span> '
        '<button type="button" class="wb-btn" id="pk-reset-filters">Näytä kaikki</button>'
        '</div>'
    )
    accept_all_disabled = ' disabled' if replaceable_total == 0 else ''
    workbench_bar = (
        '<div class="wb-bar" role="toolbar" aria-label="Muokkaustyökalut">\n'
        '  <div class="wb-group" role="group" aria-label="Näkymä">\n'
        '    <button type="button" class="wb-btn wb-view-btn active" id="pk-view-orig" data-view="original" aria-pressed="true">Alkuperäinen</button>\n'
        '    <button type="button" class="wb-btn wb-view-btn" id="pk-view-fixed" data-view="fixed" aria-pressed="false">Korjattu teksti</button>\n'
        '    <button type="button" class="wb-btn wb-view-btn" id="pk-view-diff" data-view="diff" aria-pressed="false">Vertaa muutoksia</button>\n'
        '  </div>\n'
        '  <div class="wb-group">\n'
        f'    <button type="button" class="wb-btn" id="pk-accept-all"{accept_all_disabled}>Hyväksy kaikki</button>\n'
        f'    <button type="button" class="wb-btn" id="pk-accept-visible"{accept_all_disabled}>Hyväksy näkyvät</button>\n'
        '    <button type="button" class="wb-btn" id="pk-clear-all" disabled>Tyhjennä</button>\n'
        '  </div>\n'
        '  <div class="wb-group">\n'
        '    <button type="button" class="wb-btn" id="pk-copy-fixed">Kopioi korjattu teksti</button>\n'
        '    <button type="button" class="wb-btn" id="pk-download-txt">Lataa .txt</button>\n'
        '  </div>\n'
        f'  <span class="wb-counter" id="pk-counter" aria-live="polite">Hyväksytty 0 / {replaceable_total} · Ohitettu 0</span>\n'
        '  <span class="wb-status" id="pk-status" aria-live="polite"></span>\n'
        '</div>'
    )
    payload_json = _safe_json_for_script({'text': text, 'suggestions': payload_suggestions})
    esc_title = html.escape(title)
    esc_plain = html.escape(text)
    return f"""<!doctype html>
<html lang="fi">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc_title}</title>
<style>{_CSS}</style>
</head>
<body>
<h1>{esc_title}</h1>
<div class="stats">
  <span><strong>Sanat:</strong> {st['words']}</span>
  <span><strong>Virkkeet:</strong> {st['sentences']}</span>
  <span><strong>Keskim.:</strong> {st['avg_words_per_sentence']} sanaa/virke</span>
  <span><strong>Pitkät virkkeet (&gt;15):</strong> {st['long_sentences_gt15']} ({st['long_sentence_pct_gt15']} %) · <strong>&gt;22:</strong> {st['long_sentences_gt22']}</span>
  <span><strong>Sanasto:</strong> {st['unique_words']} uniikkia ({ttr_pct} %)</span>
  <span><strong>Pitkät (&gt;12):</strong> {st['long_word_pct_gt12']} %</span>
  <span><strong>LIX:</strong> {st['lix']}</span>
  <span><strong>Lukuaika:</strong> ~{read_str}</span>
  <span><strong>Havainnot:</strong> {st['total_suggestions']} ({sev['error']} virhe, {sev['warning']} varoitus, {sev['style']} tyyli, {sev['info']} info)</span>
</div>
{workbench_bar}
<div class="doc" id="pk-doc-original">{highlighted}</div>
<div class="doc doc-fixed" id="pk-doc-fixed" hidden>{esc_plain}</div>
<div class="doc doc-diff" id="pk-doc-diff" hidden>{esc_plain}</div>
<h2>Havainnot ({len(suggestions)})</h2>
{filters_html}
{issues_html}
<script type="application/json" id="pk-data">{payload_json}</script>
<script type="text/javascript">{_WORKBENCH_JS}</script>
</body>
</html>
"""
