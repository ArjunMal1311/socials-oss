// Hair: a few hundred thick locks, each a bent, pointed, grooved piece of its own. They grow out of the head, fall, and never go through it.
import * as T from 'three';
import { V, clamp, lerp, random } from './lens.js';
import { NOISE } from './stuff.js';

export const HEAD = { w: 1.36, h: 1.26, d: 1.24, r: .36 };
/** How far a point is from the head, and which way is out */
const outside = (p, H = HEAD) => { const x = Math.abs(p.x) - H.w / 2 + H.r, y = Math.abs(p.y) - H.h / 2 + H.r, z = Math.abs(p.z) - H.d / 2 + H.r, a = Math.max(x, 0), b = Math.max(y, 0), c = Math.max(z, 0), l = Math.hypot(a, b, c); if (l > 1e-6) return [l - H.r, V(Math.sign(p.x) * a / l, Math.sign(p.y) * b / l, Math.sign(p.z) * c / l)]; return x > y && x > z ? [x - H.r, V(Math.sign(p.x), 0, 0)] : y > z ? [y - H.r, V(0, Math.sign(p.y), 0)] : [z - H.r, V(0, 0, Math.sign(p.z))]; };
const onHead = d => { let p = d.clone().normalize().multiplyScalar(2); for (let i = 0; i < 24; i++) { const [q] = outside(p); p.addScaledVector(p.clone().normalize(), -q * .9); } return p; };

