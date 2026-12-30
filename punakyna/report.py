"""Itseensä sisältyvä offline-HTML-raportti Punakynän tarkistustuloksista.

Ei ulkoisia riippuvuuksia, fontteja tai verkko-osoitteita. Kaikki teksti
suojataan html.escape()-funktiolla (XSS-turvallinen).
"""
import html

from .pipeline import _IntervalTracker, _is_valid_span
from .registry import BY_ID
from .stats import text_stats

_SEV_RANK = {'info': 0, 'style': 1, 'warning': 2, 'error': 3}
_SEV_LABEL = {'error': 'Virhe', 'warning': 'Varoitus', 'style': 'Tyyli', 'info': 'Info'}

_CSS = """
:root { --bg: #ffffff; --fg: #1d232a; --muted: #5c6670; --card: #f6f8fa; --border: #d8dee4; --accent: #2563eb; }
@media (prefers-color-scheme: dark) {
  :root { --bg: #12161b; --fg: #e6edf3; --muted: #9aa5b1; --card: #1b222a; --border: #303843; --accent: #60a5fa; }
}
body { font: 16px/1.6 system-ui, -apple-system, sans-serif; background: var(--bg); color: var(--fg); max-width: 920px; margin: 2rem auto; padding: 0 1.25rem; }
h1 { font-size: 1.5rem; margin: 0 0 .5rem; }
.stats { display: flex; flex-wrap: wrap; gap: .75rem 1.25rem; background: var(--card); border: 1px solid var(--border); border-radius: 10px; padding: .9rem 1.1rem; margin: 1rem 0 1.5rem; font-size: .92rem; }
.doc { white-space: pre-wrap; background: var(--card); border: 1px solid var(--border); border-radius: 10px; padding: 1.1rem 1.25rem; margin-bottom: 1.5rem; }
mark { padding: 0 1px; border-radius: 3px; color: inherit; cursor: help; scroll-margin-top: 2rem; transition: opacity .15s ease, background-color .15s ease; }
mark.sev-error { background: rgba(220, 38, 38, .22); border-bottom: 2px solid #dc2626; }
mark.sev-warning { background: rgba(217, 119, 6, .22); border-bottom: 2px solid #d97706; }
mark.sev-style { background: rgba(37, 99, 235, .18); border-bottom: 2px solid #2563eb; }
mark.sev-info { background: rgba(107, 114, 128, .20); border-bottom: 2px solid #6b7280; }
mark.is-dim { background: transparent; border-bottom-color: transparent; }
mark:target { outline: 2px solid var(--accent); outline-offset: 2px; animation: pk-pulse 1.1s ease-out 2; }
@keyframes pk-pulse {
  0%, 100% { box-shadow: 0 0 0 0 rgba(37, 99, 235, 0); }
  50% { box-shadow: 0 0 0 5px rgba(37, 99, 235, .35); }
}
.filters { display: flex; flex-wrap: wrap; gap: .45rem; margin: 0 0 1rem; }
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
.issue.is-hidden { display: none; }
.meta { font-size: .84rem; color: var(--muted); }
.jump { color: var(--accent); text-decoration: none; }
.jump:hover { text-decoration: underline; }
.repl { font-family: ui-monospace, monospace; background: rgba(16, 185, 129, .15); padding: .1rem .35rem; border-radius: 4px; }
@media print {
  :root { --bg: #ffffff; --fg: #000000; --muted: #444444; --card: #ffffff; --border: #cccccc; }
  body { max-width: none; margin: 0; padding: 0; font-size: 11pt; color: #000; background: #fff; }
  .filters, .jump { display: none !important; }
  .stats, .doc, .issue { background: #fff; break-inside: avoid; }
  .issue.is-hidden { display: block; }
  mark { -webkit-print-color-adjust: exact; print-color-adjust: exact; border-bottom-width: 1.5px; }
  mark.is-dim { background: transparent; border-bottom-color: transparent; }
  a { color: #000; text-decoration: none; }
  @page { margin: 1.5cm; }
}
"""

_FILTER_JS = """
(function () {
  var btns = document.querySelectorAll('.filter-btn');
  var issues = document.querySelectorAll('.issue');
  var marks = document.querySelectorAll('mark[data-sev]');
  btns.forEach(function (btn) {
    btn.addEventListener('click', function () {
      var sev = btn.getAttribute('data-sev');
      btns.forEach(function (b) {
        var on = b === btn;
        b.classList.toggle('active', on);
        b.setAttribute('aria-pressed', on ? 'true' : 'false');
      });
      issues.forEach(function (el) {
        el.classList.toggle('is-hidden', sev !== 'all' && el.getAttribute('data-sev') !== sev);
      });
      marks.forEach(function (m) {
        m.classList.toggle('is-dim', sev !== 'all' && m.getAttribute('data-sev') !== sev);
      });
    });
  });
})();
"""


