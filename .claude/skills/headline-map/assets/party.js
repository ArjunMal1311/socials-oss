// Fireworks, flight lines and lines on the ground: thin bright strips, laid over the finished globe and hidden where the globe is in front of them.
import * as T from 'three';
import { V, clamp, ease, random } from './lens.js';
import { unit, RAD } from './true.js';

export function strips(max = 24000) {
  const g = new T.BufferGeometry(), at = new Float32Array(max * 12), hue = new Float32Array(max * 12), side = new Float32Array(max * 8), I = new Uint32Array(max * 6); for (let i = 0; i < max; i++) I.set([0, 1, 2, 2, 1, 3].map(k => k + i * 4), i * 6);
  g.setAttribute('position', new T.BufferAttribute(at, 3)); g.setAttribute('hue', new T.BufferAttribute(hue, 3)); g.setAttribute('side', new T.BufferAttribute(side, 2)); g.setIndex(new T.BufferAttribute(I, 1));
  const m = new T.Mesh(g, new T.ShaderMaterial({ vertexShader: 'attribute vec3 hue;attribute vec2 side;varying vec3 c;varying vec2 s;void main(){c=hue;s=side;gl_Position=vec4(position.xy,0.,1.);}', fragmentShader: 'varying vec3 c;varying vec2 s;void main(){float k=max(0.,1.-dot(s,s));gl_FragColor=vec4(c*k*k,1.);}', blending: T.CustomBlending, blendSrc: T.OneFactor, blendDst: T.OneFactor, depthTest: false, depthWrite: false, transparent: true, side: T.DoubleSide })); m.frustumCulled = false;
  let n = 0; const W = { w: 1, h: 1 };
  return { mesh: m, size(w, h) { W.w = w; W.h = h; }, clear() { n = 0; }, done() { g.setDrawRange(0, n * 6); for (const k of ['position', 'hue', 'side']) g.attributes[k].needsUpdate = true; },
    /** from a to b in picture points, `wide` points across, colours at both ends. cap .5 and a = b: a round spot */
    add(a, b, wide, ca, cb, cap = .3) { if (n >= max) return; let dx = b[0] - a[0], dy = b[1] - a[1], l = Math.hypot(dx, dy); if (l < 1e-3) { dx = 1; dy = 0; l = 1; } const x = -dy / l * wide / 2, y = dx / l * wide / 2, ex = dx / l * wide * cap, ey = dy / l * wide * cap, e = cap === .5 ? 1 : 0, P = [[a[0] - ex + x, a[1] - ey + y, ca, 1], [a[0] - ex - x, a[1] - ey - y, ca, -1], [b[0] + ex + x, b[1] + ey + y, cb, 1], [b[0] + ex - x, b[1] + ey - y, cb, -1]]; P.forEach((p, i) => { const k = n * 4 + i; at[k * 3] = p[0] / W.w * 2 - 1; at[k * 3 + 1] = 1 - p[1] / W.h * 2; at[k * 3 + 2] = 0; hue[k * 3] = p[2][0]; hue[k * 3 + 1] = p[2][1]; hue[k * 3 + 2] = p[2][2]; side[k * 2] = p[3]; side[k * 2 + 1] = i < 2 ? -e : e; }); n++; } };
}
const TONES = [[1, .62, .20], [1, .80, .45], [1, .34, .30], [.35, .85, 1], [1, .50, .78], [.62, 1, .55]];
/** All rockets of one party at second t. It runs from `from` to `until`; a rocket needs about 2 seconds. Returns the lights it throws. */
export function fireworks(p, t, s, out, W) {
  const c = V(...unit(...p.spot)), e = V(0, 1, 0).cross(c).normalize(), o = c.clone().cross(e), away = c.clone().sub(s.ro).length(), S = p.size / 1920 * 2 * s.tan * away, k = W / 1080, fires = [], gap = p.gap ?? .2, gone = 1 - ease((t - p.until - .35) / .4), wide = p.spread ?? .9, first = p.early ?? 0;
  if (gone < .01) return fires;
  for (let i = 0; ; i++) {
    const born = p.from - first + i * gap; if (born > Math.min(t, p.until)) break; const u = t - born; if (u > 2.3) continue;
    const r = random(i * 7919 + 13 + (p.seed || 0) * 101); r(); r(); const a = r() * 6.283, d = Math.sqrt(r()) * wide * S, big = .55 + .55 * r(), up = (.95 + .85 * r()) * S, base = c.clone().addScaledVector(e, Math.cos(a) * d).addScaledVector(o, Math.sin(a) * d), tone = TONES[Math.floor(r() * (r() < .55 ? 2 : TONES.length))], climb = .42, lean = e.clone().multiplyScalar((r() - .5) * .3 * S);
    const way = q => base.clone().addScaledVector(c, up * (1 - (1 - q) ** 2)).addScaledVector(lean, q);
    if (u < climb) { const q = u / climb; for (let n = 0; n < 5; n++) { const x = Math.max(0, q - n * .05), y = Math.max(0, q - (n + 1) * .05), A = s.on(way(x)), B = s.on(way(y)); if (A && B) { const v = 1.5 * (1 - n / 5); out.add(A, B, 5 * k, [v, v * .7, v * .35], [v * .8, v * .5, v * .2]); } } continue; }
    const v = u - climb, mid = way(1), fade = Math.exp(-v * 2.1) * clamp((1.85 - v) / .5) * gone, rays = Math.round(64 * big + 22), R = .95 * big * S, pos = (f, h, q) => mid.clone().addScaledVector(f, R * h * (1 - Math.exp(-3.4 * q))).addScaledVector(c, -.34 * S * q * q);
    if (v < .16) { const A = s.on(mid); if (A) { const z = (1 - v / .16) * 5; out.add(A, [A[0] + .1, A[1]], 60 * k * big * (p.size / 130) ** .5, [z, z * .85, z * .6], [z, z * .85, z * .6], .5); } }
    for (let n = 0; n < rays; n++) { const z = 1 - 2 * (n + .5) / rays, w = n * 2.39996, q = Math.sqrt(1 - z * z), f = V(Math.cos(w) * q, z, Math.sin(w) * q), h = .82 + .3 * r(), tw = v > .7 ? .35 + .65 * Math.abs(Math.sin(v * 31 + n * 1.7)) : 1, c2 = n % 5 ? tone : [1, .9, .7]; let A = s.on(pos(f, h, v)); if (!A) continue;
      const hot = Math.exp(-v * 7) * 2.2, long = .17 + .12 * v; for (let m = 1; m <= 3; m++) { const B = s.on(pos(f, h, Math.max(0, v - long * m / 3))); if (!B) break; const x = fade * tw * 2.5 * (1 - (m - 1) / 3), y = fade * tw * 2.5 * (1 - m / 3), g = l => c2.map(q => q * l + hot * l * .5); out.add(A, B, (5.2 - m) * k * (p.size / 150) ** .35, g(x), g(y)); A = B; } }
    fires.push({ p: mid, r: S * 1.5, c: V(...tone).multiplyScalar(3.4 * fade * big), v: fade * big });
  }
  return fires;
}
/** A line in the air between two places. `far` 0 to 1: how much of it is drawn. */
export function arc(a, t, s, out, W, span) {
  const p = V(...unit(...a.from)), q = V(...unit(...a.to)), w = p.angleTo(q), axis = p.clone().cross(q).normalize(), go = clamp((t - a.at) / (a.long ?? 1)), far = go * go * (3 - 2 * go), n = 90, k = W / 1080, on = span(a, t, .25), c = a.rgb; let was = null;
  const way = u => p.clone().applyAxisAngle(axis, w * u).multiplyScalar(1 + (a.high ?? .16) * 4 * u * (1 - u) * Math.min(1, w));
  for (let i = 0; i <= n; i++) { const u = i / n; if (u > far) break; const A = s.on(way(u)); if (A && was) { const v = on * (1.1 + 2.2 * Math.exp(-(far - u) * 16)); out.add(was, A, 9 * k, c.map(x => x * v), c.map(x => x * v)); } was = A; }
  const A = s.on(way(far)); if (A && on > .01) out.add(A, [A[0] + .1, A[1]], 46 * k, c.map(x => x * 2.4 * on + on), c.map(x => x * 2.4 * on + on), .5);
}
/** A line over the ground through a list of places, with light that runs along it. */
export function trace(l, t, s, out, W, span) {
  const k = W / 1080, on = span(l, t, .3), go = ease((t - l.at) / (l.long ?? .8)), c = l.rgb, P = []; for (let i = 1; i < l.path.length; i++) for (let u = 0; u < 1; u += 1 / 150) P.push([l.path[i - 1][0] + (l.path[i][0] - l.path[i - 1][0]) * u, l.path[i - 1][1] + (l.path[i][1] - l.path[i - 1][1]) * u]);
  for (let i = 1; i < P.length * go; i++) { const A = s.on(V(...unit(...P[i - 1]))), B = s.on(V(...unit(...P[i]))); if (!A || !B) continue; const v = on * (1.0 + .7 * Math.max(0, Math.sin(i * .05 - t * 5))); if (l.dashed && i % 10 > 5) continue; out.add(A, B, (l.wide ?? 7) * k, c.map(x => x * v), c.map(x => x * v), 0); out.add(A, B, (l.wide ?? 7) * 7 * k, c.map(x => x * v * .16), c.map(x => x * v * .16), 0); }
}
