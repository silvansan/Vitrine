/* A guest's own tablet view.
 *
 * Shows their set like the pulpit tablet. Until the production desk gives them
 * control it is a practice view: taps are simulated and nothing reaches vMix.
 * The red badge asks the back tablet for access; green means their taps go live
 * (relayed by the server to the vMix PC, which checks the grant again).
 */
(function () {
  'use strict';

  // A tablet page doesn't zoom: no pinch, no double-tap zoom (iPad Safari ignores user-scalable=no,
  // so its gesture events are stopped here; CSS touch-action stops double-tap zoom everywhere).
  ['gesturestart', 'gesturechange', 'gestureend'].forEach(function (type) {
    document.addEventListener(type, function (ev) { ev.preventDefault(); }, { passive: false });
  });
  document.addEventListener('touchmove', function (ev) {
    if (ev.touches && ev.touches.length > 1) ev.preventDefault();
  }, { passive: false });

  // The page's language: the dictionary comes with the page (see i18n.py). T('English {x}', {x: 1}).
  var I18N = {};
  try { I18N = JSON.parse(document.getElementById('i18n').textContent) || {}; } catch (e) { I18N = {}; }
  function T(text, vars) {
    var out = I18N[text] || text;
    Object.keys(vars || {}).forEach(function (k) { out = out.split('{' + k + '}').join(String(vars[k])); });
    return out;
  }
  var root = document.getElementById('app');
  var token = root.dataset.token;
  var q = '?e=' + encodeURIComponent(root.dataset.event);
  var api = '/g/' + token + '/api/';
  // Files per page, remembered on this device.
  var PAGE_SIZES = [4, 6, 8, 9, 12, 16];
  var LAYOUTS = { 4: [[2, 2], [2, 2]], 6: [[3, 2], [2, 3]], 8: [[4, 2], [2, 4]], 9: [[3, 3], [3, 3]], 12: [[4, 3], [3, 4]], 16: [[4, 4], [4, 4]] };
  var PER_PAGE = 6;
  try { PER_PAGE = parseInt(localStorage.getItem('vitrine_per_page'), 10) || 6; } catch (e) { /* private mode */ }
  if (!LAYOUTS[PER_PAGE]) PER_PAGE = 6;
  var swiped = 0;
  var scrolling = 0;
  var scrollTimer = null;
  var firstIndex = 0;
  var scrollToIndex = null;
  var lastKey = '';
  var lastHtml = '';

  var state = null;   // /api/state: set, guest, service
  var live = null;    // /api/live: control, requested, live, audio, …
  var page = 0;
  var sim = null;     // practice: { asset_id, kind, start, offset, paused, duration_ms }
  var toastTimer = null;
  var busy = false;

  function h(s) { var d = document.createElement('div'); d.textContent = s == null ? '' : String(s); return d.innerHTML; }
  function fmt(ms) {
    var t = Math.max(0, Math.floor((ms || 0) / 1000));
    var m = Math.floor(t / 60), s = t % 60;
    return m + ':' + (s < 10 ? '0' : '') + s;
  }
  function toast(text) {
    clearTimeout(toastTimer);
    var el = document.querySelector('.toast');
    if (!el) { el = document.createElement('div'); el.className = 'toast'; el.setAttribute('role', 'alert'); document.body.appendChild(el); }
    el.textContent = text;
    toastTimer = setTimeout(function () { el.remove(); }, 3500);
  }
  function get(path) {
    return fetch(api + path + q, { cache: 'no-store' }).then(function (r) {
      if (r.status === 401 || r.status === 403) { location.href = '/g/' + token + '/' + q; throw new Error('pin'); }
      return r.json();
    });
  }
  function post(path, body) {
    return fetch(api + path + q, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body || {}) })
      .then(function (r) { return r.json(); });
  }

  function items() { return (state && state.set) || []; }
  function control() { return !!(live && live.control); }

  // A clip plays a part of a video: [in, out]. Times on this page are counted from its mark in.
  function span(a) {
    var c = a && a.clip;
    var start = (c && c.in_ms) || 0;
    var end = (c && c.out_ms) || (a && a.duration_ms) || 0;
    return { start: start, length: Math.max(0, end - start) };
  }
  function isOn(a, cur, key) {
    if (!cur) return false;
    if (cur[key + 'entry']) return cur[key + 'entry'] === a.item_id;
    return cur[key + 'id'] === a.id && !a.clip;
  }

  // What is on screen from this guest's point of view: live (with control) or simulated.
  function current() {
    if (control() || !sim) {
      var l = live && (live.live || live.audio);
      if (!l) return null;
      var start = l.in_ms || 0;
      var end = l.out_ms || l.duration_ms || 0;
      return { asset_id: l.asset_id, pending_id: l.pending_id, asset_entry: l.entry_id || 0, pending_entry: l.pending_entry || 0,
        kind: l.kind, start: start, position_ms: Math.max(0, (l.position_ms || 0) - start), duration_ms: Math.max(0, end - start),
        paused: l.paused, audio: !live.live };
    }
    var pos = sim.paused ? sim.offset : sim.offset + (Date.now() - sim.start);
    if (sim.duration_ms && pos >= sim.duration_ms) {
      if (sim.hold) { sim.offset = sim.duration_ms; sim.paused = true; pos = sim.duration_ms; } // a clip that holds its last frame
      else { sim = null; return null; }
    }
    return { asset_id: sim.asset_id, asset_entry: sim.entry, kind: sim.kind, start: sim.in_ms, position_ms: pos,
      duration_ms: sim.duration_ms, paused: sim.paused, simulated: true };
  }

  function badge() {
    if (!live || !live.online) return '<span class="access grey"><span class="d"></span>' + T('vMix PC offline · practice') + '</span>';
    if (!live.here) return '<span class="access grey"><span class="d"></span>' + T('Not your event right now · practice') + '</span>';
    if (live.control) return '<span class="access green"><span class="d"></span>' + T('You control the screen') + '</span>';
    if (live.requested) return '<button type="button" class="access amber" data-act="cancel"><span class="d"></span>' + T('Waiting for the desk… (cancel)') + '</button>';
    return '<button type="button" class="access red" data-act="request"><span class="d"></span>' + T('Ask for access') + '</button>';
  }

  function layout() {
    var l = LAYOUTS[PER_PAGE][window.innerWidth >= window.innerHeight ? 0 : 1];
    var rows = l[1];
    // fewer rows on a low screen (a phone held sideways)
    var room = window.innerHeight - (window.innerWidth <= 760 ? 220 : 150); // without the header
    while (rows > 1 && room / rows < 90) rows--;
    return { cols: window.innerWidth < 520 ? Math.min(l[0], 2) : l[0], rows: rows };
  }

  // Closed tips stay closed on this tablet (the practice one and the "you control the screen"
  // one separately, so getting control still shows its tip once).
  var closedTips = {};
  function tipClosed(kind) {
    if (closedTips[kind]) return true;
    try { return localStorage.getItem('vitrine-tip-' + kind) === '1'; } catch (e) { return false; }
  }
  function closeTip(kind) {
    closedTips[kind] = true;
    try { localStorage.setItem('vitrine-tip-' + kind, '1'); } catch (e) { /* private mode */ }
  }

  function pager(pages) {
    var html = '<div class="pager">';
    if (pages > 1) {
      html += '<button type="button" data-act="page" data-d="-1"' + (page > 0 ? '' : ' disabled') + ' aria-label="' + T('Previous page') + '">‹</button>';
      if (pages <= 8) {
        html += '<span class="dots">';
        for (var i = 0; i < pages; i++) html += '<button type="button" class="pdot" data-act="page-to" data-page="' + i + '" aria-label="' + T('Page {n} of {total}', { n: i + 1, total: pages }) + '"' + (i === page ? ' aria-current="page"' : '') + '></button>';
        html += '</span>';
      } else {
        html += '<input type="range" class="pslider" min="1" max="' + pages + '" value="' + (page + 1) + '" data-act-change="page" aria-label="' + T('Page') + '"><span>' + (page + 1) + ' / ' + pages + '</span>';
      }
      html += '<button type="button" data-act="page" data-d="1"' + (page < pages - 1 ? '' : ' disabled') + ' aria-label="' + T('Next page') + '">›</button>';
    }
    html += '<select class="per-page" data-act-change="per-page" aria-label="' + T('Files per page') + '">';
    PAGE_SIZES.forEach(function (n) { html += '<option value="' + n + '"' + (n === PER_PAGE ? ' selected' : '') + '>' + T('{n} per page', { n: n }) + '</option>'; });
    return html + '</select></div>';
  }

  function metrics(grid) {
    var gap = parseFloat(getComputedStyle(grid).columnGap) || 0;
    var first = grid.querySelector('.tile');
    var colW = (first ? first.getBoundingClientRect().width : grid.clientWidth) + gap;
    var cols = parseInt(grid.style.getPropertyValue('--cols'), 10) || 1;
    var max = grid.scrollWidth - grid.clientWidth;
    var step = colW * cols;
    return { colW: colW, step: step, max: max, count: Math.max(1, Math.round(max / step) + 1) };
  }
  function goToPage(p) {
    var grid = root.querySelector('.grid');
    if (!grid) return;
    var m = metrics(grid);
    p = Math.max(0, Math.min(m.count - 1, p));
    grid.scrollTo({ left: Math.min(m.max, p * m.step), behavior: 'smooth' });
  }
  function syncPager() {
    var grid = root.querySelector('.grid');
    if (!grid || !grid.querySelector('.tile')) return;
    var m = metrics(grid);
    page = grid.scrollLeft >= m.max - 2 ? m.count - 1 : Math.min(m.count - 1, Math.round(grid.scrollLeft / m.step));
    firstIndex = Math.round(grid.scrollLeft / m.colW) * (parseInt(grid.style.getPropertyValue('--rows'), 10) || 1);
    root.querySelectorAll('.pdot').forEach(function (d, i) { if (i === page) d.setAttribute('aria-current', 'page'); else d.removeAttribute('aria-current'); });
    var slider = root.querySelector('.pslider');
    if (slider && document.activeElement !== slider) { slider.value = page + 1; slider.nextElementSibling.textContent = (page + 1) + ' / ' + m.count; }
    var prev = root.querySelector('[data-act=page][data-d="-1"]'), next = root.querySelector('[data-act=page][data-d="1"]');
    if (prev) prev.disabled = grid.scrollLeft <= 2;
    if (next) next.disabled = grid.scrollLeft >= m.max - 2;
  }


  /* Update the page in place: only what changed is touched, so the scroll position, images,
     focus and a finger on a button stay as they are (instead of replacing the whole page). */
  function morph(target, html) {
    var next = document.createElement(target.tagName);
    next.innerHTML = html;
    morphChildren(target, next);
  }
  function morphSame(a, b) {
    if (a.nodeType !== b.nodeType) return false;
    if (a.nodeType !== 1) return true;
    return a.tagName === b.tagName && (a.id || '') === (b.id || '') &&
      a.getAttribute('data-key') === b.getAttribute('data-key');
  }
  function morphChildren(from, to) {
    var a = from.firstChild;
    var b = to.firstChild;
    while (b) {
      var nextB = b.nextSibling;
      if (!a) {
        from.appendChild(b);
      } else if (!morphSame(a, b)) {
        var nextA = a.nextSibling;
        from.replaceChild(b, a);
        a = nextA;
      } else {
        morphNode(a, b);
        a = a.nextSibling;
      }
      b = nextB;
    }
    while (a) {
      var gone = a;
      a = a.nextSibling;
      from.removeChild(gone);
    }
  }
  function morphNode(a, b) {
    if (a.nodeType !== 1) {
      if (a.nodeValue !== b.nodeValue) a.nodeValue = b.nodeValue;
      return;
    }
    var i, attr;
    for (i = 0; i < b.attributes.length; i++) {
      attr = b.attributes[i];
      if (a.getAttribute(attr.name) !== attr.value) a.setAttribute(attr.name, attr.value);
    }
    for (i = a.attributes.length - 1; i >= 0; i--) {
      attr = a.attributes[i];
      if (!b.hasAttribute(attr.name)) a.removeAttribute(attr.name);
    }
    var tag = a.tagName;
    if (tag === 'INPUT' || tag === 'TEXTAREA') {
      // Never overwrite what someone is typing.
      if (a !== document.activeElement) {
        var value = tag === 'TEXTAREA' ? b.textContent : (b.getAttribute('value') || '');
        if (a.value !== value) a.value = value;
      }
      a.checked = b.hasAttribute('checked');
      if (tag === 'TEXTAREA') return;
    }
    if (tag === 'OPTION') a.selected = b.hasAttribute('selected');
    morphChildren(a, b);
  }

  function render() {
    if (scrolling) return; // the next poll redraws once the strip has settled
    var active = document.activeElement;
    if (active && active.tagName === 'SELECT' && root.contains(active)) return; // iPad closes an open dropdown when it is redrawn
    if (!state) { root.innerHTML = '<div class="banner">' + T('Loading…') + '</div>'; return; }
    var cur = current();
    var list = items();
    var lay = layout();
    var pages = Math.max(1, Math.ceil(Math.ceil(list.length / lay.rows) / lay.cols));
    // One header holds everything (name, what is on screen, pages, back to the banner, access), so
    // the tiles get the height. The tip floats in a corner and can be closed.
    var status = T('Screen shows the banner'), cls = '';
    if (cur && cur.pending_id) { status = T('Sending to the screen…'); cls = 'pend'; }
    else if (cur && cur.asset_id) {
      status = (cur.simulated ? T('Practice:') + ' ' : '') + (cur.audio ? T('Your audio is playing') : cur.kind === 'video' ? T('Your video is on screen') : T('Your picture is on screen'));
      cls = 'live';
    } else if (control() && live.other_on_screen) { status = T('Something else is on screen'); }
    var html = '<header class="head"><div class="who"><div class="name">' + h(state.guest.name) + '</div><div class="sub">' +
      h(state.service.name) + ' · ' + h(state.service.when || '') + '</div></div>' +
      '<div class="status ' + cls + '"><span class="d"></span>' + status + '</div>' +
      '<div class="tools">' + pager(pages) +
      '<button type="button" class="clear" data-act="clear"' + (cur && (cur.asset_id || cur.pending_id) ? '' : ' disabled') + '>' + T('Back to the banner') + '</button></div>' +
      '<a class="back" href="' + h(root.dataset.back) + '">' + T('← My set') + '</a>' + badge() + '</header>';

    var tipKind = control() ? 'control' : 'practice';
    if (!tipClosed(tipKind)) {
      var tip = control()
        ? T('Your taps go to the projector. Only your own files; the production desk can take over at any time.')
        : T('Practice: taps don\'t reach the projector.') + ' ' +
          (live && live.online && live.here ? T('Tap {ask} when it\'s your turn; the production desk turns it green.', { ask: '<strong>' + T('Ask for access') + '</strong>' }) : T('You can try everything here.'));
      html += '<aside class="tip' + (control() ? ' ok' : '') + '" role="note"><span>' + tip + '</span>' +
        '<button type="button" class="tip-x" data-act="tip-close" data-kind="' + tipKind + '" aria-label="' + T('Close') + '">✕</button></aside>';
    }

    html += '<main class="grid' + (list.length ? '' : ' empty-grid') + '" style="--cols:' + lay.cols + ';--rows:' + lay.rows + '">';
    var slice = list;
    if (!slice.length) html += '<div class="empty">' + T('Your set is empty. Add files on your page first.') + '</div>';
    slice.forEach(function (a, i) {
      var n = i + 1;
      var isLive = isOn(a, cur, 'asset_');
      var isPend = !isLive && cur && (cur.pending_entry ? cur.pending_entry === a.item_id : cur.pending_id === a.id && !a.clip);
      var label = a.kind === 'video' ? T('Video') + ' · ' + fmt(a.duration_ms) : a.kind === 'audio' ? T('Audio') + ' · ' + fmt(a.duration_ms) : T('Photo');
      if (a.clip) label = (a.clip.label || T('Clip')) + ' · ' + fmt(a.clip.in_ms || 0) + '–' + (a.clip.out_ms ? fmt(a.clip.out_ms) : T('end'));
      html += '<button type="button" class="tile' + (isLive ? ' live' : '') + (isPend ? ' pend' : '') + (a.clip ? ' clip' : '') + '" data-act="tap" data-id="' + a.item_id + '">' +
        (a.thumb ? '<img src="' + h(a.thumb) + '" alt="">' : '<span class="ph">' + h(a.kind) + '</span>') +
        '<span class="num">' + n + '</span>' + '<span class="meta">' + h(label) + '</span>' +
        (isLive ? '<span class="badge">' + (cur.simulated ? 'PRACTICE' : 'ON SCREEN') + '</span>' : '') +
        (isPend ? '<span class="badge">SENDING…</span>' : '') +
        (isLive && cur.duration_ms ? '<span class="bar" data-progress style="width:0"></span>' : '') +
        '</button>';
    });
    html += '</main>';

    if (cur && cur.asset_id && (cur.kind === 'video' || cur.kind === 'audio')) {
      var a2 = list.filter(function (x) { return isOn(x, cur, 'asset_'); })[0] || list.filter(function (x) { return x.id === cur.asset_id; })[0] || {};
      var sp = { start: cur.start || 0, length: cur.duration_ms || 0 };
      html += '<div class="transport">' +
        '<button type="button" data-act="seek" data-to="0">' + T('From start') + '</button>' +
        '<button type="button" data-act="skip" data-d="-10000">−10s</button>' +
        '<button type="button" data-act="' + (cur.paused ? 'play' : 'pause') + '">' + (cur.paused ? T('Play') : T('Pause')) + '</button>' +
        '<button type="button" data-act="skip" data-d="10000">+10s</button>';
      (a2.markers || []).slice().sort(function (x, y) { return x.t_ms - y.t_ms; }).forEach(function (m) {
        var rel = m.t_ms - sp.start;
        if (rel < 0 || (sp.length && rel >= sp.length)) return; // outside the clip
        html += '<button type="button" data-act="seek" data-to="' + rel + '">' + h(m.label || fmt(m.t_ms)) + ' · ' + fmt(rel) + '</button>';
      });
      html += '<div class="prog"><div class="track"><i data-progress style="width:0"></i></div>' +
        '<span data-left></span></div></div>';
    }

    // Only redraw when something visible changed; the time and bars move in place. Redrawing
    // every second made the page jump, restarted images and could swallow a tap.
    if (html === lastHtml) { showProgress(cur); return; }
    lastHtml = html;
    var old = root.querySelector('.grid');
    var keepLeft = old ? old.scrollLeft : 0;
    var keepTop = window.scrollY;
    var key = list.map(function (a) { return a.item_id || a.id; }).join(',') + '|' + PER_PAGE;
    morph(root, html);
    if (Math.abs(window.scrollY - keepTop) > 1) window.scrollTo(0, keepTop);
    showProgress(cur);
    var grid = root.querySelector('.grid');
    if (grid) {
      if (scrollToIndex != null) {
        grid.scrollLeft = Math.floor(scrollToIndex / lay.rows) * metrics(grid).colW;
        scrollToIndex = null;
      } else if (key === lastKey) {
        grid.scrollLeft = keepLeft;
      }
      if (!grid._bound) grid.addEventListener('scroll', function () {
        scrolling = Date.now();
        clearTimeout(scrollTimer);
        scrollTimer = setTimeout(function () { scrolling = 0; syncPager(); }, 200);
        syncPager();
      }, { passive: true });
      grid._bound = true;
      syncPager();
    }
    lastKey = key;
  }

  function showProgress(cur) {
    var pct = cur && cur.duration_ms ? Math.min(100, 100 * cur.position_ms / cur.duration_ms) : 0;
    root.querySelectorAll('[data-progress]').forEach(function (el) { el.style.width = pct + '%'; });
    var left = root.querySelector('[data-left]');
    if (left && cur) left.textContent = T('{left} left', { left: fmt(Math.max(0, (cur.duration_ms || 0) - (cur.position_ms || 0))) });
  }

  function send(action, body) {
    if (busy) return;
    busy = true;
    post('live/' + action, body).then(function (res) {
      busy = false;
      if (res.live) live = res.live;
      if (!res.ok && res.error) toast(res.error);
      render();
    }).catch(function () { busy = false; toast(T('No connection.')); });
  }

  // id: the set entry (item_id); one video can have several clips.
  function tap(id) {
    var a = items().filter(function (x) { return x.item_id === id; })[0];
    if (!a) return;
    var cur = current();
    var on = cur && (isOn(a, cur, 'asset_') || (cur.pending_entry ? cur.pending_entry === id : cur.pending_id === a.id && !a.clip));
    if (control()) {
      if (on) send(cur.audio ? 'stop_audio' : 'clear');
      else send('take', { asset_id: a.id, entry_id: a.item_id, start_ms: 0 });
      return;
    }
    if (on) { sim = null; }
    else {
      var sp = span(a);
      sim = { asset_id: a.id, entry: a.item_id, kind: a.kind, start: Date.now(), offset: 0, paused: false,
        in_ms: sp.start, duration_ms: (a.kind === 'video' || a.kind === 'audio') ? sp.length : 0,
        hold: !!(a.clip && a.clip.out_ms && a.clip.at_end !== 'fade') };
    }
    render();
  }

  // ms: from the start of what plays (the mark in of a clip).
  function seekTo(ms) {
    var cur = current();
    if (!cur) return;
    ms = Math.max(0, Math.min(ms, Math.max(0, (cur.duration_ms || 0) - 500)));
    if (control()) { send('seek', { position_ms: (cur.start || 0) + ms }); return; }
    if (sim) { sim.offset = ms; sim.start = Date.now(); sim.paused = false; render(); }
  }

  root.addEventListener('change', function (ev) {
    var el = ev.target;
    if (el.tagName === 'SELECT') el.blur();
    if (el.dataset.actChange === 'page') goToPage(parseInt(el.value, 10) - 1);
    if (el.dataset.actChange === 'per-page') {
      PER_PAGE = parseInt(el.value, 10) || 6;
      try { localStorage.setItem('vitrine_per_page', String(PER_PAGE)); } catch (e) { /* private mode */ }
      scrollToIndex = firstIndex; // keep the first visible file in view
      render();
    }
  });

  /* Mouse: drag the strip sideways like a finger (touch scrolls natively). */
  var drag = null;
  root.addEventListener('pointerdown', function (ev) {
    if (ev.pointerType !== 'mouse' || ev.button !== 0) return;
    var grid = ev.target.closest('.grid');
    if (grid) drag = { x: ev.clientX, left: grid.scrollLeft, grid: grid, moved: false };
  });
  window.addEventListener('pointermove', function (ev) {
    if (!drag) return;
    var dx = ev.clientX - drag.x;
    if (!drag.moved && Math.abs(dx) < 6) return;
    if (!drag.moved) { drag.moved = true; drag.grid.classList.add('dragging'); }
    drag.grid.scrollLeft = drag.left - dx;
  });
  window.addEventListener('pointerup', function () {
    if (!drag) return;
    var d = drag;
    drag = null;
    if (!d.moved) return;
    swiped = Date.now();
    d.grid.classList.remove('dragging');
    var m = metrics(d.grid);
    d.grid.scrollTo({ left: Math.round(d.grid.scrollLeft / m.colW) * m.colW, behavior: 'smooth' });
  });
  root.addEventListener('click', function (ev) {
    if (Date.now() - swiped < 300 && ev.target.closest('.grid')) { ev.stopPropagation(); ev.preventDefault(); }
  }, true);
  window.addEventListener('resize', function () { scrollToIndex = firstIndex; render(); });

  root.addEventListener('click', function (ev) {
    var el = ev.target.closest('[data-act]');
    if (!el || el.disabled) return;
    var act = el.dataset.act;
    var cur = current();
    switch (act) {
      case 'tap': tap(parseInt(el.dataset.id, 10)); break;
      case 'request': send('request_access'); break;
      case 'tip-close': closeTip(el.dataset.kind); lastHtml = ''; render(); break;
      case 'cancel': send('cancel_request'); break;
      case 'page': goToPage(page + parseInt(el.dataset.d, 10)); break;
      case 'page-to': goToPage(parseInt(el.dataset.page, 10)); break;
      case 'clear':
        if (control()) send(cur && cur.audio ? 'stop_audio' : 'clear');
        else { sim = null; render(); }
        break;
      case 'pause':
      case 'play':
        if (control()) send(act);
        else if (sim) {
          if (act === 'pause') { sim.offset = sim.offset + (Date.now() - sim.start); sim.paused = true; }
          else { sim.start = Date.now(); sim.paused = false; }
          render();
        }
        break;
      case 'seek': seekTo(parseInt(el.dataset.to, 10)); break;
      case 'skip': if (cur) seekTo(cur.position_ms + parseInt(el.dataset.d, 10)); break;
    }
  });

  function gotLive(data) {
    if (!data || data.ok === false) return;
    var wasControl = control();
    live = data;
    if (!wasControl && live.control) { sim = null; toast(T('You control the screen now.')); }
    if (wasControl && !live.control) toast(T('The production desk took control back.'));
    render();
  }

  // Changes are pushed over a WebSocket; while it is open, the page only checks every 15 s
  // (in case a push was missed), otherwise every second as before.
  var socketOpen = false;
  function connect() {
    if (!window.WebSocket) return;
    var ws;
    try {
      ws = new WebSocket((location.protocol === 'https:' ? 'wss://' : 'ws://') + location.host + '/ws/guest/' + token + '/' + q);
    } catch (err) { return; }
    ws.onopen = function () { socketOpen = true; };
    ws.onmessage = function (ev) { try { gotLive(JSON.parse(ev.data)); } catch (err) { /* ignore */ } };
    ws.onclose = function () { socketOpen = false; setTimeout(connect, 5000); };
  }

  function poll() {
    get('live').then(gotLive).catch(function () {}).then(function () { setTimeout(poll, socketOpen ? 15000 : 1000); });
  }

  get('state').then(function (data) { state = data; render(); poll(); connect(); });
  setInterval(function () { if (sim && !sim.paused) render(); }, 500);
  // Keep the screen on while this view is open (https, so the Wake Lock API works).
  if (navigator.wakeLock) {
    var wake = function () { navigator.wakeLock.request('screen').catch(function () {}); };
    document.addEventListener('visibilitychange', function () { if (document.visibilityState === 'visible') wake(); });
    wake();
  }
})();
