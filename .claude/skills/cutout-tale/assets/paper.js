// Old printed paper: textures, cut shapes, folds, lines and hairs. Every piece of a puppet or a set is painted here once, big, and then only moved.
'use strict'
const rng = s => { let a = (s * 2654435761) >>> 0 || 1; return () => { a = a + 0x6D2B79F5 | 0; let t = Math.imul(a ^ a >>> 15, 1 | a); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296 } }
const seedOf = s => { let h = 2166136261; for (const c of String(s)) h = Math.imul(h ^ c.charCodeAt(0), 16777619); return (h >>> 0) % 1e6 }
const lerp = (a, b, k) => a + (b - a) * k, clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x)), smooth = k => k * k * (3 - 2 * k)
const wave = seed => { const r = rng(seed), v = Array.from({ length: 256 }, () => r() * 2 - 1); return x => { const i = Math.floor(x), f = smooth(x - i); return lerp(v[i & 255], v[i + 1 & 255], f) } }
const hex = c => [1, 3, 5].map(i => parseInt(c.slice(i, i + 2), 16))
const css = (c, a = 1) => { const [r, g, b] = Array.isArray(c) ? c : hex(c); return `rgba(${r | 0},${g | 0},${b | 0},${a})` }
const mix = (a, b, k) => { a = Array.isArray(a) ? a : hex(a); b = Array.isArray(b) ? b : hex(b); return a.map((v, i) => lerp(v, b[i], k)) }
const DARK = [20, 17, 16], BONE = [226, 214, 188]
const down = (c, k) => mix(c, [22, 20, 24], k), up = (c, k) => mix(c, [236, 222, 190], k)        // darker goes cold and brown black, lighter goes to bone
const canvas = (w, h, often) => { const c = document.createElement('canvas'); c.width = Math.max(1, Math.ceil(w)); c.height = Math.max(1, Math.ceil(h)); c.g = c.getContext('2d', { willReadFrequently: !!often }); return c }