/** The styles. Each is a list of tufts: how many, where on the head (a direction), which way they go, how long and wide, how much they fall. */
const STYLES = {
  spikes: r => [
    { n: 96, at: () => V((r() - .5) * 1.9, .75 + .5 * r(), (r() - .60) * 1.9), go: p => V(p.x * 1.6 + (r() - .5) * .9, .62 + .35 * r(), p.z * 1.2 + (r() - .5) * .9), long: [.46, .78], wide: [.075, .125], fall: 2.0 },
    { n: 34, at: () => V((r() - .5) * 1.6, .92, .52 + .30 * r()), go: p => V(p.x * .8 + .45 * Math.sin(p.x * 6 + 1) + (r() - .5) * .7, .40, 1.0), long: [.54, .84], wide: [.07, .115], fall: 4.8 },
    { n: 84, at: () => { const s = r() < .5 ? -1 : 1; return V(s, -.05 + .85 * r(), .50 - 1.4 * r()); }, go: p => V(p.x * .85, .05 + .35 * r(), (r() - .6) * .9), long: [.40, .68], wide: [.075, .12], fall: 4.2 },
    { n: 18, at: () => { const s = r() < .5 ? -1 : 1; return V(s, .42 + .45 * r(), .66 + .2 * r()); }, go: p => V(p.x * .55, -.25, .55 * r()), long: [.42, .66], wide: [.075, .11], fall: 4 },
    { n: 70, at: () => V((r() - .5) * 1.7, -.35 + 1.15 * r(), -1), go: () => V((r() - .5) * 1.0, .1 + .4 * r(), -.9), long: [.42, .76], wide: [.08, .125], fall: 3.4 }],
  flame: r => [
    { n: 80, at: () => V((r() - .5) * 1.7, .85 + .3 * r(), .75 - 1.6 * r()), go: p => V(p.x * .55 + (r() - .5) * .3, 1.25, -.35 + .2 * p.z + (r() - .5) * .3), long: [.62, 1.05], wide: [.085, .14], fall: .35, twist: .4 },
    { n: 26, at: () => V((r() - .5) * 1.5, .80, .84), go: p => V(p.x * .7, 1.0, .75), long: [.55, .8], wide: [.08, .12], fall: -.7, back: 2.4 },
    { n: 54, at: () => { const s = r() < .5 ? -1 : 1; return V(s, .1 + .75 * r(), .42 - 1.2 * r()); }, go: p => V(p.x * .55, .7, -.65), long: [.35, .6], wide: [.07, .11], fall: 0 },
    { n: 48, at: () => V((r() - .5) * 1.6, -.1 + .9 * r(), -1), go: () => V((r() - .5) * .5, .75, -.6), long: [.4, .7], wide: [.08, .12], fall: .6 }],
  pony: r => [
    { n: 60, at: () => V((r() - .5) * 1.9, .55 + .6 * r(), .62 - 1.2 * r()), go: p => V(-p.x * .5, .35, -1.1), long: [.75, 1.1], wide: [.10, .15], fall: .5, hug: .9 },
    { n: 46, at: () => { const s = r() < .5 ? -1 : 1; return V(s, -.25 + .9 * r(), .35 - 1.2 * r()); }, go: p => V(p.x * .1, .55, -1), long: [.6, .95], wide: [.09, .14], fall: -.6, hug: 1 },
    { n: 34, at: () => V((r() - .5) * 1.6, -.4 + 1.1 * r(), -1), go: p => V(-p.x * .4, .9, -.25), long: [.5, .8], wide: [.09, .13], fall: -.4, hug: 1 },
    { n: 20, at: () => V((r() - .5) * 1.45, .93, .62), go: p => V(p.x * .7 + .3, .32, 1), long: [.50, .72], wide: [.08, .12], fall: 5.2 },
    { n: 8, at: () => { const s = r() < .5 ? -1 : 1; return V(s * .98, .55, .62 + .1 * r()); }, go: p => V(p.x * .35, -.2, .5), long: [.75, 1.05], wide: [.075, .11], fall: 5 },
    { n: 64, from: () => V((r() - .5) * .16, .66 + (r() - .5) * .14, -.70), go: () => V((r() - .5) * .9, .75 + .5 * r(), -1), long: [1.25, 1.95], wide: [.09, .15], fall: 3.3 }],
  bob: r => [
    { n: 96, at: () => V((r() - .5) * 2, .5 + .6 * r(), .6 - 1.6 * r()), go: p => V(p.x * 1.2, .1, p.z * .8), long: [.85, 1.25], wide: [.11, .16], fall: 5, hug: .5 },
    { n: 54, at: () => { const s = r() < .5 ? -1 : 1; return V(s, .1 + .6 * r(), .5 - 1.4 * r()); }, go: p => V(p.x * .4, -.7, 0), long: [.7, .95], wide: [.11, .15], fall: 3, hug: .3 },
    { n: 24, at: () => V((r() - .5) * 1.6, .95, .6), go: p => V(p.x * .4, .3, 1), long: [.52, .66], wide: [.10, .14], fall: 6 }],
  short: r => [
    { n: 90, at: () => V((r() - .5) * 2, .7 + .5 * r(), .8 - 1.8 * r()), go: p => V(p.x + (r() - .5) * .9, .8, .5 + (r() - .5)), long: [.22, .38], wide: [.09, .13], fall: 1.6 },
    { n: 70, at: () => { const s = r() < .5 ? -1 : 1; return V(s, .25 + .6 * r(), .35 - 1.3 * r()); }, go: p => V(p.x * .5, -.3, -.2), long: [.2, .34], wide: [.09, .12], fall: 2 },
    { n: 40, at: () => V((r() - .5) * 1.7, .1 + .8 * r(), -1), go: () => V((r() - .5) * .4, -.4, -.5), long: [.22, .36], wide: [.09, .13], fall: 2 }],
  curly: r => [
    { n: 230, at: () => { const v = V(r() - .5, r() - .5, r() - .5).normalize(); return v.z > .45 && v.y < .52 ? null : v.y < -.25 ? null : v; }, go: p => p.clone().add(V(r() - .5, r() - .5, r() - .5).multiplyScalar(1.4)), long: [.30, .46], wide: [.075, .10], fall: 1, curl: 5 }],
  buns: r => [...STYLES.pony(r).slice(0, 5), { n: 66, from: () => { const s = r() < .5 ? -1 : 1; return V(s * .52, .72, -.18).add(V(r() - .5, r() - .5, r() - .5).normalize().multiplyScalar(.14)); }, go: p => V(p.x - Math.sign(p.x) * .52, p.y - .72, p.z + .18), long: [.34, .46], wide: [.09, .12], fall: 0, curl: 4 }],
  ring: r => [
    { n: 46, at: () => { const s = r() < .5 ? -1 : 1; return V(s, -.12 + .5 * r(), .2 - 1.1 * r()); }, go: p => V(p.x, .15 + .3 * r(), -.3 * r()), long: [.22, .38], wide: [.07, .11], fall: 2 },
    { n: 36, at: () => V((r() - .5) * 1.6, -.2 + .5 * r(), -1), go: () => V((r() - .5) * .6, .1, -.8), long: [.22, .38], wide: [.08, .11], fall: 2 }],
  beard: r => [
    { n: 64, at: () => V((r() - .5) * 1.75, -.52 - .35 * r(), .92), go: p => V(p.x * .5 + (r() - .5) * .3, -.75, .75), long: [.40, .72], wide: [.09, .13], fall: 1.4, twist: .3 },
    { n: 34, at: () => { const s = r() < .5 ? -1 : 1; return V(s, -.55 + .55 * r(), .45 - .2 * r()); }, go: p => V(p.x * .5, -.9, .35), long: [.3, .5], wide: [.08, .11], fall: 1 },
    { n: 22, at: () => { const s = r() < .5 ? -1 : 1; return V(s * (.06 + .34 * r()), -.30, 1); }, go: p => V(p.x * 3.2, -.16, .55), long: [.26, .40], wide: [.075, .10], fall: 1.6 }],
};
export const STYLE_NAMES = Object.keys(STYLES);

