/*
START_MODULE_CONTRACT: MOD-DESK-CLIENT
PURPOSE: Give every narrator screen one literal feedback path, located receipts and a quiet lower entry.
PRD_REF: docs/PRD.md#FAMILY-DESK
INVARIANTS:
- feedback is never inserted into the tree and closing or failed delivery retains the draft [review: engine lead]
- the browser hashes every message before CloudFront signs it and remembers only its own receipts [review: engine lead]
- click alone opens the common sheet without scrolling; dismissal retains and advertises drafts [review: browser walk]
- one lower row and one quieter list behind the page top update their words and active route on every screen [review: browser walk]
- photo choice is edited in settings and submitted only by a separate save [review: browser walk]
- words are acknowledged before pictures start; unfinished pictures stay in the tray and can be selected again from the same receipt [review: browser walk]
CHANGES_WITH:
- MOD-DESK-AWS-TEMPLATE (body digest and extensible envelope)
- MOD-DESK-FEEDBACK (read and addressed receipt fields)
- MOD-DESK-TREE-ADD (shared sender and receipt history)
- MOD-DESK-ATTACHMENTS (upload slots, refusal reasons, limits in words.json)
:END_MODULE_CONTRACT
*/
(async function () {
  if (window.familiarDesk) return;
  window.familiarDesk = true;
  const base = new URL('../', document.currentScript.src);
  const identity = await window.familiarDeskIdentity;
  const config = await (window.familiarWords ??= fetch(new URL('desk/words.json', base)).then(r => r.json()));
  const guest = config.guest;
  const cut = base.pathname.match(/^\/g\/([a-z0-9][a-z0-9-]{0,62})\/$/)?.[1];
  const slug = cut || 'preview';
  const scope = '?guest_cut=' + slug + '&edition=' + config.build;
  const api = '/api/feedback';
  const words = () => config.languages?.[document.documentElement.lang] || config;
  // A desk page exists in the source language and in each reader language that has its translation.
  const localPage = (page, lang = document.documentElement.lang) =>
    lang !== config.source_language && (config.page_languages?.[page] || []).includes(lang)
      ? `/desk/${page}.${lang}.html` : `/desk/${page}.html`;
  const chosenLanguage = () => {
    const prefix = 'familiar:' + encodeURIComponent(config.family_id) + ':';
    try {
      for (let i = 0; i < localStorage.length; i++) {
        const name = localStorage.key(i);
        if (name.startsWith(prefix) && name.endsWith(':family-language')) return localStorage.getItem(name);
      }
    } catch { /* storage closed: the page keeps its own language */ }
    return '';
  };
  const el = (tag, cls, text) => {
    const n = document.createElement(tag); if (cls) n.className = cls;
    if (text !== undefined) n.textContent = text; return n;
  };
  const key = 'familiar-feedback:' + config.family_id + (guest ? ':' + slug : '') + (identity ? ':' + identity.sub : '');
  const read = (name, fallback) => { try { return JSON.parse(localStorage.getItem(key + name)) || fallback; } catch { return fallback; } };
  const save = (name, value) => { try { localStorage.setItem(key + name, JSON.stringify(value)); } catch { /* received messages remain in the inbox */ } };
  let mine = read(':mine', []), drafts = read(':drafts', {}), receipts = {};
  const waiting = read(':files-waiting', {});
  const saveWaiting = () => save(':files-waiting', waiting);
  // Pictures and scans travel with the words: camera or gallery on a phone, files or a drop on a computer.
  // Only a signed-in relative (personal desk) or the host on loopback can send them.
  const canAttach = (!!identity || /^(127\.0\.0\.1|localhost|.+\.localhost)$/.test(location.hostname))
    && !document.querySelector('meta[name="familiar-static-demo"]');
  const limits = config.attach_limits || {};
  const CLIP = '<svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true"><path d="M20.5 11.2l-8.3 8.3a5 5 0 0 1-7.1-7.1l8.3-8.3a3.3 3.3 0 0 1 4.7 4.7l-8.3 8.3a1.7 1.7 0 0 1-2.4-2.4l7.6-7.6" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/></svg>';
  function attacher(host, changed = () => {}, showError = message => { status.textContent = message; }) {
    const box = {list: []}, tray = el('div', 'desk-attach'), input = el('input'), add = el('button', 'desk-attach-add');
    const fileReceipts = new WeakMap();
    input.type = 'file'; input.multiple = true; input.hidden = true;
    input.accept = 'image/*,.heic,.heif,application/pdf,.pdf';
    add.type = 'button'; add.innerHTML = CLIP;
    const addLabel = el('span'); add.append(addLabel);
    tray.append(add, input); tray.hidden = !canAttach; host.append(tray);
    box.render = () => {
      addLabel.textContent = words().attach || '';
      tray.querySelectorAll('figure').forEach(node => node.remove());
      box.list.forEach((item, index) => {
        const figure = el('figure', 'desk-thumb'), image = el('img'), remove = el('button', 'desk-thumb-remove', '×');
        figure.dataset.state = item.state || ''; figure.style.setProperty('--sent', item.sent || 0);
        figure.dataset.kind = (item.file.name.split('.').pop() || '').slice(0, 4).toUpperCase();
        image.alt = ''; image.src = item.url; image.onerror = () => image.remove();
        remove.type = 'button'; remove.disabled = !!box.busy;
        remove.setAttribute('aria-label', (words().attach_remove || '×') + ': ' + item.file.name);
        remove.onclick = () => { removeFile(index); box.render(); changed(); };
        figure.append(image, remove); add.before(figure);
      });
    };
    function removeFile(index) {
      const [item] = box.list.splice(index, 1);
      URL.revokeObjectURL(item.url);
      if (!box.list.length) fileReceipts.delete(box.list);
    }
    box.put = files => {
      if (box.busy) return;
      if (guest && box.list.length + files.length > limits.message_files) {
        showError(refusal({error:'file_many'}).message);
        return;
      }
      for (const file of files) if (box.list.length < (limits.message_files || 10)) box.list.push({file, url: URL.createObjectURL(file)});
      box.render(); changed();
    };
    box.use = list => { box.list = list; box.render(); };
    box.clear = () => { while (box.list.length) removeFile(box.list.length - 1); box.render(); };
    box.lock = busy => { box.busy = add.disabled = busy; box.render(); };
    box.mark = (n, state, sent = 0) => { const item = box.list[n - 1]; if (item) { item.state = state; item.sent = sent; } box.render(); };
    box.send = async (details, acknowledged) => {
      const receipt = fileReceipts.get(box.list);
      try {
        const item = await sendFeedback(details, box.list.map(item => item.file), box.mark, acknowledged, receipt);
        if (item.uploadNotice && !receipt) fileReceipts.set(box.list, waiting[item.id].item);
        return item;
      } finally {
        for (let i = box.list.length - 1; i >= 0; i--) if (box.list[i].state === 'sent') removeFile(i);
        box.render(); changed();
      }
    };
    add.onclick = () => input.click();
    input.onchange = () => { box.put(input.files); input.value = ''; };
    for (const name of ['dragover', 'drop']) host.addEventListener(name, event => {
      if (!canAttach || !event.dataTransfer?.types?.includes('Files')) return;
      event.preventDefault(); if (name === 'drop') box.put(event.dataTransfer.files);
    });
    box.render();
    return box;
  }
  window.familiarDeskAttach = attacher;
  const refusal = (body, n = 0) => {
    const w = words(), message = body?.error === 'proposal_changed' ? w.show.guest_changed : w[body?.error];
    const error = new Error(fmt(message || w.file_failed || w.failed,
      {mb: Math.round((limits.file_bytes || 0) / 1048576), count: limits.message_files || ''}));
    error.file = body?.file || n; return error;
  };
  const hex = buffer => Array.from(new Uint8Array(buffer), x => x.toString(16).padStart(2, '0')).join('');
  const bodyHash = async body => hex(await crypto.subtle.digest('SHA-256', new TextEncoder().encode(body)));
  const request = async (path, options, timeout) => {
    const controller = new AbortController(), timer = setTimeout(() => controller.abort(), timeout);
    try {
      const response = await fetch(path, {...options, credentials: 'same-origin', signal: controller.signal});
      return {ok: response.ok, body: await response.json().catch(() => null)};
    } finally { clearTimeout(timer); }
  };
  const post = async (path, value, timeout = 45000, keepalive = false) => {
    const body = JSON.stringify(value);
    return request(path, {method: 'POST', body, keepalive,
      headers: {'Content-Type': 'application/json', 'X-Amz-Content-Sha256': await bodyHash(body)}}, timeout);
  };
  async function carry(slot, blob, progress) {
    const hash = hex(await crypto.subtle.digest('SHA-256', await blob.arrayBuffer()));
    return new Promise(resolve => {
      const xhr = new XMLHttpRequest();
      xhr.open('PUT', slot.url); xhr.timeout = 5 * 60 * 1000;
      xhr.setRequestHeader('Content-Type', 'application/octet-stream');
      xhr.setRequestHeader('X-Amz-Content-Sha256', hash);
      let idle, loaded = 0;
      const watch = () => { clearTimeout(idle); idle = setTimeout(() => xhr.abort(), 45000); };
      xhr.onloadstart = watch;
      xhr.upload.onprogress = event => {
        if (event.loaded <= loaded) return;
        loaded = event.loaded; watch(); progress(loaded);
      };
      xhr.onload = () => {
        let body = null; try { body = JSON.parse(xhr.responseText); } catch { /* failed connection */ }
        resolve({ok: xhr.status >= 200 && xhr.status < 300, body});
      };
      xhr.onerror = xhr.ontimeout = xhr.onabort = () => resolve({ok: false, network: true});
      xhr.onloadend = () => clearTimeout(idle);
      xhr.send(blob);
    });
  }
  const digests = new WeakMap();
  async function upload(item, file, progress) {
    if (file.size > limits.file_bytes) throw refusal({error: 'file_large'});
    if (!digests.has(file)) digests.set(file, hex(await crypto.subtle.digest('SHA-256', await file.arrayBuffer())));
    const head = btoa(String.fromCharCode(...new Uint8Array(await file.slice(0, 64).arrayBuffer())));
    const declared = {n: 1, size: file.size, sha256: digests.get(file), name: file.name};
    const {ok, body: answer} = await post('/api/feedback/files', {id: item.id, single: true, files: [{...declared, head}]});
    if (!ok || !answer) throw refusal(answer);
    if (answer.accepted) return declared;
    const bytes = limits.single_part_bytes || 1048576, parts = answer.uploads;
    const size = slot => Math.min(bytes, file.size - slot.part * bytes);
    let received = file.size - parts.reduce((sum, slot) => sum + size(slot), 0);
    for (const slot of parts) {
      const offset = slot.part * bytes;
      progress('sending', received / file.size);
      const sent = await carry(slot, file.slice(offset, offset + size(slot)),
        loaded => progress('sending', (received + loaded) / file.size));
      if (!sent.ok) throw Object.assign(refusal(sent.body), {network: sent.network});
      received += size(slot);
    }
    const committed = await post('/api/feedback', {...item, files: [declared], file_upload: true}, 65000);
    if (!committed.ok || committed.body?.id !== item.id) throw refusal(committed.body);
    return declared;
  }
  const nav = document.querySelector('#desk-nav');
  const more = document.querySelector('#desk-more');
  const entry = el('button', '', words().remark); entry.type = 'button';
  entry.setAttribute('aria-controls', 'desk-feedback'); entry.setAttribute('aria-expanded', 'false');
  document.querySelector('#desk-feedback-entry').append(entry);
  // On a phone the same entry is the first line of the quieter list, so the lower row keeps its four places.
  const second = el('button', 'desk-more-remark', words().remark_write || words().remark); second.type = 'button';
  second.onclick = () => open({}, true); more?.prepend(second);
  const dialog = el('dialog'); dialog.id = 'desk-feedback'; dialog.setAttribute('aria-labelledby', 'desk-feedback-title');
  const form = el('form'), heading = el('h2'), where = el('p', 'desk-feedback-where'); heading.id = 'desk-feedback-title';
  // dialog.show() focuses this fixed sheet; the textarea then uses preventScroll.
  dialog.tabIndex = -1; dialog.autofocus = true;
  const label = el('label'), area = el('textarea'); area.required = true; area.maxLength = 6000; area.rows = 3;
  label.append(area);
  const status = el('p'); status.setAttribute('role', 'status');
  const send = el('button'), close = el('button'); send.type = 'submit'; close.type = 'button';
  const myTitle = el('h3'), history = el('div', 'desk-feedback-history'); history.setAttribute('aria-live', 'polite');
  // A new person has its own form; the remark sheet only points to it.
  const addHint = el('p', 'desk-feedback-add'), addLink = el('button'); addLink.type = 'button';
  addHint.append(el('span'), addLink);
  addLink.onclick = () => { const person = context.person; hide(); window.familiarDeskAddPerson?.(person); };
  const tray = el('div');
  form.append(heading, where, addHint, label, tray, status, send, close); dialog.append(form, myTitle, history); document.body.append(dialog);
  // Each draft keeps its own pictures while the page is open; a picture alone is a whole remark.
  const attached = {}, sheetFiles = attacher(tray, () => { area.required = !sheetFiles.list.length; update(); });
  let context = {}, draftKey = '', pending = null;
  const fmt = (text, values) => Object.entries(values).reduce((s, [k, v]) => s.replaceAll('{' + k + '}', v), text);
  function locate({prefill, ...details} = {}) {
    const w = words(), shell = document.querySelector('[data-feedback-screen]');
    const feed = document.querySelector('.feed-viewer'), panel = document.querySelector('.panel');
    const cardOpen = panel && (!matchMedia('(max-width:800px)').matches || panel.classList.contains('open'));
    const screen = feed ? 'feed' : shell?.dataset.feedbackScreen || (location.pathname.includes('progress') ? 'progress' : 'page');
    const data = {page: location.pathname + location.search + location.hash, screen,
      language: document.documentElement.lang, person: screen === 'tree' && cardOpen ? panel.dataset.feedbackPerson || '' : '',
      feed: feed?.dataset.feedbackFeed || '', step: feed?.dataset.feedbackStep || '', text_mode: feed?.dataset.feedbackTextMode || '',
      selection: String(getSelection() || '').slice(0, 300), viewport: innerWidth + 'x' + innerHeight,
      engine_version: config.engine_version, build: config.build, ...details};
    const person = document.querySelector(`.panel[data-feedback-person="${CSS.escape(data.person || '')}"]`)?.dataset.feedbackPersonLabel || data.person;
    if (guest && !data.guestLocation) {
      data.guestLocation = document.querySelector('.paper-view') ? 'papers' :
        /^g-[1-9]\d*$/.test(data.person) ? data.person + ' · ' + person.slice(0,200) :
        document.querySelector('.guest-research')?.dataset.section ||
        ({feed:'story', stories:'story', papers:'papers', research:'research'})[screen] || 'names';
    }
    data.where = data.feed ? fmt(w.where_feed, {feed: feed?.dataset.feedbackFeedLabel || data.feed, step: data.step,
      mode: data.text_mode === 'kids' ? w.kids_text : w.full_text})
      : data.person ? fmt(w.where_person, {person}) : w['screen_' + screen] || document.title;
    if (data.question || !data.subject && data.finding || /^(blank|amendment):/.test(data.subject || ''))
      data.where += ' · ' + (data.finding || data.question);
    return data;
  }
  let guestCursor = '', guestRead, guestReadTimer;
  const guestProposals = new Map();
  const currentProposals = () => {
    const revised = new Set([...guestProposals.values()].map(row => row.previous));
    return [...guestProposals.values()].filter(row => row.kind === 'add_person' && !revised.has(row.id));
  };
  if (guest) window.familiarGuestProposals = () => currentProposals().filter(row => row.anchor
    && !['read', 'addressed'].includes(row.status));
  function renderHistory() {
    const w = words(); myTitle.textContent = w.my_remarks; history.replaceChildren();
    const recent = (guest ? [...mine, ...currentProposals()].sort((a,b) =>
      (a.received_at || a.client_time || '').localeCompare(b.received_at || b.client_time || '')) : mine.slice(-20))
      .filter(item => !waiting[item.id]).reverse();
    const pending = Object.values(waiting).map(row => mine.find(item => item.id === row.item.id) || row.item).reverse();
    if (!recent.length && !pending.length) history.append(el('p', '', w.no_remarks));
    for (const item of [...pending, ...recent]) {
      const queued = waiting[item.id];
      const mark = receipts[item.id] || item.receipt || item, row = el('article');
      const fileCount = item.file_count || item.files?.length;
      row.append(el('small', '', item.where || item.page));
      if (item.text) row.append(el('p', '', item.text));
      if (!queued || queued.received) row.append(el('small', 'desk-receipt-state',
        (fileCount ? '📎 ' + fileCount + ' · ' : '') +
        (guest && item.kind === 'add_person' && !['read', 'addressed'].includes(mark.status) ? w.show.guest_pending : w['status_' + mark.status] || w.status_sent)));
      if (mark.reply) row.append(el('p', 'desk-feedback-reply', w.researcher_reply + ': ' + mark.reply));
      if (guest && item.kind === 'add_person' && !['read', 'addressed'].includes(mark.status)) {
        const edit = el('button', 'link', w.show.guest_edit);
        edit.type = 'button'; edit.onclick = () => { hide(); window.familiarGuestEdit?.(item); };
        row.append(edit);
      }
      if (queued) {
        const input = el('input'), retry = el('button', '', w.files_retry);
        input.type = 'file'; input.multiple = true; input.hidden = true;
        input.accept = 'image/*,.heic,.heif,application/pdf,.pdf';
        retry.type = 'button'; retry.disabled = fileSends.has(item.id);
        retry.onclick = () => input.click();
        input.onchange = () => { if (input.files.length) sendFiles(queued.item, [...input.files], queued.received); };
        row.append(el('p', '', retry.disabled ? w.files_sending : filesNotice(queued.names)), retry, input);
      }
      history.append(row);
    }
    if (guestCursor) {
      const more = el('button', 'link', config.more_messages);
      more.type = 'button';
      more.onclick = () => refreshHistory(guestCursor);
      history.append(more);
    }
  }
  async function readGuestHistory(cursor) {
    const r = await fetch(api + scope + (cursor ? '&cursor=' + encodeURIComponent(cursor) : ''), {cache: 'no-store'});
    if (r.status === 429) return cursor;
    if (!r.ok) return null;
    const page = await r.json();
    guestCursor = page.cursor || '';
    for (const row of page.items) {
      if (['add_person', 'withdraw_person'].includes(row.kind)) {
        guestProposals.set(row.id, row); continue;
      }
      const item = mine.find(item => item.id === row.id);
      if (!item) mine.unshift(row);
      receipts[row.id] = {status:row.status || 'sent', reply:row.reply || ''};
      (item || row).receipt = receipts[row.id];
    }
    mine.sort((a,b)=>(a.received_at || a.client_time || '').localeCompare(b.received_at || b.client_time || ''));
    save(':mine', mine);
    document.dispatchEvent(new Event('familiar-guest-proposals'));
    return guestCursor || null;
  }
  async function refreshHistory(cursor = '') {
    try {
      if (guest) {
        if (identity?.role === 'guest' && !guestRead) {
          guestRead = true;
          clearTimeout(guestReadTimer);
          guestReadTimer = null;
          try {
            const next = await readGuestHistory(cursor);
            if (next !== null) guestReadTimer = setTimeout(() => refreshHistory(next), 10100);
          } finally { guestRead = false; }
        }
        renderHistory();
        return;
      }
      if (identity?.role !== 'reader') {
        const r = await fetch(new URL('desk/feedback.json', base), {cache: 'no-store'});
        if (r.ok) receipts = {...receipts, ...await r.json()};
      }
      // Cloud receipts are a build projection; loopback adds live read marks.
      for (let start = 0; start < mine.length; start += 30) {
        const ids = mine.slice(start, start + 30).map(x => x.id).join(',');
        const r = await fetch('/api/feedback?ids=' + encodeURIComponent(ids), {cache: 'no-store'});
        if (r.ok) for (const row of (await r.json()).items || []) {
          if (row.status) receipts[row.id] = {status: row.status, reply: row.reply || ''};
        }
      }
      for (const item of mine) if (receipts[item.id]) item.receipt = receipts[item.id];
      save(':mine', mine);
    } catch { /* previous receipts and successful local sends still show */ }
    renderHistory();
  }
  function remember(item) {
    if (guest && ['add_person', 'withdraw_person'].includes(item.kind)) {
      guestProposals.set(item.id, item);
      renderHistory();
      document.dispatchEvent(new Event('familiar-guest-proposals'));
    } else if (!['ask_answer', 'ask_state'].includes(item.kind) && !mine.some(x => x.id === item.id)) {
      mine.push({...item}); save(':mine', mine); renderHistory();
    }
    document.dispatchEvent(new CustomEvent('familiar-feedback-received', {detail: item}));
  }
  const fileSends = new Set();
  const filesNotice = (names, reason = '') => fmt(words().files_pending, {names: names.join(', ')}) + (reason ? ' ' + reason : '');
  const retryContext = (item, received) => {
    if (received && item.kind === 'ask_answer') return {...item, text: '', wants: {}};
    return item;
  };
  async function sendFiles(item, files, received, progress = () => {}) {
    if (fileSends.has(item.id)) return {received, notice: words().files_sending};
    fileSends.add(item.id);
    const names = files.map(file => file.name);
    const row = {item: retryContext(item, received), names, received};
    waiting[item.id] = row; saveWaiting(); renderHistory();
    let reason = '';
    try {
      for (const [index, file] of files.entries()) {
        try {
          const sent = await upload(item, file, (state, part) => progress(index + 1, state, part));
          if (!row.received) { row.received = true; remember(item); }
          const entry = mine.find(x => x.id === item.id);
          if (entry && !entry.files?.some(x => x.sha256 === sent.sha256)) {
            (entry.files ||= []).push(sent); save(':mine', mine);
          }
          names.splice(names.indexOf(file.name), 1);
          saveWaiting(); progress(index + 1, 'sent', 1);
        } catch (error) {
          progress(index + 1, 'refused');
          reason = error.message && 'file' in error ? error.message : words().file_failed;
          if (error.network || error.name === 'AbortError' || error.name === 'TypeError') break;
        }
      }
    } finally {
      if (!names.length) delete waiting[item.id];
      fileSends.delete(item.id); saveWaiting(); renderHistory(); update();
    }
    return {received: row.received, notice: names.length ? filesNotice(names, reason) : ''};
  }
  // The guest grant and the remark are one batch. Only the server's receipt
  // id is visible to the correspondent; retries keep the original request id.
  async function sendGuest(item, files, progress = () => {}) {
    const {profile} = await window.familiarReader;
    if (profile.guest?.edition !== config.build) throw refusal({error: 'edition_changed'});
    const {id, text, build, guestLocation: where} = item;
    const note = {kind:'remark', page:'/g/' + slug + '/', id, text, build, where};
    if (item.kind === 'add_person') {
      const {anchor, relation, new_person} = item;
      Object.assign(note, {kind:item.kind, anchor, relation, new_person});
    }
    if (item.kind === 'withdraw_person') note.kind = item.kind;
    if (item.previous) note.previous = item.previous;
    if (files.length) {
      if (files.length > limits.message_files) throw refusal({error:'file_many'});
      if (files.reduce((sum,file)=>sum+file.size,0) > limits.message_bytes) throw refusal({error:'file_batch_large'});
      const rows = [];
      for (const file of files) {
        if (file.size > limits.file_bytes) throw refusal({error:'file_large'}, rows.length+1);
        const head = btoa(String.fromCharCode(...new Uint8Array(await file.slice(0,64).arrayBuffer())));
        rows.push({name:file.name, size:file.size, head, sha256:hex(await crypto.subtle.digest('SHA-256',await file.arrayBuffer()))});
      }
      const grant = await post(api + '/files' + scope, {id,build,files:rows});
      if (!grant.ok || !grant.body) throw refusal(grant.body);
      for (const slot of grant.body.uploads || []) {
        const file = files[slot.n-1], start = slot.part * limits.part_bytes;
        const sent = await carry(slot, file.slice(start,start+limits.part_bytes),
          bytes=>progress(slot.n,'sending',(start+bytes)/file.size));
        if (!sent.ok) throw refusal(sent.body,slot.n);
      }
      note.files = rows.map(({size,name,sha256},i)=>({n:i+1,size,name,sha256}));
    }
    const result = await post(api + scope, note, 65000);
    if (!result.ok || !result.body?.id) throw refusal(result.body);
    files.forEach((_,i)=>progress(i+1,'sent',1));
    const saved = {...note, client_time:item.client_time, id:result.body.id, text:result.body.text ?? text};
    if (item.kind === 'add_person') saved.file_count = note.files?.length || item.file_count || 0;
    if (saved.text !== text) saved.deliveryNotice = words().original_sent;
    remember(saved);
    return saved;
  }
  async function sendFeedback(details, files = [], progress, acknowledged = () => {}, fileReceipt) {
    const item = {kind: 'remark', ...locate(details), id: crypto.randomUUID(), client_time: new Date().toISOString(), ...details};
    if (guest) return sendGuest(item, files, progress);
    let received = false;
    if (!files.length || item.text.trim()) {
      const answer = await post('/api/feedback', item, 45000, true).catch(() => null);
      if (!answer?.ok || answer.body?.id !== item.id) throw new Error(words().failed);
      if (answer.body.duplicate && typeof answer.body.text === 'string' && answer.body.text !== item.text) {
        item.text = answer.body.text; remember(item);
        return {...item, deliveryNotice: words().original_sent};
      }
      received = true;
      if (answer.body.withdrawn) item.withdrawn = true;
      if (item.kind !== 'paper_withdrawal') remember(item);
      acknowledged(files.length);
    }
    if (files.length) {
      const result = await sendFiles(fileReceipt || item, files, !!fileReceipt || received, progress);
      if (!result.received) throw new Error(result.notice || words().failed);
      item.uploadNotice = result.notice;
    }
    return item;
  }
  window.familiarDeskSend = sendFeedback;
  const paperWords = {
    ru: ['Убрать документ', 'Это рабочая запись', 'Это личный документ', 'Это не наш документ',
      'Просьба передана хозяину', 'Документ отозван. Обновите сборку кабинета.'],
    en: ['Take this paper out', 'It is a working note', 'It is a private document', 'It does not belong to us',
      'Request sent to the host', 'Paper withdrawn. Rebuild the desk to see the updated pages.'],
    pl: ['Wycofaj dokument', 'To notatka robocza', 'To dokument prywatny', 'To nie nasz dokument',
      'Prośba przekazana gospodarzowi', 'Dokument wycofany. Przebuduj rodzinny pulpit.'],
    sv: ['Ta bort dokumentet', 'Det är en arbetsanteckning', 'Det är ett privat dokument', 'Det är inte vårt dokument',
      'Begäran skickad till värden', 'Dokumentet har dragits tillbaka. Bygg om familjens läsrum.'],
  };
  window.familiarPaperRemoval = node => {
    if (guest || !node || (!identity && !['127.0.0.1', 'localhost', '[::1]'].includes(location.hostname))) return;
    const subject = node.dataset.paperRemoval;
    if (!subject || subject.length > 200 ||
      !/^(?:[\p{L}\p{N}_.:-]+|\/(?:[\p{L}\p{N}_.-]+\/)*[\p{L}\p{N}_.-]+)$/u.test(subject) ||
      subject.split('/').some(part => part === '.' || part === '..')) return;
    const lang = node.dataset.language || document.documentElement.lang;
    const [title, ...copy] = paperWords[lang] || paperWords.ru.map((text, i) =>
      config.languages?.[lang]?.['paper_action_' + (i + 1)] || text);
    const details = el('details', 'paper-removal');
    const summary = el('summary', '', title);
    const status = el('p', '', '');
    status.setAttribute('role', 'status');
    const actions = el('div', 'paper-removal-actions');
    for (const [i, reason] of ['working-note', 'private-document', 'not-ours'].entries()) {
      const button = el('button', 'link', copy[i]);
      button.type = 'button';
      button.onclick = async () => {
        for (const choice of actions.children) choice.disabled = true;
        status.textContent = words().sending;
        try {
          const item = await sendFeedback({kind: 'paper_withdrawal', screen: 'paper', subject, text: reason});
          status.textContent = copy[item.withdrawn ? 4 : 3];
          actions.remove();
        } catch {
          status.textContent = words().failed;
          for (const choice of actions.children) choice.disabled = false;
        }
      };
      actions.append(button);
    }
    details.append(summary, actions, status);
    node.replaceChildren(details);
  };
  document.querySelectorAll('[data-paper-removal]').forEach(window.familiarPaperRemoval);
  function choiceSettings(section, loopback, saving, selfSubject) {
    const form = section.querySelector('form'), kind = section.dataset.deskChoice;
    const research = kind === 'research_share', familyChoice = kind !== 'photo_choice';
    const input = form.querySelector('input'), save = form.querySelector('button');
    const recorded = form.querySelector('[data-recorded-choice]');
    const modeNote = form.querySelector('[data-choice-mode]');
    const status = section.querySelector('[role="status"]');
    let subject, mode, allowed, read = 0;
    if (research) section.querySelector('[data-share-cutoff]').textContent = new Date().getFullYear() - 75;
    const choiceText = (value, years = 75) => !value ? (words().choice_off || 'Выключено')
      : research ? (words().choice_older || 'Разрешено (старше {years} лет, без живых)').replace('{years}', years) : (words().choice_on || 'Разрешено');
    const dateTime = new Intl.DateTimeFormat(document.documentElement.lang || 'ru-RU', {dateStyle: 'short', timeStyle: 'short'});
    const getChoice = async person => {
      const answer = await request('/api/feedback?' + kind + '=1&subject=' + encodeURIComponent(person),
        {cache: 'no-store'}, 45000);
      if (!answer.ok || !answer.body?.mode) throw new Error();
      return answer.body;
    };
    function show({mode: capacity, choice, default: initial}) {
      mode = capacity;
      if (modeNote) modeNote.hidden = familyChoice || mode !== 'by_word' || subject === selfSubject();
      input.checked = allowed = choice?.allowed ?? initial;
      save.disabled = true;
      const by = choice?.by.startsWith('shared entry bound to ') ? (words().choice_shared || 'Общий вход') : choice?.by;
      const source = !familyChoice && choice?.mode === 'by_word' && subject !== selfSubject() ? (words().choice_reported || ' · со слов этого человека') : '';
      recorded.textContent = choice ? choiceText(allowed, choice.years) + ' · ' + by + ' · ' + dateTime.format(new Date(choice.at)) + source
        : choiceText(allowed) + (familyChoice ? (words().choice_default || ' · по умолчанию') : (words().choice_archive || ' · по решению семейного архива'));
      section.hidden = false;
      form.hidden = false;
    }
    async function load(person) {
      const latest = ++read;
      subject = person;
      form.hidden = true;
      if (research) section.hidden = true;
      status.textContent = person ? (words().choice_loading || 'Загружаем выбор…') : '';
      if (!person) return;
      try {
        const result = await getChoice(person);
        if (latest !== read) return;
        show(result);
        status.textContent = '';
      } catch {
        if (latest === read) status.textContent = (words().choice_error || 'Не удалось открыть выбор. Обновите страницу.');
      }
    }
    input.addEventListener('change', () => { save.disabled = input.checked === allowed; });
    form.addEventListener('submit', async event => {
      event.preventDefault();
      if (save.disabled) return;
      const pending = input.checked;
      input.disabled = save.disabled = true;
      saving(1);
      status.textContent = (words().choice_saving || 'Сохраняем выбор…');
      let saved = false;
      try {
        const item = {id: crypto.randomUUID(), kind, text: choiceText(pending), page: location.pathname,
          subject, [kind + '_mode']: mode, [kind + '_allowed']: pending};
        if (research) item.research_share_years = 75;
        const sent = await post('/api/feedback', item, loopback && !familyChoice ? 600000 : 45000, true);
        if (!sent.ok || sent.body?.id !== item.id) throw new Error();
        saved = true;
        if (sent.body.applied === false) throw new Error();
        show(await getChoice(subject));
        status.textContent = familyChoice || sent.body.applied ? (words().choice_saved || 'Выбор сохранён.') : (words().choice_pending || 'Выбор записан. Показ снимков изменится после обновления кабинета.');
      } catch {
        form.hidden = true;
        status.textContent = saved ? (words().choice_reload || 'Выбор записан. Обновите страницу, чтобы увидеть его.')
          : (words().choice_failed || 'Не удалось подтвердить сохранение. Обновите страницу, чтобы проверить выбор.');
      } finally {
        input.disabled = false;
        saving(-1);
      }
    });
    return load;
  }
  async function deskSettings(page) {
    if (identity?.role === 'guest') return;
    const select = page.querySelector('select'), other = page.querySelector('.photo-settings-other');
    const status = page.querySelector('[role="status"]');
    const loopback = /^(127\.0\.0\.1|(?:.*\.)?localhost)$/.test(location.hostname);
    const keeper = identity?.role === 'owner' || loopback;
    let subject = config.shared_photo_person || identity?.person, saves = 0;
    const saving = change => { saves += change; if (select) select.disabled = saves > 0; };
    const selfSubject = () => subject;
    const photoLoad = choiceSettings(page.querySelector('[data-desk-choice="photo_choice"]'), loopback, saving, selfSubject);
    const mediaLoad = keeper ? choiceSettings(page.querySelector('[data-desk-choice="guest_media"]'), loopback, saving, selfSubject) : null;
    const researchSection = page.querySelector('[data-desk-choice="research_share"]');
    const researchLoad = (keeper || config.shared_photo_person)
      ? choiceSettings(researchSection, loopback, saving, selfSubject) : null;
    try {
      if (keeper || identity?.person) {
        const graph = await request('/graph/tree.json', {}, 45000);
        if (!graph.ok || !graph.body?.people) throw new Error();
        const {people, identityAliases} = graph.body;
        const raw = subject || graph.body.defaultViewer || graph.body.narrator || graph.body.root || '';
        subject = identityAliases?.[raw] || raw;
        if (keeper && !config.shared_photo_person && select && other) {
          const options = Object.entries(people).filter(([, person]) => person.living !== false)
            .map(([id, p]) => new Option(p.namePresentation?.full || p.name || id, id));
          options.sort((a, b) => a.text.localeCompare(b.text, 'ru'));
          select.append(...options);
          select.value = subject || '';
          other.hidden = false;
          select.addEventListener('change', () => void photoLoad(select.value || subject));
        }
      }
      if (!subject && !keeper) {
        status.textContent = (words().choice_link || 'Попросите хозяина связать ваш вход с карточкой.');
        return;
      }
      await Promise.all([photoLoad(subject), researchLoad?.(subject), mediaLoad?.(subject)]);
    } catch {
      status.textContent = (words().settings_error || 'Не удалось открыть настройки. Обновите страницу.');
    }
  }
  const settings = document.querySelector('[data-desk-settings]');
  if (settings) void deskSettings(settings);
  const hasDraft = key => drafts[key]?.text?.trim() || attached[key]?.length;
  function keepDraft() {
    if (draftKey) { drafts[draftKey] = {text: area.value, pending, context}; save(':drafts', drafts); }
    if (hasDraft(draftKey)) save(':active-draft', draftKey);
    update();
  }
  function hide() { keepDraft(); dialog.close(); entry.setAttribute('aria-expanded', 'false'); }
  function placeSheet() {
    const feed = document.querySelector('.feed-viewer');
    const head = document.querySelector(feed ? '.feed-head' : '.page-top,.shell .top');
    const bar = feed ? document.querySelector('.feed-foot') : [...document.querySelectorAll('#desk-footer')]
      .find(node => node.getBoundingClientRect().height > 0 && getComputedStyle(node).display !== 'none');
    dialog.style.setProperty('--feedback-bottom', Math.max(34, bar ? innerHeight - bar.getBoundingClientRect().top + 8 : 34) + 'px');
    dialog.style.setProperty('--feedback-top', Math.max(8, head ? head.getBoundingClientRect().bottom + 8 : 8) + 'px');
  }
  const localPreview = guest && identity?.role !== 'guest';
  function open(details = {}, resume = false) {
    if (send.disabled && !localPreview) return;
    if (dialog.open) keepDraft();
    const w = words(), next = locate(details);
    const saved = read(':active-draft', '');
    const latest = hasDraft(saved) ? saved : Object.keys(drafts).reverse().find(hasDraft);
    draftKey = resume && latest ? latest
      : JSON.stringify([next.page, next.person, next.question, details.kind || 'remark',
        ...(/^(blank|amendment):/.test(details.subject || '') ? [details.subject] : []),
        ...(!next.subject && next.finding ? [next.finding] : [])]);
    const draft = drafts[draftKey]; context = hasDraft(draftKey) && draft ? draft.context : next;
    pending = draft?.pending || null; area.value = draft?.text || details.prefill || '';
    sheetFiles.use(attached[draftKey] ||= []); area.required = !sheetFiles.list.length;
    heading.textContent = context.kind === 'name_person' ? w.name_person : ['correction', 'decline'].includes(context.kind) ? w.correct : context.question ? w.answer : w.remark;
    where.textContent = w.attached_to + ': ' + context.where;
    addHint.hidden = guest || !window.familiarDeskAddPerson || !['tree', 'person'].includes(context.screen);
    addHint.firstChild.textContent = w.add_elsewhere + ' '; addLink.textContent = w.add_relative;
    if (label.firstChild?.nodeType === Node.TEXT_NODE) label.firstChild.remove();
    label.prepend(document.createTextNode(w.feedback_label));
    send.textContent = w.send; close.textContent = w.close; status.textContent = '';
    if (localPreview) {
      send.disabled = true;
      status.textContent = words().draft_preview || (document.documentElement.lang === 'ru'
        ? 'Предпросмотр. Черновик останется в этом браузере.'
        : 'Preview. Your draft stays in this browser.');
    }
    placeSheet(); if (!dialog.open) dialog.show(); entry.setAttribute('aria-expanded', 'true');
    renderHistory(); refreshHistory();
    area.focus({preventScroll: true});
  }
  window.familiarDeskOpen = details => open(details);
  document.addEventListener('familiar-feedback-open', event => open(event.detail));
  entry.onclick = () => { if (dialog.open) hide(); else open({}, true); };
  close.onclick = hide;
  dialog.addEventListener('keydown', event => { if (['ArrowLeft', 'ArrowRight', ' '].includes(event.key)) event.stopPropagation(); });
  document.addEventListener('keydown', event => {
    if (dialog.open && event.key === 'Escape') { event.preventDefault(); event.stopImmediatePropagation(); hide(); entry.focus({preventScroll: true}); }
  }, true);
  document.addEventListener('pointerdown', event => { if (dialog.open && !dialog.contains(event.target) && ![entry, second].includes(event.target)) hide(); });
  // The place already open scrolls back to its beginning.
  nav.addEventListener('click', event => { if (event.target.closest('[aria-current]')?.hash === location.hash && location.pathname === base.pathname) scrollTo({top: 0, behavior: 'smooth'}); });
  area.oninput = keepDraft;
  form.onsubmit = async event => {
    event.preventDefault(); if ((!area.value.trim() && !sheetFiles.list.length) || send.disabled) return;
    send.disabled = area.readOnly = true; sheetFiles.lock(true);
    status.textContent = words().sending; pending ||= crypto.randomUUID(); keepDraft();
    try {
      const item = await sheetFiles.send({...context, kind: context.kind || 'remark', id: pending, text: area.value}, files => {
          area.value = ''; pending = null; keepDraft();
          if (files) status.textContent = words().words_sent;
        });
      if (!item.deliveryNotice) area.value = '';
      pending = null; keepDraft();
      status.textContent = [item.deliveryNotice || words().received, item.uploadNotice].filter(Boolean).join(' · ');
    } catch (error) {
      if (error.file) sheetFiles.mark(error.file, 'refused');
      status.textContent = error.message || words().failed;
    }
    finally { send.disabled = area.readOnly = false; sheetFiles.lock(false); }
  };
  for (const answer of document.querySelectorAll('.desk-answer')) {
    const pictures = attacher(answer.querySelector('button[type=submit]').parentElement, () => {
      answer.querySelector('textarea').required = !pictures.list.length; });
    answer.onsubmit = async event => {
      event.preventDefault(); const input = answer.querySelector('textarea'), result = answer.querySelector('[role=status]');
      const button = answer.querySelector('button[type=submit]'); if (!input.value.trim() && !pictures.list.length) return;
      if (button.disabled) return;
      button.disabled = input.readOnly = true; pictures.lock(true);
      result.textContent = words().sending; answer.dataset.pending ||= crypto.randomUUID();
      try {
        const item = await pictures.send({...locate({kind: 'answer', question: answer.dataset.question}), text: input.value, id: answer.dataset.pending}, files => {
            if (files) result.textContent = words().words_sent;
          });
        if (!item.deliveryNotice) input.value = '';
        delete answer.dataset.pending;
        result.textContent = [item.deliveryNotice || words().received, item.uploadNotice].filter(Boolean).join(' · ');
      } catch (error) {
        if (error.file) pictures.mark(error.file, 'refused');
        result.textContent = error.message || words().failed;
      }
      finally { button.disabled = input.readOnly = false; pictures.lock(false); }
    };
  }
  function update() {
    // Avoid mutations when unchanged: the reader observer also watches child text.
    const hasDraft = Object.values(drafts).some(draft => draft.text?.trim()) || Object.values(attached).some(list => list.length);
    const label = words().remark + (hasDraft ? ' · ' + words().unsent_draft : '');
    if (entry.textContent !== label) entry.textContent = label;
    entry.title = label; entry.dataset.draft = String(hasDraft);
    for (const node of document.querySelectorAll('.desk-private-label')) if (node.textContent !== words().private_notice) node.textContent = words().private_notice;
    const write = words().remark_write || words().remark;
    if (second.textContent !== write) second.textContent = write;
    const route = new URLSearchParams(location.hash.slice(1));
    const view = route.has('feed') ? 'stories' : route.has('person') ? 'tree' : route.get('view') || 'tree';
    // A document's own page belongs to the papers; a kinship word to the tree it was read in.
    const place = location.pathname.startsWith(base.pathname + 'sources/') ? 'papers' : location.pathname !== base.pathname && location.pathname !== base.pathname+'index.html' ? '' : view === 'kinship' ? 'tree' : view;
    for (const link of document.querySelectorAll('#desk-nav a, #desk-more a[data-desk-label]')) {
      const label = words()[link.dataset.deskLabel], text = link.querySelector('span');
      if (text && label !== undefined && text.textContent !== label) text.textContent = label;
      const page = {nav_asks: 'asks', nav_correspondence: 'correspondence', nav_progress: 'progress', nav_search_map: 'search-map'}[link.dataset.deskLabel];
      if (page) {
        const href = localPage(page);
        if (link.getAttribute('href') !== href) link.setAttribute('href', href);
      }
      const active = link.pathname === base.pathname || guest ? link.hash === '#view=' + place : location.pathname === link.pathname;
      if (active && !link.hasAttribute('aria-current')) link.setAttribute('aria-current', 'page'); else if (!active) link.removeAttribute('aria-current');
    }
  }
  // A desk page shown in one language opens itself in the reader's language when that version exists.
  const here = location.pathname.match(/^\/desk\/(asks|correspondence|progress|search-map)(?:\.[a-z-]+)?\.html$/);
  const chosen = chosenLanguage();
  const target = here && chosen && (config.languages || {})[chosen] && localPage(here[1], chosen);
  if (target && target !== location.pathname) { location.replace(target + location.hash); return; }
  new MutationObserver(update).observe(document.querySelector('#root') || nav, {childList: true, subtree: true});
  new MutationObserver(update).observe(document.documentElement, {attributes: true, attributeFilter: ['lang']});
  update(); document.dispatchEvent(new Event('familiar-desk-ready'));
  window.addEventListener('hashchange', update);
  window.addEventListener('pagehide', keepDraft);
  if (guest) refreshHistory();
  window.addEventListener('focus', () => { if ((guest && !guestReadTimer) || dialog.open) refreshHistory(); });
  window.addEventListener('resize', () => { if (dialog.open) placeSheet(); });
})();
