// Punakynä-tausta: välittää tekstin native-isännälle. Tekstiä ei lähetetä
// verkkoon - ainoa ulosmenevä kanava on selaimen hallitsema native messaging.
const HOST = 'fi.punakyna.host';

function renderSummary(resp) {
  console.log('Punakynä-löydökset:', resp);
  const old = document.getElementById('punakyna-summary');
  if (old) old.remove();

  const panel = document.createElement('div');
  panel.id = 'punakyna-summary';
  panel.setAttribute('role', 'status');
  panel.setAttribute('aria-live', 'polite');
  Object.assign(panel.style, {
    position: 'fixed',
    top: '12px',
    right: '12px',
    zIndex: '2147483647',
    maxWidth: '360px',
    maxHeight: '60vh',
    overflowY: 'auto',
    padding: '12px 14px',
    borderRadius: '8px',
    border: '1px solid #cbd5e1',
    background: '#ffffff',
    color: '#0f172a',
    fontFamily: 'system-ui, -apple-system, sans-serif',
    fontSize: '13px',
    lineHeight: '1.4',
    boxShadow: '0 8px 24px rgba(15, 23, 42, 0.16)',
  });

  const header = document.createElement('div');
  Object.assign(header.style, {
    display: 'flex',
    justifyContent: 'space-between',
    alignItems: 'center',
    marginBottom: '8px',
    fontWeight: '600',
  });
  const title = document.createElement('span');
  title.textContent = 'Punakynä';
  const close = document.createElement('button');
  close.type = 'button';
  close.textContent = '×';
  close.setAttribute('aria-label', 'Sulje');
  Object.assign(close.style, {
    border: 'none',
    background: 'transparent',
    color: '#475569',
    fontSize: '18px',
    lineHeight: '1',
    cursor: 'pointer',
    padding: '0 2px',
  });
  close.addEventListener('click', () => panel.remove());
  header.appendChild(title);
  header.appendChild(close);
  panel.appendChild(header);

  if (!resp || typeof resp !== 'object') {
    const empty = document.createElement('div');
    empty.textContent = 'Ei vastausta isännältä.';
    panel.appendChild(empty);
    document.body.appendChild(panel);
    return;
  }

  if (resp.error) {
    const err = document.createElement('div');
    err.textContent = `Virhe: ${String(resp.error)}`;
    err.style.color = '#b91c1c';
    panel.appendChild(err);
    document.body.appendChild(panel);
    return;
  }

  const badgeColors = {
    error: '#dc2626',
    warning: '#d97706',
    style: '#2563eb',
    info: '#64748b',
  };

  if (resp.stats && typeof resp.stats === 'object') {
    const s = resp.stats;
    const statsEl = document.createElement('div');
    let statsText =
      `Sanat: ${s.words ?? 0} · Virkkeet: ${s.sentences ?? 0} · ` +
      `LIX: ${s.lix ?? 0} · Lukuaika: ~${s.reading_time_sec ?? 0} s`;
    const longSents = Number(s.long_sentences_gt15);
    if (longSents > 0) {
      statsText += ` · Pitkät (>15): ${s.long_sentences_gt15}`;
    }
    statsEl.textContent = statsText;
    Object.assign(statsEl.style, {
      marginBottom: '8px',
      paddingBottom: '6px',
      borderBottom: '1px solid #e2e8f0',
      color: '#334155',
      fontSize: '12px',
    });
    panel.appendChild(statsEl);
  }

  const suggs = Array.isArray(resp.suggestions) ? resp.suggestions : [];
  if (suggs.length === 0) {
    const ok = document.createElement('div');
    ok.textContent = 'Ei huomautuksia.';
    ok.style.color = '#15803d';
    panel.appendChild(ok);
  } else {
    const list = document.createElement('ul');
    Object.assign(list.style, {
      listStyle: 'none',
      margin: '0',
      padding: '0',
      display: 'grid',
      gap: '6px',
    });
    for (const sg of suggs.slice(0, 10)) {
      const li = document.createElement('li');
      const meta = document.createElement('div');
      Object.assign(meta.style, {
        display: 'flex',
        gap: '6px',
        alignItems: 'center',
        marginBottom: '2px',
      });
      const sev = typeof sg.severity === 'string' ? sg.severity : 'info';
      const badge = document.createElement('span');
      badge.textContent = sev;
      Object.assign(badge.style, {
        display: 'inline-block',
        padding: '1px 5px',
        borderRadius: '4px',
        background: badgeColors[sev] || badgeColors.info,
        color: '#ffffff',
        fontSize: '10px',
        fontWeight: '600',
        textTransform: 'uppercase',
      });
      const rule = document.createElement('code');
      rule.textContent = typeof sg.rule === 'string' ? sg.rule : '';
      rule.style.fontSize = '11px';
      rule.style.color = '#475569';
      meta.appendChild(badge);
      meta.appendChild(rule);

      const msg = document.createElement('div');
      msg.textContent = typeof sg.message === 'string' ? sg.message : '';
      li.appendChild(meta);
      li.appendChild(msg);

      const reps = Array.isArray(sg.replacements)
        ? sg.replacements.filter((r) => typeof r === 'string' && r.trim().length > 0).slice(0, 3)
        : [];
      if (reps.length > 0) {
        const repRow = document.createElement('div');
        Object.assign(repRow.style, {
          display: 'flex',
          flexWrap: 'wrap',
          alignItems: 'center',
          gap: '4px',
          marginTop: '2px',
          fontSize: '12px',
          color: '#475569',
        });
        const arrow = document.createElement('span');
        arrow.textContent = '→ ';
        repRow.appendChild(arrow);
        for (const rep of reps) {
          const chip = document.createElement('span');
          chip.textContent = rep;
          Object.assign(chip.style, {
            padding: '1px 5px',
            borderRadius: '4px',
            border: '1px solid #bbf7d0',
            background: '#f0fdf4',
            color: '#15803d',
            fontFamily: 'ui-monospace, SFMono-Regular, Menlo, monospace',
            fontSize: '11px',
          });
          repRow.appendChild(chip);
        }
        li.appendChild(repRow);
      }

      list.appendChild(li);
    }
    panel.appendChild(list);
    if (suggs.length > 10) {
      const more = document.createElement('div');
      more.textContent = `…ja ${suggs.length - 10} muuta löydöstä.`;
      more.style.marginTop = '6px';
      more.style.color = '#64748b';
      more.style.fontSize = '12px';
      panel.appendChild(more);
    }
  }

  document.body.appendChild(panel);
}

chrome.action.onClicked.addListener(async (tab) => {
  const [{result}] = await chrome.scripting.executeScript({
    target: {tabId: tab.id},
    func: () => (window.getSelection() || '').toString(),
  });
  if (!result || !result.trim()) return;
  try {
    const resp = await chrome.runtime.sendNativeMessage(HOST, {
      text: result,
      include_stats: true,
    });
    await chrome.scripting.executeScript({
      target: {tabId: tab.id},
      func: renderSummary,
      args: [resp],
    });
  } catch (e) {
    console.error('Punakynä-isäntä ei vastaa (rekisteröitykö manifesti?):', e);
  }
});
