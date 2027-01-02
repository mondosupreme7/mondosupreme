[... earlier output omitted: 1396 lines, 55282 characters dropped from the start ...]
  $('#all').innerHTML = all.map(row).join('');
  const empty = $('#empty');
  empty.hidden = all.length !== 0 || hlpMode === 'history';
  empty.textContent = pages.length ? 'No pages match that search.' : (isOwner ? 'No pages yet. Tap New page to start one.' : 'No pages yet.');
  applyHlp();
}
function showHome() {
  editingId = null;
  editHash = '';
  $('#editorView').hidden = true;
  $('#pageView').hidden = true;
  $('#homeView').hidden = false;
  document.body.classList.remove('show-page');
  document.title = 'Wiki — Mondosupreme';
  renderHome();
  window.scrollTo(0, 0);
}
function wideSections() {
  return window.matchMedia('(min-width: 880px)').matches;
}
function sectionShell(h2) {
  const section = document.createElement('section');
  section.className = 'wiki-section';
  const label = (h2.textContent || '').replace(/\s+/g, ' ').trim().toLowerCase();
  if (label === 'see also') section.classList.add('wiki-see-also');
  if (label === 'references') section.classList.add('wiki-references');
  const btn = document.createElement('button');
  btn.type = 'button';
  btn.className = 'wiki-section-toggle';
  btn.textContent = (h2.textContent || '').replace(/\s+/g, ' ').trim() || 'Section';
  const panel = document.createElement('div');
  panel.className = 'wiki-section-panel';
  if (!h2.id) h2.id = 'sec-' + Math.random().toString(36).slice(2, 8);
  panel.id = h2.id + '-panel';
  btn.setAttribute('aria-controls', panel.id);
  btn.setAttribute('aria-expanded', 'true');
  h2.replaceChildren(btn);
  section.appendChild(h2);
  section.appendChild(panel);
  return { section, panel };
}
function foldSections(root) {
  const kids = [...root.childNodes];
  const frag = document.createDocumentFragment();
  let panel = null;
  kids.forEach(node => {
    if (node.nodeType === 1 && node.tagName === 'H2') {
      const made = sectionShell(node);
      panel = made.panel;
      frag.appendChild(made.section);
      return;
    }
    if (panel) panel.appendChild(node);
    else frag.appendChild(node);
  });
  root.replaceChildren();
  [...frag.childNodes].forEach(node => root.appendChild(node));
}
function applySectionState(root) {
  const open = wideSections();
  root.querySelectorAll('.wiki-section-panel').forEach(panel => {
    const toggle = panel.parentElement ? panel.parentElement.querySelector('.wiki-section-toggle') : null;
    panel.hidden = open ? false : 'until-found';
    if (toggle) toggle.setAttribute('aria-expanded', open ? 'true' : 'false');
  });
}
function openPanel(panel) {
  if (!panel) return;
  panel.hidden = false;
  const toggle = panel.parentElement ? panel.parentElement.querySelector('.wiki-section-toggle') : null;
  if (toggle) toggle.setAttribute('aria-expanded', 'true');
}
function placeToc(root) {
  const heads = [...root.querySelectorAll('h2, h3')].filter(h => h.id);
  if (heads.length < 2) return;
  const nav = document.createElement('nav');
  nav.className = 'wiki-toc';
  nav.setAttribute('aria-label', 'Contents');
  const details = document.createElement('details');
  details.open = true;
  const summary = document.createElement('summary');
  summary.textContent = 'Contents';
  details.appendChild(summary);
  const list = document.createElement('ol');
  heads.forEach(h => {
    const li = document.createElement('li');
    li.className = h.tagName === 'H3' ? 'toc-3' : 'toc-2';
    const a = document.createElement('a');
    a.href = '#' + h.id;
    a.textContent = (h.textContent || '').replace(/\s+/g, ' ').trim() || 'Section';
    a.addEventListener('click', e => {
      e.preventDefault();
      const target = document.getElementById(h.id);
      if (!target) return;
      openPanel(target.closest('.wiki-section-panel'));
      const reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
      target.scrollIntoView({ behavior: reduce ? 'auto' : 'smooth', block: 'start' });
    });
    li.appendChild(a);
    list.appendChild(li);
  });
  details.appendChild(list);
  nav.appendChild(details);
  const first = root.querySelector('.wiki-section');
  if (first) root.insertBefore(nav, first);
  else root.appendChild(nav);
}
function buildInfobox(rows, title, image, caption) {
  const src = safeImage(image || '');
  const fields = (rows || []).filter(row => row && row.label);
  if (!src && !fields.length) return null;
  const aside = document.createElement('aside');
  aside.className = 'wiki-infobox';
  const capId = 'wikiInfoCap';
  const heading = document.createElement('p');
  heading.className = 'wiki-info-title';
  heading.id = capId;
  heading.textContent = title || 'Details';
  aside.appendChild(heading);
  if (src) {
    const fig = document.createElement('figure');
    fig.className = 'wiki-thumb';
    const img = document.createElement('img');
    img.src = src;
    img.alt = caption || '';
    fig.appendChild(img);
    if (caption) {
      const note = document.createElement('figcaption');
      note.textContent = caption;
      fig.appendChild(note);
      img.alt = '';
    }
    aside.appendChild(fig);
  }
  if (fields.length) {
    const scroll = document.createElement('div');
    scroll.className = 'wiki-scroll';
    scroll.tabIndex = 0;
    scroll.setAttribute('role', 'region');
    scroll.setAttribute('aria-labelledby', capId);
    const table = document.createElement('table');
    const body = document.createElement('tbody');
    fields.forEach(row => {
      const tr = document.createElement('tr');
      const th = document.createElement('th');
      th.scope = 'row';
      th.textContent = row.label;
      const td = document.createElement('td');
      td.textContent = row.value;
      tr.appendChild(th);
      tr.appendChild(td);
      body.appendChild(tr);
    });
    table.appendChild(body);
    scroll.appendChild(table);
    aside.appendChild(scroll);
  }
  return aside;
}
function boldLead(prose, title) {
  const name = cleanTitle(title);
  if (!prose || !name) return;
  const para = [...prose.children].find(node => node.tagName === 'P');
  if (!para) return;
  const already = [...para.querySelectorAll('strong')].some(node => node.textContent.toLowerCase().indexOf(name.toLowerCase()) >= 0);
  if (already) return;
  const walk = document.createTreeWalker(para, NodeFilter.SHOW_TEXT);
  let node;
  while ((node = walk.nextNode())) {
    const parent = node.parentElement;
    if (parent && parent.closest('strong, a, code')) continue;
    const raw = node.textContent;
    const idx = raw.toLowerCase().indexOf(name.toLowerCase());
    if (idx < 0) continue;
    const strong = document.createElement('strong');
    strong.textContent = raw.slice(idx, idx + name.length);
    const frag = document.createDocumentFragment();
    if (idx > 0) frag.appendChild(document.createTextNode(raw.slice(0, idx)));
    frag.appendChild(strong);
    if (idx + name.length < raw.length) frag.appendChild(document.createTextNode(raw.slice(idx + name.length)));
    node.parentNode.replaceChild(frag, node);
    break;
  }
}
function buildReferences(notes, list) {
  const section = document.createElement('section');
  section.className = 'wiki-section wiki-references';
  const h2 = document.createElement('h2');
  h2.id = 'references';
  const btn = document.createElement('button');
  btn.type = 'button';
  btn.className = 'wiki-section-toggle';
  btn.textContent = 'References';
  const panel = document.createElement('div');
  panel.className = 'wiki-section-panel';
  panel.id = 'references-panel';
  btn.setAttribute('aria-controls', panel.id);
  btn.setAttribute('aria-expanded', 'true');
  h2.appendChild(btn);
  const ol = document.createElement('ol');
  ol.className = 'wiki-refs';
  notes.forEach((note, i) => {
    const li = document.createElement('li');
    li.id = 'ref-' + note.id;
    const span = document.createElement('span');
    const tree = sanitizedTree(renderInline(note.text, { pages: list, links: true, notes: [] }));
    [...tree.childNodes].forEach(node => span.appendChild(document.importNode(node, true)));
    li.appendChild(span);
    li.appendChild(document.createTextNode(' '));
    const back = document.createElement('a');
    back.className = 'wiki-back';
    back.href = '#cite-' + note.id;
    back.textContent = 'back';
    li.appendChild(back);
    ol.appendChild(li);
    li.value = i + 1;
  });
  panel.appendChild(ol);
  section.appendChild(h2);
  section.appendChild(panel);
  return section;
}
function fillArticle(host, md, list, title, opts) {
  const parts = splitArticle(md);
  host.replaceChildren();
  const prose = document.createElement('div');
  prose.className = 'wiki-prose';
  paintMarkdown(prose, parts.body, list, { notes: parts.notes, checkable: !!(opts && opts.checkable) });
  boldLead(prose, title);
  foldSections(prose);
  if (parts.notes.length) prose.appendChild(buildReferences(parts.notes, list));
  placeToc(prose);
  const box = buildInfobox(parts.infobox, title, parts.image, parts.caption);
  if (box) {
    const toc = prose.querySelector('.wiki-toc');
    const first = prose.querySelector('.wiki-section');
    if (toc && toc.parentNode === prose) toc.after(box);
    else if (first) prose.insertBefore(box, first);
    else prose.appendChild(box);
  }
  applySectionState(prose);
  host.appendChild(prose);
}
function showPage(id, keepScroll) {
  editingId = null;
  editHash = '';
  const p = pages.find(x => x.id === id);
  $('#homeView').hidden = true;
  $('#editorView').hidden = true;
  $('#pageView').hidden = false;
  document.body.classList.add('show-page');
  const el = $('#pageView');
  el.replaceChildren();
  const suggest = $('#wikiSuggest');
  if (suggest) suggest.hidden = true;
  if (!p) {
    document.title = 'Wiki — Mondosupreme';
    const missing = document.createElement('p');
    missing.className = 'empty';
    missing.append('That page is not here. ');
    const back = document.createElement('a');
    back.href = '#/';
    back.textContent = 'All pages';
    missing.appendChild(back);
    el.appendChild(missing);
    if (!keepScroll) window.scrollTo(0, 0);
    return;
  }
  document.title = p.title + ' · Wiki — Mondosupreme';
  pushHistory(p);
  const own = canMutate();
  const article = document.createElement('article');
  article.className = 'wiki-article';
  const crumbs = document.createElement('nav');
  crumbs.className = 'wiki-crumbs';
  crumbs.setAttribute('aria-label', 'Breadcrumb');
  const crumbList = document.createElement('ol');
  const crumbHome = document.createElement('li');
  const crumbA = document.createElement('a');
  crumbA.href = '#/';
  crumbA.textContent = 'Wiki';
  crumbHome.appendChild(crumbA);
  const crumbHere = document.createElement('li');
  crumbHere.setAttribute('aria-current', 'page');
  crumbHere.textContent = p.title;
  crumbList.appendChild(crumbHome);
  crumbList.appendChild(crumbHere);
  crumbs.appendChild(crumbList);
  article.appendChild(crumbs);
  const tabs = document.createElement('nav');
  tabs.className = 'wiki-tabs no-print';
  tabs.setAttribute('aria-label', 'Article');
  const read = document.createElement('a');
  read.href = '#/page/' + p.id;
  read.textContent = 'Read';
  read.setAttribute('aria-current', 'page');
  tabs.appendChild(read);
  if (own) {
    const edit = document.createElement('a');
    edit.href = '#/edit/' + p.id;
    edit.textContent = 'Edit';
    tabs.appendChild(edit);
    const hist = document.createElement('button');
    hist.type = 'button';
    hist.id = 'btnHistory';
    hist.textContent = 'History';
    tabs.appendChild(hist);
  }
  const all = document.createElement('a');
  all.href = '#/';
  all.textContent = 'All pages';
  tabs.appendChild(all);
  const printBtn = document.createElement('button');
  printBtn.type = 'button';
  printBtn.id = 'btnPrint';
  printBtn.textContent = 'Print';
  tabs.appendChild(printBtn);
  if (own) {
    const del = document.createElement('button');
    del.type = 'button';
    del.id = 'btnDelete';
    del.textContent = 'Delete';
    tabs.appendChild(del);
  }
  article.appendChild(tabs);
  const h1 = document.createElement('h1');
  h1.id = 'wikiTitle';
  h1.tabIndex = -1;
  h1.textContent = p.title;
  article.appendChild(h1);
  const edited = editedSentence(savedWhen(p));
  if (edited || !isOwner) {
    const meta = document.createElement('p');
    meta.className = 'wiki-edited';
    if (edited) meta.append(document.createTextNode(edited));
    if (!isOwner) {
      if (edited) meta.append(document.createTextNode(' '));
      const lock = document.createElement('span');
      lock.className = 'wiki-lock';
      lock.setAttribute('role', 'img');
      lock.setAttribute('aria-label', 'This page is read-only. Only an admin can change it.');
      lock.title = 'This page is read-only. Only an admin can change it.';
      lock.innerHTML = '<svg viewBox="0 0 24 24" width="16" height="16" aria-hidden="true"><rect x="5" y="11" width="14" height="9" rx="1.5" fill="none" stroke="currentColor" stroke-width="1.8"/><path d="M8 11V8a4 4 0 0 1 8 0v3" fill="none" stroke="currentColor" stroke-width="1.8"/></svg>';
      meta.appendChild(lock);
    }
    article.appendChild(meta);
  }
  const body = document.createElement('div');
  body.className = 'wiki-body';
  body.id = 'wikiBody';
  article.appendChild(body);
  fillArticle(body, p.body, pages, p.title, { checkable: own });
  const tags = p.tags || [];
  if (tags.length) {
    const cats = document.createElement('nav');
    cats.className = 'wiki-cats';
    cats.setAttribute('aria-label', 'Categories');
    const heading = document.createElement('h2');
    heading.textContent = 'Categories';
    cats.appendChild(heading);
    const ul = document.createElement('ul');
    ul.setAttribute('role', 'list');
    tags.forEach(name => {
      const li = document.createElement('li');
      const a = document.createElement('a');
      a.href = '#/tag/' + encodeURIComponent(name);
      a.textContent = name;
      li.appendChild(a);
      ul.appendChild(li);
    });
    cats.appendChild(ul);
    article.appendChild(cats);
  }
  const links = backlinkPages(pages, p);
  const linked = document.createElement('section');
  linked.className = 'wiki-backlinks';
  const linkedHead = document.createElement('h2');
  linkedHead.textContent = 'What links here';
  linked.appendChild(linkedHead);
  if (links.length) {
    const ul = document.createElement('ul');
    links.forEach(other => {
      const li = document.createElement('li');
      const a = document.createElement('a');
      a.href = '#/page/' + other.id;
      a.textContent = other.title;
      li.appendChild(a);
      ul.appendChild(li);
    });
    linked.appendChild(ul);
  } else {
    const none = document.createElement('p');
    none.className = 'meta';
    none.textContent = 'No pages link here yet.';
    linked.appendChild(none);
  }
  article.appendChild(linked);
  el.appendChild(article);
  $('#btnPrint').onclick = () => window.print();
  if ($('#btnDelete')) $('#btnDelete').onclick = () => deletePage(p);
  if ($('#btnHistory')) $('#btnHistory').onclick = () => openHistory(p);
  if (!keepScroll) window.scrollTo(0, 0);
}
function openHistory(page) {
  const box = $('#historyList');
  if (!box) return;
  box.replaceChildren();
  const revs = page.history || [];
  if (!revs.length) {
    const p = document.createElement('p');
    p.textContent = 'No earlier versions yet. The last five saves stay here.';
    box.appendChild(p);
  }
  revs.forEach(rev => {
    const card = document.createElement('article');
    card.className = 'history-card';
    const meta = document.createElement('p');
    meta.className = 'meta';
    meta.textContent = (editedLabel(rev.t) || 'Earlier') + ' · ' + rev.title;
    card.appendChild(meta);
    const preview = document.createElement('div');
    preview.className = 'wiki-body';
    paintMarkdown(preview, rev.body, pages);
    card.appendChild(preview);
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'btn primary';
    btn.textContent = 'Restore this version';
    btn.onclick = () => restoreRevision(page.id, rev);
    card.appendChild(btn);
    box.appendChild(card);
  });
  $('#historyDialog').showModal();
}
function restoreRevision(id, rev) {
  if (!canMutate()) { toast('Only the owner can restore a version'); return; }
  const page = pages.find(p => p.id === id);
  if (!page || !rev) return;
  const oldTitle = page.title;
  rememberHistory(page);
  page.title = cleanTitle(rev.title) || page.title;
  page.body = clipBody(rev.body);
  page.tags = clipTags(rev.tags);
  page.updated = new Date().toISOString();
  if (oldTitle !== page.title) {
    pages.forEach(p => { if (p.id !== page.id) p.body = rewriteWikiLinks(p.body, oldTitle, page.title); });
    page.body = rewriteWikiLinks(page.body, oldTitle, page.title);
  }
  save();
  if (serverLive && !rulesBlocked && page.createdAt && page.author && !pendingCreates.has(page.id)) {
    shareUpdate(page.id);
    if (oldTitle !== page.title) {
      pages.forEach(p => { if (p.id !== page.id && p.createdAt && p.author) shareUpdate(p.id); });
    }
  }
  const dlg = $('#historyDialog');
  if (dlg && dlg.open) dlg.close();
  toast('Version restored');
  showPage(page.id);
}
function showEditor(id, prefill) {
  const hash = location.hash;
  if (!$('#editorView').hidden && editHash === hash && ((id && editingId === id) || (!id && !editingId))) return;
  const p = id ? pages.find(x => x.id === id) : null;
  if (id && !p) { location.hash = '#/'; return; }
  if (!canMutate()) {
    toast('Only an admin can change pages');
    location.hash = p ? '#/page/' + p.id : '#/';
    return;
  }
  editingId = p ? p.id : null;
  editHash = hash;
  $('#editorHeading').textContent = p ? 'Edit page' : 'New page';
  $('#title').value = p ? p.title : (prefill || '');
  $('#tags').value = p ? (p.tags || []).join(', ') : '';
  $('#body').value = p ? p.body : '';
  $('#btnDeleteEdit').hidden = !p;
  const templates = $('#templates');
  if (templates) templates.hidden = !!p;
  $('#homeView').hidden = true;
  $('#pageView').hidden = true;
  $('#editorView').hidden = false;
  document.body.classList.remove('show-page');
  document.title = (p ? 'Edit ' + p.title : 'New page') + ' · Wiki — Mondosupreme';
  takeSnap();
  setPreview(previewOn);
  window.scrollTo(0, 0);
  if (!p) $('#title').focus();
  else if (!p.body) $('#body').focus();
}
function previewPages() {
  const title = cleanTitle($('#title').value);
  const list = pages.filter(p => p.id !== editingId);
  if (title) list.push({ id: editingId || 'draft', title, body: '', tags: [] });
  return list;
}
function updatePreview() {
  const title = cleanTitle($('#title').value) || 'Untitled';
  $('#previewTitle').textContent = title;
  const host = $('#previewBody');
  host.classList.add('wiki-body');
  fillArticle(host, $('#body').value, previewPages(), title);
}
function setPreview(on) {
  previewOn = on;
  const btn = $('#btnPreview');
  btn.setAttribute('aria-pressed', on ? 'true' : 'false');
  btn.textContent = on ? 'Hide preview' : 'Preview';
  $('#preview').hidden = !on;
  $('#panes').classList.toggle('is-preview', on);
  if (on) updatePreview();
}
function onSave() {
  const title = cleanTitle($('#title').value);
  if (!title) { toast('Add a title'); return; }
  if (pages.some(p => p.id !== editingId && cleanTitle(p.title).toLowerCase() === title.toLowerCase())) {
    toast('A page with that title already exists');
    return;
  }
  const prev = editingId ? pages.find(p => p.id === editingId) : null;
  if (prev && !canMutate()) { toast('Only the owner can edit pages'); return; }
  const shortened = $('#body').value.length > LIMITS.body;
  let body = clipBody($('#body').value);
  const tags = clipTags($('#tags').value);
  const now = new Date().toISOString();
  const renamed = [];
  if (prev && prev.title !== title) {
    pages.forEach(p => {
      if (p.id === prev.id) return;
      const next = rewriteWikiLinks(p.body, prev.title, title);
      if (next !== p.body) { p.body = next; renamed.push(p.id); }
    });
    body = rewriteWikiLinks(body, prev.title, title);
  }
  let id = editingId;
  if (prev) {
    rememberHistory(prev);
    prev.title = title;
    prev.body = body;
    prev.tags = tags;
    prev.updated = now;
  } else {
    id = freshId(new Set(pages.map(p => p.id)));
    pages.unshift({ id, title, body, tags, created: now, updated: now, author: '', createdAt: 0, history: [] });
  }
  save();
  if (serverLive && !rulesBlocked) {
    if (prev && prev.createdAt && prev.author && !pendingCreates.has(id)) {
      shareUpdate(id);
      renamed.forEach(other => {
        const page = pages.find(p => p.id === other);
        if (page && page.createdAt && page.author) shareUpdate(other);
      });
    } else shareCreate(id);
  } else if (!prev) unsynced.add(id);
  toast(shortened ? 'Page saved, and the extra text was cut to fit.' : 'Page saved');
  skipDirty = true;
  const dest = '#/page/' + id;
  if (location.hash === dest) route();
  else location.hash = dest;
}
function deletePage(p) {
  if (!p) return;
  if (!canMutate()) { toast('Only the owner can delete pages'); return; }
  if (!confirm('Delete "' + p.title + '"?')) return;
  const onServer = !!(p.createdAt && p.author && !pendingCreates.has(p.id));
  pages = pages.filter(x => x.id !== p.id);
  pendingCreates.delete(p.id);
  unsynced.delete(p.id);
  save();
  if (onServer) shareRemove(p.id);
  toast('Page deleted');
  skipDirty = true;
  if (location.hash === '#/' || location.hash === '' || location.hash === '#') route();
  else location.hash = '#/';
}
function cancelEdit() {
  skipDirty = true;
  if (editingId && pages.some(p => p.id === editingId)) location.hash = '#/page/' + editingId;
  else if (location.hash === '#/' || location.hash === '' || location.hash === '#') route();
  else location.hash = '#/';
}
function createFromTitle(encoded) {
  let title = '';
  try { title = decodeURIComponent(encoded); } catch { title = ''; }
  title = cleanTitle(title);
  if (!title) { location.hash = '#/'; return; }
  const existing = findPage(pages, title);
  if (existing) { location.hash = '#/page/' + existing.id; return; }
  showEditor(null, title);
}
function exportJSON() {
  const blob = new Blob([JSON.stringify({ site: 'Mondosupreme.com', version: 1, exported: new Date().toISOString(), pages }, null, 2)], { type: 'application/json' });
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = 'mondosupreme-wiki-' + new Date().toISOString().slice(0, 10) + '.json';
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  toast('Backup exported');
}
function importJSON(file) {
  if (!isOwner) { toast('Only an admin can import pages'); return; }
  const rd = new FileReader();
  rd.onload = () => {
    let parsed;
    try { parsed = parseWikiBackup(JSON.parse(rd.result)); } catch { parsed = null; }
    if (!parsed) { alert("That file isn't a valid wiki backup."); return; }
    const clean = parsed.pages.map(clonePage);
    const replace = confirm('Import ' + clean.length + ' page(s).\nOK = replace all current pages\nCancel = merge with existing');
    if (!serverLive || rulesBlocked) {
      if (replace) pages = clean;
      else pages = disambiguate([...new Map([...pages, ...clean].map(p => [p.id, p])).values()]);
    } else if (!isOwner) {
      if (replace) toast('Only the owner can replace or delete pages. New ones will be added.');
      const existing = new Set(pages.map(p => p.id));
      clean.forEach(p => {
        if (existing.has(p.id) || pages.some(x => cleanTitle(x.title).toLowerCase() === cleanTitle(p.title).toLowerCase())) p.id = freshId(new Set(pages.map(x => x.id)));
        p.author = '';
        p.createdAt = 0;
        pages.unshift(p);
        shareCreate(p.id);
      });
    } else if (replace) {
      const keep = new Set(clean.map(p => p.id));
      const existing = new Map(pages.map(p => [p.id, p]));
      pages.forEach(p => { if (!keep.has(p.id) && p.createdAt && p.author) shareRemove(p.id); });
      pages = clean.map(p => {
        const prev = existing.get(p.id);
        if (prev && prev.author && prev.createdAt) return { ...p, author: prev.author, createdAt: prev.createdAt, history: p.history || prev.history || [] };
        return { ...p, author: '', createdAt: 0 };
      });
      pages.forEach(p => { if (p.createdAt && p.author) shareUpdate(p.id); else shareCreate(p.id); });
    } else {
      const existing = new Map(pages.map(p => [p.id, p]));
      clean.forEach(p => {
        const prev = existing.get(p.id);
        if (prev && prev.author && prev.createdAt) {
          const merged = { ...prev, ...p, author: prev.author, createdAt: prev.createdAt };
          const i = pages.findIndex(x => x.id === p.id);
          if (i >= 0) pages[i] = merged;
          shareUpdate(p.id);
        } else {
          if (prev || pages.some(x => cleanTitle(x.title).toLowerCase() === cleanTitle(p.title).toLowerCase())) p.id = freshId(new Set(pages.map(x => x.id)));
          p.author = '';
          p.createdAt = 0;
          pages.unshift(p);
          shareCreate(p.id);
        }
      });
    }
    save();
    toast('Imported ' + clean.length + ' page(s)');
    skipDirty = true;
    if (location.hash === '#/' || location.hash === '' || location.hash === '#') route();
    else location.hash = '#/';
  };
  rd.onerror = () => alert("That file isn't a valid wiki backup.");
  rd.readAsText(file);
}
function route() {
  const hash = location.hash || '';
  const editorOpen = $('#editorView') && !$('#editorView').hidden;
  if (editorOpen && !skipDirty && isDirty() && hash !== editHash) {
    if (!confirm('Leave without saving this page?')) {
      skipDirty = true;
      location.hash = editHash;
      return;
    }
  }
  skipDirty = false;
  if (hash === '' || hash === '#' || hash === '#/') { showHome(); return; }
  let m = hash.match(/^#\/page\/([A-Za-z0-9_-]+)$/);
  if (m) { showPage(m[1]); return; }
  m = hash.match(/^#\/edit\/([A-Za-z0-9_-]+)$/);
  if (m) { showEditor(m[1]); return; }
  if (hash === '#/new') { showEditor(null); return; }
  m = hash.match(/^#\/new\/(.+)$/);
  if (m) { createFromTitle(m[1]); return; }
  m = hash.match(/^#\/tag\/([^?#]+)$/);
  if (m) {
    let name = '';
    try { name = decodeURIComponent(m[1]); } catch { name = ''; }
    tag = clipStr(name, LIMITS.tag).toLowerCase();
    query = '';
    const search = $('#search');
    if (search) search.value = '';
    const box = $('#wikiSuggest');
    if (box) box.hidden = true;
    showHome();
    return;
  }
  showHome();
}
function paintSuggest() {
  const box = $('#wikiSuggest');
  if (!box) return;
  const q = query.trim().toLowerCase();
  box.replaceChildren();
  if (!q || ($('#homeView') && $('#homeView').hidden && $('#editorView') && !$('#editorView').hidden)) { box.hidden = true; return; }
  const hits = pages.filter(p => [p.title, p.body, ...(p.tags || [])].join('\n').toLowerCase().includes(q)).slice(0, 8);
  if (!hits.length) {
    const empty = document.createElement('p');
    empty.className = 'wiki-suggest-empty';
    const a = document.createElement('a');
    a.href = '/search/?q=' + encodeURIComponent(query.trim());
    a.textContent = 'No wiki pages match. Search the site';
    empty.appendChild(a);
    box.appendChild(empty);
    box.hidden = false;
    return;
  }
  const ul = document.createElement('ul');
  hits.forEach(page => {
    const li = document.createElement('li');
    const a = document.createElement('a');
    a.href = '#/page/' + page.id;
    a.textContent = page.title;
    li.appendChild(a);
    ul.appendChild(li);
  });
  box.appendChild(ul);
  box.hidden = false;
}
const TEMPLATES = {
  blank: '',
  howto: '# What this is\n\nA short description of the job.\n\n## What you need\n\n- One thing\n\n## Steps\n\n1. First step\n2. Next step\n\n## If it goes wrong\n\nWhat to check.\n',
  pack: '# Packing list\n\n- [ ] Passport\n- [ ] Medicine\n- [ ] Charger\n\n## Already packed\n\n- [x] Tickets\n',
  cruise: '# Trip\n\n**Ship:** \n**Dates:** \n**Port:** \n\n## Plan\n\n- [ ] Boarding documents\n- [ ] \n\n## Notes\n\nWhat we want to remember.\n'
};
function wrapSel(before, after, placeholder) {
  const el = $('#body');
  const start = el.selectionStart || 0;
  const end = el.selectionEnd || 0;
  const selected = el.value.slice(start, end) || placeholder;
  el.setRangeText(before + selected + after, start, end, 'select');
  const from = start + before.length;
  el.setSelectionRange(from, from + selected.length);
  el.focus();
  if (previewOn) updatePreview();
}
function insertLine(prefix) {
  const el = $('#body');
  const start = el.selectionStart || 0;
  const needBreak = start > 0 && el.value[start - 1] !== '\n';
  el.setRangeText((needBreak ? '\n' : '') + prefix, start, start, 'end');
  el.focus();
  if (previewOn) updatePreview();
}
function insertFmt(kind) {
  const el = $('#body');
  if (!el) return;
  if (kind === 'h1' || kind === 'h2') {
    const start = el.selectionStart || 0;
    const lineStart = el.value.lastIndexOf('\n', Math.max(0, start - 1)) + 1;
    const prefix = kind === 'h1' ? '# ' : '## ';
    if (!el.value.slice(lineStart).startsWith(prefix)) el.setRangeText(prefix, lineStart, lineStart, 'end');
    el.focus();
    if (previewOn) updatePreview();
    return;
  }
  if (kind === 'bold') wrapSel('**', '**', 'bold');
  else if (kind === 'italic') wrapSel('*', '*', 'italic');
  else if (kind === 'link') wrapSel('[[', ']]', 'Page Name');
  else if (kind === 'task') insertLine('- [ ] ');
  else if (kind === 'bullet') insertLine('- ');
  else if (kind === 'code') {
    const selected = el.value.slice(el.selectionStart || 0, el.selectionEnd || 0);
    if (selected.indexOf('\n') >= 0) wrapSel('```\n', '\n```', selected);
    else wrapSel('`', '`', 'code');
  } else if (kind === 'photo') {
    $('#photoUrl').value = '';
    $('#photoDialog').showModal();
  }
}
function applyTemplate(kind) {
  if (!Object.prototype.hasOwnProperty.call(TEMPLATES, kind)) return;
  const next = TEMPLATES[kind];
  if ($('#body').value.trim() && !confirm('Replace the page text with this starter?')) return;
  $('#body').value = next;
  if (previewOn) updatePreview();
  $('#body').focus();
}
function insertImage(url) {
  const safe = safeImage(url);
  if (!safe) { toast('Use an https image link or a JPEG photo'); return; }
  const el = $('#body');
  const start = el.selectionStart || 0;
  const chunk = (start > 0 && el.value[start - 1] !== '\n' ? '\n' : '') + '![](' + safe + ')\n';
  if (el.value.length + chunk.length > LIMITS.body) { toast('That photo is too big for this page'); return; }
  el.setRangeText(chunk, start, el.selectionEnd || start, 'end');
  el.focus();
  if (previewOn) updatePreview();
}
function shrinkJpeg(file) {
  return new Promise(resolve => {
    const url = URL.createObjectURL(file);
    const img = new Image();
    img.onload = () => {
      URL.revokeObjectURL(url);
      const sw = img.naturalWidth || img.width || 1;
      const sh = img.naturalHeight || img.height || 1;
      let maxEdge = 1000;
      let quality = 0.7;
      let data = '';
      for (let attempt = 0; attempt < 8; attempt++) {
        const scale = Math.min(1, maxEdge / Math.max(sw, sh));
        const c = document.createElement('canvas');
        c.width = Math.max(1, Math.round(sw * scale));
        c.height = Math.max(1, Math.round(sh * scale));
        const ctx = c.getContext('2d', { alpha: false });
        ctx.fillStyle = '#fff';
        ctx.fillRect(0, 0, c.width, c.height);
        ctx.drawImage(img, 0, 0, c.width, c.height);
        try { data = c.toDataURL('image/jpeg', quality); } catch { data = ''; }
        if (data && data.length <= 70000 && safeImage(data)) { resolve(data); return; }
        if (quality > 0.45) quality = Math.round((quality - 0.1) * 100) / 100;
        else maxEdge = Math.round(maxEdge * 0.75);
        if (maxEdge < 280) break;
      }
      resolve('');
    };
    img.onerror = () => { URL.revokeObjectURL(url); resolve(''); };
    img.src = url;
  });
}
function init() {
  load();
  heldPages = pages.filter(p => !isStock(p)).map(clonePage);
  const year = $('#yr');
  if (year) year.textContent = String(new Date().getFullYear());
  $('#btnNew').onclick = () => { location.hash = '#/new'; };
  $('#btnExport').onclick = exportJSON;
  $('#importFile').addEventListener('change', e => {
    if (e.target.files[0]) importJSON(e.target.files[0]);
    e.target.value = '';
  });
  $('#search').addEventListener('input', e => {
    query = e.target.value;
    if (query.trim()) tag = '';
    if (hlpMode === 'history') hlpMode = 'find';
    paintSuggest();
    if ($('#homeView') && !$('#homeView').hidden) renderHome();
  });
  $('#search').addEventListener('keydown', e => {
    if (e.key !== 'Escape') return;
    const box = $('#wikiSuggest');
    if (box) box.hidden = true;
  });
  const searchForm = $('#wikiSearchForm');
  if (searchForm) searchForm.addEventListener('submit', e => {
    e.preventDefault();
    const q = query.trim();
    if (!q) return;
    const hits = pages.filter(p => [p.title, p.body, ...(p.tags || [])].join('\n').toLowerCase().includes(q.toLowerCase()));
    if (!hits.length) {
      location.href = '/search/?q=' + encodeURIComponent(q);
      return;
    }
    tag = '';
    const box = $('#wikiSuggest');
    if (box) box.hidden = true;
    if ($('#homeView') && !$('#homeView').hidden && (location.hash === '#/' || location.hash === '' || location.hash === '#')) renderHome();
    else location.hash = '#/';
  });
  const word = document.querySelector('.wiki-word');
  if (word) word.addEventListener('click', () => {
    query = '';
    tag = '';
    const search = $('#search');
    if (search) search.value = '';
    const box = $('#wikiSuggest');
    if (box) box.hidden = true;
  });
  document.querySelectorAll('.hlp-tabs [data-mode]').forEach(button => {
    button.addEventListener('click', () => setHlp(button.dataset.mode));
  });
  $('#tagBar').addEventListener('click', e => {
    const button = e.target.closest('[data-tag]');
    if (!button) return;
    tag = tag === button.dataset.tag ? '' : button.dataset.tag;
    query = '';
    const search = $('#search');
    if (search) search.value = '';
    const box = $('#wikiSuggest');
    if (box) box.hidden = true;
    renderHome();
  });
  document.addEventListener('click', e => {
    const btn = e.target.closest && e.target.closest('.wiki-section-toggle');
    if (!btn) return;
    const panel = document.getElementById(btn.getAttribute('aria-controls'));
    if (!panel) return;
    const open = btn.getAttribute('aria-expanded') === 'true';
    panel.hidden = open ? 'until-found' : false;
    btn.setAttribute('aria-expanded', open ? 'false' : 'true');
  });
  document.addEventListener('beforematch', e => {
    const panel = e.target;
    if (!panel.classList || !panel.classList.contains('wiki-section-panel')) return;
    const toggle = panel.parentElement ? panel.parentElement.querySelector('.wiki-section-toggle') : null;
    if (toggle) toggle.setAttribute('aria-expanded', 'true');
  });
  const wideMedia = window.matchMedia('(min-width: 880px)');
  const onWide = () => {
    document.querySelectorAll('.wiki-section-panel').forEach(panel => {
      const toggle = panel.parentElement ? panel.parentElement.querySelector('.wiki-section-toggle') : null;
      const open = wideMedia.matches;
      panel.hidden = open ? false : 'until-found';
      if (toggle) toggle.setAttribute('aria-expanded', open ? 'true' : 'false');
    });
  };
  if (wideMedia.addEventListener) wideMedia.addEventListener('change', onWide);
  else if (wideMedia.addListener) wideMedia.addListener(onWide);
  $('#btnPreview').onclick = () => setPreview(!previewOn);
  $('#body').addEventListener('input', () => { if (previewOn) updatePreview(); });
  $('#title').addEventListener('input', () => { if (previewOn) updatePreview(); });
  $('#title').addEventListener('keydown', e => { if (e.key === 'Enter') e.preventDefault(); });
  $('#tags').addEventListener('keydown', e => { if (e.key === 'Enter') e.preventDefault(); });
  $('#pageForm').addEventListener('submit', e => { e.preventDefault(); onSave(); });
  $('#btnCancel').onclick = cancelEdit;
  $('#btnDeleteEdit').onclick = () => deletePage(pages.find(p => p.id === editingId));
  document.querySelectorAll('[data-fmt]').forEach(btn => {
    btn.addEventListener('click', () => insertFmt(btn.dataset.fmt));
  });
  document.querySelectorAll('[data-tmpl]').forEach(btn => {
    btn.addEventListener('click', () => applyTemplate(btn.dataset.tmpl));
  });
  $('#photoCancel').onclick = () => $('#photoDialog').close();
  $('#photoForm').addEventListener('submit', e => {
    e.preventDefault();
    const url = $('#photoUrl').value.trim();
    if (!safeImage(url)) { toast('Use an https image link'); return; }
    insertImage(url);
    $('#photoDialog').close();
  });
  $('#photoFile').addEventListener('change', async e => {
    const file = e.target.files && e.target.files[0];
    e.target.value = '';
    if (!file) return;
    const data = await shrinkJpeg(file);
    if (!data) { toast('Could not use that photo. Try a smaller JPEG.'); return; }
    insertImage(data);
    $('#photoDialog').close();
  });
  $('#historyClose').onclick = () => $('#historyDialog').close();
  $('#pageView').addEventListener('change', e => {
    const box = e.target;
    if (!box.matches || !box.matches('input[type=checkbox]')) return;
    if (!canMutate()) { box.checked = !box.checked; return; }
    const m = (location.hash || '').match(/^#\/page\/([A-Za-z0-9_-]+)$/);
    const page = m && pages.find(p => p.id === m[1]);
    if (!page) return;
    const boxes = [...$('#wikiBody').querySelectorAll('li.task input')];
    const next = toggleTask(page.body, boxes.indexOf(box));
    if (next === page.body) return;
    rememberHistory(page);
    page.body = next;
    page.updated = new Date().toISOString();
    save();
    if (serverLive && !rulesBlocked && page.createdAt && page.author && !pendingCreates.has(page.id)) shareUpdate(page.id);
    showPage(page.id, true);
  });
  const ownerBtn = $('#ownerBtn');
  if (ownerBtn) ownerBtn.onclick = () => {
    if (typeof firebase === 'undefined' || !firebase.apps || !firebase.apps.length) { toast('Shared sign-in is not available yet'); return; }
    const user = firebase.auth().currentUser;
    if (isAdminNow()) { signOutOwner(); return; }
    $('#ownerError').hidden = true;
    $('#ownerPass').value = '';
        $('#ownerDialog').showModal();
  };
  $('#ownerCancel').onclick = () => $('#ownerDialog').close();
  $('#ownerForm').addEventListener('submit', async e => {
    e.preventDefault();
    $('#ownerError').hidden = true;
    try {
      await signInOwner($('#ownerEmail').value.trim(), $('#ownerPass').value);
      $('#ownerPass').value = '';
      $('#ownerDialog').close();
    } catch (err) {
      $('#ownerPass').value = '';
      const code = String(err && err.code || '');
      $('#ownerError').textContent = code.indexOf('invalid-credential') >= 0 || code.indexOf('wrong-password') >= 0 || code.indexOf('user-not-found') >= 0
        ? 'That email or password is wrong.'
        : 'Could not sign in.';
      $('#ownerError').hidden = false;
    }
  });
  window.addEventListener('hashchange', route);
  route();
  whenFirebaseReady(connectWiki);
}
if (typeof document !== 'undefined') document.addEventListener('DOMContentLoaded', init);
if (typeof module !== 'undefined' && module.exports) {
  module.exports = { renderMarkdown, parseWikiBackup, rewriteWikiLinks, safeHref, safeImage, cleanTitle, toggleTask, headingList, backlinkPages, pageLinkNames, splitArticle };
}
})();
