// The cave rock: Blender-built mesh chunks + the echo rock shader.
import * as THREE from 'three';
import { echoUniforms, ECHO_GLSL } from './echo.js';

// Tileable multi-octave noise texture made once at startup (R slab id, G mid, B broad, A cracks)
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
  for (let j = 0; j < cells; j++) for (let i = 0; i < cells; i++) pts.push([(i + rnd()) / cells, (j + rnd()) / cells, rnd()]);
  for (let y = 0; y < size; y++) for (let x = 0; x < size; x++) {
    const u = x / size, v = y / size;
    const fine = o[0](u, v) * 0.6 + o[1](u, v) * 0.4;
    const mid = o[1](u, v) * 0.5 + o[2](u, v) * 0.5;
    const broad = o[3](u, v) * 0.6 + o[4](u, v) * 0.4;
    let d1 = 9, d2 = 9, id = 0;
    for (const p of pts) {
      let dx = Math.abs(u - p[0]); dx = Math.min(dx, 1 - dx);
      let dy = Math.abs(v - p[1]); dy = Math.min(dy, 1 - dy);
      const d = dx * dx + dy * dy;
      if (d < d1) { d2 = d1; d1 = d; id = p[2]; } else if (d < d2) d2 = d;
    }
    const crack = Math.min(1, (Math.sqrt(d2) - Math.sqrt(d1)) * 26 + (fine - 0.5) * 0.35);
    const k = (x + y * size) * 4;
    data[k] = id * 255; data[k + 1] = mid * 255; data[k + 2] = broad * 255; data[k + 3] = crack * 255;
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
      attribute vec3 _light; varying vec3 vL;
      varying vec3 vW; varying vec3 vN; varying vec4 vC;
      void main() {
        vL = _light;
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
      varying vec3 vL;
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
        // slabs: big flat blocks, longer than tall, each with its own value and tilt
        vec4 sl = tri((vW + (t1.g - 0.5) * 1.6) * vec3(1.0, 1.75, 1.0), n, 0.030);
        vec4 sm = tri((vW + (t2.g - 0.5) * 0.5) * vec3(1.0, 1.6, 1.0), n, 0.085);
        // bump from the noise height (surface gradient)
        float h = t1.b * 0.9 + t1.g * 0.35 + t2.g * 0.12 + smoothstep(0.0, 0.5, sl.a) * 0.30 + smoothstep(0.0, 0.5, sm.a) * 0.10 + sl.r * 0.25;
        vec3 dpx = dFdx(vW), dpy = dFdy(vW);
        float dhx = dFdx(h), dhy = dFdy(h);
        vec3 r1 = cross(dpy, n), r2 = cross(n, dpx);
        float det = dot(dpx, r1);
        vec3 grad = (dhx * r1 + dhy * r2) * sign(det) / max(abs(det), 1e-6);
        float bumpFade = 1.0 / (1.0 + distance(cameraPosition, vW) * 0.06);
        n = normalize(n - grad * 0.8 * bumpFade);
        // palette: the plane decides the pigment. Tops take the sun and dust, faces are
        // umber and rose, undercuts fall to blue. Broad patches keep any plane from being flat.
        float broad = t1.b, mid = t1.g;
        float turn = vN.y + (mid - 0.5) * 0.45;
        vec3 under = mix(vec3(0.13, 0.14, 0.21), vec3(0.20, 0.14, 0.21), smoothstep(0.42, 0.58, broad));
        vec3 face = mix(vec3(0.27, 0.185, 0.155), vec3(0.24, 0.23, 0.27), smoothstep(0.40, 0.52, broad));
        face = mix(face, vec3(0.38, 0.22, 0.17), smoothstep(0.54, 0.62, mid) * 0.6);
        vec3 top = mix(vec3(0.40, 0.32, 0.23), vec3(0.52, 0.43, 0.29), smoothstep(0.42, 0.56, t2.g));
        vec3 alb = mix(under, face, smoothstep(-0.42, -0.12, turn));
        alb = mix(alb, top, smoothstep(0.38, 0.56, turn + sed * 0.15));
        // dry brush: strokes that run with the strata
        float strata = texture(tNoise, vec2(dot(vW.xz, vec2(0.7, 0.71)) * 0.035, vW.y * 0.26)).g;
        alb *= 0.80 + 0.42 * smoothstep(0.38, 0.62, strata) * (1.0 - abs(vN.y)) + 0.10 * smoothstep(0.35, 0.65, t2.g);
        alb *= 0.66 + 0.62 * sl.r + 0.26 * (sm.r - 0.5);
        alb = mix(alb, alb * vec3(1.22, 0.96, 0.78), step(0.62, sl.r) * 0.7);
        alb = mix(alb, alb * vec3(0.80, 0.98, 1.20), step(sl.r, 0.3) * 0.7);
        float fung = clamp(1.0 - abs(reg - 0.34) * 6.0, 0.0, 1.0);
        float crys = clamp(1.0 - abs(reg - 0.67) * 6.0, 0.0, 1.0) * step(0.5, reg);
        float ruin = smoothstep(0.85, 1.0, reg);
        alb = mix(alb, mix(vec3(0.09, 0.17, 0.19), vec3(0.16, 0.26, 0.17), mid), fung * 0.5);
        alb = mix(alb, mix(vec3(0.16, 0.10, 0.34), vec3(0.32, 0.20, 0.46), smoothstep(0.4, 0.6, broad)), crys * 0.42);
        alb = mix(alb, vec3(0.42, 0.32, 0.23) * (0.8 + 0.4 * t2.g), ruin * 0.45);
        // moss lies on everything that faces up, thickest where water or spores reach
        float damp = clamp(0.35 + wet * 0.8 + fung * 0.7 - crys * 1.2 - smoothstep(60.0, 10.0, vW.x) * 0.25, 0.0, 1.0);
        float moss = smoothstep(0.62, 0.80, vN.y + (broad - 0.5) * 1.1 + (mid - 0.5) * 0.3) * damp;
        vec3 mossc = mix(vec3(0.05, 0.17, 0.15), vec3(0.20, 0.33, 0.12), smoothstep(0.36, 0.62, broad * 0.7 + t2.g * 0.3 + (n.y - 0.75) * 0.5));
        alb = mix(alb, mossc, moss * 0.92);
        wet *= 1.0 - moss * 0.7;
        alb *= mix(1.0, 0.62, wet);
        alb *= (0.42 + 0.58 * smoothstep(0.02, 0.30, sl.a)) * (0.74 + 0.26 * smoothstep(0.0, 0.3, sm.a));           // inked cracks
        // light
        vec3 eCol;
        vec4 e = echoReveal(vW, n, eCol);
        vec3 V = normalize(cameraPosition - vW);
        // the squeak lights form, not fog: broad planes, coloured by the place it lands in
        float rev = e.x * (0.42 + 0.72 * planes(n.y * 0.35 + 0.55, broad));
        eCol = mix(eCol, zoneTint(vW) * 2.2, 0.28);
        vec3 glo = glowLight(vW, n);
        float cavity = 0.18 + 0.82 * ao * ao;
        float up = planes(n.y * 0.5 + 0.5, mid);
        vec3 zt = zoneTint(vW);
        vec3 baked = vL * (0.72 + 0.42 * smoothstep(0.42, 0.58, mid)) * (0.72 + 0.4 * clamp(dot(n, vN), 0.0, 1.0));
        vec3 light = (zt * vec3(0.62, 0.80, 1.25) * up * 0.25 + baked * 1.55) * uDusk * (0.55 + 0.45 * ao) + glo * 1.15 + rev * eCol * vec3(0.94, 0.98, 1.02) * 1.15;
        vec3 col = alb * light * cavity;
        // wet sheen catches echoes and glow
        float fres = pow(1.0 - clamp(dot(n, V), 0.0, 1.0), 3.0);
        col += (rev * eCol + glo * 0.5 + zoneTint(vW) * 0.10) * wet * (0.06 + 0.45 * fres);
        // living light: soft lichen blooms in the garden and crown, never thin lines
        float bloom = smoothstep(0.60, 0.74, t2.b * 0.55 + t1.g * 0.45) * (crys + fung);
        col += bloom * mix(vec3(0.10, 0.45, 0.34), vec3(0.34, 0.16, 0.62), crys) * 0.16;
        // wavefront and contour lines
        col += eCol * e.y * (0.35 + 0.65 * ao) * 0.5;
        col += eCol * e.z * 0.04;
        gHazeP = vW;
        col = echoFog(col, distance(cameraPosition, vW), e.w);
        // the far side of a slice, seen from inside the rock
        if (!gl_FrontFacing) col = sectionPaint(vW, 0.35);
        gl_FragColor = vec4(col, 1.0);
        #include <tonemapping_fragment>
        #include <colorspace_fragment>
      }`,
    side: THREE.DoubleSide,
  });
}
