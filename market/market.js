[... earlier output omitted: 887 lines, 34856 characters dropped from the start ...]
  function mailForm(item, buyer, seller, label) {
    var form = document.createElement('form');
    form.className = 'mail-form';
    form.dataset.buyer = buyer;
    form.dataset.seller = seller;
    var nameLabel = document.createElement('label');
    nameLabel.appendChild(document.createTextNode('Your name'));
    var nameInput = document.createElement('input');
    nameInput.maxLength = 24;
    nameInput.autocomplete = 'nickname';
    nameInput.value = cache.name || (item.author === (user && user.uid) ? item.seller : '') || '';
    nameLabel.appendChild(nameInput);
    var bodyLabel = document.createElement('label');
    bodyLabel.appendChild(document.createTextNode(label || 'Message the seller'));
    var bodyInput = document.createElement('textarea');
    bodyInput.maxLength = 400;
    bodyInput.rows = 3;
    bodyInput.required = true;
    bodyLabel.appendChild(bodyInput);
    var err = document.createElement('p');
    err.className = 'owner-error';
    err.hidden = true;
    var actions = document.createElement('div');
    actions.className = 'form-actions';
    var submit = document.createElement('button');
    submit.className = 'btn primary';
    submit.type = 'submit';
    submit.textContent = label || 'Send private message';
    actions.appendChild(submit);
    form.appendChild(nameLabel);
    form.appendChild(bodyLabel);
    form.appendChild(err);
    form.appendChild(actions);
    form.addEventListener('submit', function (event) {
      event.preventDefault();
      submitMail(item.id, buyer, seller, nameInput.value, bodyInput.value, err);
    });
    return form;
  }
  function setTabs() {
    document.querySelectorAll('#catTabs button').forEach(function (btn) {
      btn.setAttribute('aria-selected', btn.getAttribute('data-cat') === cat ? 'true' : 'false');
    });
  }
  function showStep(n) {
    step = n;
    document.querySelectorAll('#itemForm .step').forEach(function (el) {
      el.hidden = el.getAttribute('data-step') !== String(n);
    });
    var labels = ['Details', 'Price', 'Photos', 'Preview'];
    var label = $('#stepLabel');
    if (label) label.textContent = 'Step ' + n + ' of 4 · ' + labels[n - 1];
    $('#stepBack').hidden = n === 1;
    $('#stepNext').hidden = n === 4;
    $('#postBtn').hidden = n !== 4;
    if (n === 4) paintPreview();
  }
  function validateStep(n) {
    if (n === 1) {
      if (!cleanLine($('#postTitle').value, 80)) return formError('Add a title, up to 80 characters.');
      if (!cleanCat($('#postCat').value)) return formError('Pick a category.');
      if (!cleanCondition($('#postCondition').value)) return formError('Pick a condition.');
      if (!cleanBody($('#postBody').value, 2000)) return formError('Add a description.');
    }
    if (n === 2) {
      if (parsePrice($('#postPrice').value) == null) return formError('Enter a price from $0.00 to $1,000,000.00. Use 0 for free.');
      if (!cleanName($('#postSeller').value)) return formError('Seller name should start with a letter or number. Letters, numbers, underscores, and spaces, up to 24 characters.');
    }
    formError('');
    return true;
  }
  function paintPhotoStrip() {
    var strip = $('#photoStrip');
    var preview = $('#photoPreview');
    if (!strip) return;
    strip.textContent = '';
    photoDraft.forEach(function (src, index) {
      var thumb = document.createElement('div');
      thumb.className = 'photo-thumb';
      thumb.appendChild(photoEl(src, 'Photo ' + (index + 1), 'thumb', true));
      var remove = document.createElement('button');
      remove.type = 'button';
      remove.className = 'btn';
      remove.textContent = '×';
      remove.setAttribute('aria-label', 'Remove photo ' + (index + 1));
      remove.addEventListener('click', function () {
        photoDraft.splice(index, 1);
        paintPhotoStrip();
      });
      thumb.appendChild(remove);
      strip.appendChild(thumb);
    });
    if (preview) {
      if (photoDraft[0]) {
        preview.src = photoDraft[0];
        preview.alt = 'Selected photo';
        preview.hidden = false;
      } else {
        preview.removeAttribute('src');
        preview.hidden = true;
      }
    }
  }
  function addDraft(src) {
    var safe = safePhoto(src);
    if (!safe) return false;
    if (photoDraft.length >= 4) {
      formError('Four photos is the limit.');
      return false;
    }
    if (safe.length > PHOTO_RULE) {
      formError('That photo is too big to store. Try a smaller one.');
      return false;
    }
    photoDraft.push(safe);
    formError('');
    paintPhotoStrip();
    return true;
  }
  function paintPreview() {
    var box = $('#preview');
    if (!box) return;
    var fields = fieldsFromForm(true);
    box.textContent = '';
    if (!fields) return;
    if (photoDraft[0]) box.appendChild(photoEl(photoDraft[0], fields.title, 'detail-photo', false));
    var title = document.createElement('h3');
    title.textContent = fields.title;
    var price = document.createElement('p');
    price.className = 'detail-price';
    price.textContent = formatMoney(fields.price);
    var meta = document.createElement('p');
    meta.textContent = [CONDITIONS[fields.condition], CATS[fields.category], fields.seller, fields.location].filter(Boolean).join(' · ');
    var desc = document.createElement('div');
    desc.className = 'desc';
    desc.textContent = fields.description;
    var note = document.createElement('p');
    note.className = 'hint';
    note.textContent = photoDraft.length ? photoDraft.length + ' photo' + (photoDraft.length === 1 ? '' : 's') + ' ready.' : 'No photo yet. You can still post.';
    box.appendChild(title);
    box.appendChild(price);
    box.appendChild(meta);
    box.appendChild(desc);
    box.appendChild(note);
  }
  function showForm(id, force) {
    var painted = id || 'new';
    if (!force && $('#formView').dataset.painted === painted && !$('#formView').hidden) {
      $('#listView').hidden = true;
      $('#detailView').hidden = true;
      return;
    }
    var existing = id ? cache.items[id] : null;
    if (id && (!existing || !(isOwner || ownsItem(existing)))) {
      location.hash = existing ? '#/item/' + id : '#/';
      return;
    }
    $('#listView').hidden = true;
    $('#detailView').hidden = true;
    $('#formView').hidden = false;
    $('#formView').dataset.painted = painted;
    $('#formTitle').textContent = existing ? 'Edit listing' : 'Post an item';
    $('#postBtn').textContent = existing ? 'Save listing' : 'Post item';
    $('#itemForm').dataset.id = existing ? existing.id : '';
    $('#postTitle').value = existing ? existing.title : '';
    $('#postPrice').value = existing ? (Number(existing.price) / 100).toFixed(2) : '';
    $('#postCondition').value = existing ? canonCond(existing.condition) : '';
    $('#postCat').value = existing ? canonCat(existing.category) : '';
    $('#postSeller').value = existing ? existing.seller : (cache.name || '');
    $('#postLocation').value = existing ? (existing.location || '') : '';
    $('#postBody').value = existing ? existing.description : '';
    $('#photoUrl').value = '';
    $('#photoFile').value = '';
    photoDraft = existing ? photosOf(existing).slice(0, 4) : [];
    formError('');
    setPhotoNote('');
    paintPrice();
    paintPhotoStrip();
    showStep(1);
  }
  function setPhotoNote(text) {
    var note = $('#photoNote');
    if (!note) return;
    note.hidden = !text;
    note.textContent = text || '';
  }
  function paintPrice() {
    var el = $('#priceReadout');
    if (!el) return;
    var cents = parsePrice($('#postPrice').value);
    el.textContent = cents == null ? '' : formatMoney(cents);
  }
  function drawJpeg(img, edge, quality) {
    var scale = Math.min(1, edge / Math.max(img.width, img.height, 1));
    var w = Math.max(1, Math.round(img.width * scale));
    var h = Math.max(1, Math.round(img.height * scale));
    var canvas = document.createElement('canvas');
    canvas.width = w;
    canvas.height = h;
    var ctx = canvas.getContext('2d', { alpha: false });
    ctx.fillStyle = '#fff';
    ctx.fillRect(0, 0, w, h);
    ctx.drawImage(img, 0, 0, w, h);
    try { return canvas.toDataURL('image/jpeg', quality); } catch (e) { return ''; }
  }
  function shrinkFile(file) {
    return new Promise(function (resolve, reject) {
      var reader = new FileReader();
      reader.onerror = function () { reject(new Error('photo')); };
      reader.onload = function () {
        var img = new Image();
        img.onload = function () {
          var edge = 720;
          var quality = 0.72;
          var data = '';
          var i;
          for (i = 0; i < 12; i++) {
            data = drawJpeg(img, edge, quality);
            if (data && data.length <= PHOTO_MAX && PHOTO_RE.test(data)) {
              resolve(data);
              return;
            }
            if (quality > 0.42) quality = Math.round((quality - 0.1) * 100) / 100;
            else edge = Math.max(160, Math.round(edge * 0.75));
            if (edge <= 160 && quality <= 0.42) break;
          }
          reject(new Error('photo'));
        };
        img.onerror = function () { reject(new Error('photo')); };
        img.src = String(reader.result || '');
      };
      reader.readAsDataURL(file);
    });
  }
  function fieldsFromForm(silent) {
    var title = cleanLine($('#postTitle').value, 80);
    if (!title) return silent ? null : formError('Add a title, up to 80 characters.');
    var price = parsePrice($('#postPrice').value);
    if (price == null) return silent ? null : formError('Enter a price from $0.00 to $1,000,000.00. Use 0 for free.');
    var condition = cleanCondition($('#postCondition').value);
    if (!condition) return silent ? null : formError('Pick a condition.');
    var category = cleanCat($('#postCat').value);
    if (!category) return silent ? null : formError('Pick a category.');
    var seller = cleanName($('#postSeller').value);
    if (!seller) return silent ? null : formError('Seller name should start with a letter or number. Letters, numbers, underscores, and spaces, up to 24 characters.');
    var location = cleanLine($('#postLocation').value, 80);
    var description = cleanBody($('#postBody').value, 2000);
    if (!description) return silent ? null : formError('Add a description.');
    if (!silent) formError('');
    return { title: title, price: price, condition: condition, category: category, seller: seller, location: location, description: description, photos: photoDraft.slice(0, 4) };
  }
  function dayStamp() { return Math.floor(Date.now() / DAY_MS) * DAY_MS; }
  function takeQuota() {
    var day = dayStamp();
    var q = cache.quota || { n: 0, day: 0 };
    var n = q.day === day ? Number(q.n) + 1 : 1;
    if (!isOwner && n > DAILY) {
      var err = new Error('Daily limit reached (24 listings and questions).');
      err.code = 'quota';
      throw err;
    }
    var wait = RATE_MS - (Date.now() - (cache.lastPost || 0));
    return { n: n, day: day, wait: !isOwner && wait > 0 ? wait : 0 };
  }
  function rememberQuota(q) {
    cache.lastPost = Date.now();
    if (!q || isOwner) return;
    cache.quota = { n: q.n, day: q.day };
  }
  function baseRecord(fields, existing) {
    var photos = (fields.photos || []).slice(0, 4);
    var status = existing ? statusOf(existing) : 'active';
    return scrubItem({
      id: existing ? existing.id : makeId(),
      title: fields.title,
      price: fields.price,
      condition: fields.condition,
      category: fields.category,
      location: fields.location,
      description: fields.description,
      seller: fields.seller,
      photo: photos[0] || '',
      photos: photos,
      author: existing && existing.author ? existing.author : (user ? user.uid : 'local'),
      createdAt: existing && existing.createdAt ? existing.createdAt : Date.now(),
      updatedAt: Date.now(),
      sold: status === 'sold',
      status: status,
      featured: existing ? !!existing.featured : false,
      official: existing ? !!existing.official : !!isOwner,
      localOnly: true,
      pendingSync: !existing || !existing.sample,
      sample: existing ? !!existing.sample : false
    });
  }
  function wirePayload(record, quota, fresh) {
    var photos = {};
    photosOf(record).forEach(function (src, index) { photos[String(index)] = src; });
    var status = statusOf(record);
    var payload = {
      title: record.title,
      price: record.price,
      condition: canonCond(record.condition),
      category: canonCat(record.category),
      location: record.location || '',
      description: record.description,
      seller: record.seller,
      photo: photos['0'] || '',
      photos: photos,
      status: status,
      author: record.author,
      createdAt: fresh ? firebase.database.ServerValue.TIMESTAMP : record.createdAt,
      updatedAt: firebase.database.ServerValue.TIMESTAMP,
      sold: status === 'sold',
      featured: !!record.featured,
      official: !!record.official
    };
    if (quota) {
      payload.seq = quota.n;
      payload.day = quota.day;
      payload.sold = false;
      payload.status = 'active';
      payload.featured = false;
      payload.official = false;
    }
    return payload;
  }
  async function serverQuota() {
    var day = dayStamp();
    var n = 1;
    var snap = await firebase.database().ref('market/c/' + user.uid).once('value');
    var cur = snap.val();
    if (cur && cur.day === day) n = Number(cur.n) + 1;
    if (n > DAILY) {
      var err = new Error('Daily limit reached (24 listings and questions).');
      err.code = 'quota';
      throw err;
    }
    var wait = RATE_MS - (Date.now() - (cache.lastPost || 0));
    if (wait > 0) await sleep(wait);
    return { n: n, day: day };
  }
  async function rulesMissing() {
    try {
      await firebase.database().ref('market/items').limitToFirst(1).once('value');
      return false;
    } catch (e) { return denied(e); }
  }
  function keepLocal(record) {
    cache.items[record.id] = record;
    var kept = save();
    toast(kept ? (rulesBlocked ? 'Saved on this device until Firebase rules are published.' : 'Saved on this device.') : 'This browser is full. Remove an older photo listing.');
  }
  async function submitItem(event) {
    event.preventDefault();
    if (posting) return;
    if (step < 4) {
      if (!validateStep(step)) return;
      showStep(step + 1);
      return;
    }
    var fields = fieldsFromForm();
    if (!fields) { showStep(1); return; }
    var editing = $('#itemForm').dataset.id || '';
    var existing = editing ? cache.items[editing] : null;
    if (editing && (!existing || !(isOwner || ownsItem(existing)))) { formError('Only the seller can edit this listing.'); return; }
    if (fields.photos.some(function (src) { return src && src.length > PHOTO_RULE; })) {
      formError('That photo is too big to store. Try a smaller one.');
      return;
    }
    posting = true;
    $('#postBtn').disabled = true;
    try {
      cache.name = fields.seller;
      if (existing && !existing.localOnly && readsOk && user) {
        await patchItem(existing.id, fields);
        location.hash = '#/item/' + existing.id;
        return;
      }
      var record = baseRecord(fields, existing);
      if (existing && existing.sample) record.sample = true;
      if (!readsOk || !user || record.sample || (existing && existing.localOnly)) {
        if (!existing) {
          var localQuota = takeQuota();
          if (localQuota.wait) await sleep(localQuota.wait);
          rememberQuota(localQuota);
        }
        record.pendingSync = !record.sample;
        keepLocal(record);
        location.hash = '#/item/' + record.id;
        return;
      }
      var quota = isOwner ? null : await serverQuota();
      record.author = user.uid;
      record.official = !!isOwner;
      var updates = {};
      updates['market/items/' + record.id] = wirePayload(record, quota, true);
      if (!isOwner) {
        updates['market/rate/' + user.uid] = firebase.database.ServerValue.TIMESTAMP;
        updates['market/c/' + user.uid] = { n: quota.n, day: quota.day };
      }
      await firebase.database().ref().update(updates);
      record.localOnly = false;
      record.pendingSync = false;
      cache.items[record.id] = record;
      rememberQuota(quota);
      if (!save()) toast('Posted online. This browser could not keep a copy.');
      else toast('Posted.');
      location.hash = '#/item/' + record.id;
    } catch (err) {
      if (err && err.code === 'quota') { formError(err.message); return; }
      if (denied(err) && await rulesMissing()) {
        showBanner();
        readsOk = false;
        var fallback = baseRecord(fields, existing);
        if (!existing) {
          try { rememberQuota(takeQuota()); } catch (e) { formError(e.message); return; }
        }
        keepLocal(fallback);
        location.hash = '#/item/' + fallback.id;
        return;
      }
      if (denied(err)) {
        showBanner();
        var local = baseRecord(fields, existing);
        if (!existing) {
          try {
            var q = takeQuota();
            if (q.wait) await sleep(q.wait);
            rememberQuota(q);
          } catch (e) { formError(e.message); return; }
        }
        keepLocal(local);
        location.hash = '#/item/' + local.id;
        return;
      }
      formError('Could not post. Wait a few seconds and try again.');
    } finally {
      posting = false;
      var btn = $('#postBtn');
      if (btn) btn.disabled = false;
    }
  }
  async function submitOffer(lid) {
    if (posting) return;
    var item = cache.items[lid];
    var errEl = $('#offerError');
    if (!item || statusOf(item) === 'sold') { toast('This listing is sold.'); return; }
    var name = cleanName($('#offerName').value);
    if (!name) { errEl.textContent = 'Name should start with a letter or number. Letters, numbers, underscores, and spaces, up to 24 characters.'; errEl.hidden = false; return; }
    var body = cleanBody($('#offerBody').value, 400).replace(/[\r\n]+/g, ' ').trim();
    if (!body) { errEl.textContent = 'Write a question or an offer.'; errEl.hidden = false; return; }
    if (body.length > 400) { errEl.textContent = 'Keep it to 400 characters.'; errEl.hidden = false; return; }
    var kind = $('#offerKind').value === 'offer' ? 'offer' : 'question';
    errEl.hidden = true;
    cache.name = name;
    var id = makeId();
    var record = { id: id, kind: kind, name: name, body: body, author: user ? user.uid : 'local', createdAt: Date.now(), localOnly: true, pendingSync: true };
    posting = true;
    $('#offerBtn').disabled = true;
    try {
      if (item.localOnly || item.sample || !readsOk || !user) {
        var localQuota = takeQuota();
        if (localQuota.wait) await sleep(localQuota.wait);
        if (!cache.offers[lid]) cache.offers[lid] = {};
        cache.offers[lid][id] = record;
        rememberQuota(localQuota);
        save();
        toast(rulesBlocked ? 'Saved on this device until Firebase rules are published.' : 'Saved on this device.');
        showDetail(lid, true);
        return;
      }
      var quota = isOwner ? null : await serverQuota();
      var payload = {
        kind: kind,
        name: name,
        body: body,
        author: user.uid,
        createdAt: firebase.database.ServerValue.TIMESTAMP
      };
      var updates = {};
      updates['market/offers/' + lid + '/' + id] = payload;
      if (!isOwner) {
        payload.seq = quota.n;
        payload.day = quota.day;
        updates['market/rate/' + user.uid] = firebase.database.ServerValue.TIMESTAMP;
        updates['market/c/' + user.uid] = { n: quota.n, day: quota.day };
      }
      await firebase.database().ref().update(updates);
      record.author = user.uid;
      record.localOnly = false;
      record.pendingSync = false;
      if (!cache.offers[lid]) cache.offers[lid] = {};
      cache.offers[lid][id] = record;
      rememberQuota(quota);
      save();
      toast(kind === 'offer' ? 'Offer posted.' : 'Question posted.');
      showDetail(lid, true);
    } catch (err) {
      if (err && err.code === 'quota') { toast(err.message); return; }
      if (denied(err)) {
        showBanner();
        readsOk = false;
        if (!cache.offers[lid]) cache.offers[lid] = {};
        cache.offers[lid][id] = record;
        save();
        toast('Saved on this device until Firebase rules are published.');
        showDetail(lid, true);
        return;
      }
      toast('Could not post that. Wait a few seconds and try again.');
    } finally {
      posting = false;
      var btn = $('#offerBtn');
      if (btn) btn.disabled = false;
    }
  }
  async function submitMail(lid, buyer, seller, nameRaw, bodyRaw, errEl) {
    if (posting) return;
    var item = cache.items[lid];
    if (!item || statusOf(item) === 'sold') { toast('This listing is sold.'); return; }
    if (!user) { toast('Sign-in is still starting.'); return; }
    var name = cleanName(nameRaw);
    if (!name) { errEl.textContent = 'Name should start with a letter or number. Letters, numbers, underscores, and spaces, up to 24 characters.'; errEl.hidden = false; return; }
    var body = cleanBody(bodyRaw, 400).replace(/[\r\n]+/g, ' ').trim();
    if (!body) { errEl.textContent = 'Write a short message.'; errEl.hidden = false; return; }
    if (buyer !== user.uid && seller !== user.uid) { errEl.textContent = 'Only the buyer and the seller can use this thread.'; errEl.hidden = false; return; }
    errEl.hidden = true;
    cache.name = name;
    var id = makeId();
    var record = { id: id, lid: lid, buyer: buyer, seller: seller, name: name, body: body, createdAt: Date.now(), localOnly: true };
    posting = true;
    try {
      var remoteSeller = item.author && item.author !== 'local' && !item.sample && !item.localOnly;
      if (!remoteSeller || !readsOk) {
        var localQuota = takeQuota();
        if (localQuota.wait) await sleep(localQuota.wait);
        cache.mail[id] = record;
        rememberQuota(localQuota);
        save();
        toast('Saved on this device.');
        showDetail(lid, true);
        return;
      }
      var quota = isOwner ? null : await serverQuota();
      var payload = {
        lid: lid,
        buyer: buyer,
        seller: seller,
        name: name,
        body: body,
        createdAt: firebase.database.ServerValue.TIMESTAMP
      };
      var updates = {};
      updates['market/mail/' + buyer + '/' + id] = payload;
      if (seller !== buyer) updates['market/mail/' + seller + '/' + id] = payload;
      if (!isOwner && quota) {
        updates['market/rate/' + user.uid] = firebase.database.ServerValue.TIMESTAMP;
        updates['market/c/' + user.uid] = { n: quota.n, day: quota.day };
      }
      await firebase.database().ref().update(updates);
      record.localOnly = false;
      inbox[id] = record;
      delete cache.mail[id];
      rememberQuota(quota);
      save();
      toast('Message sent.');
      showDetail(lid, true);
    } catch (err) {
      if (err && err.code === 'quota') { toast(err.message); return; }
      if (denied(err)) {
        mailBlocked = true;
        var q2 = null;
        try { q2 = takeQuota(); } catch (e) { toast(e.message); return; }
        if (q2.wait) await sleep(q2.wait);
        cache.mail[id] = record;
        rememberQuota(q2);
        save();
        toast('Saved on this device until Firebase rules are published.');
        showDetail(lid, true);
        return;
      }
      toast('Could not send that. Wait a few seconds and try again.');
    } finally { posting = false; }
  }
  async function patchItem(id, changes) {
    var item = cache.items[id];
    if (!item || !(isOwner || ownsItem(item))) return;
    if (!isOwner) {
      changes = Object.assign({}, changes, {
        featured: !!item.featured,
        official: !!item.official,
        author: item.author,
        createdAt: item.createdAt
      });
    }
    if (changes.photos) {
      changes.photo = changes.photos[0] || '';
    }
    if (changes.status) changes.sold = changes.status === 'sold';
    if (changes.sold === true) changes.status = 'sold';
    if (changes.sold === false && changes.status !== 'pending') changes.status = changes.status || 'active';
    var next = scrubItem(Object.assign({}, item, changes, { updatedAt: Date.now(), id: id }));
    delete next.contact;
    if (item.localOnly || item.sample || !readsOk || !user) {
      cache.items[id] = next;
      save();
      return;
    }
    var payload = wirePayload(next, null, false);
    payload.author = item.author;
    payload.createdAt = item.createdAt;
    try {
      await firebase.database().ref('market/items/' + id).set(payload);
      next.localOnly = false;
      cache.items[id] = next;
      save();
    } catch (e) {
      if (denied(e)) showBanner();
      toast('Could not save that change.');
      throw e;
    }
  }
  async function shareItem(id) {
    var item = cache.items[id];
    if (!item) return;
    var url = location.origin + '/market/#/item/' + encodeURIComponent(id);
    var data = { title: item.title, text: item.title + ' · ' + formatMoney(item.price), url: url };
    if (navigator.share) {
      try { await navigator.share(data); return; } catch (e) {
        if (e && e.name === 'AbortError') return;
      }
    }
    if (navigator.clipboard && navigator.clipboard.writeText) {
      try { await navigator.clipboard.writeText(url); toast('Link copied.'); return; } catch (e) {}
    }
    toast('Copy this link: ' + url);
  }
  async function onTool(act, id, extra) {
    if (act === 'share') { shareItem(id); return; }
    if (act === 'edit' || act === 'sold' || act === 'pending' || act === 'delete') {
      var owned = cache.items[id];
      if (!owned || !(isOwner || ownsItem(owned))) return;
    } else if (act !== 'edit-offer' && act !== 'delete-offer' && !isOwner) return;
    if (act === 'edit') { location.hash = '#/edit/' + id; return; }
    if (act === 'sold' || act === 'pending' || act === 'feature') {
      var item = cache.items[id];
      if (!item) return;
      var changes;
      if (act === 'feature') changes = { featured: !item.featured };
      else if (act === 'pending') changes = statusOf(item) === 'pending' ? { status: 'active', sold: false } : { status: 'pending', sold: false };
      else changes = statusOf(item) === 'sold' ? { status: 'active', sold: false } : { status: 'sold', sold: true };
      try { await patchItem(id, changes); } catch (e) { return; }
      render(true);
      return;
    }
    if (act === 'delete') {
      if (!confirm('Delete this listing and its questions?')) return;
      var doomed = cache.items[id];
      if (!doomed) return;
      if (!doomed.localOnly && !doomed.sample && readsOk && user) {
        var updates = {};
        updates['market/items/' + id] = null;
        Object.keys(offerBag(id)).forEach(function (oid) {
          if (!offerBag(id)[oid].localOnly) updates['market/offers/' + id + '/' + oid] = null;
        });
        try { await firebase.database().ref().update(updates); }
        catch (e) { toast('Could not delete that listing.'); return; }
      }
      delete cache.items[id];
      delete cache.offers[id];
      save();
      location.hash = '#/';
      return;
    }
    if (act === 'delete-offer') {
      var bag = cache.offers[extra] || {};
      var row = bag[id];
      if (!row || !(isOwner || (user && row.author === user.uid))) return;
      if (!confirm('Delete this question or offer?')) return;
      if (row && !row.localOnly && readsOk && user) {
        try { await firebase.database().ref('market/offers/' + extra + '/' + id).set(null); }
        catch (e) { toast('Could not delete that.'); return; }
      }
      if (cache.offers[extra]) delete cache.offers[extra][id];
      save();
      render(true);
      return;
    }
    if (act === 'edit-offer') {
      var current = (cache.offers[extra] || {})[id];
      if (!current || !(isOwner || (user && current.author === user.uid))) return;
      var nextBody = prompt('Edit question or offer', current.body);
      if (nextBody == null) return;
      var body = cleanBody(nextBody, 400).replace(/[\r\n]+/g, ' ').trim();
      if (!body) { toast('That cannot be empty.'); return; }
      if (current.localOnly || !readsOk || !user) {
        current.body = body;
        save();
        render(true);
        return;
      }
      try {
        await firebase.database().ref('market/offers/' + extra + '/' + id).set({
          kind: current.kind === 'offer' ? 'offer' : 'question',
          name: current.name,
          body: body,
          author: current.author,
          createdAt: current.createdAt
        });
        current.body = body;
        save();
        render(true);
      } catch (e) { toast('Could not edit that.'); }
    }
  }
  function mirror() {
    if (!readsOk) return;
    if (gotItems) {
      var items = {};
      Object.keys(serverItems || {}).forEach(function (id) {
        if (!ID_RE.test(id) || !serverItems[id] || !serverItems[id].title) return;
        items[id] = scrubItem(Object.assign({ id: id, localOnly: false, pendingSync: false, sample: false }, serverItems[id]));
        delete items[id].contact;
      });
      Object.keys(cache.items || {}).forEach(function (id) {
        var item = cache.items[id];
        if (item && item.localOnly && !items[id]) items[id] = scrubItem(item);
      });
      cache.items = items;
    }
    if (gotOffers) {
      var offers = {};
      Object.keys(serverOffers || {}).forEach(function (lid) {
        if (!ID_RE.test(lid)) return;
        offers[lid] = {};
        var bag = serverOffers[lid] || {};
        Object.keys(bag).forEach(function (id) {
          if (!ID_RE.test(id) || !bag[id] || !bag[id].body) return;
          offers[lid][id] = Object.assign({ id: id, localOnly: false, pendingSync: false }, bag[id]);
        });
      });
      Object.keys(cache.offers || {}).forEach(function (lid) {
        var bag = cache.offers[lid] || {};
        Object.keys(bag).forEach(function (id) {
          var row = bag[id];
          if (row && row.localOnly && !(offers[lid] && offers[lid][id])) {
            if (!offers[lid]) offers[lid] = {};
            offers[lid][id] = row;
          }
        });
      });
      cache.offers = offers;
    }
    save();
  }
  async function flushPending() {
    if (flushPending.running || !readsOk || !user) return;
    flushPending.running = true;
    try {
      var pending = Object.keys(cache.items).map(function (id) { return cache.items[id]; }).filter(function (item) {
        return item && item.pendingSync && item.localOnly && !item.sample;
      });
      for (var i = 0; i < pending.length; i++) {
        var item = pending[i];
        if (item.author && item.author !== 'local' && item.author !== user.uid) continue;
        try {
          var quota = isOwner ? null : await serverQuota();
          item.author = user.uid;
          if (isOwner) item.official = true;
          var updates = {};
          updates['market/items/' + item.id] = wirePayload(item, quota, true);
          if (!isOwner) {
            updates['market/rate/' + user.uid] = firebase.database.ServerValue.TIMESTAMP;
            updates['market/c/' + user.uid] = { n: quota.n, day: quota.day };
          }
          await firebase.database().ref().update(updates);
          item.localOnly = false;
          item.pendingSync = false;
          rememberQuota(quota);
          save();
        } catch (e) {
          if (denied(e)) showBanner();
          break;
        }
      }
    } finally { flushPending.running = false; }
  }
  function listen() {
    if (!user || listenedUid === user.uid) return;
    var db = firebase.database();
    if (listenedUid) {
      db.ref('market/items').off();
      db.ref('market/offers').off();
    }
    listenedUid = user.uid;
    var note = function () { mirror(); render(); if (readsOk) flushPending(); };
    db.ref('market/items').on('value', function (snap) {
      serverItems = snap.val() || {};
      gotItems = true;
      readsOk = true;
      hideBanner();
      note();
    }, function (err) {
      if (denied(err)) { readsOk = false; showBanner(); }
      render();
    });
    db.ref('market/offers').on('value', function (snap) {
      serverOffers = snap.val() || {};
      gotOffers = true;
      if (!rulesBlocked) readsOk = true;
      note();
    }, function (err) {
      if (denied(err)) { readsOk = false; showBanner(); }
      render();
    });
    listenMail();
  }
  function listenMail() {
    if (!user || mailUid === user.uid) return;
    var db = firebase.database();
    if (mailUid) db.ref('market/mail/' + mailUid).off();
    mailUid = user.uid;
    inbox = {};
    db.ref('market/mail/' + user.uid).on('value', function (snap) {
      var next = {};
      var val = snap.val() || {};
      Object.keys(val).forEach(function (id) {
        if (!ID_RE.test(id) || !val[id] || !val[id].body) return;
        if (val[id].buyer !== user.uid && val[id].seller !== user.uid) return;
        next[id] = val[id];
      });
      inbox = next;
      mailBlocked = false;
      render();
    }, function (err) {
      if (denied(err)) mailBlocked = true;
    });
  }
  function connect() {
    var config = window.MONDO_BOARD_CONFIG;
    if (typeof firebase === 'undefined' || !config || !config.apiKey || !config.databaseURL) return;
    try { if (!firebase.apps.length) firebase.initializeApp(config); } catch (e) { return; }
    firebase.auth().onAuthStateChanged(function (next) {
      if (!next) {
        user = null;
        isOwner = false;
        inbox = {};
        clearTimeout(anonTimer);
        anonTimer = setTimeout(function () {
          if (firebase.auth().currentUser) return;
          firebase.auth().signInAnonymously().catch(function () { showBanner(); });
        }, 600);
        render();
        return;
      }
      clearTimeout(anonTimer);
      user = next;
      isOwner = isAdminNow();
      if (!connect.ownerListen) {
        connect.ownerListen = true;
        document.addEventListener('mondo-owner', function () {
          var on = isAdminNow();
          if (on === isOwner) return;
          isOwner = on;
          render();
        });
      }
      listen();
      render();
    });
  }
  function render(force) {
    var ownerBtn = $('#ownerBtn');
    if (ownerBtn && !window.MONDO_MEMBER) ownerBtn.textContent = isOwner ? 'Sign out' : 'Owner sign in';
    var where = route();
    var active = document.activeElement;
    var typing = active && active.closest && (active.closest('#itemForm') || active.closest('#offerForm') || active.closest('.mail-form'));
    if (where.view === 'new' || where.view === 'edit') {
      if (!(typing && active.closest('#itemForm'))) showForm(where.view === 'edit' ? where.id : '', force);
      return;
    }
    if (where.view === 'item') {
      if (!typing) showDetail(where.id, force);
      return;
    }
    showList();
  }
  function boot() {
    seed();
    scrubAll();
    var year = $('#yr');
    if (year) year.textContent = String(new Date().getFullYear());
    $('#search').addEventListener('input', function () { query = $('#search').value; paintRows(); });
    $('#sort').addEventListener('change', function () { sort = $('#sort').value; paintRows(); });
    $('#condFilter').addEventListener('change', function () {
      cond = $('#condFilter').value;
      if (!CONDITIONS[cond]) cond = 'all';
      paintRows();
    });
    $('#priceMin').addEventListener('input', function () {
      priceMin = formatPriceInput($('#priceMin').value);
      if (priceMin !== $('#priceMin').value) $('#priceMin').value = priceMin;
      paintRows();
    });
    $('#priceMax').addEventListener('input', function () {
      priceMax = formatPriceInput($('#priceMax').value);
      if (priceMax !== $('#priceMax').value) $('#priceMax').value = priceMax;
      paintRows();
    });
    $('#catTabs').addEventListener('click', function (event) {
      var btn = event.target.closest('button[data-cat]');
      if (!btn) return;
      cat = btn.getAttribute('data-cat') || 'all';
      if (!CATS[cat] && cat !== 'all') cat = 'all';
      setTabs();
      paintRows();
    });
    $('#itemForm').addEventListener('submit', submitItem);
    $('#stepNext').addEventListener('click', function () {
      if (!validateStep(step)) return;
      showStep(Math.min(4, step + 1));
    });
    $('#stepBack').addEventListener('click', function () {
      formError('');
      showStep(Math.max(1, step - 1));
    });
    $('#postPrice').addEventListener('input', function () {
      var next = formatPriceInput($('#postPrice').value);
      if (next !== $('#postPrice').value) $('#postPrice').value = next;
      paintPrice();
    });
    $('#postPrice').addEventListener('blur', function () {
      var cents = parsePrice($('#postPrice').value);
      if (cents != null) $('#postPrice').value = (cents / 100).toFixed(2);
      paintPrice();
    });
    $('#photoFile').addEventListener('change', function () {
      var files = $('#photoFile').files ? Array.prototype.slice.call($('#photoFile').files) : [];
      if (!files.length) return;
      setPhotoNote('Resizing photo…');
      var chain = Promise.resolve();
      files.forEach(function (file) {
        chain = chain.then(function () {
          if (photoDraft.length >= 4) return;
          return shrinkFile(file).then(function (data) { addDraft(data); });
        });
      });
      chain.then(function () {
        setPhotoNote(photoDraft.length ? 'Photo ready.' : '');
        $('#photoFile').value = '';
      }).catch(function () {
        setPhotoNote('');
        formError('That photo is too big to store. Try a smaller one.');
      });
    });
    $('#addPhotoUrl').addEventListener('click', function () {
      var href = safeHttps($('#photoUrl').value.trim());
      if (!href) { formError('Photo URLs have to start with https://'); return; }
      if (addDraft(href)) {
        $('#photoUrl').value = '';
        setPhotoNote('Photo ready.');
      }
    });
    document.body.addEventListener('click', function (event) {
      var btn = event.target.closest('[data-act]');
      if (!btn) return;
      onTool(btn.getAttribute('data-act'), btn.getAttribute('data-id'), btn.getAttribute('data-extra'));
    });
    $('#ownerBtn').addEventListener('click', function () {
      if (typeof firebase === 'undefined' || !firebase.apps.length) { toast('Shared sign-in is not available yet'); return; }
      if (isAdminNow()) {
        firebase.auth().signOut();
        return;
      }
      $('#ownerError').hidden = true;
      $('#ownerPass').value = '';
      $('#ownerDialog').showModal();
    });
    $('#ownerCancel').addEventListener('click', function () { $('#ownerDialog').close(); });
    $('#ownerForm').addEventListener('submit', function (event) {
      event.preventDefault();
      $('#ownerError').hidden = true;
      firebase.auth().signInWithEmailAndPassword($('#ownerEmail').value.trim(), $('#ownerPass').value).then(function () {
        $('#ownerPass').value = '';
        $('#ownerDialog').close();
      }).catch(function () {
        $('#ownerPass').value = '';
        $('#ownerError').textContent = 'That email or password is wrong.';
        $('#ownerError').hidden = false;
      });
    });
    window.addEventListener('hashchange', function () { render(true); });
    whenFirebaseReady(connect);
    render();
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot);
  else boot();
})();
