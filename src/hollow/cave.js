// The cave rock: Blender-built mesh chunks + the echo rock shader.
import * as THREE from 'three';
import { echoUniforms, ECHO_GLSL } from './echo.js';

// Tileable multi-octave noise texture made once at startup (R fine, G mid, B broad, A cracks)
export function makeRockNoise(size = 256) {
  const data = new Uint8Array(size * size * 4);
  const rnd = mulberry(91);
  const octave = (cells) => {
    const g = new Float32Array(cells * cells);
    for (let i = 0; i < g.length; i++) g[i] = rnd();
    return (x, y) => {
      const fx = x * cells, fy = y * cells;
      const ix = Math.floor(fx), iy = Math.floor(fy);
      const tx = fx - ix, ty = fy - iy;
      const sx = tx * tx * (3 - 2 * tx), sy = ty * ty * (3 - 2 * ty);
      const a = g[(ix % cells) + (iy % cells) * cells], b = g[((ix + 1) % cells) + (iy % cells) * cells];
      const c = g[(ix % cells) + ((iy + 1) % cells) * cells], d = g[((ix + 1) % cells) + ((iy + 1) % cells) * cells];
      return a + (b - a) * sx + (c - a) * sy + (a - b - c + d) * sx * sy;
    };
  };
  const o = [octave(64), octave(32), octave(16), octave(8), octave(4)];
  // cracks: distance to nearest cell edge in a jittered (voronoi) grid
  const cells = 10, pts = [];
  for (let j = 0; j < cells; j++) for (let i = 0; i < cells; i++) pts.push([(i + rnd()) / cells, (j + rnd()) / cells]);
  for (let y = 0; y < size; y++) for (let x = 0; x < size; x++) {
    const u = x / size, v = y / size;
    const fine = o[0](u, v) * 0.6 + o[1](u, v) * 0.4;
    const mid = o[1](u, v) * 0.5 + o[2](u, v) * 0.5;
    const broad = o[3](u, v) * 0.6 + o[4](u, v) * 0.4;
    let d1 = 9, d2 = 9;
    for (const p of pts) {
      let dx = Math.abs(u - p[0]); dx = Math.min(dx, 1 - dx);
      let dy = Math.abs(v - p[1]); dy = Math.min(dy, 1 - dy);
      const d = dx * dx + dy * dy;
      if (d < d1) { d2 = d1; d1 = d; } else if (d < d2) d2 = d;
    }
    const crack = Math.min(1, (Math.sqrt(d2) - Math.sqrt(d1)) * 18);
    const k = (x + y * size) * 4;
    data[k] = fine * 255; data[k + 1] = mid * 255; data[k + 2] = broad * 255; data[k + 3] = crack * 255;
  }
  const tex = new THREE.DataTexture(data, size, size, THREE.RGBAFormat);
  tex.wrapS = tex.wrapT = THREE.RepeatWrapping;
  tex.magFilter = THREE.LinearFilter; tex.minFilter = THREE.LinearMipmapLinearFilter;
  tex.generateMipmaps = true; tex.needsUpdate = true;
  return tex;
}

function mulberry(a) {
  return () => { a |= 0; a = a + 0x6D2B79F5 | 0; let t = Math.imul(a ^ a >>> 15, 1 | a); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; };
}

