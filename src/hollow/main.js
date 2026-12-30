// Echo Caves: The Hollow — immersive 3D exploration vertical slice.
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { CaveField } from './sdf.js';
import { echoUniforms, EchoSystem, KINDS } from './echo.js';
import { makeRockNoise, makeRockMaterial } from './cave.js';
import { Bat } from './flight.js';
import { CameraRig } from './cameras.js';
import { Input } from './input.js';
import { Moka } from './moka.js';
import { World } from './world.js';
import { Creatures } from './creatures.js';
import { SoundScape } from './audio.js';
import { UI } from './ui.js';
import { Fx } from './fx.js';
import { Painter, makeSection } from './paint.js';

const ASSETS = 'assets/hollow/';
const canvas = document.getElementById('view');
const isTouch = matchMedia('(pointer: coarse)').matches;
const params = new URLSearchParams(location.search);
const store = {
  get(k, d) { try { const v = localStorage.getItem('hollow-' + k); return v == null ? d : JSON.parse(v); } catch { return d; } },
  set(k, v) { try { localStorage.setItem('hollow-' + k, JSON.stringify(v)); } catch { /* private mode */ } },
};

const renderer = new THREE.WebGLRenderer({ canvas, antialias: false, powerPreference: 'high-performance' });
let G = null; // the running game
let quality = store.get('quality', isTouch ? 'low' : 'high');
let scale = 1;            // drops on slow machines, see pace()
const painter = new Painter(renderer);
function applyQuality() {
  // the painted frame has a pixel budget: brush strokes don't need every pixel of a 4K screen
  const budget = (quality === 'high' ? 1.75e6 : 0.72e6) * scale, area = innerWidth * innerHeight;
  const k = Math.min(devicePixelRatio || 1, Math.sqrt(budget / area));
  const w = Math.max(2, Math.round(innerWidth * k)), h = Math.max(2, Math.round(innerHeight * k));
  renderer.setPixelRatio(1);
  renderer.setSize(w, h, false);
  painter.setSize(w, h, quality);
  if (G) G.world.viewH = h;
}
// keep it smooth: if frames run long for a while, paint a smaller canvas
let slow = 0, seen = 0;
function pace(ms) {
  if (document.hidden || ms > 400) return;
  seen++; if (seen < 60) return;
  slow += (ms > 26 ? 1 : ms < 19 ? -0.5 : 0); slow = Math.max(0, slow);
  if (slow > 45 && scale > 0.4) { scale *= 0.78; slow = 0; seen = 0; applyQuality(); }
}
applyQuality();
renderer.toneMapping = THREE.NoToneMapping;      // the painter does the tone curve and the grade
renderer.outputColorSpace = THREE.SRGBColorSpace;

const scene = new THREE.Scene();
scene.background = new THREE.Color(0x010204);
const camera = new THREE.PerspectiveCamera(75, innerWidth / innerHeight, 0.05, 400);
addEventListener('resize', () => { camera.aspect = innerWidth / innerHeight; camera.updateProjectionMatrix(); applyQuality(); });

const ui = new UI(store);
const input = new Input(canvas, ui);
ui.bindInput(input, isTouch);
document.body.classList.toggle('coarse', isTouch);
if (window.EchoPrefs?.pad) Object.assign(window.EchoPrefs.pad, { 1: 'KeyE', 2: 'KeyQ', 3: 'KeyV', 4: 'KeyC', 5: 'Space', 8: 'KeyJ' });

// ---------------------------------------------------------------------------
async function load() {
  const loader = new GLTFLoader();
  const files = ['layout.json', 'scatter.json', 'cave_sdf.bin', 'cave_light.bin', 'cave.glb', '../moka/moka2.glb', '../moka/moka2_extras.glb', '../fx/fx.glb', 'props.glb', 'hero.glb', 'creatures.glb'];
  let done = 0;
  const tick = (name) => { done++; ui.loading(done / files.length, name); };
  const get = async (f, kind) => {
    const r = await fetch(ASSETS + f);
    if (!r.ok) throw new Error(f + ' ' + r.status);
    const v = kind === 'json' ? await r.json() : await r.arrayBuffer();
    tick(f); return v;
  };
  const gltf = (f, optional) => new Promise((res, rej) => loader.load(ASSETS + f, (g) => { tick(f); res(g); }, undefined,
    (e) => { tick(f); optional ? res(null) : rej(e); }));
  const layout = await get('layout.json', 'json');
  const scatter = await get('scatter.json', 'json').catch(() => { tick('scatter.json'); return null; });
  const [litBuf, sdfBuf, cave, moka, extras, fx, props, hero, creatures] = await Promise.all([get('cave_light.bin'),
    get('cave_sdf.bin'), gltf('cave.glb'), gltf('../moka/moka2.glb', true), gltf('../moka/moka2_extras.glb', true), gltf('../fx/fx.glb', true), gltf('props.glb', true), gltf('hero.glb', true), gltf('creatures.glb', true)]);
  return { layout, scatter, litBuf, sdfBuf, cave, moka, extras, fx, props, hero, creatures };
}

