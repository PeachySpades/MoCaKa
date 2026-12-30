// The menu shell: Explore's cave list, the settings sheet, keyboard and controller focus,
// and which camera the 3D cave uses for each screen.  Match logic stays in game.js.
(() => {
  'use strict';
  const $ = (id) => document.getElementById(id), P = window.EchoPrefs, G = window.EchoGame, M = () => window.EchoMenu;
  const get = (k) => { try { return JSON.parse(localStorage.getItem(k)); } catch { return null; } };

  // ---- which camera
  const SHOT = [['.lk-overlay', 'creator'], ['#levels-screen:not([hidden])', 'sheet'], ['#battle-screen:not([hidden])', 'lobby'], ['#title-screen:not([hidden])', 'title']];
  let was = '';
  function camera() { const s = SHOT.find(([q]) => document.querySelector(q)); const n = s ? s[1] : ''; if (n && n !== was) M()?.shot(n); was = n || was; }
  new MutationObserver(camera).observe(document.body, { attributes: true, attributeFilter: ['hidden'], subtree: true, childList: true });
  camera();

  // ---- Explore: choose a cave
  const levels = $('levels-screen');
  function openLevels() {
    const L = window.ECHO_LEVELS, next = Math.min(L.length - 1, get('echo-caves-next') || 0);
    const best = L.map((_, i) => get('echo-caves-best-' + i) || 0), open = L.map((_, i) => i === 0 || best[i - 1] > 0 || i <= next || best[i] > 0);
    $('levels-list').innerHTML = L.map((l, i) => { const [, name] = l.name.split(': '); return `<button type="button" class="way" data-cave="${i}" ${open[i] ? '' : 'disabled'}><span class="ic num">${['I', 'II', 'III', 'IV', 'V'][i]}</span><b>${name || l.name}</b><small>${!open[i] ? `Finish cave ${i} first` : best[i] ? `Best ${best[i]} of 3` : 'Not flown yet'}</small><span class="seeds" aria-hidden="true">${[0, 1, 2].map((k) => `<svg class="${k < best[i] ? 'on' : ''}"><use href="#i-seed"/></svg>`).join('')}</span></button>`; }).join('');
    $('title-screen').hidden = true; levels.hidden = false; focusFirst(levels, `[data-cave="${next}"]`);
  }
  function closeLevels() { levels.hidden = true; $('title-screen').hidden = false; $('play-button').focus({ preventScroll: true }); }
  $('levels-list').addEventListener('click', (e) => { const b = e.target.closest('[data-cave]'); if (b && !b.disabled) go(() => { levels.hidden = true; G.enter('cave', +b.dataset.cave); }); });

  // Moka takes off, the picture dips, the cave opens
  function go(f) { P.buzz('tap'); if (M()) M().leave(f); else f(); }
  window.EchoShell = { go, openLevels, openSettings };

  // ---- settings
  const sheet = $('settings-screen'); let from = null;
  const ROWS = [
    { id: 'sound', name: 'Sound', icon: 'note', opts: [['on', 'On'], ['off', 'Off']], get: () => ($('sound-toggle').classList.contains('off') ? 'off' : 'on'), set: () => $('sound-toggle').click() },
    { id: 'view', name: 'Picture', icon: 'eye', opts: [['3d', '3D'], ['2d', 'Flat']], get: () => get('echo-view') || '3d', set: (v) => document.querySelector(`#view-row [data-view="${v}"]`).click() },
    { id: 'quality', name: 'Detail', icon: 'crystal', opts: [['auto', 'Auto'], ['high', 'Rich'], ['low', 'Light']] },
    { id: 'hud', name: 'On-screen info', icon: 'map', note: 'Quiet hides everything until it matters.', opts: [['full', 'Normal'], ['quiet', 'Quiet']] },
    { id: 'touch', name: 'Touch controls', icon: 'phone', note: 'Auto hides them when you use keys or a controller.', opts: [['auto', 'Auto'], ['always', 'Always'], ['never', 'Never']] },
    { id: 'haptics', name: 'Vibration', icon: 'pad', opts: [[true, 'On'], [false, 'Off']] },
    { id: 'motion', name: 'Camera shake', icon: 'echo', opts: [[1, 'Full'], [0.4, 'Soft'], [0, 'None']] },
  ];
  function drawSettings() {
    $('settings-list').innerHTML = ROWS.map((r, i) => { const v = r.get ? r.get() : P.get(r.id); return `<div class="set" role="group" aria-label="${r.name}"><svg class="ic" aria-hidden="true"><use href="#i-${r.icon}"/></svg><div><b>${r.name}</b>${r.note ? `<small>${r.note}</small>` : ''}</div><div class="opts">${r.opts.map(([k, n], j) => `<button type="button" class="opt${k === v ? ' on' : ''}" aria-pressed="${k === v}" data-r="${i}" data-o="${j}">${n}</button>`).join('')}</div></div>`; }).join('');
  }
  $('settings-list').addEventListener('click', (e) => { const b = e.target.closest('[data-r]'); if (!b) return; const r = ROWS[+b.dataset.r], v = r.opts[+b.dataset.o][0]; if ((r.get ? r.get() : P.get(r.id)) !== v) r.set ? r.set(v) : P.set(r.id, v); drawSettings(); $('settings-list').querySelector(`[data-r="${b.dataset.r}"][data-o="${b.dataset.o}"]`)?.focus({ preventScroll: true }); });
  function openSettings() { from = document.activeElement; drawSettings(); sheet.hidden = false; focusFirst(sheet); }
  function closeSettings() { sheet.hidden = true; from?.focus?.({ preventScroll: true }); }
  $('settings-button').addEventListener('click', openSettings); $('pause-settings').addEventListener('click', openSettings);
  $('my-bat-button').addEventListener('click', () => $('customize').click());
  document.addEventListener('click', (e) => { const c = e.target.closest('[data-close]'); if (c) c.dataset.close === 'levels' ? closeLevels() : closeSettings(); if (e.target === sheet) closeSettings(); });

  // ---- arrows and controller walk the buttons of the top screen
  const top = () => [sheet, $('powers-screen'), $('pause-screen'), $('end-screen'), levels, $('battle-screen'), $('title-screen')].find((s) => s && !s.hidden);
  const items = (s) => [...s.querySelectorAll('button, input, select')].filter((b) => !b.disabled && b.offsetParent !== null);
  function focusFirst(s, sel) { if (P.device === 'touch') return; (s.querySelector(sel || '.primary, .way, .opt.on, button') || items(s)[0])?.focus({ preventScroll: true }); }
  function move(dx, dy) {
    const s = top(); if (!s) return false; const L = items(s), cur = L.includes(document.activeElement) ? document.activeElement : null;
    if (!cur) { focusFirst(s); return true; } const a = cur.getBoundingClientRect(), ax = a.x + a.width / 2, ay = a.y + a.height / 2; let best = null, score = 1e9;
    for (const b of L) { if (b === cur) continue; const r = b.getBoundingClientRect(), x = r.x + r.width / 2 - ax, y = r.y + r.height / 2 - ay, f = x * dx + y * dy, o = Math.abs(x * dy) + Math.abs(y * dx); if (f < 4) continue; const q = f + o * 2.2; if (q < score) { score = q; best = b; } }
    best?.focus({ preventScroll: false }); return true;
  }
  const back = () => { const s = top(); if (s === sheet) closeSettings(); else if (s === levels) closeLevels(); else if (s === $('powers-screen')) $('powers-done').click(); else if (s === $('pause-screen')) $('pause-resume').click(); else if (s === $('battle-screen')) $('duel-back').click(); else return false; return true; };
  addEventListener('keydown', (e) => {
    if (document.querySelector('.lk-overlay') || !top() || e.target.tagName === 'INPUT') return; const D = { ArrowUp: [0, -1], ArrowDown: [0, 1], ArrowLeft: [-1, 0], ArrowRight: [1, 0] }[e.key];
    if (D) { move(...D); e.preventDefault(); e.stopImmediatePropagation(); } else if (e.key === 'Escape' && !e.repeat && back()) { e.preventDefault(); e.stopImmediatePropagation(); }
    else if ((e.key === 'Enter' || e.key === ' ') && items(top()).includes(document.activeElement)) e.stopImmediatePropagation();      // the button's own click does it
  }, true);
  P.menuNav = (now, held) => { if (!top() || document.querySelector('.lk-overlay')) return false; const hit = (k) => now.has(k) && !held.has(k); if (hit('KeyW')) move(0, -1); if (hit('KeyS')) move(0, 1); if (hit('KeyA')) move(-1, 0); if (hit('KeyD')) move(1, 0); if (hit('KeyF')) document.activeElement?.click?.(); if (hit('KeyR') || hit('Escape')) back(); return true; };
})();
