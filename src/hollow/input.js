// Keyboard, mouse (pointer lock) and touch, folded into one set of intents.
export class Input {
  constructor(canvas, ui) {
    this.canvas = canvas;
    this.keys = new Set();
    this.move = { x: 0, y: 0 };   // strafe, forward
    this.vert = 0;                 // up / down
    this.look = { dx: 0, dy: 0 };  // accumulated look delta (pixels-ish)
    this.boost = false; this.freeLook = false;
    this.squeakDown = false; this.squeakT = 0;
    this.events = [];              // 'chirp' | 'call' | 'perch' | 'bite' | 'cam' | 'cam1'..'cam3' | 'pause' | 'journal'
    this.touch = { stick: null, look: null };
    this.touchMove = { x: 0, y: 0 };
    this.touchVert = 0; this.touchBoost = false;
    this.isTouch = matchMedia('(pointer: coarse)').matches;
    this.locked = false;
    this.enabled = true;
    this._bind(ui);
  }
  push(e) { this.events.push(e); }
  take() { const e = this.events; this.events = []; return e; }

  _bind(ui) {
    const down = (e) => {
      if (!this.enabled) return;
      const k = e.code;
      if (this.keys.has(k)) return;
      this.keys.add(k);
      if (k === 'KeyF' || k === 'Enter') this._squeakStart();
      if (k === 'KeyE') this.push('perch');
      if (k === 'KeyQ') this.push('bite');
      if (k === 'KeyV') this.push('cam');
      if (k === 'Digit1') this.push('cam1');
      if (k === 'Digit2') this.push('cam2');
      if (k === 'Digit3') this.push('cam3');
      if (k === 'Escape' || k === 'KeyP') this.push('pause');
      if (k === 'KeyJ' || k === 'Tab') { this.push('journal'); e.preventDefault(); }
      if (['Space', 'ArrowUp', 'ArrowDown', 'Tab'].includes(k)) e.preventDefault();
    };
    const up = (e) => {
      const k = e.code;
      this.keys.delete(k);
      if (k === 'KeyF' || k === 'Enter') this._squeakEnd();
    };
    addEventListener('keydown', down);
    addEventListener('keyup', up);
    addEventListener('blur', () => { this.keys.clear(); this.squeakDown = false; });

    // mouse
    const c = this.canvas;
    c.addEventListener('mousedown', (e) => {
      if (!this.enabled || window.EchoPrefs?.touch) return;
      if (!this.locked && !this.noLock) {
        // some embedded pages refuse mouse capture: fall back to dragging to look
        try { const r = c.requestPointerLock(); r?.catch?.(() => { this.noLock = true; }); } catch { this.noLock = true; }
        return;
      }
      if (this.noLock && e.button === 0) { this.drag = { t: performance.now(), d: 0 }; return; }
      if (e.button === 0) this._squeakStart();
      if (e.button === 2) this.push('bite');
      if (e.button === 1) this.freeLookMouse = true;
    });
    addEventListener('mouseup', (e) => {
      if (this.drag && e.button === 0) { if (this.drag.d < 6) this.push(performance.now() - this.drag.t > 380 ? 'call' : 'chirp'); this.drag = null; }
      if (e.button === 0) this._squeakEnd();
      if (e.button === 1) this.freeLookMouse = false;
    });
    c.addEventListener('contextmenu', (e) => e.preventDefault());
    document.addEventListener('pointerlockerror', () => { this.noLock = true; });
    document.addEventListener('pointerlockchange', () => { this.locked = document.pointerLockElement === c; });
    addEventListener('mousemove', (e) => {
      if (this.drag) { this.drag.d += Math.abs(e.movementX) + Math.abs(e.movementY); this.look.dx += e.movementX * 1.6; this.look.dy += e.movementY * 1.6; }
      if (!this.locked) return;
      this.look.dx += e.movementX; this.look.dy += e.movementY;
    });

    // touch: left half = flight stick, right half = look; buttons are separate elements
    c.addEventListener('touchstart', (e) => {
      if (!this.enabled) return;
      for (const t of e.changedTouches) {
        if (t.clientX < innerWidth * 0.42 && !this.touch.stick) {
          this.touch.stick = { id: t.identifier, x0: t.clientX, y0: t.clientY, x: t.clientX, y: t.clientY };
          ui?.showStick(t.clientX, t.clientY);
        } else if (!this.touch.look) {
          this.touch.look = { id: t.identifier, x: t.clientX, y: t.clientY };
        }
      }
      e.preventDefault();
    }, { passive: false });
    c.addEventListener('touchmove', (e) => {
      for (const t of e.changedTouches) {
        const s = this.touch.stick, l = this.touch.look;
        if (s && t.identifier === s.id) {
          s.x = t.clientX; s.y = t.clientY;
          const R = 60;
          let dx = (s.x - s.x0) / R, dy = (s.y - s.y0) / R;
          const m = Math.hypot(dx, dy); if (m > 1) { dx /= m; dy /= m; }
          this.touchMove.x = dx; this.touchMove.y = -dy;
          ui?.moveStick(s.x0 + dx * R, s.y0 + dy * R);
        } else if (l && t.identifier === l.id) {
          this.look.dx += (t.clientX - l.x) * 1.6; this.look.dy += (t.clientY - l.y) * 1.6;
          l.x = t.clientX; l.y = t.clientY;
        }
      }
      e.preventDefault();
    }, { passive: false });
    const tend = (e) => {
      for (const t of e.changedTouches) {
        if (this.touch.stick && t.identifier === this.touch.stick.id) {
          this.touch.stick = null; this.touchMove.x = this.touchMove.y = 0; ui?.hideStick();
        }
        if (this.touch.look && t.identifier === this.touch.look.id) this.touch.look = null;
      }
    };
    c.addEventListener('touchend', tend); c.addEventListener('touchcancel', tend);
  }

  // on-screen buttons call these
  _squeakStart() { if (!this.squeakDown) { this.squeakDown = true; this.squeakT = performance.now(); } }
  _squeakEnd() {
    if (!this.squeakDown) return;
    this.squeakDown = false;
    const held = (performance.now() - this.squeakT) / 1000;
    this.push(held > 0.38 ? 'call' : 'chirp');
  }
  squeakCharge() { return this.squeakDown ? Math.min(1, (performance.now() - this.squeakT) / 1000 / 0.38) : 0; }

  update() {
    const k = this.keys;
    const ax = (k.has('KeyD') || k.has('ArrowRight') ? 1 : 0) - (k.has('KeyA') || k.has('ArrowLeft') ? 1 : 0);
    const pad = window.EchoPrefs?.device === 'pad' ? window.EchoPrefs.stick : null;   // (analogue flight, right stick looks)
    if (pad) { this.look.dx += pad.lx * 13; this.look.dy += pad.ly * 9; }
    const ay = (k.has('KeyW') || k.has('ArrowUp') ? 1 : 0) - (k.has('KeyS') || k.has('ArrowDown') ? 1 : 0);
    this.move.x = (pad && pad.x) || ax || this.touchMove.x;
    this.move.y = (pad && -pad.y) || ay || this.touchMove.y;
    this.vert = ((k.has('Space') ? 1 : 0) - (k.has('KeyC') || k.has('ControlLeft') ? 1 : 0)) || this.touchVert;
    this.boost = k.has('ShiftLeft') || k.has('ShiftRight') || this.touchBoost;
    this.freeLook = k.has('AltLeft') || !!this.freeLookMouse;
  }
  consumeLook() { const l = { dx: this.look.dx, dy: this.look.dy }; this.look.dx = this.look.dy = 0; return l; }
}
