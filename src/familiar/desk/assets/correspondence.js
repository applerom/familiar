/* PURPOSE: Open one letter where the eye is, give it an address, filter by sender and line, copy and record human actions. */
(() => {
  async function start() {
    if (window.familiarDeskUser?.role === 'reader') return;
    const config = await (await fetch('/desk/words.json')).json();
    const w = (config.languages?.[document.documentElement.lang] || config).correspondence;
    const rows = new Map();
    document.querySelectorAll('[data-letter]').forEach(row => {
      const id = row.dataset.letter;
      if (!rows.has(id)) rows.set(id, []);
      rows.get(id).push(row);
    });
    const pane = document.querySelector('.mail-pane'), wide = matchMedia('(min-width:960px)');
    let selected;
    const place = () => { if (selected) (wide.matches ? pane : selected.row.parentElement).append(selected.detail); };
    const address = id => { history.replaceState(null, '', id ? '#document-' + id : location.pathname + location.search); };
    const close = () => {
      if (!selected) return;
      selected.detail.hidden = true; selected.home.append(selected.detail);
      selected.row.setAttribute('aria-expanded', 'false'); selected = null; address('');
    };
    const counts = () => {
      for (const group of document.querySelectorAll('.mail-place, .mail-section, .mail-folded')) {
        const shown = group.querySelectorAll('.mail-item:not([hidden])').length;
        group.hidden = !shown && !group.classList.contains('mail-folded');
        const count = group.querySelector(':scope > h3 .mail-count, :scope > summary .mail-count');
        if (count) count.textContent = shown;
      }
    };
    const filters = [...document.querySelectorAll('[data-filter]')], filterKey = 'familiar-correspondence-filter:' + config.family_id;
    const filter = () => {
      const chosen = Object.fromEntries(filters.map(select => [select.dataset.filter, select.value]));
      for (const item of document.querySelectorAll('.mail-item'))
        item.hidden = Object.entries(chosen).some(([key, value]) => value && item.dataset[key] !== value);
      counts();
      try { localStorage.setItem(filterKey, JSON.stringify(chosen)); } catch { /* the choice lives for this visit */ }
    };
    try {
      const saved = JSON.parse(localStorage.getItem(filterKey)) || {};
      for (const select of filters) if ([...select.options].some(o => o.value === saved[select.dataset.filter])) select.value = saved[select.dataset.filter];
    } catch { /* no saved choice */ }
    for (const select of filters) select.onchange = filter;
    // The keeper works one place at a sitting: the places left open last time open again.
    const sections = [...document.querySelectorAll('.mail-section')], openKey = 'familiar-correspondence-open:' + config.family_id;
    try {
      const open = JSON.parse(localStorage.getItem(openKey));
      if (Array.isArray(open)) for (const section of sections) section.open = open.includes(section.dataset.place);
    } catch { /* first visit: the most urgent place is open */ }
    for (const section of sections) section.addEventListener('toggle', () => {
      try { localStorage.setItem(openKey, JSON.stringify(sections.filter(s => s.open).map(s => s.dataset.place))); } catch { /* this visit only */ }
    });
    const openAddressed = () => {
      const id = decodeURIComponent(location.hash.replace(/^#(document-)?/, ''));
      const row = rows.get(id)?.[0];
      if (!row) return;
      const item = row.closest('.mail-item');
      if (item.hidden) { for (const select of filters) select.value = ''; filter(); }
      for (let up = row.closest('details'); up; up = up.parentElement.closest('details')) up.open = true;
      if (selected?.row !== row) row.click();
      row.focus({preventScroll: true});
      row.scrollIntoView({block: wide.matches ? 'center' : 'start'});
    };
    wide.addEventListener('change', place);
    const family = config.family_id + ':' + (window.familiarDeskUser?.sub || 'local');
    for (const [subject, triggers] of rows) {
      const card = document.getElementById('document-' + subject), detail = document.getElementById('letter-' + subject);
      const status = detail.querySelector('[role=status]');
      const label = triggers[0].querySelector('strong').textContent;
      const draftKey = 'familiar-correspondence:' + family + ':' + subject;
      let draft = {};
      try { draft = JSON.parse(localStorage.getItem(draftKey)) || {}; } catch { /* keep the live draft */ }
      const save = () => { try { localStorage.setItem(draftKey, JSON.stringify(draft)); } catch { /* keep the live draft */ } };
      for (const row of triggers) row.onclick = () => {
        const wasSelected = selected?.row === row; close();
        if (!wasSelected) { selected = {home: card, row, detail}; detail.hidden = false; row.setAttribute('aria-expanded', 'true'); place(); pane.scrollTop = 0; address(subject); }
      };
      const setState = (state, icon) => {
        card.dataset.state = state;
        for (const row of triggers) {
          row.querySelector('.mail-state').dataset.status = state;
          row.querySelector('[data-state-label]').textContent = w['state_' + state];
          row.querySelector('[data-state-icon]').textContent = icon;
        }
      };
      const markSent = () => {
        detail.querySelector('[data-sent]').hidden = true;
        detail.querySelector('[data-follow]').hidden = false; detail.querySelector('[data-reply]').hidden = false;
        const info = detail.querySelector('[data-sent-info]'); info.hidden = false;
        info.textContent = w.sent_info.replace('{by}', draft.sent_by).replace('{at}', draft.sent_at);
        setState('sent', '◷');
      };
      const showReply = item => {
        if (detail.querySelector('[data-feedback="' + CSS.escape(item.id) + '"]')) return;
        const reply = document.createElement('div'); reply.className = 'mail-reply'; reply.dataset.feedback = item.id;
        const literal = document.createElement('p'); literal.className = 'desk-prose'; literal.textContent = item.text;
        const meaning = document.createElement('p'); meaning.textContent = w.pending_meaning;
        reply.append(literal, meaning); detail.querySelector('[data-replies]').append(reply);
        detail.querySelector('[data-remark]').hidden = false; setState('answered', '✓');
      };
      const send = async (action, text, button) => {
        const key = action === 'correspondence_sent' ? 'sent' : 'reply';
        button.disabled = true; status.textContent = w.saving;
        draft[key] ||= crypto.randomUUID(); save();
        try {
          await window.familiarDeskSend({id: draft[key], kind: action, subject, text, page: location.pathname,
            screen: 'correspondence', where: label, client_time: new Date().toISOString(), engine_version: config.engine_version, build: config.build});
          status.textContent = w.saved;
          if (key === 'sent') {
            draft.sent_done = true; draft.sent_at = new Date().toLocaleString(document.documentElement.lang);
            draft.sent_by = window.familiarDeskUser?.username || detail.querySelector('[data-sent-info]').dataset.sender; markSent();
          } else {
            const item = {id: draft.reply, text}; (draft.received ||= []).push(item); showReply(item);
            detail.querySelector('textarea').value = ''; draft.text = ''; delete draft.reply; button.disabled = false;
          }
          save();
        } catch { status.textContent = w.failed; button.disabled = false; }
      };
      detail.querySelectorAll('[data-copy]').forEach(button => button.onclick = async () => {
        const value = detail.querySelector('[data-value="' + button.dataset.copy + '"]');
        try { await navigator.clipboard.writeText(value.textContent); status.textContent = w.copied; }
        catch { const range = document.createRange(); range.selectNodeContents(value); const selection = getSelection(); selection.removeAllRanges(); selection.addRange(range); status.textContent = w.copy_manually; }
      });
      detail.querySelector('[data-sent]').onclick = event => send('correspondence_sent', w.sent, event.currentTarget);
      const form = detail.querySelector('[data-reply]'), area = form.querySelector('textarea');
      area.value = draft.text || ''; area.oninput = () => { draft.text = area.value; delete draft.reply; save(); };
      form.onsubmit = event => { event.preventDefault(); if (area.value.trim()) send('correspondence_reply', area.value, form.querySelector('button')); };
      detail.querySelector('[data-remark]').onclick = () => window.familiarDeskOpen({subject, screen: 'correspondence', finding: label});
      if (draft.sent_done && card.dataset.state === 'ready') markSent();
      draft.received = (draft.received || []).filter(item => !detail.querySelector('[data-feedback="' + CSS.escape(item.id) + '"]'));
      if (['sent', 'answered'].includes(card.dataset.state)) for (const item of draft.received) showReply(item);
      save();
    }
    filter();
    openAddressed();
    addEventListener('hashchange', openAddressed);
  }
  if (window.familiarDeskSend) start(); else document.addEventListener('familiar-desk-ready', start, {once: true});
})();
