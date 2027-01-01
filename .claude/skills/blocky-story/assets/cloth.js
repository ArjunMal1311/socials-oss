// Clothes. Each piece starts as a tube of cloth that is too long for the body inside it, and is then left to settle: threads that can't stretch, a body
// that can't be entered, a little weight. The folds are the ones the cloth finds itself. It takes about half a second a piece, once, when the page opens.
import * as T from 'three';
import { random, clamp, ease } from './lens.js';
import { dressed, noise3 } from './stuff.js';

/** A point on a rounded rectangle (half sizes a and b, corner r). s goes round once from 0 to 1 and starts in the middle of the front. -> [x, z, nx, nz] */
export function around(a, b, r, s) {
  r = Math.min(r, a, b); const A = a - r, B = b - r, q = Math.PI / 2 * r, all = 4 * (A + B + q); let d = ((s % 1 + 1) % 1) * all;
  const turn = (cx, cz, from) => { const w = from + d / Math.max(r, 1e-6), n = [Math.sin(w), Math.cos(w)]; return [cx + r * n[0], cz + r * n[1], ...n]; }, P = Math.PI / 2;
  if (d < A) return [d, b, 0, 1]; d -= A; if (d < q) return turn(A, B, 0); d -= q; if (d < 2 * B) return [a, B - d, 1, 0]; d -= 2 * B; if (d < q) return turn(A, -B, P); d -= q;
  if (d < 2 * A) return [A - d, -b, 0, -1]; d -= 2 * A; if (d < q) return turn(-A, -B, 2 * P); d -= q; if (d < 2 * B) return [-a, -B + d, -1, 0]; d -= 2 * B; if (d < q) return turn(-A, B, 3 * P); d -= q; return [-A + d, b, 0, 1];
}