/** All locks of a style as one mesh. sway is a vector the tips follow. */
export function makeHair(style, color, { tip = null, seed = 1, shine = 1, some = 1 } = {}) {
  const r = random(seed * 6151 + 77), P = [], N = [], UV = [], C = [], I = [], base = new T.Color(color), end = new T.Color(tip || color), k0 = new T.Color(), SEG = some < 1 ? 7 : 11, SIDE = some < 1 ? 6 : 8;
  for (const t of STYLES[style](r)) for (let n = 0; n < t.n * some; n++) {
    let p; if (t.from) p = t.from(); else { const d = t.at(); if (!d) continue; p = onHead(d); if (d.z > .3) p.y = Math.max(p.y, .40 + (style === 'beard' ? -9 : 0)); }
    const out0 = t.from ? p.clone().normalize() : outside(p)[1], long = lerp(...t.long, r()), wide = lerp(...t.wide, r()) * (some < 1 ? 1.25 : 1), dir = t.go(p).normalize().addScaledVector(out0, .35 * (1 - (t.hug || 0))).normalize(), path = [p.clone().addScaledVector(out0, -.02)], ds = long / SEG, curl = (t.curl || 0) * (r() < .5 ? -1 : 1), side0 = V(r() - .5, r() - .5, r() - .5), pull = (t.fall ?? 1) * (.75 + .5 * r());
    for (let s = 0; s < SEG; s++) { dir.y -= pull * ds * .9; if (t.back) { dir.z -= t.back * ds * 1.3; dir.y += .5 * ds; } if (curl) dir.applyAxisAngle(side0.clone().normalize(), curl * ds * 2.4); if (t.twist) dir.x += t.twist * Math.sin(s * .9 + n) * ds; dir.normalize(); const q = path.at(-1).clone().addScaledVector(dir, ds), [d, o] = outside(q), keep = (t.hug ? .035 : .03) + .012 * (n % 4); if (d < keep) { q.addScaledVector(o, keep - d); dir.copy(q).sub(path.at(-1)).normalize(); } path.push(q); }
    k0.copy(base).multiplyScalar(.72 + .56 * r()); const off = P.length / 3, up = V(), sideV = V(), tan = V(); let lastN = out0.clone();
    for (let s = 0; s <= SEG; s++) {
      const u = s / SEG; tan.copy(path[Math.min(s + 1, SEG)]).sub(path[Math.max(s - 1, 0)]).normalize(); sideV.crossVectors(tan, lastN).normalize(); up.crossVectors(sideV, tan).normalize(); lastN = up.clone(); const w = wide * (u < .22 ? lerp(.62, 1, u / .22) : (1 - ((u - .22) / .78) ** 1.7) ** .85) + .0015, th = w * .52;
      for (let a = 0; a <= SIDE; a++) { const w0 = a / SIDE * Math.PI * 2, x = Math.cos(w0), y = Math.sin(w0), nn = sideV.clone().multiplyScalar(x / 1).addScaledVector(up, y / .52).normalize(); P.push(path[s].x + sideV.x * x * w + up.x * y * th, path[s].y + sideV.y * x * w + up.y * y * th, path[s].z + sideV.z * x * w + up.z * y * th); N.push(nn.x, nn.y, nn.z); UV.push(a / SIDE, u); const m = lerp(.42, 1.12, clamp(u * 2.2)); C.push(lerp(k0.r, end.r, u * u) * m, lerp(k0.g, end.g, u * u) * m, lerp(k0.b, end.b, u * u) * m); }
      if (s < SEG) for (let a = 0; a < SIDE; a++) { const o = off + s * (SIDE + 1) + a, q = o + SIDE + 1; I.push(o, q, o + 1, q, q + 1, o + 1); }
    }
  }
  const g = new T.BufferGeometry(); g.setAttribute('position', new T.Float32BufferAttribute(P, 3)); g.setAttribute('normal', new T.Float32BufferAttribute(N, 3)); g.setAttribute('uv', new T.Float32BufferAttribute(UV, 2)); g.setAttribute('color', new T.Float32BufferAttribute(C, 3)); g.setIndex(I);
  const u = { sway: { value: V() } }, wave = s => { Object.assign(s.uniforms, u); s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nuniform vec3 sway;').replace('#include <begin_vertex>', '#include <begin_vertex>\ntransformed+=sway*uv.y*uv.y;'); };
  const m = new T.MeshPhysicalMaterial({ vertexColors: true, roughness: .30 / shine, clearcoat: .7 * shine, clearcoatRoughness: .16, envMapIntensity: 1.5, side: T.DoubleSide, specularIntensity: 1 });
  m.onBeforeCompile = s => { wave(s); s.vertexShader = s.vertexShader.replace('uniform vec3 sway;', 'uniform vec3 sway;varying vec2 lu;').replace('#include <begin_vertex>', '#include <begin_vertex>\nlu=uv;'); s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nvarying vec2 lu;' + NOISE).replace('#include <color_fragment>', '#include <color_fragment>\nfloat gr=noise(vec3(lu.x*16.,lu.y*1.4,3.));diffuseColor.rgb*=.75+.5*gr;').replace('#include <normal_fragment_maps>', '#include <normal_fragment_maps>\nnormal=bump(-vViewPosition,normal,gr*.0035,1.);').replace('#include <clearcoat_normal_fragment_maps>', '#include <clearcoat_normal_fragment_maps>\n#ifdef USE_CLEARCOAT\nclearcoatNormal=normalize(mix(clearcoatNormal,normal,.6));\n#endif'); };
  m.customProgramCacheKey = () => 'lock'; const dark = new T.MeshDepthMaterial({ side: T.DoubleSide }); dark.onBeforeCompile = wave; dark.customProgramCacheKey = () => 'lock-shadow'; const mesh = new T.Mesh(g, m); mesh.customDepthMaterial = dark; mesh.castShadow = mesh.receiveShadow = true; mesh.frustumCulled = false; mesh.sway = u.sway.value; return mesh;
}
