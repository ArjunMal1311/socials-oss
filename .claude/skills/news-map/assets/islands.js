// Small islands the world map is too coarse for: from an outline in degrees to heights, reefs, a lagoon and the lights of the villages.
import * as T from 'three';
import { random, clamp, ease } from './lens.js';
const RAD = Math.PI / 180, EARTH = 6371;

/** Distance in steps to the nearest filled cell (exact, two sweeps). */
function near(full, n) {
  const f = new Float32Array(n * n), v = new Int32Array(n), z = new Float32Array(n + 1), row = new Float32Array(n), INF = 1e9; for (let i = 0; i < n * n; i++) f[i] = full[i] ? 0 : INF;
  const sweep = (at, step) => { for (let q = 0; q < n; q++) row[q] = f[at + q * step]; let k = 0; v[0] = 0; z[0] = -INF; z[1] = INF; for (let q = 1; q < n; q++) { let s; do { s = ((row[q] + q * q) - (row[v[k]] + v[k] * v[k])) / (2 * q - 2 * v[k]); } while (s <= z[k] && --k >= 0); k++; v[k] = q; z[k] = s; z[k + 1] = INF; } k = 0; for (let q = 0; q < n; q++) { while (z[k + 1] < q) k++; f[at + q * step] = (q - v[k]) ** 2 + row[v[k]]; } };
  for (let x = 0; x < n; x++) sweep(x, n); for (let y = 0; y < n; y++) sweep(y * n, 1); for (let i = 0; i < n * n; i++) f[i] = Math.sqrt(f[i]); return f;
}
/** Smooth random hills, 0 to 1, repeatable. */
function hills(seed) { const h = (x, y) => { let a = Math.imul(x | 0, 374761393) + Math.imul(y | 0, 668265263) + seed * 144269; a = Math.imul(a ^ a >>> 13, 1274126177); return ((a ^ a >>> 16) >>> 0) / 4294967296; }, one = (x, y) => { const i = Math.floor(x), j = Math.floor(y), u = ease(x - i), v = ease(y - j); return (h(i, j) * (1 - u) + h(i + 1, j) * u) * (1 - v) + (h(i, j + 1) * (1 - u) + h(i + 1, j + 1) * u) * v; }; return (x, y, o = 5) => { let s = 0, a = .5; for (let k = 0; k < o; k++) { s += a * one(x, y); x = x * 2.03 + 11.3; y = y * 2.03 + 7.7; a *= .5; } return s; }; }