async function boot() {
  const A = await load();
  if (A.scatter) {          // the prop tool drops markers onto the real ground
    Object.assign(A.layout.markers, A.scatter.markers);
    A.layout.starseeds = A.scatter.starseeds;
  }
  const field = new CaveField(A.sdfBuf, A.layout.sdf);
  field.stamp(A.scatter?.solids || []);
  const h = A.layout.sdf;
  echoUniforms.uSdf.value = field.texture();
  echoUniforms.uSdfOrigin.value.set(h.origin[0] - 0.5 * h.cell, h.origin[1] - 0.5 * h.cell, h.origin[2] - 0.5 * h.cell);
  echoUniforms.uSdfExtent.value.set(h.size[0] * h.cell, h.size[1] * h.cell, h.size[2] * h.cell);

  // the light baked in Blender, as a volume for everything that is not cave wall
  const lv = A.layout.light, lt = new THREE.Data3DTexture(new Uint8Array(A.litBuf), ...lv.size);
  lt.format = THREE.RGBAFormat; lt.minFilter = lt.magFilter = THREE.LinearFilter; lt.unpackAlignment = 1; lt.needsUpdate = true;
  echoUniforms.uLit.value = lt;
  echoUniforms.uLitOrigin.value.set(...lv.origin).addScalar(-lv.cell / 2);
  echoUniforms.uLitExtent.value.set(...lv.size).multiplyScalar(lv.cell);

  // cave rock
  const noise = makeRockNoise();
  echoUniforms.tGrain.value = noise;
  const rockMat = makeRockMaterial(noise);
  A.cave.scene.traverse((o) => {
    if (o.isMesh) { o.material = rockMat; o.frustumCulled = true; o.geometry.computeBoundingSphere(); }
  });
  scene.add(A.cave.scene);
  const section = makeSection(); scene.add(section);
  const chunks = []; A.cave.scene.traverse((o) => { if (o.isMesh) chunks.push(o); });

  const echo = new EchoSystem();
  const sound = new SoundScape(field, store);
  const world = new World(scene, A, field, echo, sound);
  const bat = new Bat(field);
  bat.waterBox = world.waterBox;
  const moka = new Moka(scene, A.moka, A.extras);
  const fx = new Fx(scene, A.fx, field, camera);
  moka.rock = chunks;
  const creatures = new Creatures(scene, A, field, echo, sound, world);
  const rig = new CameraRig(camera, field, A.layout.guide);
  Object.assign(rig.settings, store.get('cam', {}));
  rig.mode = store.get('view', 'third');

  const spawn = new THREE.Vector3(...A.layout.markers.spawn);
  G = { A, chunks, section, field, echo, sound, world, bat, moka, creatures, rig, fx, hold: 0, time: 0, hearts: 3, maxHearts: 3,
        spawn, roost: spawn.clone(), state: 'title', seeds: new Set(store.get('seeds', [])), found: new Set(),
        glyphs: new Set(), journal: new Set(), finished: false, ended: false, hitT: 0 };
  applyQuality();
  resetBat(spawn);
  ui.setupSettings(rig, (q) => { quality = q; store.set('quality', q); applyQuality(); }, quality, sound);
  ui.ready(() => start());
  world.onGlyph = (id) => onGlyph(id);
  world.onSky = () => ui.toast('Too bright, and roots all across. The singers\' gate is another way out.', 4);
  world.onSeed = (i) => onSeed(i);
  ui.updateHud(G);
  // render the title backdrop
  requestAnimationFrame(frame);
  if (params.has('autostart')) start();
}

function resetBat(p) {
  const { bat, field } = G;
  bat.pos.copy(p); bat.vel.set(0, 0, 0);
  bat.state = 'fly';
  bat.grab(true) || bat.grab(false);
  if (bat.grabTo) bat.pos.copy(bat.grabTo);
  bat.lookYaw = 0; bat.lookPitch = -0.1;
}