// ---- textures, all from numbers
const TEX = {}
function noiseField(n, sx, sy, oct, seed) {                                                       // tiles
  const out = new Float32Array(n * n); let amp = 1, sum = 0
  for (let o = 0; o < oct; o++) {
    const cx = Math.max(1, Math.round(n / sx * 2 ** o)), cy = Math.max(1, Math.round(n / sy * 2 ** o)), r = rng(seed + o * 77), v = Float32Array.from({ length: cx * cy }, () => r())
    for (let y = 0; y < n; y++) {
      const fy = y / n * cy, y0 = fy | 0, ky = smooth(fy - y0), a = (y0 % cy) * cx, b = ((y0 + 1) % cy) * cx
      for (let x = 0; x < n; x++) { const fx = x / n * cx, x0 = fx | 0, kx = smooth(fx - x0), p = x0 % cx, q = (x0 + 1) % cx; out[y * n + x] += amp * lerp(lerp(v[a + p], v[a + q], kx), lerp(v[b + p], v[b + q], kx), ky) }
    }
    sum += amp; amp *= .55
  }
  for (let i = 0; i < out.length; i++) out[i] /= sum
  return out
}
function toTex(n, f) { const c = canvas(n, n, true), d = c.g.createImageData(n, n); for (let i = 0; i < n * n; i++) { const [r, g, b, a] = f(i, i % n, i / n | 0); d.data[i * 4] = r; d.data[i * 4 + 1] = g; d.data[i * 4 + 2] = b; d.data[i * 4 + 3] = a } c.g.putImageData(d, 0, 0); return c }
function makeTextures() {
  const N = 1024, r = rng(5), blot = noiseField(N, 150, 150, 6, 11), fine = noiseField(N, 9, 9, 3, 21), strk = noiseField(N, 7, 190, 3, 31), strk2 = noiseField(N, 230, 5, 3, 61), wear = noiseField(N, 60, 60, 5, 41)
  TEX.mottle = toTex(N, i => { const v = 128 + (blot[i] - .5) * 420 + (fine[i] - .5) * 90; return [v, v, v, 255] })
  TEX.grain = toTex(N, () => { const v = 128 + (r() + r() + r() - 1.5) * 105; return [v, v, v, 255] })
  TEX.streak = toTex(N, i => { const v = 128 + (strk[i] - .5) * 360 + (fine[i] - .5) * 120; return [v, v, v, 255] })
  TEX.weave = toTex(N, i => { const v = 128 + (strk[i] - .5) * 230 + (strk2[i] - .5) * 230; return [v, v, v, 255] })
  TEX.wear = toTex(N, i => [232, 220, 192, wear[i] > .63 && fine[i] > .54 ? clamp((wear[i] - .63) * 14) * clamp((fine[i] - .54) * 12) * 255 : 0])
  TEX.dirt = toTex(N, i => [18, 15, 14, wear[i] < .40 && fine[i] < .47 ? clamp((.40 - wear[i]) * 12) * clamp((.47 - fine[i]) * 12) * 255 : 0])
  const dots = d => { const q = rng(d * 999 | 0); return toTex(N, i => [0, 0, 0, q() * .75 + fine[i] * .5 < d ? 255 : 0]) }
  TEX.stipA = dots(.34); TEX.stipB = dots(.62)
  const c = canvas(N, N), g = c.g, q = rng(8)                                                     // specks, hairs of dust and scratches
  for (let i = 0; i < 520; i++) { const s = q() ** 5 * 2.6 + .45; g.fillStyle = css(q() < .72 ? [236, 226, 200] : DARK, .35 + q() * .6); g.beginPath(); g.ellipse(q() * N, q() * N, s, s * (.4 + q() * .6), q() * 3, 0, 7); g.fill() }
  for (let i = 0; i < 46; i++) { const x = q() * N, y = q() * N, a = q() * 6.3, l = 8 + q() ** 3 * 90; g.strokeStyle = css(q() < .6 ? [236, 226, 200] : DARK, .2 + q() * .4); g.lineWidth = .5 + q() * .7; g.beginPath(); g.moveTo(x, y); g.quadraticCurveTo(x + Math.cos(a) * l / 2 + q() * 9 - 4, y + Math.sin(a) * l / 2 + q() * 9 - 4, x + Math.cos(a) * l, y + Math.sin(a) * l); g.stroke() }
  TEX.speck = c
}
const tint = {}
function stipple(col, dense) {                                                                    // coloured dots, kept
  const k = css(col) + dense; if (tint[k]) return tint[k]
  const c = canvas(1024, 1024); c.g.fillStyle = css(col); c.g.fillRect(0, 0, 1024, 1024); c.g.globalCompositeOperation = 'destination-in'; c.g.drawImage(dense ? TEX.stipB : TEX.stipA, 0, 0)
  return tint[k] = c
}