/** One settled piece. a, b: half width and depth, top and bottom: heights, long: how much too long the cloth is, loose: how far it may stand off, stiff: big or small folds */
export function settle({ a, b, r = .2, top, bottom, open = 0, nu = 116, nv = 88, long = 1.25, round = 1.04, loose = .15, stiff = .3, weight = .5, seed = 1, steps = 230, tuck = .09, slim = null }) {
  const R = random(seed * 7919 + 13), inner = Math.min(a, b) - .02, line = [], N = nu * nv, X = new Float64Array(N * 3), O = new Float64Array(N * 3), W = new Float64Array(N).fill(1);
  // the cut: from the hole or the middle of the top, over the edge, down the side, tucked in at the end
  const add = (d, y) => { const l = line.at(-1); line.push([d, y, l ? l[2] + Math.hypot(d - l[0], y - l[1]) : 0]); }, start = open || inner;
  if (start > r) add(start, top); for (let k = 0; k <= 10; k++) { const w = k / 10 * Math.PI / 2, d = r * (1 - Math.sin(w)); if (d <= start) add(d, top - r * (1 - Math.cos(w))); } add(0, bottom + tuck); add(tuck * .7, bottom + tuck * .3); add(tuck, bottom);
  const all = line.at(-1)[2], cut = l => { let i = 1; while (i < line.length - 1 && line[i][2] < l) i++; const p = line[i - 1], q = line[i], k = (l - p[2]) / (q[2] - p[2]); return [p[0] + (q[0] - p[0]) * k, p[1] + (q[1] - p[1]) * k]; }, side = line.findIndex(p => p[0] < 1e-6), from = line[side][2];
  const wide = y => slim ? slim(clamp((top - y) / (top - bottom))) : 1;
  for (let j = 0; j < nv; j++) { const [d, y] = cut(all * j / (nv - 1)), w = wide(y); for (let i = 0; i < nu; i++) { const p = around(Math.max(.01, a * w - d), Math.max(.01, b * w - d), Math.max(.02, r - d), i / nu), k = (j * nu + i) * 3, s = .16 * Math.max(0, noise3(p[0] * 1.7 + seed * 9, y * 4.6 + p[0] * .8, p[1] * 1.7) - .38) + .01 * R(); X[k] = p[0] + p[2] * s; X[k + 1] = y; X[k + 2] = p[1] + p[3] * s; } }
  for (let i = 0; i < nu; i++) W[i] = W[N - 1 - i] = W[N - 1 - nu - i] = 0;
  const I = [], J = [], L = [], K = [], tie = (i, j, i2, j2, k, fu, fv) => { if (j2 >= nv || j2 < 0) return; const p = j * nu + i, q = j2 * nu + (i2 + nu) % nu, l0 = all * (j + j2) / 2 / (nv - 1), on = ease((l0 - from) / .15), v = .75 + .5 * noise3(i / nu * 7 + seed, j / nv * 4, seed * 3), f = 1 + on * (fv - 1) * v, x = X[p * 3] - X[q * 3], y = X[p * 3 + 1] - X[q * 3 + 1], z = X[p * 3 + 2] - X[q * 3 + 2], g = 1 + on * (fu - 1); I.push(p); J.push(q); K.push(k); L.push(Math.hypot(Math.hypot(x, z) * g, y * f)); };
  for (let j = 0; j < nv; j++) for (let i = 0; i < nu; i++) { tie(i, j, i + 1, j, 1, round, long); tie(i, j, i, j + 1, 1, round, long); tie(i, j, i + 1, j + 1, .5, round, long); tie(i, j, i - 1, j + 1, .5, round, long); tie(i, j, i + 2, j, stiff, round, long); tie(i, j, i, j + 2, stiff, round, long); tie(i, j, i + 4, j, stiff * .5, round, long); tie(i, j, i, j + 4, stiff * .5, round, long); }
  const M = I.length, i4 = Int32Array.from(I), j4 = Int32Array.from(J), l4 = Float64Array.from(L), k4 = Float64Array.from(K), cy = (top + bottom) / 2, hy = (top - bottom) / 2 + .02; O.set(X); const Y0 = Float64Array.from({ length: N }, (_, v) => X[v * 3 + 1]);
  const off = k => { const w = wide(X[k + 1]), hx = a * w - .05 - r * .8, hz = b * w - .05 - r * .8, hh = hy - .04 - r * .8, x = X[k], y = X[k + 1] - cy, z = X[k + 2], qx = Math.abs(x) - hx, qy = Math.abs(y) - hh, qz = Math.abs(z) - hz, mx = Math.max(qx, 0), my = Math.max(qy, 0), mz = Math.max(qz, 0), l = Math.hypot(mx, my, mz) || 1e-9; return [l + Math.min(Math.max(qx, qy, qz), 0) - r * .8, Math.sign(x) * mx / l, Math.sign(y) * my / l, Math.sign(z) * mz / l]; };
  for (let s = 0; s < steps; s++) {
    const damp = s < steps * .75 ? .93 : .7; for (let k = 0; k < N * 3; k += 3) { if (!W[k / 3]) continue; for (let c = 0; c < 3; c++) { const o = O[k + c], x = X[k + c]; O[k + c] = x; X[k + c] = x + (x - o) * damp; } X[k + 1] -= weight * .0004; }
    for (let it = 0; it < 2; it++) for (let m = 0; m < M; m++) { const p = i4[m] * 3, q = j4[m] * 3, wp = W[i4[m]], wq = W[j4[m]], w = wp + wq; if (!w) continue; const x = X[q] - X[p], y = X[q + 1] - X[p + 1], z = X[q + 2] - X[p + 2], d = Math.sqrt(x * x + y * y + z * z) || 1e-9, f = (d - l4[m]) / d * k4[m] / w; X[p] += x * f * wp; X[p + 1] += y * f * wp; X[p + 2] += z * f * wp; X[q] -= x * f * wq; X[q + 1] -= y * f * wq; X[q + 2] -= z * f * wq; }
    for (let v = nu; v < N - 2 * nu; v++) { const k = v * 3, [d, x, y, z] = off(k); let f = 0; if (d < 0) f = -d; else if (d > loose) f = (loose - d) * .5; X[k] += x * f; X[k + 1] += y * f; X[k + 2] += z * f; if (d < .012) { for (let c = 0; c < 3; c++) O[k + c] += (X[k + c] - O[k + c]) * .8; X[k + 1] += (Y0[v] - X[k + 1]) * .10; } }   // cloth that lies on the body stays where it is
  }
  return { nu, nv, X, off, loose, all };
}

/** The settled cloth as a mesh; skip > 1 takes every second thread, for people far away. bones: [y of the joint, how soft it bends] */
export function sewn(c, { skip = 1, bend = null } = {}) {
  const { nu, nv, X, off, loose, all } = c, P = [], UV = [], F = [], I = [], SI = [], SW = [], js = []; for (let j = 0; j < nv - 1; j += skip) js.push(j); js.push(nv - 1); const cols = nu / skip | 0;
  js.forEach(j => { for (let i = 0; i <= cols; i++) { const k = (j * nu + (i * skip) % nu) * 3; P.push(X[k], X[k + 1], X[k + 2]); UV.push(i / cols * 4, j / (nv - 1) * all); F.push(clamp(off(k)[0] / loose)); if (bend) { const w = ease((bend[0] + bend[1] - X[k + 1]) / (2 * bend[1])); SI.push(0, 1, 0, 0); SW.push(1 - w, w, 0, 0); } } });
  for (let j = 0; j < js.length - 1; j++) for (let i = 0; i < cols; i++) { const o = j * (cols + 1) + i, n = o + cols + 1; I.push(o, n, o + 1, n, n + 1, o + 1); }
  const g = new T.BufferGeometry(); g.setAttribute('position', new T.Float32BufferAttribute(P, 3)); g.setAttribute('uv', new T.Float32BufferAttribute(UV, 2)); g.setAttribute('fold', new T.Float32BufferAttribute(F, 1)); if (bend) { g.setAttribute('skinIndex', new T.Uint16BufferAttribute(SI, 4)); g.setAttribute('skinWeight', new T.Float32BufferAttribute(SW, 4)); }
  g.setIndex(I); g.computeVertexNormals(); const n = g.attributes.normal; for (let j = 0; j < js.length; j++) { const p = j * (cols + 1), q = p + cols, x = n.getX(p) + n.getX(q), y = n.getY(p) + n.getY(q), z = n.getZ(p) + n.getZ(q), l = Math.hypot(x, y, z) || 1; for (const e of [p, q]) n.setXYZ(e, x / l, y / l, z / l); }
  return g;
}