function start() {
  G.state = 'play';
  G.rig.ease();
  ui.showHud(true, isTouch);
  G.sound.start();
  // Moka wakes with a small squeak of their own: the first look at the cave
  G.wake = 0.9;
  ui.toast('Call out to see', 4);
  ui.hint(ui.controls(), 9);
  ui.objective('Find the three singing stones');
  ui.setCam(G.rig.mode);
}

function onGlyph(id) {
  G.glyphs.add(id);
  G.moka.play('celebrate');
  G.sound.chime(3 + G.glyphs.size);
  ui.updateHud(G);
  if (G.glyphs.size >= 3) {
    ui.toast('The Old Song wakes. Something opened, far to the east.', 6);
    ui.objective('Follow the moonlight out of the Hollow');
    G.world.openGate();
  } else {
    ui.toast(`A stone sings back (${G.glyphs.size} of 3)`, 4);
  }
}
function onSeed(i) {
  G.seeds.add(i); store.set('seeds', [...G.seeds]);
  G.sound.chime(8);
  G.moka.play('celebrate', 0.6);
  ui.toast(`Starseed ${G.seeds.size} of ${G.A.layout.starseeds.length}`, 3);
  ui.updateHud(G);
}

function hurt(from, power = 1) {
  if (G.hitT > 0) return;
  G.hitT = 1.6;
  G.hearts -= 1;
  const away = G.bat.pos.clone().sub(from).normalize();
  G.rig.shake = 1; G.hold = 0.09; G.rig.kick?.(away, 1);
  G.moka.react(away, G.bat, true);
  G.fx.hit(G.bat.pos, away, 0xe27d6e, 0.9); G.sound.hurt(); window.EchoPrefs?.buzz('hit');
  G.bat.vel.addScaledVector(away, 9 * power);
  G.bat.bonk = 0.8;
  if (G.bat.state !== 'fly') G.bat.setState('fly');
  ui.updateHud(G);
  if (G.hearts <= 0) {
    ui.toast('Moka flees back to the last roost…', 3);
    setTimeout(() => { G.hearts = G.maxHearts; resetBat(G.roost); G.creatures.calm(); ui.updateHud(G); }, 900);
  }
}

// ---------------------------------------------------------------------------
let last = performance.now();
const _v = new THREE.Vector3();
function frame(now) {
  if (!manual) requestAnimationFrame(frame);
  pace(now - last);
  const dt = Math.min(0.05, (now - last) / 1000); last = now;
  if (!G) return;
  tick(dt);
  painter.render(scene, camera);
}
// tests drive the game without waiting for the screen: ?manual, then __step(seconds)
const manual = params.has('manual');
window.__step = (secs, draw = true, dt = 1 / 60) => { for (let t = 0; t < secs; t += dt) tick(dt); if (draw) painter.render(scene, camera); };

