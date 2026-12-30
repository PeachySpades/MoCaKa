// HUD, menus, touch buttons and settings for The Hollow.
const $ = (id) => document.getElementById(id);
const CAM_NAMES = { side: 'From the side', third: 'From behind', first: "Moka's eyes" };
const Prefs = window.EchoPrefs, icon = (n, on = '') => `<svg class="i ${on}" aria-hidden="true"><use href="#i-${n}"/></svg>`;
// the same keys and pad buttons everywhere they are named
const KEY = { fly: ['WASD', 'Stick'], call: ['F', 'A'], grab: ['E', 'B'], bite: ['Q', 'X'], up: ['Space', 'RB'], down: ['C', 'LB'], boost: ['Shift', 'RT'] };
const cap = (k) => `<kbd>${KEY[k][Prefs.device === 'pad' ? 1 : 0]}</kbd>`;

export class UI {
  constructor(store) {
    this.store = store;
    this.timers = {};
    this.showHud(false);
  }
  loading(f, name) {
    $('loadbar').querySelector('i').style.width = Math.round(f * 100) + '%';
    $('loadbar').querySelector('span').textContent = 'Waking the cave';
  }
  ready(cb) {
    const b = $('start'); b.disabled = false; $('loadbar').classList.add('done'); b.focus();
    b.onclick = () => { $('title').hidden = true; cb(); };
  }
  error(msg) { $('loadbar').querySelector('span').textContent = 'Could not load: ' + msg; }
  showHud(on) {
    this.on = on;
    const paint = () => { const t = this.on && Prefs.touch; $('hud').hidden = $('corner').hidden = !this.on; $('touch').hidden = !t; document.body.classList.toggle('touch', Prefs.touch); };
    paint(); if (!this.sub) this.sub = Prefs.on(paint);
  }
  // a line of HUD that has something new to say comes up, then rests again
  wake(id, secs = 4) { const e = $(id); e.classList.add('now'); clearTimeout(this.timers[id]); this.timers[id] = setTimeout(() => e.classList.remove('now'), secs * 1000); }
  // what can be done right here: the matching button or key appears
  context(c) {
    const id = c.bite ? 'bite' : c.grab ? 'grab' : c.hang ? 'hang' : ''; if (id === this.ctx) return; this.ctx = id;
    $('t-perch').classList.toggle('can', !!(c.grab || c.hang)); $('t-bite').classList.toggle('can', !!c.bite);
    const p = $('prompt'); p.classList.toggle('on', id === 'bite' || id === 'grab'); if (id === 'bite') p.innerHTML = cap('bite') + 'Bite'; if (id === 'grab') p.innerHTML = cap('grab') + 'Hold on';
  }
  isOpen() { return !$('pause').hidden || !$('journal').hidden || !$('end').hidden || !$('title').hidden; }

  bindInput(input, touch) {
    this.input = input;
    const hold = (id, on, off) => {
      const el = $(id);
      el.addEventListener('touchstart', (e) => { e.preventDefault(); on(); }, { passive: false });
      el.addEventListener('touchend', (e) => { e.preventDefault(); off && off(); }, { passive: false });
      el.addEventListener('touchcancel', () => off && off());
      el.addEventListener('mousedown', (e) => { e.stopPropagation(); on(); });
      el.addEventListener('mouseup', () => off && off());
    };
    hold('t-squeak', () => input._squeakStart(), () => input._squeakEnd());
    hold('t-up', () => { input.touchVert = 1; }, () => { input.touchVert = 0; });
    hold('t-down', () => { input.touchVert = -1; }, () => { input.touchVert = 0; });
    hold('t-boost', () => { input.touchBoost = true; }, () => { input.touchBoost = false; });
    hold('t-perch', () => input.push('perch'));
    hold('t-bite', () => input.push('bite'));
    hold('t-cam', () => input.push('cam'));
    hold('t-menu', () => input.push('pause'));
    $('resume').onclick = () => this.pause(false);
    $('journal-btn').onclick = () => { this.pause(false); this.journal(this._G); };
    $('jclose').onclick = () => { $('journal').hidden = true; };
    document.addEventListener('pointerlockchange', () => {
      if (!document.pointerLockElement && !$('hud').hidden && !this.isOpen() && Prefs.device === 'keys') this.pause(true);
    });
  }
  showStick(x, y) { const s = $('stick'); s.style.display = 'block'; s.style.left = x + 'px'; s.style.top = y + 'px'; s.firstElementChild.style.transform = ''; }
  moveStick(x, y) { const s = $('stick'); const dx = x - parseFloat(s.style.left), dy = y - parseFloat(s.style.top); s.firstElementChild.style.transform = `translate(${dx}px,${dy}px)`; }
  hideStick() { $('stick').style.display = 'none'; }