// ---- shapes: lists of [x, y, roundness]; the scissors make them a little crooked
function outline(pts, { round = 10, wob = 1.3, seed = 1, open = false, step = 5 } = {}) {
  const n = pts.length, raw = []
  for (let i = 0; i < n; i++) {
    const p = pts[i], a = pts[(i + n - 1) % n], b = pts[(i + 1) % n], r0 = p[2] ?? round
    if (open && (i === 0 || i === n - 1) || r0 <= 0) { raw.push([p[0], p[1]]); continue }
    const la = Math.hypot(a[0] - p[0], a[1] - p[1]) || 1, lb = Math.hypot(b[0] - p[0], b[1] - p[1]) || 1, ra = Math.min(r0, la * .5), rb = Math.min(r0, lb * .5)
    const A = [p[0] + (a[0] - p[0]) / la * ra, p[1] + (a[1] - p[1]) / la * ra], B = [p[0] + (b[0] - p[0]) / lb * rb, p[1] + (b[1] - p[1]) / lb * rb], m = Math.max(3, Math.ceil((ra + rb) / step))
    for (let k = 0; k <= m; k++) { const t = k / m; raw.push([(1 - t) ** 2 * A[0] + 2 * t * (1 - t) * p[0] + t * t * B[0], (1 - t) ** 2 * A[1] + 2 * t * (1 - t) * p[1] + t * t * B[1]]) }
  }
  const out = [], m = raw.length, w1 = wave(seed * 13 + 1), w2 = wave(seed * 13 + 2); let s = 0
  for (let i = 0; i < (open ? m - 1 : m); i++) {
    const a = raw[i], b = raw[(i + 1) % m], l = Math.hypot(b[0] - a[0], b[1] - a[1]), k = Math.max(1, Math.round(l / step))
    for (let j = 0; j < k; j++) { const t = j / k; s += l / k; out.push([lerp(a[0], b[0], t) + w1(s / 34) * wob, lerp(a[1], b[1], t) + w2(s / 34) * wob]) }
  }
  if (open) out.push(raw[m - 1])
  return out
}
const oval = (x, y, rx, ry = rx, a = 0, n = 26) => Array.from({ length: n }, (_, i) => { const t = i / n * 2 * Math.PI, c = Math.cos(t) * rx, s = Math.sin(t) * ry; return [x + c * Math.cos(a) - s * Math.sin(a), y + c * Math.sin(a) + s * Math.cos(a), 99] })
function curve(pts, n = 12) {                                                                     // a soft line through points (Catmull-Rom)
  const out = []; for (let i = 0; i < pts.length - 1; i++) { const p = [pts[i - 1] || pts[i], pts[i], pts[i + 1], pts[i + 2] || pts[i + 1]]; for (let k = 0; k < n; k++) { const t = k / n, f = d => .5 * (2 * p[1][d] + (p[2][d] - p[0][d]) * t + (2 * p[0][d] - 5 * p[1][d] + 4 * p[2][d] - p[3][d]) * t * t + (3 * p[1][d] - p[0][d] - 3 * p[2][d] + p[3][d]) * t ** 3); out.push([f(0), f(1)]) } } out.push(pts[pts.length - 1].slice(0, 2)); return out
}
const inside = (p, q) => { let c = false; for (let i = 0, j = q.length - 1; i < q.length; j = i++) if (q[i][1] > p[1] !== q[j][1] > p[1] && p[0] < (q[j][0] - q[i][0]) * (p[1] - q[i][1]) / (q[j][1] - q[i][1]) + q[i][0]) c = !c; return c }
const box = pts => { let a = 1e9, b = 1e9, c = -1e9, d = -1e9; for (const [x, y] of pts) { a = Math.min(a, x); b = Math.min(b, y); c = Math.max(c, x); d = Math.max(d, y) } return [a, b, c, d] }
const trace = (g, pts, open) => { g.beginPath(); pts.forEach(([x, y], i) => i ? g.lineTo(x, y) : g.moveTo(x, y)); if (!open) g.closePath() }