function tick(dt) {
  const title = G.state === 'title';
  const paused = title || ui.isOpen();
  if (paused && !title) dt = 0;
  // hit-stop: a contact holds for a few frames
  if (G.hold > 0) { G.hold -= dt; dt *= 0.07; }
  G.time += dt;
  echoUniforms.uTime.value = G.time;
  const { bat, rig, echo, world, creatures, moka, sound, fx } = G;

  if (!paused) {
    if (G.later && (G.later.t -= dt) <= 0) { const f = G.later.f; G.later = null; f(); }
    input.update();
    // events
    for (const e of input.take()) {
      if (e === 'chirp' || e === 'call') squeak(e);
      else if (e === 'perch') { if (bat.state === 'fly') { if (!bat.grab(false)) ui.toast('Nothing to hold on to', 1.2); } else bat.takeoff(); }
      else if (e === 'bite') bite();
      else if (e === 'cam') cycleCam();
      else if (e === 'cam1') setCam('side');
      else if (e === 'cam2') setCam('third');
      else if (e === 'cam3') setCam('first');
      else if (e === 'pause') ui.pause(true);
      else if (e === 'journal') ui.journal(G);
    }
    const look = input.consumeLook();
    rig.applyLook(bat, look, input.freeLook);
    const frameCtl = rig.controlFrame(bat);
    let intent;
    if (frameCtl.side) {
      intent = { move: { x: 0, y: input.move.x }, vert: THREE.MathUtils.clamp(input.move.y + input.vert, -1, 1), boost: input.boost,
                 steer: frameCtl.steer, right: frameCtl.right, side: true };
      // keep Moka near the route's depth while side-scrolling
      const g = frameCtl.guide;
      const off = _v.subVectors(bat.pos, g.point); off.y = 0;
      const lateral = off.sub(g.tangent.clone().multiplyScalar(off.dot(g.tangent)));
      if (bat.state === 'fly') {      // a damped spring keeps the flight in the plane we are looking at
        const vlat = bat.vel.clone().setY(0); vlat.addScaledVector(g.tangent, -vlat.dot(g.tangent));
        bat.vel.addScaledVector(lateral, -16 * dt).addScaledVector(vlat, -Math.min(1, 7 * dt));
      }
      // face along the route, keeping left or right when idle
      const dir = Math.cos(bat.lookYaw) * g.tangent.x + Math.sin(bat.lookYaw) * g.tangent.z >= 0 ? 1 : -1;
      bat.lookYaw = Math.atan2(g.tangent.z * dir, g.tangent.x * dir);
      if (Math.abs(input.move.x) > 0.1) bat.lookYaw = Math.atan2(g.tangent.z * Math.sign(input.move.x), g.tangent.x * Math.sign(input.move.x));
    } else {
      let steer = frameCtl.steer;
      if (input.freeLook) steer = bat.heading.clone();   // look around without changing course
      const right = new THREE.Vector3().crossVectors(steer, new THREE.Vector3(0, 1, 0)).normalize();
      intent = { move: input.move, vert: input.vert, boost: input.boost, steer, right, side: false };
    }
    bat.update(dt, intent);
    for (const e of bat.events) {
      if (e === 'bonk') { const n = bat.bonkN.clone().negate(); moka.react(n, bat, bat.bonkPower > 13); fx.puff(bat.pos.clone().addScaledVector(n, -0.3), n, 12, 2.2); G.hold = 0.04; window.EchoPrefs?.buzz('tap'); rig.shake = Math.min(1, bat.bonkPower / 12); sound.bonk(bat.pos, bat.bonkPower); creatures.noise(bat.pos, 18); }
      if (e === 'land' || e === 'hang') { moka.play(e === 'hang' ? 'hang_grab' : 'land'); sound.land(bat.pos); if (e === 'hang') G.roost.copy(bat.pos); }
      if (e === 'takeoff') { moka.play('takeoff'); sound.flapBurst(bat.pos); }
      if (e === 'splash') { sound.splash(bat.pos); fx.ripple(new THREE.Vector3(bat.pos.x, world.waterBox.y + 0.03, bat.pos.z), 1.8); }
    }
    bat.events.length = 0;
    // a boost starts with one big stroke and a ring of pushed air
    const boosting = bat.state === 'fly' && intent.boost && bat.speed > 4;
    if (boosting && !G.boosted) { moka.play('boost', 1.2); fx.gust(bat.pos, bat.heading); window.EchoPrefs?.buzz('tap'); } G.boosted = boosting;
    // water answers wings passing close over it
    const wb = world.waterBox, low = wb && bat.pos.x > wb.min.x && bat.pos.x < wb.max.x && bat.pos.z > wb.min.z && bat.pos.z < wb.max.z ? bat.pos.y - wb.y : 9;
    if (low < 2.4 && bat.state === 'fly' && (G.ripT = (G.ripT || 0) - dt) <= 0) { G.ripT = 0.16 + low * 0.10; fx.ripple(new THREE.Vector3(bat.pos.x, wb.y + 0.03, bat.pos.z), 0.8 + 0.9 * (1 - low / 2.4)); }
    // a charged call shows a meter
    ui.charge(input.squeakCharge());
    // is there rock to hold, or something to bite, right here?
    if ((G.ctxT = (G.ctxT || 0) - dt) <= 0) {
      G.ctxT = 0.12; const p = bat.pos, fly = bat.state === 'fly';
      ui.context({ grab: fly && bat.speed < 7 && G.field.dist(p.x, p.y, p.z) > -1.3, hang: !fly, bite: creatures.near?.(p, 2.6) });
    }
    if (G.wake > 0 && (G.wake -= dt) <= 0) squeak('chirp');
    if (G.hitT > 0) G.hitT -= dt;
  }

  echoUniforms.uMoka.value.set(bat.pos.x, bat.pos.y, bat.pos.z, 4.5);
  moka.update(dt, bat, rig.mode, G.time, title ? 9 : rig.near);
  if (moka.hands?.[0]) { const k = bat.state === 'fly' && rig.mode !== 'first' ? Math.max(0, Math.min(1, (bat.speed - 8) / 6)) : 0; fx.air(moka.hands.map((b) => (k ? b.getWorldPosition(new THREE.Vector3()) : null)), k); }
  fx.update(dt, renderer.domElement.height);
  world.update(dt, G.time, bat, camera);
  creatures.update(dt, G.time, bat, (from, p) => hurt(from, p), G.state === 'play' && !paused);
  if (title && (G.titlePing = (G.titlePing ?? 1.2) - dt) <= 0) { G.titlePing = 6; echo.emit(bat.pos.clone().addScaledVector(bat.heading, 0.2), 'chirp', G.time); moka.play('squeak'); }
  if (!paused) discover();
  if (title) rig.showcase(bat, G.time, camera.aspect);
  else rig.update(paused ? 0.016 : dt, bat, G.time);
  G.section.place(camera, echoUniforms.uCutOn.value > 0.5);
  world.updateGlows(camera.position);
  for (const c of G.chunks) c.visible = c.geometry.boundingSphere.center.distanceTo(camera.position) - c.geometry.boundingSphere.radius < 85;
  sound.update(dt, camera, bat);
  document.body.classList.toggle('fp', rig.mode === 'first');
  ui.vignette(rig, bat);

  // exit
  if (!G.ended && world.gateOpen && bat.pos.y > G.A.layout.markers.exit[1] - 6) finish();
}

