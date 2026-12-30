// Echolocation: sound pings that travel through the cave and reveal it.
//
// Every surface shader in The Hollow calls echoReveal(): a ping is a sphere of
// sound expanding from where Moka squeaked.  Where the wavefront touches a
// surface it draws a bright line; behind the front the surface stays lit and
// slowly dissolves back into darkness.  Sound is blocked by rock: the shader
// marches the baked distance field from each surface point towards the ping's
// origin, so the far side of a pillar stays dark (a sound shadow).
import * as THREE from 'three';

export const MAX_PINGS = 6;
export const MAX_GLOWS = 14;

export const KINDS = {
  chirp: { speed: 30, range: 26, strength: 1.0, decay: 2.4, width: 0.7, noise: 22 },
  call:  { speed: 22, range: 70, strength: 1.25, decay: 4.2, width: 1.15, noise: 70 },
  pulse: { speed: 14, range: 9, strength: 0.6, decay: 1.4, width: 0.6, noise: 0 },   // ambient: things that sing back
};

export const echoUniforms = {
  uTime: { value: 0 },
  uPingA: { value: Array.from({ length: MAX_PINGS }, () => new THREE.Vector4(0, -999, 0, -99)) },
  uPingB: { value: Array.from({ length: MAX_PINGS }, () => new THREE.Vector4(1, 0, 0, 1)) },
  uPingC: { value: Array.from({ length: MAX_PINGS }, () => new THREE.Vector4(0.6, 0.85, 1.0, 1)) },
  uGlowP: { value: Array.from({ length: MAX_GLOWS }, () => new THREE.Vector4(0, -999, 0, 1)) },
  uGlowC: { value: Array.from({ length: MAX_GLOWS }, () => new THREE.Vector4(0, 0, 0, 0)) },
  uSdf: { value: null },
  uLit: { value: null },                                   // light baked in Blender, as a coarse volume
  uLitOrigin: { value: new THREE.Vector3() },
  uLitExtent: { value: new THREE.Vector3(1, 1, 1) },
  uSdfOrigin: { value: new THREE.Vector3() },
  uSdfExtent: { value: new THREE.Vector3(1, 1, 1) },
  uMoka: { value: new THREE.Vector4(0, 0, 0, 4.5) },       // xyz, radius of Moka's faint presence light
  uMokaColor: { value: new THREE.Vector3(0.10, 0.11, 0.16) },
  uAmbient: { value: 0.012 },
  uFog: { value: new THREE.Vector4(1, 1, 1, 0.020) },      // haze tint, density
  uDusk: { value: 1 },                                     // how strong the painted twilight is
  uCut: { value: new THREE.Vector4(0, 0, 0, 0) },          // side view cutaway plane (xyz normal, w=d), w=0 off
  uCutOn: { value: 0 },
  tGrain: { value: null },                                 // the rock noise, shared with props
};

