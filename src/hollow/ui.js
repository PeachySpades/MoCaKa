// HUD, menus, touch buttons and settings for The Hollow.
const $ = (id) => document.getElementById(id);
const CAM_NAMES = { side: 'Side view', third: 'Third person', first: 'First person' };

export class UI {
  constructor(store) {
    this.store = store;
    this.timers = {};
  }
  loading(f, name) {
    $('loadbar').querySelector('i').style.width = Math.round(f * 100) + '%';
    $('loadbar').querySelector('span').textContent = f >= 1 ? 'Ready' : 'Loading ' + name + '…';
  }
  ready(cb) {
    const b = $('start'); b.disabled = false; b.focus();
    b.onclick = () => { $('title').hidden = true; cb(); };
  }
  error(msg) { $('loadbar').querySelector('span').textContent = 'Could not load: ' + msg; }
  showHud(on, touch) {
    $('hud').hidden = !on;
    $('touch').hidden = !(on && touch);
    document.body.classList.toggle('touch', !!touch);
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
      if (!document.pointerLockElement && !$('hud').hidden && !this.isOpen() && !touch) this.pause(true);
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
    if (on) document.exitPointerLock?.();
  }
  setCam(m) {
    for (const b of $('viewseg').children) b.classList.toggle('on', b.dataset.v === m);
    const l = $('camlabel'); l.textContent = CAM_NAMES[m] + (document.body.classList.contains('coarse') ? '' : '  ·  V to switch');
    l.classList.add('on'); clearTimeout(this.timers.cam);
    this.timers.cam = setTimeout(() => l.classList.remove('on'), 2200);
  }
  toast(msg, secs = 3) {
    const t = $('toast'); t.textContent = msg; t.classList.add('on');
    clearTimeout(this.timers.toast); this.timers.toast = setTimeout(() => t.classList.remove('on'), secs * 1000);
  }
  hint(msg, secs = 6) {
    if (/[?&]nohints/.test(location.search)) return;
    const h = $('hint'); h.textContent = msg; h.style.opacity = 1;
    clearTimeout(this.timers.hint); this.timers.hint = setTimeout(() => { h.style.opacity = 0; }, secs * 1000);
  }
  objective(msg) { $('objective').textContent = msg; }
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
    $('glyphs').innerHTML = ['falls', 'garden', 'crown'].map((g, i) => `<i class="${G.glyphs.has(g) ? 'on' : ''}">${'ᚠᚢᚦ'[i]}</i>`).join('');
    $('seeds').textContent = `✦ ${G.seeds.size} / ${G.A.layout.starseeds.length}`;
    $('hearts').textContent = '♥'.repeat(Math.max(0, G.hearts)) + '♡'.repeat(Math.max(0, G.maxHearts - G.hearts));
  }
  journal(G) {
    if (!G) return;
    const list = $('jlist');
    list.innerHTML = G.A.layout.discoveries.map((d) => G.journal.has(d.name)
      ? `<li><b>${d.name}</b><small>${d.text}</small></li>`
      : `<li class="unknown"><b>???</b><small>Somewhere in the dark.</small></li>`).join('') +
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