  setupSettings(rig, setQuality, quality, sound) {
    const s = rig.settings, save = () => this.store.set('cam', s);
    const sens = $('s-sens'), fov = $('s-fov'), mot = $('s-motion'), inv = $('s-invert'), vig = $('s-vig'), vol = $('s-vol');
    sens.value = s.sens; fov.value = s.fov; mot.value = s.motion; inv.checked = !!s.invertY; vig.checked = !!s.vignette;
    $('o-fov').textContent = s.fov + '°';
    sens.oninput = () => { s.sens = +sens.value; save(); };
    fov.oninput = () => { s.fov = +fov.value; $('o-fov').textContent = s.fov + '°'; save(); };
    mot.oninput = () => { s.motion = +mot.value; save(); };
    inv.onchange = () => { s.invertY = inv.checked; save(); };
    vig.onchange = () => { s.vignette = vig.checked; save(); };
    vol.value = this.store.get('vol', 0.8);
    vol.oninput = () => { sound.setVolume(+vol.value); this.store.set('vol', +vol.value); };
    for (const b of $('viewseg').children) b.onclick = () => { this.onCam(b.dataset.v); };
    const qs = $('qseg').children;
    const markQ = (q) => { for (const b of qs) b.classList.toggle('on', b.dataset.q === q); };
    for (const b of qs) b.onclick = () => { setQuality(b.dataset.q); markQ(b.dataset.q); };
    markQ(quality);
  }
  pause(on) {
    $('pause').hidden = !on;
    if (on) { document.exitPointerLock?.(); $('resume').focus(); }
  }
  setCam(m) {
    for (const b of $('viewseg').children) b.classList.toggle('on', b.dataset.v === m);
    const l = $('camlabel'); l.textContent = CAM_NAMES[m];
    l.classList.add('on'); clearTimeout(this.timers.cam);
    this.timers.cam = setTimeout(() => l.classList.remove('on'), 2200);
  }
  toast(msg, secs = 3) {
    const t = $('toast'); t.textContent = msg; t.classList.add('on');
    clearTimeout(this.timers.toast); this.timers.toast = setTimeout(() => t.classList.remove('on'), secs * 1000);
  }
  hint(msg, secs = 6) {
    if (/[?&]nohints/.test(location.search)) return;
    const h = $('hint'); h.innerHTML = msg; h.style.opacity = 1;
    clearTimeout(this.timers.hint); this.timers.hint = setTimeout(() => { h.style.opacity = 0; }, secs * 1000);
  }
  objective(msg) { $('objective').textContent = msg; this.wake('objective', 7); }
  // how to fly, for whatever is in the player's hands
  controls() { return Prefs.touch ? `<span>${icon('body')}Left thumb flies, right thumb looks</span><span>${icon('echo')}Hold for a long call</span>` : `<span>${cap('fly')}Fly</span><span>${cap('up')}${cap('down')}Up and down</span><span>${cap('call')}Call</span><span>${cap('boost')}Fast</span>`; }
  discovery(name, text) {
    const d = $('discovery'); d.querySelector('b').textContent = name; d.querySelector('p').textContent = text;
    d.classList.add('on'); clearTimeout(this.timers.disc);
    this.timers.disc = setTimeout(() => d.classList.remove('on'), 5200);
  }
  charge(f) {
    const c = $('charge'); c.classList.toggle('on', f > 0.05);
    c.firstElementChild.style.width = Math.round(f * 100) + '%';
  }
  vignette(rig, bat) {
    const v = $('vignette');
    const on = rig.settings.vignette && rig.mode === 'first';
    v.style.opacity = on ? Math.min(0.9, Math.max(0, (bat.speed - 5) / 10)) : 0;
  }
  updateHud(G) {
    this._G = G;
    const found = G.glyphs.size + '/' + G.seeds.size, hp = G.hearts;
    $('glyphs').innerHTML = ['falls', 'garden', 'crown'].map((g) => icon('glyph', G.glyphs.has(g) ? 'on' : '')).join('');
    $('seeds').innerHTML = icon('seed') + `${G.seeds.size} / ${G.A.layout.starseeds.length}`;
    $('hearts').innerHTML = Array.from({ length: G.maxHearts }, (_, i) => `<svg class="i ${i < hp ? 'on' : ''}" viewBox="0 0 24 24" aria-hidden="true"><path fill="${i < hp ? 'currentColor' : 'none'}" stroke="currentColor" stroke-width="1.4" d="M12 19.6C6.3 15.7 3.5 12.4 3.7 8.9 3.9 5.700 8.700 3.900 12 8c2.300-3.700 7.800-2.700 8.300 1 .5 3.700-2.900 7-8.300 10.600z"/></svg>`).join('');
    if (found !== this.found) { this.found = found; this.wake('finds', 6); }
    if (hp !== this.hp) { if (hp < this.hp) { const h = $('hearts'); h.classList.remove('hurt'); void h.offsetWidth; h.classList.add('hurt'); } this.hp = hp; this.wake('hearts', hp <= 1 ? 9999 : 6); }
  }
  journal(G) {
    if (!G) return;
    const list = $('jlist');
    list.innerHTML = G.A.layout.discoveries.map((d) => G.journal.has(d.name)
      ? `<li><b>${d.name}</b><small>${d.text}</small></li>`
      : `<li class="unknown"><b>Not found yet</b><small>Somewhere in the dark.</small></li>`).join('') +
      `<li><b>Starseeds</b><small>${G.seeds.size} of ${G.A.layout.starseeds.length} found. They hide where you don't usually look.</small></li>`;
    $('journal').hidden = false;
    document.exitPointerLock?.();
  }
  end(text, again) {
    $('endtext').textContent = text; $('end').hidden = false;
    document.exitPointerLock?.();
    $('again').onclick = again;
  }
}