// GLSL shared by every material
export const ECHO_GLSL = /* glsl */`
uniform float uTime;
uniform vec4 uPingA[${MAX_PINGS}];
uniform vec4 uPingB[${MAX_PINGS}];
uniform vec4 uPingC[${MAX_PINGS}];
uniform vec4 uGlowP[${MAX_GLOWS}];
uniform vec4 uGlowC[${MAX_GLOWS}];
uniform highp sampler3D uSdf;
uniform highp sampler3D uLit;
uniform vec3 uLitOrigin;
uniform vec3 uLitExtent;
uniform vec3 uSdfOrigin;
uniform vec3 uSdfExtent;
uniform vec4 uMoka;
uniform vec3 uMokaColor;
uniform float uAmbient;
uniform float uDusk;
uniform vec4 uFog;
uniform vec4 uCut;
uniform float uCutOn;

vec3 gHazeP = vec3(0.0);           // set before echoFog: where the haze is seen
float echoHash(vec3 p) {
  p = fract(p * 0.3183099 + vec3(0.1, 0.2, 0.3));
  p *= 17.0;
  return fract(p.x * p.y * p.z * (p.x + p.y + p.z));
}
float sdfAt(vec3 p) {
  vec3 uvw = (p - uSdfOrigin) / uSdfExtent;
  return (texture(uSdf, uvw).r * 255.0 - 128.0) / 16.0;
}
// the painter's light (lamps, skylight and bounce) at a point in the air
vec3 litAt(vec3 p) { vec3 c = texture(uLit, (p - uLitOrigin) / uLitExtent).rgb; return c * c * 4.0; }
// how much sound gets from a to b (1 = open air, ~0.15 = behind rock)
float soundPath(vec3 a, vec3 b) {
  vec3 d = b - a; float L = length(d);
  if (L < 1.0) return 1.0;
  vec3 s = d / L;
  float m = min(L, 28.0);
  float block = 0.0;
  for (int i = 1; i <= 7; i++) {
    float t = m * (float(i) / 7.5);
    float v = sdfAt(a + s * t);
    block = max(block, smoothstep(0.15, 1.1, v));
  }
  return mix(1.0, 0.12, block);
}
// Returns: x = reveal light, y = wavefront glow, z = contour lines, w = dissolve mask.
// col receives the tint of the pings that reveal this point.
vec4 echoReveal(vec3 p, vec3 n, out vec3 col) {
  vec4 acc = vec4(0.0);
  col = vec3(0.0);
  for (int i = 0; i < ${MAX_PINGS}; i++) {
    vec4 A = uPingA[i];  // origin, t0
    vec4 B = uPingB[i];  // speed, range, strength, decay
    vec4 C = uPingC[i];  // tint rgb, front width
    float age = uTime - A.w;
    if (age < 0.0 || B.z <= 0.0) continue;
    float d = distance(p, A.xyz);
    if (d > B.y) continue;
    float r = B.x * age;
    float since = age - d / B.x;
    float fall = 1.0 - smoothstep(B.y * 0.45, B.y, d);
    if (since < -C.w / B.x) continue;   // not reached yet
    float occ = soundPath(p + n * 0.35, A.xyz);
    vec3 toO = normalize(A.xyz - p);
    float facing = 0.13 + 0.87 * pow(clamp(dot(n, toO) * 0.5 + 0.5, 0.0, 1.0), 1.7);
    float q = (d - r) / C.w;                       // crisp leading edge, soft wake
    float front = (q > 0.0 ? exp(-q * q * 5.0) : exp(q * 1.1)) * (0.55 + 0.45 * facing) * fall * (0.35 + 0.65 * occ) * B.z;
    float linger = since > 0.0 ? exp(-since / B.w) : 0.0;
    float rev = linger * fall * facing * occ * B.z;
    // contour lines: rings of equal distance from the squeak, they fade first
    float ring = abs(fract(d * 0.42) - 0.5);
    float lines = (1.0 - smoothstep(0.0, 0.06, ring)) * linger * linger * fall * occ;
    acc.x += rev; acc.y += front; acc.z += lines;
    acc.w = max(acc.w, linger * fall);
    col += C.rgb * (rev + front);
  }
  float tot = acc.x + acc.y + 1e-4;
  col /= tot;
  acc.x = acc.x / (1.0 + acc.x * 0.55);        // close surfaces keep their colour
  return acc;
}
// soft bioluminescent point lights (no shadows), wrap lit
vec3 glowLight(vec3 p, vec3 n) {
  vec3 L = vec3(0.0);
  for (int i = 0; i < ${MAX_GLOWS}; i++) {
    vec4 G = uGlowP[i]; vec4 C = uGlowC[i];
    if (C.w <= 0.0) continue;
    vec3 d = G.xyz - p; float dist = length(d);
    float att = clamp(1.0 - dist / G.w, 0.0, 1.0); att *= att;
    float wrap = clamp((dot(n, d / max(dist, 1e-3)) + 0.4) / 1.4, 0.0, 1.0);
    L += C.rgb * C.w * att * wrap;
  }
  vec3 dm = uMoka.xyz - p; float dmL = length(dm);
  float am = clamp(1.0 - dmL / uMoka.w, 0.0, 1.0);
  L += uMokaColor * am * am * (0.4 + 0.6 * clamp(dot(n, dm / max(dmL, 1e-3)), 0.0, 1.0));
  return L;
}
// The painted twilight: each part of the cave has its own colour of light, laid in
// like a wash.  It is dim (the squeak still does the seeing) but never plain black.
vec3 zoneTint(vec3 p) {
  vec3 c = vec3(0.13, 0.21, 0.37) * 0.55; float w = 0.55;                     // deep ultramarine
  #define ZONE(P, R, C) { vec3 q = (p - P) / R; float k = exp(-dot(q, q)); c += C * k * 1.6; w += k * 1.6; }
  ZONE(vec3(2.0, 2.0, 0.0), vec3(11.0, 9.0, 9.0), vec3(0.62, 0.90, 1.35))          // the roost: first blue
  ZONE(vec3(30.0, -3.0, 0.0), vec3(16.0, 8.0, 9.0), vec3(0.22, 0.86, 1.00))        // the passage: sea glass
  ZONE(vec3(92.0, -4.0, -24.0), vec3(26.0, 26.0, 20.0), vec3(0.14, 0.74, 0.86))    // the falls: turquoise
  ZONE(vec3(122.0, -7.0, 12.0), vec3(18.0, 13.0, 16.0), vec3(0.72, 0.40, 0.22))    // the ruins: lamp gold
  ZONE(vec3(79.0, -2.0, 6.0), vec3(13.0, 24.0, 14.0), vec3(0.42, 0.56, 0.78))      // moonbeam
  ZONE(vec3(60.0, -23.0, 63.0), vec3(24.0, 14.0, 20.0), vec3(0.16, 0.50, 0.30))    // the garden: leaf green
  ZONE(vec3(128.0, 70.0, -17.0), vec3(16.0, 14.0, 16.0), vec3(0.34, 0.28, 0.58))   // the crown: violet
  ZONE(vec3(43.0, 12.0, 0.0), vec3(8.0, 6.0, 8.0), vec3(0.66, 0.42, 0.26))         // painted roost: clay
  ZONE(vec3(166.0, 50.0, 3.0), vec3(12.0, 50.0, 12.0), vec3(0.32, 0.44, 0.78))     // the way out: moonlight
  return c / w;
}
// graphic light: two broad planes with a hand-cut edge between them
float planes(float x, float wobble) {
  x += (wobble - 0.5) * 0.34;
  return 0.30 + 0.34 * smoothstep(0.30, 0.40, x) + 0.36 * smoothstep(0.62, 0.70, x);
}
vec3 duskLight(vec3 p, vec3 n, float wobble) {
  vec3 z = zoneTint(p);
  float up = planes(n.y * 0.5 + 0.5, wobble);
  vec3 cool = z * vec3(0.62, 0.78, 1.25), warm = z * vec3(1.25, 1.10, 0.92);
  vec3 b = litAt(p + n * 1.2);
  return (mix(cool, warm, up) * up * 0.24 + b * (0.22 + 1.0 * up) * 1.15) * uDusk;
}
// air is not empty: haze takes the colour of the light it hangs in, so distance reads
// as stacked washes, pale where the skylight pours in and ink blue where it doesn't
vec3 hazeAt(vec3 p) {
  vec3 d = p - cameraPosition; float L = length(d); d /= max(L, 1e-3); L = min(L, 75.0);
  vec3 s = litAt(cameraPosition + d * L * 0.22) * 0.8 + litAt(cameraPosition + d * L * 0.45) + litAt(cameraPosition + d * L * 0.70) + litAt(cameraPosition + d * L * 0.93) * 0.9;
  return (zoneTint(p) * 0.050 + s * 0.135 * vec3(0.84, 1.0, 1.10)) * uFog.rgb * uDusk;
}
vec3 echoFog(vec3 c, float dist, float revealed) {
  float f = 1.0 - exp(-pow(uFog.w * 1.15 * dist * (1.0 - 0.45 * clamp(revealed, 0.0, 1.0)), 1.45));   // clear foreground, then washes
  return mix(c, hazeAt(gHazeP), f);
}
// solid rock seen in cross-section: inked strata, lit along the cut edge
vec3 sectionPaint(vec3 p, float d) {
  vec3 z = zoneTint(p);
  float a = p.y * 0.55 + 0.9 * sin(p.x * 0.21 + p.z * 0.17) + 0.45 * sin(p.x * 0.63 - p.z * 0.4 + p.y * 0.3);
  float band = smoothstep(0.40, 0.55, abs(fract(a * 0.5) - 0.5) * 2.0);
  // a dark foreground frame, like the near rocks in a painting: ink with a breath of strata,
  // and a thin lip of rock that catches whatever light is in the room behind it
  vec3 c = mix(vec3(0.014, 0.013, 0.022), vec3(0.026, 0.022, 0.030) + z * 0.012, band);
  c *= mix(1.0, 0.30, smoothstep(0.4, 6.0, d));
  vec3 lip = z * 0.10 + litAt(p) * 0.8 * vec3(0.60, 0.48, 0.38) + vec3(0.030, 0.024, 0.022);
  c += min(lip, vec3(0.5)) * (exp(-d * 9.0) + 0.16 * exp(-d * 1.8));
  return c;
}
`;