/** A ribbed band: cuff, hem or collar. */
export function band({ a, b, r = .2, y0, y1, thick = .05, ribs = 60, deep = .018, each = 6, rows = 14 }) {
  const n = ribs * each, P = [], UV = [], F = [], I = []; for (let j = 0; j <= rows; j++) { const v = j / rows, w = v * Math.PI, out = thick * Math.sin(w) ** .6, y = y0 + (y1 - y0) * (v < .5 ? .5 * (1 - (1 - 2 * v) ** 1.3) : .5 + .5 * (2 * v - 1) ** 1.3); for (let i = 0; i <= n; i++) { const p = around(a, b, r, i / n), c = Math.cos(i / each * 2 * Math.PI), o = out + deep * (Math.abs(c) ** .7 * Math.sign(c)) * Math.sin(w) ** .5; P.push(p[0] + p[2] * o, y, p[1] + p[3] * o); UV.push(i / n * 4, y); F.push(.35 + .5 * (c * .5 + .5)); } }
  for (let j = 0; j < rows; j++) for (let i = 0; i < n; i++) { const o = j * (n + 1) + i, q = o + n + 1; I.push(o, q, o + 1, q, q + 1, o + 1); } if (y1 > y0) for (let k = 0; k < I.length; k += 3) [I[k + 1], I[k + 2]] = [I[k + 2], I[k + 1]];
  const g = new T.BufferGeometry(); g.setAttribute('position', new T.Float32BufferAttribute(P, 3)); g.setAttribute('uv', new T.Float32BufferAttribute(UV, 2)); g.setAttribute('fold', new T.Float32BufferAttribute(F, 1)); g.setIndex(I); g.computeVertexNormals(); return g;
}

/** What cloth looks like close up: threads, small creases, darker in the folds, a soft shine on the edges. */
export function fabric(color, kind = 'fleece', o = {}) {
  const c = new T.Color(color), m = new T.MeshPhysicalMaterial({ color: c, roughness: .88, sheen: .7, sheenRoughness: .45, sheenColor: c.clone().lerp(new T.Color('#fff'), .35), side: T.DoubleSide, ...o });
  const weave = { fleece: 'float th=noise(vec3(cu*130.,1.))*.6+noise(vec3(cu*62.,4.))*.4;', denim: 'float th=.5+.5*sin((cu.x*1.0+cu.y*1.0)*260.);th=th*.6+.4*noise(vec3(cu*90.,2.));', knit: 'vec2 kq=cu*vec2(34.,40.);float sd=abs(fract(kq.x)-.5)*2.,vv=fract(kq.y+sd*.5);float th=smoothstep(0.,.35,vv)*smoothstep(1.,.6,vv)*smoothstep(1.02,.7,sd);', satin: 'float th=noise(vec3(cu*180.,1.));' }[kind], deep = { fleece: .0035, denim: .0022, knit: .0085, satin: .0008 }[kind], tone = { fleece: .16, denim: .22, knit: .42, satin: .05 }[kind];
  return dressed(m, 'fabric' + kind + Object.keys(o).join(), { vertex: 'attribute float fold;varying float fo;varying vec2 cu;', begin: 'fo=fold;cu=uv;', head: 'varying float fo;varying vec2 cu;',
    color: `${weave}float cr=fbm(own*vec3(5.,11.,5.));diffuseColor.rgb*=mix(${(1 - tone).toFixed(2)},${(1 + tone * .5).toFixed(2)},th)*mix(.52,1.10,smoothstep(0.,.75,fo))*(.90+.2*cr);`, normal: `normal=bump(-vViewPosition,normal,th*${deep}+cr*.030,1.);`, rough: 'roughnessFactor=clamp(roughnessFactor+(cr-.5)*.2,.05,1.);' });
}