// a dark line whose weight comes and goes, like a nib on rough paper
function nib(g, pts, { w = 2, col = DARK, a = .9, gap = .12, seed = 3, closed = false, taper = false } = {}) {
  const f = wave(seed + 71), h = wave(seed + 72), n = pts.length, m = closed ? n + 1 : n; let L = [], R = [], s = 0
  g.fillStyle = css(col, a)
  const flush = () => { if (L.length > 1) { trace(g, L.concat(R.reverse())); g.fill() } L = []; R = [] }
  for (let i = 0; i < m; i++) {
    const p = pts[i % n], q = pts[(i + 1) % n], o = pts[(i + n - 1) % n], A = !closed && i === 0 ? p : o, B = !closed && i === n - 1 ? p : q, dx = B[0] - A[0], dy = B[1] - A[1], l = Math.hypot(dx, dy) || 1
    s += l / 2
    let k = w * (.62 + .55 * f(s / 46) + .25 * h(s / 9)); if (taper) k *= Math.sin(Math.PI * clamp(i / (n - 1), .02, .98)) ** .6
    if (h(s / 60 + 40) < -1 + gap * 2) { flush(); continue }
    k = Math.max(.25, k); L.push([p[0] - dy / l * k / 2, p[1] + dx / l * k / 2]); R.push([p[0] + dy / l * k / 2, p[1] - dx / l * k / 2])
  }
  flush()
}
function hair(g, x, y, ang, len, w = 1.6, bend = 0, col = DARK, a = .9) {                          // one pointed stroke
  const mx = x + Math.cos(ang) * len * .55 + Math.cos(ang + 1.57) * bend, my = y + Math.sin(ang) * len * .55 + Math.sin(ang + 1.57) * bend, ex = x + Math.cos(ang) * len, ey = y + Math.sin(ang) * len, nx = Math.cos(ang + 1.57) * w / 2, ny = Math.sin(ang + 1.57) * w / 2
  g.fillStyle = css(col, a); g.beginPath(); g.moveTo(x - nx, y - ny); g.quadraticCurveTo(mx - nx * .7, my - ny * .7, ex, ey); g.quadraticCurveTo(mx + nx * .7, my + ny * .7, x + nx, y + ny); g.closePath(); g.fill()
}

const tuft = (g, x, y, ang, len, w, bend, col, a = 1) => { const c = Math.cos(ang), s = Math.sin(ang), q = (u, v) => [x + c * u - s * v, y + s * u + c * v], A = q(len * .35, w * .55 + bend * .4), B = q(len, bend), C = q(len * .35, -w * .55 + bend * .4); g.fillStyle = css(col, a); g.beginPath(); g.moveTo(x, y); g.quadraticCurveTo(A[0], A[1], B[0], B[1]); g.quadraticCurveTo(C[0], C[1], x, y); g.fill() }   // a lock: thin, wide, thin

