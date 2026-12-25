/* Companion page: settings for this vMix PC. Opens from the tray icon. */
(function () {
  'use strict';

  var data = null;
  var editing = false;

  function $(id) { return document.getElementById(id); }
  function h(text) {
    return String(text == null ? '' : text).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }
  function bytes(n) {
    if (!n) return '0 MB';
    return (n / 1048576).toFixed(n > 1048576 * 100 ? 0 : 1) + ' MB';
  }
  function post(path, body) {
    return fetch(path, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body || {}) })
      .then(function (r) { return r.json().then(function (d) { if (!r.ok) alert(d.error || 'Failed'); return d; }); });
  }

  function load() {
    return fetch('/api/companion/state', { cache: 'no-store' }).then(function (r) { return r.json(); }).then(function (d) {
      data = d;
      render();
    });
  }

  function option(value, label, selected) {
    return '<option value="' + h(value) + '"' + (selected ? ' selected' : '') + '>' + h(label) + '</option>';
  }

  function render() {
    var s = data.settings;
    var st = data.status;
    var e = st.engine;
    $('agent-line').textContent = 'Version ' + data.agent.version + ' · tablets connect to http://' + data.agent.lan_ip + ':' + data.agent.port + ' · media in ' + data.agent.media_dir;
    var openUrl = 'http://' + data.agent.lan_ip + ':' + data.agent.port + '/screen';
    if ($('open-url').textContent !== openUrl) {
      $('open-url').textContent = openUrl;
      var oq = qrcode(0, 'M');
      oq.addData(openUrl);
      oq.make();
      $('open-qr').innerHTML = oq.createSvgTag({ cellSize: 4, margin: 2, scalable: false });
    }

    var rows = [
      [st.server_online ? 'ok' : (st.configured ? 'warn' : 'bad'), 'Server', st.server_online ? 'Connected (' + data.agent.server_url + ')' : (st.server_error || 'Not reachable') + (st.configured ? ' — tablets keep working with the files already here' : '')],
      [e.vmix_ok ? 'ok' : 'bad', 'vMix', e.vmix_ok ? 'Connected' + (e.vmix_version ? ' (v' + e.vmix_version + ')' : '') : 'Not reachable at ' + data.agent.vmix_url + ' — is vMix running with the Web Controller enabled?'],
      [e.default_ok ? 'ok' : 'warn', 'Default input', e.default_ok ? s.default_input_title : 'Not chosen yet'],
      [e.inputs_ok ? 'ok' : 'warn', 'Guest inputs', e.inputs_ok ? s.input_a + ' and ' + s.input_b + ' found' : (e.inputs_error || 'missing')],
      [st.sync.done === st.sync.total ? 'ok' : 'warn', 'Files', st.sync.done + ' of ' + st.sync.total + ' on this PC' + (st.sync.pending_bytes > 0 ? ' · ' + bytes(st.sync.pending_bytes) + ' to go' : '') + (st.sync.current ? ' · now: ' + st.sync.current : '') + (st.sync.last_error ? ' · last error: ' + st.sync.last_error : '')],
      [e.asset_id ? 'bad' : 'ok', 'On the projector', e.asset_id ? 'Guest media is live' : (e.mix_active || '—')]
    ];
    $('status').innerHTML = rows.map(function (r) {
      return '<span class="dot ' + r[0] + '"></span><div><strong>' + h(r[1]) + ':</strong> ' + h(r[2]) + '</div>';
    }).join('');

    if (editing) return;
    $('service').innerHTML = (data.services || []).map(function (sv) {
      return option(sv.id, sv.name + ' · ' + (sv.short_when || sv.date), data.service && data.service.id === sv.id);
    }).join('') || option(0, 'No active service on the server', true);

    $('mix').innerHTML = data.mixes.map(function (m) { return option(m, m === 1 ? 'Main output' : 'Mix ' + m, s.mix === m); }).join('');
    var inputs = data.inputs || [];
    var defaultHtml = option('', '— choose —', !s.default_input_key);
    var found = false;
    inputs.forEach(function (input) {
      var selected = input.key === s.default_input_key;
      if (selected) found = true;
      defaultHtml += option(input.key, input.number + ' · ' + input.name, selected);
    });
    if (!found && s.default_input_key) defaultHtml += option(s.default_input_key, s.default_input_title + ' (not in vMix right now)', true);
    $('default').innerHTML = defaultHtml;
    $('transition').innerHTML = data.transitions.map(function (t) { return option(t, t, s.transition === t); }).join('');
    $('transition_ms').value = s.transition_ms;
    $('clear_transition').innerHTML = option('', 'Same as above', !s.clear_transition) +
      data.transitions.map(function (t) { return option(t, t, s.clear_transition === t); }).join('');
    $('clear_transition_ms').value = s.clear_transition_ms || '';
    $('video_end_return').checked = !!s.video_end_return;
    $('seek_mode').value = s.seek_mode;
    $('input_a').value = s.input_a;
    $('input_b').value = s.input_b;
    $('input_audio').value = s.input_audio || 'GM_AUDIO';
    $('audio_keep_default').checked = !!s.audio_keep_default;
    $('video_audio').checked = !!s.video_audio;
    $('audio_fade_ms').value = s.audio_fade_ms || 0;

    var screens = data.screens || [];
    $('tablets').innerHTML = screens.length ? screens.map(function (sc) {
      return '<tr><td><span class="dot ' + (sc.online ? 'ok' : '') + '"></span> <strong>' + h(sc.name) + '</strong></td><td>' + (sc.role === 'back' ? 'Back' : 'Pulpit') +
        '</td><td class="muted">' + (sc.online ? 'connected' : 'last seen ' + new Date(sc.last_seen).toLocaleString()) +
        '</td><td><button type="button" class="btn" data-unpair="' + h(sc.id) + '">Unpair</button></td></tr>';
    }).join('') : '<tr><td class="muted">No tablets paired yet.</td></tr>';
  }

  document.addEventListener('focusin', function (e) { if (e.target.matches('select, input')) editing = true; });
  document.addEventListener('focusout', function () { editing = false; });

  document.addEventListener('change', function (e) {
    var el = e.target;
    if (el.id === 'default') {
      var input = (data.inputs || []).filter(function (i) { return i.key === el.value; })[0];
      post('/api/companion/settings', { default_input_key: el.value, default_input_title: input ? input.name : '' }).then(load);
      return;
    }
    var key = el.dataset.setting;
    if (!key) return;
    var value = el.type === 'checkbox' ? el.checked : el.value;
    if (el.dataset.type === 'int') value = parseInt(value, 10) || 0;
    var body = {};
    body[key] = value;
    post('/api/companion/settings', body).then(load);
  });

  document.addEventListener('click', function (e) {
    var unpair = e.target.closest('[data-unpair]');
    if (unpair && confirm('Unpair this tablet? It will need a new QR code.')) {
      post('/api/companion/screens/' + unpair.dataset.unpair + '/delete').then(load);
    }
  });

  /* Connection settings (config.json) */
  // Which address goes in the QR codes: automatic, one network adapter, or a typed address.
  function renderNetworks(c) {
    var addresses = c.addresses || [];
    var adapter = c.advertise_ip ? '' : (c.advertise_adapter || '');
    var seen = {};
    var html = option('', 'Automatic' + (addresses.length ? ' (now ' + addresses[0].adapter + ': ' + addresses[0].ip + ')' : ''), !c.advertise_ip && !adapter);
    addresses.forEach(function (a) {
      if (seen['_' + a.adapter]) return; // an adapter's first address is the one used
      seen['_' + a.adapter] = true;
      html += option('adapter:' + a.adapter, a.adapter + ': ' + a.ip + (a.description ? ' (' + a.description + ')' : ''), a.adapter === adapter);
    });
    if (adapter && !seen['_' + adapter]) html += option('adapter:' + adapter, adapter + ' (not connected right now)', true);
    html += option('ip', 'Another address…', !!c.advertise_ip);
    $('c-net').innerHTML = html;
    $('c-ip').value = c.advertise_ip || '';
    $('c-ip').hidden = !c.advertise_ip;
  }
  $('c-net').addEventListener('change', function () { $('c-ip').hidden = $('c-net').value !== 'ip'; });

  function loadConfig() {
    return fetch('/api/companion/config', { cache: 'no-store' }).then(function (r) {
      if (!r.ok) {
        // Opened from the back tablet: connection settings, API keys and the log stay on the vMix PC.
        $('pc-url').textContent = 'http://localhost:' + (location.port || 80) + '/companion';
        $('pc-only').hidden = false;
        $('connection').hidden = true;
        $('keys').hidden = true;
        $('log-box').hidden = true;
        $('btn-restart').hidden = true;
        return null;
      }
      return r.json();
    }).then(function (c) {
      if (!c) return;
      $('c-server').value = c.server_url || '';
      $('c-token').value = '';
      $('c-token-hint').textContent = c.token_set ? 'Saved (' + c.token_prefix + '…). Leave empty to keep it, or paste a new one.' : 'Not set yet.';
      $('c-media').value = c.media_dir || '';
      $('c-vmix').value = c.vmix_url || '';
      $('c-listen').value = c.listen || '';
      renderNetworks(c);
      $('c-offset').value = c.mix_param_offset;
      $('c-throttle').value = c.live_throttle_kbps;
      $('c-path').textContent = 'Saved in ' + c.path + ' · log: ' + c.log_path;
      if (!c.token_set) {
        $('conn-hint').textContent = 'First step: paste the server address and the agent token from the backend (Agents & tablets), then save.';
        $('connection').scrollIntoView();
      }
    });
  }

  function waitForRestart(port) {
    var target = location.protocol + '//' + location.hostname + ':' + port + '/companion';
    $('conn-error').textContent = 'Restarting the agent…';
    var tries = 0;
    var timer = setInterval(function () {
      tries++;
      fetch(target.replace('/companion', '/api/companion/state'), { cache: 'no-store' }).then(function (r) {
        if (r.ok) { clearInterval(timer); location.href = target; }
      }).catch(function () {
        if (tries > 30) { clearInterval(timer); $('conn-error').textContent = 'The agent did not come back; check the log or restart it from the tray icon.'; }
      });
    }, 1000);
  }

  function saveConfig(force) {
    $('conn-error').textContent = force ? 'Saving…' : 'Checking the connection…';
    var net = $('c-net').value;
    var body = {
      server_url: $('c-server').value, agent_token: $('c-token').value, media_dir: $('c-media').value,
      vmix_url: $('c-vmix').value, listen: $('c-listen').value, advertise_ip: net === 'ip' ? $('c-ip').value : '',
      advertise_adapter: net.indexOf('adapter:') === 0 ? net.slice(8) : '',
      mix_param_offset: parseInt($('c-offset').value, 10) || 0, live_throttle_kbps: parseInt($('c-throttle').value, 10) || 0
    };
    fetch('/api/companion/config' + (force ? '?force=1' : ''), { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })
      .then(function (r) { return r.json().then(function (d) { return { ok: r.ok, status: r.status, data: d }; }); })
      .then(function (res) {
        if (res.ok) { waitForRestart(res.data.port); return; }
        $('conn-error').textContent = res.data.error || 'Failed';
        if (res.status === 502 && confirm(res.data.error + '\n\nSave anyway?')) saveConfig(true);
      });
  }
  $('btn-save-conn').addEventListener('click', function () { saveConfig(false); });
  $('btn-restart').addEventListener('click', function () {
    post('/api/companion/restart').then(function () { waitForRestart(location.port || 80); });
  });
  $('log-box').addEventListener('toggle', function () {
    if (!$('log-box').open) return;
    fetch('/api/companion/log', { cache: 'no-store' }).then(function (r) { return r.json(); }).then(function (d) {
      $('log').textContent = d.log || '(empty)';
      $('log').scrollTop = $('log').scrollHeight;
    });
  });

  $('btn-sync').addEventListener('click', function () { post('/api/companion/sync').then(load); });
  $('btn-test').addEventListener('click', function () { post('/api/companion/test-default').then(load); });
  $('btn-pair').addEventListener('click', function () {
    post('/api/companion/pair', { role: $('pair-role').value, name: $('pair-name').value }).then(function (res) {
      if (!res || !res.url) return;
      var qr = qrcode(0, 'M');
      qr.addData(res.url);
      qr.make();
      $('qr').innerHTML = qr.createSvgTag({ cellSize: 6, margin: 2, scalable: false });
      $('qr-url').textContent = res.url;
      $('qr-code').textContent = (res.code || '').replace(/(\d{3})(\d{3})/, '$1 $2');
      $('qr-address').textContent = res.address || '';
      $('qr-source').textContent = res.source === 'agent'
        ? 'The server was not reachable, so this code was made by the agent itself.'
        : 'Signed by the Vitrine server.';
      $('qr-box').hidden = false;
    });
  });

  /* Copying. Browsers offer the clipboard API only on https and localhost, so at
     the PC's network IP (plain http) this falls back to copying a selection. */
  function copySelection(text) {
    var area = document.createElement('textarea');
    area.value = text;
    area.readOnly = true;
    area.style.cssText = 'position:fixed;top:0;left:0;opacity:0';
    document.body.appendChild(area);
    area.select();
    var ok = false;
    try { ok = document.execCommand('copy'); } catch (err) { /* not allowed */ }
    area.remove();
    return ok;
  }
  function copyText(text) {
    if (navigator.clipboard && window.isSecureContext) {
      return navigator.clipboard.writeText(text).then(function () { return true; }, function () { return copySelection(text); });
    }
    return Promise.resolve(copySelection(text));
  }
  var pillTimer = null;
  function showPill(text) {
    $('copied-pill').textContent = text;
    clearTimeout(pillTimer);
    pillTimer = setTimeout(function () { $('copied-pill').textContent = ''; }, 4000);
  }
  $('btn-key-copy').addEventListener('click', function () {
    copyText($('key-value').textContent).then(function (ok) {
      showPill(ok ? 'API key copied' : 'Couldn\u2019t copy: select the key and press Ctrl+C');
    });
  });

  /* Integration API keys */
  function loadKeys() {
    return fetch('/api/companion/keys', { cache: 'no-store' }).then(function (r) { return r.ok ? r.json() : null; }).then(function (keys) {
      if (!keys) return;
      $('key-list').innerHTML = keys.length ? keys.map(function (k) {
        var used = k.last_used && k.last_used.indexOf('0001') !== 0 ? new Date(k.last_used).toLocaleString() : 'never';
        return '<tr><td>' + h(k.name) + '</td><td><code>' + h(k.prefix) + '…</code></td><td>last used: ' + h(used) +
          '</td><td><button type="button" class="btn" data-revoke="' + h(k.id) + '">Revoke</button></td></tr>';
      }).join('') : '<tr><td class="hint">No API keys yet.</td></tr>';
    });
  }
  $('btn-key').addEventListener('click', function () {
    post('/api/companion/keys', { name: $('key-name').value }).then(function (res) {
      if (!res.key) return;
      $('key-value').textContent = res.key;
      $('key-box').hidden = false;
      $('key-name').value = '';
      copyText(res.key).then(function (ok) {
        showPill(ok ? 'API key created and copied' : 'API key created. Press Copy key to copy it');
      });
      loadKeys();
    });
  });
  document.addEventListener('click', function (e) {
    var revoke = e.target.closest('[data-revoke]');
    if (revoke && confirm('Revoke this key? Anything using it stops working.')) {
      post('/api/companion/keys/' + revoke.dataset.revoke + '/delete').then(loadKeys);
    }
  });
  loadKeys();

  var proto = location.protocol === 'https:' ? 'wss://' : 'ws://';
  function connect() {
    var ws = new WebSocket(proto + location.host + '/ws');
    ws.onmessage = function (e) {
      var msg = JSON.parse(e.data);
      if (msg.type === 'state' && data) { data.status = msg; render(); }
      else load();
    };
    ws.onclose = function () { setTimeout(connect, 2000); };
  }

  /* ---------- updates ---------- */
  function renderUpdate(u) {
    var line;
    if (u.installing) line = 'Updating to ' + u.latest + '… the agent restarts by itself in a moment.';
    else if (u.available) line = 'This agent: ' + u.current + ' · new version ' + u.latest + ' is available' + (u.published ? ' (released ' + new Date(u.published).toLocaleDateString() + ')' : '') + '.';
    else if (u.newer) line = 'This agent: ' + u.current + ' · version ' + u.latest + ' is out, but it can\u2019t be installed automatically (it is still being published, or it is older than automatic updates): download vitrine-agent.exe from “What\u2019s new” and double-click it.';
    else if (u.latest) line = 'This agent: ' + u.current + ' · up to date (latest ' + u.latest + ', checked ' + new Date(u.checked_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) + ').';
    else line = 'This agent: ' + u.current + '.';
    if (u.unsupported) line += ' ' + u.unsupported;
    if (u.last_result) line += ' ' + u.last_result;
    $('upd-line').textContent = line;
    $('upd-mode').value = u.mode || 'auto';
    $('btn-update').hidden = !u.available || !!u.installing || !!u.unsupported;
    $('upd-notes').hidden = !u.release_url;
    if (u.release_url) $('upd-notes').href = u.release_url;
    $('upd-error').textContent = u.error || '';
  }
  function loadUpdate() {
    return fetch('/api/companion/update', { cache: 'no-store' }).then(function (r) { return r.ok ? r.json() : null; })
      .then(function (u) { if (u) renderUpdate(u); });
  }
  function updateAction(body) {
    $('upd-error').textContent = '';
    return fetch('/api/companion/update', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })
      .then(function (r) { return r.json().then(function (d) { return { ok: r.ok, d: d }; }); })
      .then(function (res) {
        if (res.ok) { renderUpdate(res.d); return res; }
        if (body.action === 'install' && !body.force && /on the projector/.test(res.d.error || '') &&
            confirm('Something is on the projector. Updating restarts the agent for a few seconds (the projector keeps what it shows). Update anyway?')) {
          return updateAction({ action: 'install', force: true });
        }
        $('upd-error').textContent = res.d.error || 'Failed';
        return res;
      });
  }
  $('btn-update').addEventListener('click', function () {
    $('btn-update').disabled = true;
    $('upd-line').textContent = 'Downloading and checking the new version…';
    updateAction({ action: 'install' }).then(function (res) {
      $('btn-update').disabled = false;
      if (res && res.ok) waitForNewVersion(res.d.current);
    });
  });
  // The agent stops, the new version starts: wait until it answers with another version.
  function waitForNewVersion(old) {
    var tries = 0;
    var timer = setInterval(function () {
      tries++;
      fetch('/api/companion/update', { cache: 'no-store' }).then(function (r) { return r.json(); }).then(function (u) {
        if (u.current && u.current !== old) { clearInterval(timer); location.reload(); }
        else if (u.error) { clearInterval(timer); renderUpdate(u); }
      }).catch(function () { /* restarting */ });
      if (tries > 80) {
        clearInterval(timer);
        $('upd-error').textContent = 'The agent did not come back with the new version; see the agent log (the old version is put back if the new one fails).';
      }
    }, 1500);
  }
  $('btn-update-check').addEventListener('click', function () { updateAction({ action: 'check' }); });
  $('upd-mode').addEventListener('change', function () { updateAction({ action: 'mode', mode: $('upd-mode').value }); });
  loadUpdate();
  setInterval(loadUpdate, 60000);

  loadConfig();
  load().then(function () {
    connect();
    if (location.hash === '#pair') $('pair').scrollIntoView();
  });
  setInterval(function () { if (!editing) load(); }, 15000);
})();