def _render_highlighted_text(text, suggestions):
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
    parts = []
    cur = 0
    for idx, s in chosen:
        if s.start > cur:
            parts.append(html.escape(text[cur:s.start]))
        frag = html.escape(text[s.start:s.end])
        tip = html.escape(f'[{s.rule}] {s.message}')
        sev = html.escape(s.severity)
        parts.append(f'<mark id="pk-issue-{idx}" class="sev-{sev}" data-sev="{sev}" title="{tip}">{frag}</mark>')
        cur = s.end
    parts.append(html.escape(text[cur:]))
    return ''.join(parts), chosen_ids


def render_html_report(text, suggestions, title='Punakynä-tarkistus'):
    """Palauta kokonainen, turvallisesti escapoitu HTML-dokumentti."""
    st = text_stats(text, suggestions)
    sev = st['counts_by_severity']
    mins, secs = divmod(st['reading_time_sec'], 60)
    read_str = f'{mins} min {secs} s' if mins else f'{secs} s'
    ttr_pct = round(st['type_token_ratio'] * 100.0, 1)
    highlighted, chosen_ids = _render_highlighted_text(text, suggestions)
    text_len = len(text)
    items = []
    for idx, s in enumerate(suggestions, 1):
        spec = BY_ID.get(s.rule)
        frag = html.escape(text[s.start:s.end]) if _is_valid_span(s.start, s.end, text_len) else ''
        msg = html.escape(s.message)
        rule_id = html.escape(s.rule)
        esc_sev = html.escape(s.severity)
        label = html.escape(_SEV_LABEL.get(s.severity, s.severity))
        repl_html = ''
        if s.replacements:
            chips = ', '.join(f'<span class="repl">{html.escape(r)}</span>' for r in s.replacements)
            repl_html = f'<div class="meta">Ehdotus: {chips}</div>'
        jump_html = ''
        if idx in chosen_ids:
            jump_html = f' · <a class="jump" href="#pk-issue-{idx}">Näytä tekstissä</a>'
        src_html = ''
        if spec and spec.sources:
            src_url = html.escape(spec.sources[0])
            src_html = f' · <a href="{src_url}" rel="noopener noreferrer">Lähde</a>'
        items.append(
            f'<div class="issue sev-{esc_sev}" data-sev="{esc_sev}">'
            f'<div><strong>{label}</strong> · <code>{rule_id}</code> · "{frag}"</div>'
            f'<div>{msg}</div>{repl_html}'
            f'<div class="meta">Merkit {s.start}–{s.end}{jump_html}{src_html}</div>'
            f'</div>'
        )
    issues_html = '\n'.join(items) if items else '<p class="meta">Ei havaittuja virheitä.</p>'
    filters_html = (
        '<div class="filters" role="group" aria-label="Suodata vakavuuden mukaan">\n'
        f'  <button type="button" class="filter-btn active" data-sev="all" aria-pressed="true">Kaikki ({st["total_suggestions"]})</button>\n'
        f'  <button type="button" class="filter-btn sev-error" data-sev="error" aria-pressed="false">Virhe ({sev["error"]})</button>\n'
        f'  <button type="button" class="filter-btn sev-warning" data-sev="warning" aria-pressed="false">Varoitus ({sev["warning"]})</button>\n'
        f'  <button type="button" class="filter-btn sev-style" data-sev="style" aria-pressed="false">Tyyli ({sev["style"]})</button>\n'
        f'  <button type="button" class="filter-btn sev-info" data-sev="info" aria-pressed="false">Info ({sev["info"]})</button>\n'
        '</div>'
    )
    esc_title = html.escape(title)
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
  <span><strong>Sanasto:</strong> {st['unique_words']} uniikkia ({ttr_pct} %)</span>
  <span><strong>Pitkät (&gt;12):</strong> {st['long_word_pct_gt12']} %</span>
  <span><strong>LIX:</strong> {st['lix']}</span>
  <span><strong>Lukuaika:</strong> ~{read_str}</span>
  <span><strong>Havainnot:</strong> {st['total_suggestions']} ({sev['error']} virhe, {sev['warning']} varoitus, {sev['style']} tyyli, {sev['info']} info)</span>
</div>
<div class="doc">{highlighted}</div>
<h2>Havainnot ({len(suggestions)})</h2>
{filters_html}
{issues_html}
<script type="text/javascript">{_FILTER_JS}</script>
</body>
</html>
"""