export function makeRockMaterial(noiseTex) {
  return new THREE.ShaderMaterial({
    vertexColors: true,
    uniforms: Object.assign({ tNoise: { value: noiseTex } }, echoUniforms),
    vertexShader: /* glsl */`
      varying vec3 vW; varying vec3 vN; varying vec4 vC;
      void main() {
        vec4 w = modelMatrix * vec4(position, 1.0);
        vW = w.xyz; vN = normalize(mat3(modelMatrix) * normal);
        #ifdef USE_COLOR_ALPHA
          vC = color;
        #else
          vC = vec4(1.0, 0.0, 0.0, 0.0);
        #endif
        gl_Position = projectionMatrix * viewMatrix * w;
      }`,
    fragmentShader: /* glsl */`
      precision highp float;
      precision highp sampler3D;
      uniform sampler2D tNoise;
      varying vec3 vW; varying vec3 vN; varying vec4 vC;
      ${ECHO_GLSL}
      vec4 tri(vec3 p, vec3 n, float s) {
        vec3 b = pow(abs(n), vec3(4.0)); b /= (b.x + b.y + b.z);
        return texture(tNoise, p.zy * s) * b.x + texture(tNoise, p.xz * s) * b.y + texture(tNoise, p.xy * s) * b.z;
      }
      void main() {
        if (uCutOn > 0.5 && dot(vW, uCut.xyz) < uCut.w) discard;
        vec3 n = normalize(vN);
        if (!gl_FrontFacing) n = -n;
        float ao = vC.r, sed = vC.g, wet = vC.b, reg = vC.a;
        vec4 t1 = tri(vW, n, 0.055);
        vec4 t2 = tri(vW, n, 0.21);
        // bump from the noise height (surface gradient)
        float h = t1.b * 0.9 + t1.g * 0.35 + t2.g * 0.12 + smoothstep(0.0, 0.5, t1.a) * 0.18;
        vec3 dpx = dFdx(vW), dpy = dFdy(vW);
        float dhx = dFdx(h), dhy = dFdy(h);
        vec3 r1 = cross(dpy, n), r2 = cross(n, dpx);
        float det = dot(dpx, r1);
        vec3 grad = (dhx * r1 + dhy * r2) * sign(det) / max(abs(det), 1e-6);
        float bumpFade = 1.0 / (1.0 + distance(cameraPosition, vW) * 0.06);
        n = normalize(n - grad * 0.8 * bumpFade);
        // palette: cold slate, warm sediment, region tints
        vec3 slate = mix(vec3(0.105, 0.115, 0.15), vec3(0.17, 0.18, 0.21), t1.g);
        slate *= 0.75 + 0.5 * t2.r;
        vec3 sedc = mix(vec3(0.20, 0.17, 0.14), vec3(0.26, 0.23, 0.19), t2.g);
        vec3 alb = mix(slate, sedc, smoothstep(0.25, 0.8, sed + (t1.b - 0.5) * 0.4));
        float fung = clamp(1.0 - abs(reg - 0.34) * 6.0, 0.0, 1.0);
        float crys = clamp(1.0 - abs(reg - 0.67) * 6.0, 0.0, 1.0) * step(0.5, reg);
        float ruin = smoothstep(0.85, 1.0, reg);
        alb = mix(alb, mix(vec3(0.07, 0.14, 0.13), vec3(0.12, 0.22, 0.16), sed), fung * 0.8);
        alb = mix(alb, vec3(0.16, 0.12, 0.24) * (0.8 + 0.4 * t1.g), crys * 0.85);
        alb = mix(alb, vec3(0.27, 0.22, 0.17) * (0.8 + 0.4 * t2.g), ruin * 0.7);
        alb *= mix(1.0, 0.55, wet);
        alb *= 0.65 + 0.35 * t1.a;           // dark cracks
        // light
        vec3 eCol;
        vec4 e = echoReveal(vW, n, eCol);
        vec3 V = normalize(cameraPosition - vW);
        float dissolve = step(echoHash(floor(vW * 9.0)), e.w * 2.2);  // sonar grain while fading
        float rev = e.x * mix(0.35, 1.0, dissolve);
        vec3 light = glowLight(vW, n) + uAmbient * (0.4 + ao) + rev * eCol * vec3(0.80, 0.93, 1.12) * 1.05;
        vec3 col = alb * light * (0.12 + 0.88 * ao * ao);
        // wet sheen catches echoes and glow
        float fres = pow(1.0 - clamp(dot(n, V), 0.0, 1.0), 3.0);
        col += (rev * eCol + glowLight(vW, n) * 0.5) * wet * (0.08 + 0.5 * fres);
        // biolum mineral veins in crystal and fungal zones (always faintly on)
        float vein = smoothstep(0.92, 1.0, 1.0 - t2.a) * (crys * 1.0 + fung * 0.5);
        col += vein * mix(vec3(0.25, 0.9, 0.85), vec3(0.6, 0.35, 1.0), crys) * 0.35;
        // wavefront and contour lines
        col += eCol * e.y * (0.35 + 0.65 * ao) * 0.55;
        col += eCol * e.z * 0.13;
        col = echoFog(col, distance(cameraPosition, vW), e.w);
        // side view section: back faces seen through the cut become a dark solid
        if (!gl_FrontFacing) col = vec3(0.012, 0.013, 0.022) + eCol * e.x * 0.03;
        gl_FragColor = vec4(col, 1.0);
        #include <tonemapping_fragment>
        #include <colorspace_fragment>
      }`,
    side: THREE.DoubleSide,
  });
}