// Patch a MeshStandardMaterial (props, creatures, Moka) so it is lit by echoes
// and glow lights instead of ordinary scene lights.  Keeps PBR shading.
export function echoify(mat, opts = {}) {
  const rim = opts.rim ?? 0.6;
  const reveal = opts.reveal ?? 1.0;
  const glow = !!opts.glow;                       // vertex alpha = self glow (see art/tools/sculpt.py)
  const gain = mat.userData.glowGain = { value: opts.gain ?? 1 };
  if (glow && mat.emissive) mat.emissive.setRGB(0, 0, 0);     // glow comes from vertex alpha, not the preview emission
  mat.onBeforeCompile = (sh) => {
    Object.assign(sh.uniforms, echoUniforms);
    sh.uniforms.uRim = { value: rim };
    sh.uniforms.uRevealGain = { value: reveal };
    sh.uniforms.uGlowGain = gain;
    sh.vertexShader = sh.vertexShader
      .replace('#include <common>', '#include <common>\nvarying vec3 vEchoW;')
      .replace('#include <project_vertex>', `#include <project_vertex>
        vec4 ewp = vec4(transformed, 1.0);
        #ifdef USE_INSTANCING
          ewp = instanceMatrix * ewp;
        #endif
        vEchoW = (modelMatrix * ewp).xyz;`);
    sh.fragmentShader = sh.fragmentShader
      .replace('#include <common>', `#include <common>\nvarying vec3 vEchoW;\nuniform float uRim;\nuniform float uRevealGain;\nuniform float uGlowGain;\nuniform sampler2D tGrain;\n${ECHO_GLSL}\nvec4 gEchoAcc = vec4(0.0);`)
      .replace('#include <clipping_planes_fragment>', `#include <clipping_planes_fragment>
        if (uCutOn > 0.5 && dot(vEchoW, uCut.xyz) < uCut.w) discard;
        ${opts.hero ? '' : 'if (distance(cameraPosition, vEchoW) < 0.7 + 1.5 * echoHash(floor(vEchoW * 9.0))) discard;     // leaves part in front of the lens'}`)
      .replace('#include <roughnessmap_fragment>', `${opts.grain ? `
        {
          // weathering: the cave's own noise, so props sit in the same rock as the walls
          vec3 gn = normalize(cross(dFdx(vEchoW), dFdy(vEchoW)));
          vec3 gb = pow(abs(gn), vec3(4.0)); gb /= gb.x + gb.y + gb.z;
          vec4 g1 = texture2D(tGrain, vEchoW.zy * 0.16) * gb.x + texture2D(tGrain, vEchoW.xz * 0.16) * gb.y + texture2D(tGrain, vEchoW.xy * 0.16) * gb.z;
          vec4 g2 = texture2D(tGrain, vEchoW.zy * 0.7) * gb.x + texture2D(tGrain, vEchoW.xz * 0.7) * gb.y + texture2D(tGrain, vEchoW.xy * 0.7) * gb.z;
          float k = (0.45 + 0.75 * g1.b) * (0.7 + 0.45 * g2.g) * (0.55 + 0.45 * smoothstep(0.0, 0.45, g1.a));
          float pale = smoothstep(0.12, 0.45, dot(diffuseColor.rgb, vec3(0.333)));   // bare stone takes the most
          diffuseColor.rgb *= mix(1.0, k * 0.42, 0.35 + 0.65 * pale);
          diffuseColor.rgb = mix(diffuseColor.rgb, diffuseColor.rgb * vec3(0.82, 0.92, 1.15), pale * (1.0 - g1.g));
        }` : ''}
        #include <roughnessmap_fragment>`)
      .replace('#include <lights_fragment_end>', `#include <lights_fragment_end>
        {
          vec3 wN = normalize(inverseTransformDirection(normal, viewMatrix));
          vec3 eCol;
          vec4 e = echoReveal(vEchoW, wN, eCol); gEchoAcc = e;
          vec3 gl = glowLight(vEchoW, wN);
          e.x *= 0.45 + 0.66 * planes(wN.y * 0.4 + 0.55, 0.5);
          eCol = mix(eCol, zoneTint(vEchoW) * 2.2, 0.22);
          vec3 V = normalize(cameraPosition - vEchoW);
          float fres = pow(1.0 - clamp(dot(wN, V), 0.0, 1.0), 2.5);
          float wob = 0.5;
          reflectedLight.indirectDiffuse += diffuseColor.rgb * (gl * 1.3 + duskLight(vEchoW, wN, wob) * 1.5 + uAmbient + e.x * eCol * 0.95 * uRevealGain);
          reflectedLight.directSpecular += eCol * e.x * fres * 0.25;
          totalEmissiveRadiance += eCol * (e.y * 0.55 + fres * uRim * (e.x + e.y) * 0.8);
          ${opts.hero ? `
          // hero light: a soft key over the camera's shoulder and a cool rim, on Moka only,
          // so the pose always reads against a black cave
          vec3 hr = normalize(cross(V, vec3(0.0, 1.0, 0.0)) + vec3(1e-4));
          vec3 hk = normalize(V * 0.55 + vec3(0.0, 0.85, 0.0) + hr * 0.45);
          float key = clamp(dot(wN, hk) * 0.6 + 0.4, 0.0, 1.0);
          reflectedLight.indirectDiffuse += diffuseColor.rgb * vec3(0.60, 0.66, 0.92) * (0.10 + 0.55 * key * key);
          float up = clamp(wN.y * 0.6 + 0.4, 0.0, 1.0);
          totalEmissiveRadiance += vec3(0.34, 0.52, 0.86) * pow(1.0 - clamp(dot(wN, V), 0.0, 1.0), 3.0) * (0.12 + 0.5 * up);` : ''}
          ${glow ? `
          #ifdef USE_COLOR_ALPHA
            // living light: always breathing a little, flaring as sound washes over it
            float breath = 0.85 + 0.15 * sin(uTime * 1.1 + vEchoW.x * 0.7 + vEchoW.z * 0.9);
            totalEmissiveRadiance += vColor.rgb * vColor.a * uGlowGain * (breath * 0.62 + e.x * 0.7 + e.y * 1.1);
          #endif` : ''}
        }`)
      .replace('#include <fog_fragment>', `
        {
          gHazeP = vEchoW;
          gl_FragColor.rgb = echoFog(gl_FragColor.rgb, distance(cameraPosition, vEchoW), gEchoAcc.w);
          ${opts.hero ? 'gl_FragColor.a = 0.0;       // keeps the face crisp in the painted pass' : ''}
        }`);
  };
  mat.customProgramCacheKey = () => 'echo2' + rim + '_' + reveal + glow + !!opts.hero + !!opts.grain;
  return mat;
}

// Ping bookkeeping on the CPU side
export class EchoSystem {
  constructor() {
    this.pings = [];      // {origin, t0, kind, cfg, tint}
    this.slot = 0;
    this.listeners = [];  // callbacks(ping) for gameplay reactions
  }
  emit(origin, kindName, time, tint) {
    const cfg = KINDS[kindName];
    const ping = { origin: origin.clone(), t0: time, kind: kindName, cfg, tint: tint || new THREE.Color(0.74, 0.92, 1.0), hits: new Set() };
    const i = this.slot; this.slot = (this.slot + 1) % MAX_PINGS;
    this.pings[i] = ping;
    const u = echoUniforms;
    u.uPingA.value[i].set(origin.x, origin.y, origin.z, time);
    u.uPingB.value[i].set(cfg.speed, cfg.range, cfg.strength, cfg.decay);
    u.uPingC.value[i].set(ping.tint.r, ping.tint.g, ping.tint.b, cfg.width);
    for (const f of this.listeners) f(ping);
    return ping;
  }
  // radius of the wavefront for a ping now
  radius(ping, time) { return (time - ping.t0) * ping.cfg.speed; }
  // visit things the wavefront has just reached (each once per ping)
  sweep(time, things, onHit) {
    for (const ping of this.pings) {
      if (!ping) continue;
      const r = this.radius(ping, time);
      if (r > ping.cfg.range + 2) continue;
      for (const t of things) {
        if (ping.hits.has(t)) continue;
        const d = (t.position || t.pos).distanceTo(ping.origin);
        if (d <= r && d <= ping.cfg.range) { ping.hits.add(t); onHit(t, ping, d); }
      }
    }
  }
  // how lit a point is right now (CPU estimate, no occlusion), for gameplay
  litAt(p, time) {
    let v = 0;
    for (const ping of this.pings) {
      if (!ping) continue;
      const d = p.distanceTo(ping.origin), since = time - ping.t0 - d / ping.cfg.speed;
      if (since < 0 || d > ping.cfg.range) continue;
      v += Math.exp(-since / ping.cfg.decay) * (1 - Math.max(0, (d - ping.cfg.range * 0.45) / (ping.cfg.range * 0.55)));
    }
    return v;
  }
}