// ---- a sheet of paper that pieces are glued on
class Sheet {
  constructor(x0, y0, x1, y1, res, name = '') { this.x0 = x0; this.y0 = y0; this.w = x1 - x0; this.h = y1 - y0; this.res = res; this.seed = seedOf(name); this.r = rng(this.seed + 9); this.c = canvas(this.w * res, this.h * res); this.at(this.c.g) }
  at(g) { g.setTransform(this.res, 0, 0, this.res, -this.x0 * this.res, -this.y0 * this.res); if (this.M) { g.translate(this.M[0], this.M[1]); g.rotate(this.M[2]); g.scale(this.M[3] ?? 1, this.M[4] ?? this.M[3] ?? 1) } return g }
  moved(x, y, a, z, paint) { const M = this.M; this.M = [x, y, a, z]; this.at(this.g); paint(); this.M = M; this.at(this.g) }              // paint something turned, inside this sheet
  get g() { return this.c.g }
  tile(g, tex, op, a, size = 1, r = this.r) {                                                      // a texture over everything that is already there
    g.save(); g.setTransform(1, 0, 0, 1, 0, 0); g.globalCompositeOperation = op; g.globalAlpha = a
    const p = g.createPattern(tex, 'repeat'), z = size * this.res; p.setTransform(new DOMMatrix([z, 0, 0, z, r() * 900, r() * 900])); g.fillStyle = p; g.fillRect(0, 0, this.c.width, this.c.height); g.restore()
  }
  // one cut shape. o: tex (how rough), cloth, line (weight of the outline), lit (light edge), wear, drop (shadow on what lies below), strays
  cut(pts, col, paint, o = {}) {
    const seed = o.seed ?? this.r() * 1e5 | 0, path = o.raw ? pts : outline(pts, { round: o.round ?? 10, wob: o.wob ?? 1.3, seed }), L = canvas(this.c.width, this.c.height), g = this.at(L.g), b = box(path), t = o.tex ?? 1
    trace(g, path); g.fillStyle = css(col); g.fill(); g.globalCompositeOperation = 'source-atop'
    const P = new Paint(this, g, path, col, seed); if (!o.plain) { P.spray(down(col, .5), [b[0], b[1]], [b[2], b[3]], .34 * t, 1); P.spray(up(col, .3), [b[2], b[3]], [b[0], b[1]], .22 * t) }
    paint?.(P)
    this.tile(g, TEX.mottle, 'soft-light', .34 * t, .8); this.tile(g, o.cloth ? TEX.weave : TEX.streak, 'soft-light', (o.cloth ? .20 : .11) * t, .45); this.tile(g, TEX.grain, 'overlay', .24 * t, .62)
    this.tile(g, TEX.wear, 'source-atop', (o.wear ?? .5) * .42, .22); this.tile(g, TEX.dirt, 'source-atop', .16 * t, .4); this.tile(g, TEX.speck, 'source-atop', .6 * t, .8)
    g.globalCompositeOperation = 'destination-in'; trace(g, path); g.fillStyle = '#000'; g.fill(); g.globalCompositeOperation = 'source-atop'
    if (o.lit !== 0) { g.save(); g.translate(1.1, 1.4); g.globalCompositeOperation = 'source-atop'; nib(g, path, { w: 1.7, col: up(col, .55), a: .55 * (o.lit ?? 1), gap: .38, seed: seed + 5, closed: true }); g.restore() }
    const G = this.g; if (o.drop) { G.save(); G.shadowColor = 'rgba(8,6,8,.62)'; G.shadowBlur = o.drop * 1.1 * this.res; G.shadowOffsetX = o.drop * .45 * this.res; G.shadowOffsetY = o.drop * .8 * this.res; G.setTransform(1, 0, 0, 1, 0, 0); G.drawImage(L, 0, 0); G.restore() } else { G.save(); G.setTransform(1, 0, 0, 1, 0, 0); G.drawImage(L, 0, 0); G.restore() }
    if (o.line !== 0) nib(G, path, { w: o.line ?? 2.3, a: .92, gap: .07, seed, closed: true, col: o.ink || Sheet.pen || DARK })
    for (let i = 0; i < (o.strays || 0); i++) { const k = this.r() * path.length | 0, p = path[k], q = path[(k + 2) % path.length], an = Math.atan2(q[1] - p[1], q[0] - p[0]) - 1.57 + (this.r() - .5) * 1.7; hair(G, p[0], p[1], an, 5 + this.r() * 11, 1.2, (this.r() - .5) * 5, o.ink || DARK, .85) }
    return path
  }
}
class Paint {                                                                                       // everything here stays inside the cut shape
  constructor(sheet, g, path, col, seed) { Object.assign(this, { sheet, g, path, col, seed, r: rng(seed + 31), b: box(path) }) }
  plane(pts, col, a = 1, o = {}) { trace(this.g, outline(pts, { round: o.round ?? 5, wob: o.wob ?? 1.6, seed: this.r() * 1e5 | 0 })); this.g.fillStyle = css(col, a); this.g.fill(); return this }
  shade(pts, k = .35, a = .92, o) { return this.plane(pts, down(this.col, Math.min(.8, k * 1.22)), a, o) }
  light(pts, k = .2, a = .85, o) { return this.plane(pts, up(this.col, k * 1.15), a, o) }
  spray(col, from, to, a = .6, dense) {                                                             // dots that get thinner from one point to another
    const S = this.sheet, L = canvas(S.c.width, S.c.height), g = L.g; g.fillStyle = (p => { p.setTransform(new DOMMatrix([S.res * .62, 0, 0, S.res * .62, this.r() * 900, this.r() * 900])); return p })(g.createPattern(stipple(col, dense), 'repeat')); g.fillRect(0, 0, L.width, L.height)
    S.at(g); g.globalCompositeOperation = 'destination-in'; const q = g.createLinearGradient(to[0], to[1], from[0], from[1]); q.addColorStop(0, 'rgba(0,0,0,1)'); q.addColorStop(.35, 'rgba(0,0,0,.55)'); q.addColorStop(.72, 'rgba(0,0,0,0)'); g.fillStyle = q; g.fillRect(S.x0, S.y0, S.w, S.h)
    this.g.save(); this.g.setTransform(1, 0, 0, 1, 0, 0); this.g.globalAlpha = a; this.g.drawImage(L, 0, 0); this.g.restore(); return this
  }
  glow(x, y, rad, col, a = .5) { const q = this.g.createRadialGradient(x, y, 0, x, y, rad); q.addColorStop(0, css(col, a)); q.addColorStop(1, css(col, 0)); this.g.fillStyle = q; this.g.fillRect(x - rad, y - rad, rad * 2, rad * 2); return this }
  line(pts, w = 1.6, col = DARK, a = .8, o = {}) { nib(this.g, o.straight ? outline(pts, { open: true, round: o.round ?? 6, wob: .8, seed: this.r() * 1e5 | 0 }) : curve(pts), { w, col, a, gap: o.gap ?? .06, seed: this.r() * 1e5 | 0, taper: o.taper ?? true }); return this }
  fold(x, y, x2, y2, wide, k = .42) {                                                               // a crease: dark wedge, thin line on its edge, a lit lip beside it
    const a = Math.atan2(y2 - y, x2 - x) + 1.57, c = Math.cos(a) * wide, s = Math.sin(a) * wide
    this.light([[x - c * .25, y - s * .25], [x2 - c * .8, y2 - s * .8], [x2, y2], [x, y]], .13, .8); this.shade([[x, y], [x2, y2], [x2 + c, y2 + s], [lerp(x, x2, .45) + c * .5, lerp(y, y2, .45) + s * .5]], k, .85); this.line([[x, y], [lerp(x, x2, .5) + c * .05, lerp(y, y2, .5) + s * .05], [x2, y2]], 2, DARK, .8); return this
  }
  stitch(pts, col = DARK, a = .6, l = 8) { const p = outline(pts, { open: true, round: 14, wob: .5, step: 2, seed: this.r() * 1e5 | 0 }); for (let i = 0; i + l / 2 < p.length; i += l) nib(this.g, p.slice(i, i + (l * .55 | 0) + 1), { w: 1.5, col, a, gap: 0, seed: i }); return this }
  hairs(n, { area = this.b, ang = 1.57, spread = .5, len = [6, 12], w = 1.3, col = DARK, a = .8, where, lean } = {}) { const cols = Array.isArray(col[0]) ? col : [col]; let k = 0; for (let i = 0; i < n * 9 && k < n; i++) { const x = lerp(area[0], area[2], this.r()), y = lerp(area[1], area[3], this.r()); if (where && !inside([x, y], where)) continue; k++; hair(this.g, x, y, (lean ? lean(x, y) : ang) + (this.r() - .5) * spread, lerp(len[0], len[1], this.r()), w * (.6 + this.r() * .7), (this.r() - .5) * len[0] * .7, cols[this.r() * cols.length | 0], a) } return this }
  dots(n, col, a, s = [1, 3], where) { let k = 0; for (let i = 0; i < n * 9 && k < n; i++) { const x = lerp(this.b[0], this.b[2], this.r()), y = lerp(this.b[1], this.b[3], this.r()); if (where && !inside([x, y], where)) continue; k++; this.g.fillStyle = css(col, a * (.5 + this.r() * .5)); this.g.beginPath(); this.g.ellipse(x, y, lerp(s[0], s[1], this.r()), lerp(s[0], s[1], this.r()), this.r() * 3, 0, 7); this.g.fill() } return this }
}
