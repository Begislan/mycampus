(function () {
  'use strict';
  var root = document.getElementById('app');
  var ov = document.getElementById('ov'), box = document.getElementById('box'), toastEl = document.getElementById('toast');
  var D = root.dataset;
  var POLL_MS = 3000;

  var S = { data: null, raw: '', composer: null, drafts: {}, modalCardId: null, offline: false };
  var seq = 0, applied = 0, toastTimer = null, failures = 0;

  /* ---------- вспомогательное ---------- */
  function h(tag, attrs) {
    var e = document.createElement(tag);
    if (attrs) {
      for (var k in attrs) {
        var v = attrs[k];
        if (v == null || v === false) continue;
        if (k === 'class') e.className = v;
        else if (k === 'text') e.textContent = v;
        else if (k.slice(0, 2) === 'on') e.addEventListener(k.slice(2), v);
        else if (k === 'value') e.value = v;
        else e.setAttribute(k, v === true ? '' : v);
      }
    }
    var add = function (c) {
      if (c == null || c === false) return;
      if (Array.isArray(c)) { c.forEach(add); return; }
      e.append(c.nodeType ? c : document.createTextNode(String(c)));
    };
    for (var i = 2; i < arguments.length; i++) add(arguments[i]);
    return e;
  }
  function toast(msg) {
    toastEl.textContent = msg;
    toastEl.classList.add('show');
    clearTimeout(toastTimer);
    toastTimer = setTimeout(function () { toastEl.classList.remove('show'); }, 3500);
  }
  var PENCIL = '<svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 20h9"/><path d="M16.5 3.5a2.1 2.1 0 013 3L7 19l-4 1 1-4z"/></svg>';

  /* ---------- запросы к серверу ---------- */
  function api(method, url, body) {
    var mySeq = ++seq;
    var opts = { method: method, credentials: 'same-origin', headers: { 'X-CSRFToken': D.csrf, 'Accept': 'application/json' } };
    if (body !== undefined) { opts.headers['Content-Type'] = 'application/json'; opts.body = JSON.stringify(body); }
    return fetch(url, opts).then(function (r) {
      return r.json().catch(function () { return {}; }).then(function (j) {
        if (r.status === 403 && /присоединитесь/.test(j.error || '')) { location.reload(); throw new Error('session'); }
        if (!r.ok) { var err = new Error(j.error || 'Ошибка сервера'); err.handled = true; throw err; }
        return { data: j, seq: mySeq };
      });
    });
  }
  function apply(res) {
    if (res.seq < applied) return;   // ответ устарел: позже уже был другой
    applied = res.seq;
    if (res.data.deleted) { location.href = D.homeUrl; return; }
    var raw = JSON.stringify(res.data);
    var wasOffline = S.offline;
    S.offline = false; failures = 0;
    if (raw === S.raw) { if (wasOffline) render(); return; }
    S.raw = raw; S.data = res.data;
    if (S.modalCardId && !findCard(S.modalCardId)) closeModal();
    render();
  }
  function act(method, url, body, onDone) {
    return api(method, url, body).then(function (res) { apply(res); if (onDone) onDone(); })
      .catch(function (e) { if (e.handled) toast(e.message); else if (e.message !== 'session') toast('Нет связи с сервером. Попробуйте ещё раз.'); });
  }
  function poll() {
    if (document.hidden) return;
    api('GET', D.stateUrl).then(apply).catch(function (e) {
      if (e.message === 'session') return;
      if (++failures >= 2 && !S.offline) { S.offline = true; render(); }
    });
  }
  function cardUrl(id) { return D.cardUrl.replace(/\/0\/$/, '/' + id + '/'); }

  /* ---------- сохранение состояния интерфейса при перерисовке ---------- */
  function capture() {
    var ui = { ae: null, left: 0, lists: {} };
    var a = document.activeElement;
    if (a && a.id && root.contains(a)) ui.ae = { id: a.id, s: a.selectionStart, e: a.selectionEnd };
    var sc = root.querySelector('.scroller'); if (sc) ui.left = sc.scrollLeft;
    root.querySelectorAll('.cards').forEach(function (n) { ui.lists[n.getAttribute('data-col')] = n.scrollTop; });
    return ui;
  }
  function restore(ui) {
    var sc = root.querySelector('.scroller'); if (sc) sc.scrollLeft = ui.left;
    root.querySelectorAll('.cards').forEach(function (n) { var t = ui.lists[n.getAttribute('data-col')]; if (t) n.scrollTop = t; });
    if (ui.ae) {
      var n = document.getElementById(ui.ae.id);
      if (n && root.contains(n)) { n.focus(); try { n.setSelectionRange(ui.ae.s, ui.ae.e); } catch (e) {} }
    }
  }

  /* ---------- модальные окна ---------- */
  function openModal(title, body) {
    box.replaceChildren(
      h('div', { class: 'm-head' }, h('h2', { id: 'm-title', text: title }), h('button', { class: 'icon-btn', 'aria-label': 'Закрыть', onclick: closeModal }, '✕')),
      body);
    ov.hidden = false;
    var f = box.querySelector('textarea,input:not([readonly])'); if (f) f.focus();
  }
  function closeModal() { ov.hidden = true; box.replaceChildren(); S.modalCardId = null; }
  ov.addEventListener('mousedown', function (e) { if (e.target === ov) closeModal(); });
  document.addEventListener('keydown', function (e) { if (e.key === 'Escape' && !ov.hidden) closeModal(); });

  function twoStep(label, confirmLabel, cls, action) {
    var armed = false;
    var b = h('button', { class: 'btn ' + (cls || 'danger'), type: 'button' }, label);
    b.addEventListener('click', function () {
      if (!armed) { armed = true; b.textContent = confirmLabel; setTimeout(function () { armed = false; b.textContent = label; }, 4000); return; }
      action();
    });
    return b;
  }
  function findCard(id) { return (S.data.cards || []).find(function (c) { return c.id === id; }); }

  function cardModal(card) {
    S.modalCardId = card.id;
    var d = S.data, body = h('div', null);
    if (card.mine) {
      var ta = h('textarea', { id: 'm-text', class: 'field', maxlength: 500, 'aria-label': 'Текст карточки' }); ta.value = card.text;
      var sel = h('select', { id: 'm-col', class: 'field' }, d.columns.map(function (c) { return h('option', { value: c.id, text: c.title }); }));
      sel.value = card.column;
      body.append(
        h('label', { class: 'lbl', for: 'm-text' }, 'Текст'), ta,
        h('label', { class: 'lbl', for: 'm-col' }, 'Колонка'), sel,
        h('p', { class: 'meta', text: 'Автор: ' + card.author + ' (вы)' }),
        h('div', { class: 'row' },
          h('button', { class: 'btn primary', onclick: function () {
            var t = ta.value.trim(); if (!t) { toast('Текст не может быть пустым.'); return; }
            act('PATCH', cardUrl(card.id), { text: t, column: Number(sel.value) }, closeModal);
          } }, 'Сохранить'),
          h('span', { class: 'spacer' }),
          twoStep('Удалить', 'Точно удалить?', 'danger', function () { act('DELETE', cardUrl(card.id), undefined, closeModal); })));
    } else {
      body.append(h('p', { class: 'readtext', text: card.text }), h('p', { class: 'meta', text: 'Автор: ' + card.author }));
      if (d.organizer) body.append(h('div', { class: 'row' }, twoStep('Удалить карточку', 'Точно удалить?', 'danger', function () { act('DELETE', cardUrl(card.id), undefined, closeModal); })));
    }
    openModal(card.mine ? 'Карточка' : 'Карточка участника', body);
  }

  function shareModal() {
    var link = h('input', { class: 'field', readonly: true, 'aria-label': 'Ссылка на доску' }); link.value = D.joinUrl;
    var body = h('div', { class: 'share' },
      h('div', { class: 'meta', text: 'Код доски' }),
      h('div', { class: 'bigcode', text: D.code }),
      h('div', { class: 'qr' }, h('img', { src: D.qrUrl, width: 220, height: 220, alt: 'QR-код для входа на доску' })),
      h('div', { class: 'meta', text: 'Наведите камеру телефона на QR-код или откройте ссылку и введите код.' }),
      h('div', { class: 'linkrow' }, link, h('button', { class: 'btn', onclick: function () {
        var ok = function () { toast('Ссылка скопирована'); };
        var fail = function () { link.focus(); link.select(); toast('Скопируйте ссылку вручную'); };
        try { navigator.clipboard.writeText(D.joinUrl).then(ok, fail); } catch (e) { fail(); }
      } }, 'Копировать')));
    openModal('Пригласить на доску', body);
  }

  function settingsModal() {
    var d = S.data;
    var cols = d.columns.map(function (c) { return { id: c.id, title: c.title }; });
    var used = {}; d.cards.forEach(function (c) { used[c.column] = (used[c.column] || 0) + 1; });
    var titleIn = h('input', { id: 's-title', class: 'field', maxlength: 80 }); titleIn.value = d.board.title;
    var colsBox = h('div', null);
    function draw() {
      colsBox.replaceChildren.apply(colsBox, cols.map(function (c, i) {
        var inp = h('input', { class: 'field', maxlength: 60, 'aria-label': 'Название колонки ' + (i + 1), oninput: function (e) { cols[i].title = e.target.value; } });
        inp.value = c.title;
        return h('div', { class: 'col-row' }, inp,
          h('button', { class: 'icon-btn', 'aria-label': 'Выше', disabled: i === 0, onclick: function () { var t = cols[i]; cols[i] = cols[i - 1]; cols[i - 1] = t; draw(); } }, '↑'),
          h('button', { class: 'icon-btn', 'aria-label': 'Ниже', disabled: i === cols.length - 1, onclick: function () { var t = cols[i]; cols[i] = cols[i + 1]; cols[i + 1] = t; draw(); } }, '↓'),
          h('button', { class: 'icon-btn', 'aria-label': 'Удалить колонку', onclick: function () {
            if (c.id && used[c.id]) { toast('В колонке есть карточки. Сначала удалите их.'); return; }
            if (cols.length === 1) { toast('Нужна хотя бы одна колонка.'); return; }
            cols.splice(i, 1); draw();
          } }, '✕'));
      }));
    }
    draw();
    var err = h('p', { class: 'err', role: 'alert' });
    var body = h('div', null,
      h('label', { class: 'lbl', for: 's-title' }, 'Название доски'), titleIn,
      h('label', { class: 'lbl' }, 'Колонки'), colsBox,
      h('button', { class: 'btn', type: 'button', onclick: function () { cols.push({ id: null, title: 'Новая колонка' }); draw(); } }, '+ Добавить колонку'),
      err,
      h('div', { class: 'row' }, h('button', { class: 'btn primary', onclick: function () {
        var t = titleIn.value.trim();
        if (!t) { err.textContent = 'Введите название доски.'; return; }
        if (cols.some(function (c) { return !c.title.trim(); })) { err.textContent = 'У каждой колонки должно быть название.'; return; }
        api('POST', D.settingsUrl, { title: t, columns: cols.map(function (c) { return { id: c.id, title: c.title.trim() }; }) })
          .then(function (res) { apply(res); closeModal(); toast('Сохранено'); })
          .catch(function (e) { err.textContent = e.handled ? e.message : 'Не удалось сохранить. Попробуйте ещё раз.'; });
      } }, 'Сохранить')),
      h('hr', { class: 'hr' }),
      h('div', { class: 'meta', text: 'Удаление доски стирает все её карточки у всех участников.' }),
      h('div', { class: 'row' }, twoStep('Удалить доску', 'Точно удалить доску?', 'danger', function () {
        api('DELETE', D.settingsUrl).then(apply).catch(function () { toast('Не удалось удалить доску.'); });
      })));
    openModal('Настройки доски', body);
  }

  /* ---------- вид доски ---------- */
  function topbar() {
    var d = S.data;
    return h('header', { class: 'bar' }, h('div', { class: 'bar-in gutter' },
      h('a', { class: 'bar-btn', href: D.homeUrl, 'aria-label': 'К списку досок' }, '←'),
      h('span', { class: 'bar-title', text: d ? d.board.title : 'Доска' }),
      h('span', { class: 'code-chip', text: D.code }),
      h('span', { class: 'spacer' }),
      d && d.me ? h('span', { class: 'who', text: d.me, title: d.me }) : null,
      h('button', { class: 'bar-btn', onclick: shareModal }, 'Пригласить'),
      d && d.organizer ? h('button', { class: 'bar-btn', onclick: settingsModal }, 'Настройки') : null));
  }

  function cardNode(c) {
    var d = S.data, clickable = c.mine || d.organizer;
    var el = h('article', { class: 'card' + (c.mine ? ' mine' : '') + (!c.mine && d.organizer ? ' adm' : ''), 'data-id': c.id, tabindex: clickable ? '0' : null },
      h('p', { class: 'text', text: c.text }),
      h('div', { class: 'by' + (c.mine ? ' me' : ''), text: c.mine ? c.author + ' (вы)' : c.author }),
      c.mine ? h('span', { class: 'edit-ic', 'aria-hidden': 'true' }) : null);
    if (c.mine) {
      el.querySelector('.edit-ic').innerHTML = PENCIL;
      el.setAttribute('draggable', 'true');
      el.addEventListener('dragstart', function (e) { e.dataTransfer.setData('text/plain', String(c.id)); e.dataTransfer.effectAllowed = 'move'; el.classList.add('dragging'); });
      el.addEventListener('dragend', function () { el.classList.remove('dragging'); });
    }
    if (clickable) {
      el.addEventListener('click', function () { cardModal(c); });
      el.addEventListener('keydown', function (e) { if (e.key === 'Enter' && e.target === el) cardModal(c); });
    }
    return el;
  }

  function addCard(colId, text) {
    text = (text || '').trim(); if (!text) return;
    S.drafts[colId] = '';
    var ta = document.getElementById('ta-' + colId); if (ta) ta.value = '';
    act('POST', D.cardsUrl, { column: colId, text: text });
  }

  function composer(col) {
    if (S.composer !== col.id) return h('button', { class: 'add-btn', onclick: function () {
      S.composer = col.id; render(); var t = document.getElementById('ta-' + col.id); if (t) t.focus();
    } }, '+ Добавить карточку');
    var ta = h('textarea', { id: 'ta-' + col.id, class: 'compose', rows: 3, maxlength: 500, placeholder: 'Введите текст карточки…', 'aria-label': 'Текст новой карточки',
      oninput: function (e) { S.drafts[col.id] = e.target.value; },
      onkeydown: function (e) {
        if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); addCard(col.id, ta.value); }
        else if (e.key === 'Escape') { S.composer = null; render(); }
      } });
    ta.value = S.drafts[col.id] || '';
    return h('div', { class: 'composer' }, ta, h('div', { class: 'row' },
      h('button', { class: 'btn primary', onclick: function () { addCard(col.id, ta.value); } }, 'Добавить'),
      h('button', { class: 'icon-btn', 'aria-label': 'Закрыть форму', onclick: function () { S.composer = null; render(); } }, '✕')));
  }

  function colNode(col, all) {
    var items = all.filter(function (c) { return c.column === col.id; });
    var body = h('div', { class: 'cards', 'data-col': col.id,
      ondragover: function (e) { e.preventDefault(); e.dataTransfer.dropEffect = 'move'; body.classList.add('over'); },
      ondragleave: function () { body.classList.remove('over'); },
      ondrop: function (e) {
        e.preventDefault(); body.classList.remove('over');
        var id = Number(e.dataTransfer.getData('text/plain'));
        var c = all.find(function (x) { return x.id === id; });
        if (c && c.mine && c.column !== col.id) act('PATCH', cardUrl(id), { column: col.id });
      } }, items.map(cardNode));
    if (!items.length && S.composer !== col.id) body.append(h('div', { class: 'hint', text: 'Карточек пока нет' }));
    return h('section', { class: 'list', 'data-col': col.id, 'aria-label': col.title },
      h('header', { class: 'list-head' }, h('h3', { text: col.title }), h('span', { class: 'count', text: String(items.length) })),
      body, composer(col));
  }

  function message(title, text) {
    return h('main', { class: 'main' }, h('div', { class: 'main-in gutter' }, h('div', { class: 'panel' }, h('h1', { text: title }), h('p', { class: 'sub', text: text }))));
  }

  function render() {
    var ui = capture(), parts = [topbar()], d = S.data;
    if (S.offline) parts.push(h('div', { class: 'banner gutter' }, 'Нет связи с сервером. Данные на экране могут быть устаревшими, проверяю снова…'));
    if (!d) parts.push(message('Загрузка доски…', 'Подождите несколько секунд.'));
    else if (!d.columns.length) parts.push(message('В доске нет колонок', d.organizer ? 'Откройте «Настройки» и добавьте колонки.' : 'Организатор ещё не добавил колонки.'));
    else parts.push(h('main', { class: 'scroller gutter' }, d.columns.map(function (c) { return colNode(c, d.cards); })));
    root.replaceChildren.apply(root, parts);
    restore(ui);
  }

  render();
  poll();
  setInterval(poll, POLL_MS);
  document.addEventListener('visibilitychange', function () { if (!document.hidden) poll(); });
})();