function squeak(kind) {
  const { bat, echo, moka, sound, creatures, world } = G;
  const origin = bat.pos.clone().addScaledVector(bat.heading, 0.2);
  echo.emit(origin, kind, G.time);
  moka.play(kind === 'call' ? 'call' : 'squeak');
  sound.squeak(kind, origin);
  sound.echoReturns(origin, kind, G.time);
  G.fx.call(origin, kind, KINDS[kind].speed); window.EchoPrefs?.buzz('echo');
  creatures.noise(origin, KINDS[kind].noise);
  world.onPing(origin, kind);
}

function bite() {
  const { bat, moka, fx } = G; if (G.biteT > G.time) return; G.biteT = G.time + 0.42;
  const fly = bat.state === 'fly', dir = bat.heading.clone(), at = bat.pos.clone().addScaledVector(dir, 0.62);
  if (fly) { moka.play('bite_lunge', 1.15); bat.vel.addScaledVector(dir, 5.5); } else moka.play('bite');
  // the jaws meet five frames in: teeth, sound and result land together
  G.later = { t: 0.13, f: () => {
    at.copy(bat.pos).addScaledVector(bat.heading, 0.62); fx.bite(at, bat.heading); G.sound.bite(bat.pos);
    const got = G.creatures.bite(bat.pos, bat.heading, () => { G.hearts = Math.min(G.maxHearts, G.hearts + 1); ui.updateHud(G); ui.toast('Crunchy. One heart back', 1.6); });
    if (got === 'hush') { G.hold = 0.1; G.rig.shake = 0.6; fx.hit(at, bat.heading, 0xedb158, 1.3); G.sound.bonk(bat.pos, 12); G.sound.hushWake(at); bat.vel.addScaledVector(bat.heading, -9); G.hitT = Math.max(G.hitT, 0.8); window.EchoPrefs?.buzz('bite'); ui.toast('It lets go and slinks away', 2.4); }
    else if (got) { fx.puff(at, bat.heading, 10, 2.5); window.EchoPrefs?.buzz('tap'); }
  } };
}

function setCam(m) { G.rig.setMode(m); store.set('view', m); ui.setCam(m); }
function cycleCam() { const order = ['side', 'third', 'first']; setCam(order[(order.indexOf(G.rig.mode) + 1) % 3]); }
ui.onCam = setCam; ui.onCycleCam = cycleCam;

function discover() {
  const p = G.bat.pos;
  for (const d of G.A.layout.discoveries) {
    if (G.journal.has(d.name)) continue;
    if (p.distanceTo(_v.set(...d.pos)) < d.radius) {
      G.journal.add(d.name);
      ui.discovery(d.name, d.text);
      G.sound.discovery();
    }
  }
}

function finish() {
  G.ended = true;
  G.moka.play('celebrate');
  G.sound.finale();
  const seeds = G.seeds.size, total = G.A.layout.starseeds.length;
  const places = G.journal.size, ptotal = G.A.layout.discoveries.length;
  setTimeout(() => ui.end(`Moka found the way out. Starseeds: ${seeds} of ${total}. Places discovered: ${places} of ${ptotal}.` +
    (seeds < total || places < ptotal ? ' The Hollow still has secrets.' : ' Every secret of the Hollow is yours.'), () => location.reload()), 1800);
}

// opened from the main menu's own page: leaving hands control back to it
if (window.parent !== window) document.querySelectorAll('a[href="index.html"]').forEach((a) => a.addEventListener('click', (e) => { e.preventDefault(); window.parent.postMessage('hollow-leave', '*'); }));

boot().catch((e) => { console.error(e); ui.error(String(e)); });
window.__hollow = () => G; window.__input = input;