/** spec: { at: [lat, lon], km (width of the square), is: 'atoll' or 'volcano', parts: [{ outline, lagoon, peaks: [[lat, lon, metres]] }], towns: [[lat, lon, size]] } */
export function island(spec, n = 2048) {
  const [la, lo] = spec.at, step = spec.km / n, k = RAD * EARTH, px = ([a, o]) => [((o - lo) * k * Math.cos(la * RAD)) / step + n / 2, (a - la) * k / step + n / 2], c = document.createElement('canvas'); c.width = c.height = n; const g = c.getContext('2d', { willReadFrequently: true }), wob = hills(3), rough = spec.rough ?? (spec.is === 'atoll' ? .35 : .9);
  const fill = list => { g.fillStyle = '#000'; g.fillRect(0, 0, n, n); g.fillStyle = '#fff'; for (const o of list) if (o) { const p = o.map(px), m = p.length; g.beginPath(); for (let i = 0; i < m; i++) { const a = p[(i + m - 1) % m], b = p[i], d = p[(i + 1) % m]; if (!i) g.moveTo((a[0] + b[0]) / 2, (a[1] + b[1]) / 2); g.quadraticCurveTo(b[0], b[1], (b[0] + d[0]) / 2, (b[1] + d[1]) / 2); } g.fill(); } const q = g.getImageData(0, 0, n, n).data, out = new Uint8Array(n * n), w = rough / step; for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) { const X = clamp(Math.round(x + (wob(x * step * .8, y * step * .8) - .48) * 2.4 * w), 0, n - 1), Y = clamp(Math.round(y + (wob(x * step * .8 + 50, y * step * .8 + 9) - .48) * 2.4 * w), 0, n - 1); out[y * n + x] = q[(Y * n + X) * 4] > 127 ? 1 : 0; } return out; };
  const whole = fill(spec.parts.map(p => p.outline)), hole = fill(spec.parts.map(p => p.lagoon)), dry = whole.map((v, i) => v && !hole[i] ? 1 : 0);
  if (spec.is === 'atoll') { const pool = hills(9); for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) { const i = y * n + x; if (dry[i] && spec.pools) { const [a, b, r] = spec.pools, p = px([a, b]), d = Math.hypot(x - p[0], y - p[1]) * step / r; if (d < 1 && pool(x * step * 1.15, y * step * 1.15, 4) > .50 + .16 * d * d) { dry[i] = 0; hole[i] = 1; } } } }
  const out = near(dry, n), wet = near(dry.map(v => 1 - v), n), data = new Float32Array(n * n * 4), ridge = hills(5), peaks = spec.parts.flatMap(p => (p.peaks || []).map(q => [...px(q), q[2] / 1000]));
  for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) {
    const i = y * n + x, s = (dry[i] ? wet[i] - .5 : .5 - out[i]) * step, X = x * step, Y = y * step; let h = 0;
    if (dry[i]) { if (spec.is === 'atoll') { const v = ridge(X * 3.1, Y * 3.1, 4); h = .004 + ease(s / .3) * (.010 + .030 * ease((v - .38) / .22)); } else { let top = 0, slope = 2; for (const p of peaks) { const d = Math.hypot(x - p[0], y - p[1]) * step, v = p[2] * Math.exp(-((d / (p[2] * 11 + 1.2)) ** 1.3)); if (v > top) { top = v; slope = 1.5 + p[2] * 5; } } const r = 1 - Math.abs(ridge(X * .15, Y * .15, 7) * 2.06 - 1), q = ridge(X * .9 + 40, Y * .9, 4); h = ease(s / slope) * top * (.40 + .72 * r * r) + ease(s / 1.2) * (.03 + .05 * q) + .01; } }
    data.set([h, s, hole[i], 0], i * 4);
  }
  const rnd = random(77), spot = (x, y, r, v) => { const m = Math.ceil(r * 3); for (let j = -m; j <= m; j++) for (let i = -m; i <= m; i++) { const a = Math.round(x) + i, b = Math.round(y) + j; if (a >= 0 && b >= 0 && a < n && b < n && dry[b * n + a]) data[(b * n + a) * 4 + 3] += v * Math.exp(-((a - x) ** 2 + (b - y) ** 2) / (2 * r * r)); } };
  for (const [a, o, size] of spec.towns || []) { const p = px([a, o]), q = 1 / step; for (let i = 0; i < 40 + 160 * size; i++) { const w = rnd() * 6.283, d = -Math.log(1 - rnd() * .97) * (.35 + .9 * size) * q; spot(p[0] + Math.cos(w) * d, p[1] + Math.sin(w) * d, (.045 + .07 * rnd()) * q * (spec.km / 70) ** .5, .25 + .9 * rnd()); } }
  for (const r of spec.roads || []) { const p = r.map(px); for (let i = 1; i < p.length; i++) { const long = Math.hypot(p[i][0] - p[i - 1][0], p[i][1] - p[i - 1][1]) * step; for (let d = 0; d < long; d += .32 * (spec.km / 70)) { const u = d / long; if (rnd() < .72) spot(p[i - 1][0] + (p[i][0] - p[i - 1][0]) * u + (rnd() - .5) * .4 / step, p[i - 1][1] + (p[i][1] - p[i - 1][1]) * u + (rnd() - .5) * .4 / step, .055 / step * (spec.km / 70) ** .5, .2 + .5 * rnd()); } } }
  const half = new Uint16Array(data.length); for (let i = 0; i < data.length; i++) half[i] = T.DataUtils.toHalfFloat(clamp(data[i], -900, 900)); const tex = new T.DataTexture(half, n, n, T.RGBAFormat, T.HalfFloatType); tex.magFilter = tex.minFilter = T.LinearFilter; tex.needsUpdate = true; return tex;
}
