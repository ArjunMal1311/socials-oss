// A head of clay whose mouth can speak. The skin is one net of rings around the mouth: the first rings are the inside of the mouth, then come the lips, then the
// face, the last one ends in the neck. So the lips are really the edge of a hole: they touch, open, go round and slide under the teeth without a seam.
import * as T from 'three';
import { V, clamp, lerp, ease } from './lens.js';
import { put, mat, sculpt, melt, egg, limb, loft, tube, noise3, fbm3, merge } from './stuff.js';
import { clay, wet } from './clay.js';

export const N = 288, INSIDE = 6, LIP = 13, JOIN = 6, FACE = 176, ROWS = INSIDE + LIP + JOIN + FACE;
export const REST = { smile: 0, jaw: 0, gap: 0, wide: .06, round: 0, press: .25, tuck: 0, tongue: 0, teeth: 0 };
const COS = Float32Array.from({ length: N }, (_, i) => Math.cos(i / N * 2 * Math.PI)), SIN = Float32Array.from({ length: N }, (_, i) => Math.sin(i / N * 2 * Math.PI));
const smooth = (a, b, x) => ease((x - a) / (b - a));

/** Everything about a face that does not move. look.f(x, y, z): the distance to the skin; look.tone(x, y, z): its colour. */
export function carve(look) {
  const f = look.f, C = look.centre || V(0, -.15, 0), m = look.mouth, E = new Float32Array(FACE * N * 3), tone = new Float32Array(FACE * N * 3);
  const front = (x, y, from = 2.4) => { let z = from; for (let i = 0; i < 60; i++) { const d = f(x, y, z); if (d < .0008) break; z -= Math.max(.0008, d * .8); if (z < -.5) return -.5; } return z; };
  // the depth of the face behind the lips, on a small grid
  const G = 33, gx = m.w * 1.9, gy = .42, grid = new Float32Array(G * G); for (let j = 0; j < G; j++) for (let i = 0; i < G; i++) grid[j * G + i] = front((i / (G - 1) * 2 - 1) * gx, m.y + (j / (G - 1) * 2 - 1) * gy);
  const deep = (x, y) => { const a = clamp((x / gx * .5 + .5) * (G - 1), 0, G - 1.001), b = clamp(((y - m.y) / gy * .5 + .5) * (G - 1), 0, G - 1.001), i = a | 0, j = b | 0, p = a - i, q = b - j; return lerp(lerp(grid[j * G + i], grid[j * G + i + 1], p), lerp(grid[j * G + G + i], grid[j * G + G + i + 1], p), q); };
  const M = V(0, m.y, deep(0, m.y)), a = M.clone().sub(C), far = a.length(); a.normalize(); const right = V(1, 0, 0), up = right.clone().cross(a).negate().normalize(); if (up.y < 0) up.negate();
  const A = m.w + .075, B = m.tall ?? .165, d = V(), c = new T.Color();
  for (let j = 0; j < FACE; j++) { const s = j / (FACE - 1);
    for (let i = 0; i < N; i++) { const ex = A * COS[i], ey = B * SIN[i], q0 = Math.atan2(Math.hypot(ex, ey), far), t0 = Math.atan2(ey, ex), t1 = Math.atan2(SIN[i], COS[i]), k = smooth(0, .45, s); let dt = t1 - t0; dt = Math.atan2(Math.sin(dt), Math.cos(dt)); const th = t0 + dt * k, q = q0 + (Math.PI * .965 - q0) * s ** 1.4;
      d.copy(a).multiplyScalar(Math.cos(q)).addScaledVector(right, Math.sin(q) * Math.cos(th)).addScaledVector(up, Math.sin(q) * Math.sin(th)); let r = 2.6; for (let n = 0; n < 70; n++) { const g = f(C.x + d.x * r, C.y + d.y * r, C.z + d.z * r); if (g < .0006) break; r -= Math.max(.0006, g * .72); if (r < .1) break; }
      const o = (j * N + i) * 3; E[o] = C.x + d.x * r; E[o + 1] = C.y + d.y * r; E[o + 2] = C.z + d.z * r; c.set(look.tone(E[o], E[o + 1], E[o + 2])); tone[o] = c.r; tone[o + 1] = c.g; tone[o + 2] = c.b; } }
  return { look, E, tone, deep, front, m: { up: .062, low: .078, smile: .02, bow: .012, ...m } };
}

/** The outline of the lips for a mouth m, at place i of the ring. Writes into o: x, y of the middle of the lip, its thickness, its way out (nx, ny), its depth. */
function lip(face, m, i, o) {
  const g = face.m, c = COS[i], s = SIN[i], top = s >= 0, S = Math.abs(s), jaw = m.jaw, w = g.w * (1 + (m.wide > 0 ? .20 : .32) * m.wide - .27 * m.round + .03 * jaw), flat = lerp(.62, 1, Math.min(1, m.round + .55 * jaw));
  const t = ((g.up + g.low) / 2 + (g.up - g.low) / 2 * Math.sign(s) * Math.min(1, S * 2.5)) * (.30 + .70 * S ** .55) * (1 - .20 * m.press - .12 * Math.max(0, m.wide)) * (1 + .22 * m.round), open = S ** flat, u = c;
  let line = g.y - .012 * m.round + (g.smile * (.5 + .9 * Math.max(0, m.wide)) + .040 * (m.smile || 0)) * u * u * u * u * 1.6 + g.bow * (1 - m.round) * (Math.exp(-(((Math.abs(u) - .28) / .2) ** 2)) - .8 * Math.exp(-((u / .13) ** 2))) * (1 - .5 * m.press);
  const up = (.070 * m.gap + .034 * m.teeth) * (1 - .85 * m.round), low = m.gap * (.125 + .165 * jaw) * lerp(1, .85, m.round) + .04 * jaw * Math.min(1, m.gap * 4);
  let y = top ? line + up * open : line - low * open * (1 - .9 * m.tuck) + .024 * m.tuck * S; const over = m.press * .010 * S * (1 - Math.min(1, m.gap * 8)); y += top ? -over : over;
  const k = Math.abs(c) ** 3 * c, l = Math.hypot(k, s) || 1; o.nx = k / l; o.ny = s / l; o.t = t; o.x = w * Math.sign(c) * Math.abs(c) ** .92 + o.nx * t; o.y = y + o.ny * t; o.in = y;
  o.z = face.deep(o.x * .96, clamp(o.y, g.y - .16, g.y + .14)) + (.155 * m.round + .010 * m.press) * (1 - .45 * u * u) - (top ? 0 : (.06 * jaw + .075 * m.tuck) * S) - .035 * Math.max(0, m.wide) * u * u - .012;
}

/** The moving head: skin, teeth, tongue. set(faces, m) forms it; faces: one carved face, or [one, another, how far] while the clay is pressed. */
export function head(R) {
  const root = new T.Group(), g = new T.BufferGeometry(), P = new Float32Array(ROWS * N * 3), K = new Float32Array(ROWS * N * 3), O = new Float32Array(ROWS * N * 3), D = new Float32Array(ROWS * N), I = [];
  for (let j = 0; j < ROWS - 1; j++) for (let i = 0; i < N; i++) { const a = j * N + i, b = j * N + (i + 1) % N, c = a + N, d = b + N; I.push(a, c, b, b, c, d); }
  const attr = (k, a, n) => { const q = new T.BufferAttribute(a, n); q.setUsage(T.DynamicDrawUsage); g.setAttribute(k, q); return q; }, pos = attr('position', P, 3), col = attr('color', K, 3), own = attr('rest', O, 3), damp = attr('damp', D, 1); g.setAttribute('normal', new T.BufferAttribute(new Float32Array(ROWS * N * 3), 3)); g.setIndex(I);
  const skin = put(root, g, clay('#ffffff', { skin: 1, rest: true, vertexColors: true, fur: 'dial' })); skin.frustumCulled = false; skin.material.side = T.DoubleSide; skin.material.shadowSide = T.DoubleSide;
  // teeth: a bow of clay with a groove between two teeth, on its gum
  const bow = (top) => { const n = 90, wide = .255, back = .25, rings = [], tall = top ? .088 : .076; for (let i = 0; i <= n; i++) { const u = i / n * 2 - 1, a = u * 1.25, x = wide * Math.sin(a) / Math.sin(1.25), z = back * (Math.cos(a) - 1) / (1 - Math.cos(1.25)) * .95, q = Math.abs(u) * (top ? 4.5 : 5.5), f = q - Math.floor(q), b = Math.abs(Math.sin(Math.PI * f)) ** .45, h = tall * (1 - .16 * Math.min(1, q / 3)) * (.90 + .10 * b) * (1 - .75 * Math.abs(u) ** 7), e = .030 * (.62 + .38 * b), nx = Math.sin(a), nz = Math.cos(a), s = top ? -1 : 1, sec = [[-.016, 0], [e * .7, 0], [e, h * .35], [e * .96, h * .78], [e * .55, h * .97], [0, h], [-.016, h * .9]]; rings.push(sec.map(([o, y]) => [x + nx * o, s * y, z + nz * o])); } return loft(rings); };
  const TOP = put(root, bow(true), clay('#f3e6cd', { gloss: .30, print: .15, alone: true })), low = new T.Group(), LOW = put(low, bow(false), clay('#ecdcc0', { gloss: .30, print: .15, alone: true })); root.add(low);
  const tongue = put(low, sculpt((x, y, z) => melt(egg(x, y, z, [0, 0, .02], [.165, .055, .17]), egg(x, y, z, [0, -.02, -.12], [.15, .07, .16]), .06) + .016 * Math.exp(-((x / .02) ** 2)) * (y > 0 ? 1 : 0), [-.24, -.12, -.32], [.24, .1, .24], .014), wet('#a9554c', { gloss: .3, coat: .5 }));
  const o = {}, RIM = (LIP - 1), A0 = -1.35, A1 = 2.35, ring = [new Float32Array(N * 3), new Float32Array(N * 3)], shift = new Float32Array(N * 3), rest0 = {}, C = new T.Color(), skinned = {};
  function form(F, m, out, way) {                                            // one face with this mouth into out
    const { E, m: g } = F, still = F.still || (F.still = Array.from({ length: N }, (_, i) => { lip(F, REST, i, rest0); const a = A1; return [rest0.x - rest0.nx * rest0.t * Math.cos(a), rest0.y - rest0.ny * rest0.t * Math.cos(a), rest0.z + rest0.t * Math.sin(a)]; }));
    for (let i = 0; i < N; i++) { lip(F, m, i, o);
      for (let j = 0; j < LIP; j++) { const a = lerp(A0, A1, j / RIM), r = o.t, k = (INSIDE + j) * N * 3 + i * 3, c = Math.cos(a), s = Math.sin(a); out[k] = o.x - o.nx * r * c; out[k + 1] = o.y - o.ny * r * c; out[k + 2] = o.z + r * s * (1.12 + .25 * m.round); }
      const b = INSIDE * N * 3 + i * 3; for (let j = 0; j < INSIDE; j++) { const q = 1 - j / INSIDE, k = j * N * 3 + i * 3, y0 = g.y - .05 - .06 * m.jaw; out[k] = out[b] * (1 - .30 * q * q); out[k + 1] = lerp(out[b + 1] + SIN[i] * .06 * Math.min(1, q * 3), y0, q * q); out[k + 2] = out[b + 2] - .62 * q ** 1.2; }
      const e = (INSIDE + RIM) * N * 3 + i * 3; for (let k = 0; k < 3; k++) shift[i * 3 + k] = out[e + k] - still[i][k]; }
    for (let k = 0; k < 3; k++) for (let n = 0; n < 2; n++) { for (let i = 0; i < N; i++) ring[0][i] = (shift[((i + N - 2) % N) * 3 + k] + shift[((i + N - 1) % N) * 3 + k] + shift[i * 3 + k] + shift[((i + 1) % N) * 3 + k] + shift[((i + 2) % N) * 3 + k]) / 5; for (let i = 0; i < N; i++) shift[i * 3 + k] = ring[0][i]; }
    const first = (INSIDE + LIP + JOIN) * N * 3, jaw = m.jaw * (F.look.jaw ?? 1), smile = Math.max(0, m.wide), pull = m.round;
    for (let j = 0; j < FACE; j++) for (let i = 0; i < N; i++) { const q = (j * N + i) * 3, k = first + q, x = E[q], y = E[q + 1], z = E[q + 2], e = i * 3, dx = x - E[e], dy = y - E[e + 1], dz = z - E[e + 2], d2 = dx * dx + dy * dy + dz * dz, f = Math.exp(-d2 / lerp(.030, .075, smooth(-.10, .10, g.y - y))) * .96;
      const chin = smooth(.02, .30, g.y - y + .05) * smooth(-.25, .45, z), ch = Math.exp(-(((Math.abs(x) - g.w * 1.55) / .20) ** 2) - (((y - g.y - .20) / .20) ** 2)) * (z > 0 ? 1 : 0), sx = Math.sign(x);
      out[k] = x + shift[e] * f + sx * ch * (.035 * smile - .035 * pull - .018 * jaw); out[k + 1] = y + shift[e + 1] * f + (1 - f) * -.15 * jaw * chin + ch * .045 * smile; out[k + 2] = z + shift[e + 2] * f + (1 - f) * -.045 * jaw * chin + ch * (.045 * smile - .030 * pull - .012 * jaw); }
    for (let j = 0; j < JOIN; j++) { const s = (j + 1) / (JOIN + 1), h = s * s * (3 - 2 * s), a = (INSIDE + RIM) * N * 3, a0 = a - N * 3, b1 = first + N * 3; for (let i = 0; i < N * 3; i++) { const p = out[a + i], q = out[first + i], u = (p - out[a0 + i]) * 1.2, v = (out[b1 + i] - q) * 1.6; out[(INSIDE + LIP + j) * N * 3 + i] = lerp(p, q, h) + s * (1 - s) * (1 - s) * u - s * s * (1 - s) * v; } }
  }
  function dress(F, G, k) {                                                 // colours and the places the clay's marks stick to
    const key = F.look.name + (G ? G.look.name + k.toFixed(3) : ''); if (skinned.key === key) return; skinned.key = key; const one = q => { const out = q.dressed || (q.dressed = { K: new Float32Array(ROWS * N * 3), O: new Float32Array(ROWS * N * 3), D: new Float32Array(ROWS * N) }); if (out.done) return out; out.done = true; form(q, REST, out.O); const lipC = new T.Color(q.look.lips), hole = new T.Color('#7a2a26'), deep = new T.Color('#3a1010');
      for (let j = 0; j < ROWS; j++) for (let i = 0; i < N; i++) { const n = j * N + i, o = n * 3, f0 = i * 3, skinC = C.setRGB(q.tone[f0], q.tone[f0 + 1], q.tone[f0 + 2]); let r, d = 0; if (j < INSIDE) { r = deep.clone().lerp(hole, j / INSIDE); d = 2; } else if (j < INSIDE + LIP) { const a = (j - INSIDE) / RIM, inner = 1 - smooth(.05, .30, a); r = lipC.clone().lerp(hole, inner * .8).lerp(skinC, smooth(.80, 1, a) * .55); d = .55 * (1 - smooth(.6, 1, a)) + 1.45 * (1 - smooth(0, .22, a)); } else if (j < INSIDE + LIP + JOIN) { r = lipC.clone().lerp(skinC, .55 + .45 * smooth(0, .5, (j - INSIDE - LIP + 1) / JOIN)); } else { const e = (n - (INSIDE + LIP + JOIN) * N) * 3; r = C.setRGB(q.tone[e], q.tone[e + 1], q.tone[e + 2]); } out.K[o] = r.r; out.K[o + 1] = r.g; out.K[o + 2] = r.b; out.D[n] = d; } return out; };
    const a = one(F), b = G && one(G); for (let n = 0; n < D.length; n++) { const w = b ? ease((k * 1.9 - .45 - .55 * (fbm3(a.O[n * 3] * 1.6 + 4, a.O[n * 3 + 1] * 3.4 + a.O[n * 3] * 1.5, a.O[n * 3 + 2] * 1.6) - .5) * 2) + 0) : 0; for (let i = n * 3; i < n * 3 + 3; i++) { K[i] = b ? lerp(a.K[i], b.K[i], w) : a.K[i]; O[i] = a.O[i]; } } for (let i = 0; i < D.length; i++) D[i] = b ? lerp(a.D[i], b.D[i], k) : a.D[i]; col.needsUpdate = own.needsUpdate = damp.needsUpdate = true;
  }
  const Q = new Float32Array(ROWS * N * 3);
  return { root, skin, TOP, low, tongue,
    /** squeeze(x, y, z) -> [x, y, z]: what thumbs do to the whole head while it changes */
    set(F, m, G = null, k = 0, squeeze = null) {
      form(F, m, P); if (G) { form(G, m, Q); for (let i = 0; i < P.length; i++) P[i] = lerp(P[i], Q[i], k); } if (squeeze) for (let i = 0; i < P.length; i += 3) { const q = squeeze(P[i], P[i + 1], P[i + 2]); P[i] = q[0]; P[i + 1] = q[1]; P[i + 2] = q[2]; }
      dress(F, G, k); pos.needsUpdate = true; g.computeVertexNormals(); const g0 = (k < .5 || !G ? F : G).m, s = g0.w / .30, z = (k < .5 || !G ? F : G).deep(0, g0.y), t = clamp(m.tongue, 0, 2);
      TOP.scale.set(s, 1, s); TOP.position.set(0, g0.y + .062 + .004 * m.teeth, z - .085); const q_ = (k < .5 || !G ? F : G).look.thin ?? 1; low.scale.set(s * q_, q_, s * q_); low.position.set(0, g0.y + (1 - q_) * .10 - .088 - .150 * m.jaw - .03 * m.gap, z - .150 - .05 * m.jaw); LOW.position.set(0, 0, 0);
      const lift = Math.min(1, t), out = Math.max(0, t - 1); tongue.position.set(0, .012 + lift * (.045 + .11 * m.jaw) + .02 * m.jaw + out * .01, -.10 + .045 * lift + .10 * out); tongue.rotation.x = -.15 - .30 * lift * (1 - out) + .1 * m.jaw; const on = !squeeze || squeeze.keep || k > .98; TOP.visible = low.visible = on || !squeeze; } };
}

/** An eye: a painted glass ball, two lids of clay that turn over it, lashes. open 0 to 1.3, gaze [x, y] in radians */
export function eye(at, r, o) {
  const root = new T.Group(); root.position.set(...at); const ballG = new T.SphereGeometry(r, 48, 32), iris = new T.Color(o.iris || '#5a3418');
  const m = wet('#f4ece0', { gloss: .05, coat: 1, head: 'uniform vec3 iris;uniform float big;', color: `float q=acos(clamp(own.z/length(own),-1.,1.)),w=atan(own.y,own.x),R=big,v=noise(vec3(w*9.,q*14.,1.));vec3 I=iris*(.55+.9*v)*(.75+1.3*smoothstep(.0,R,q))+iris*.8*smoothstep(-.2,-.9,own.y/length(own.xy))*smoothstep(R*.4,R*.9,q);I*=1.-.82*smoothstep(R*.80,R*1.02,q);diffuseColor.rgb*=1.-.35*smoothstep(.6,1.3,q)*vec3(.6,1.,1.);diffuseColor.rgb=mix(diffuseColor.rgb,I,1.-smoothstep(R,R*1.06,q));diffuseColor.rgb*=1.-.985*(1.-smoothstep(R*${(o.pupil ?? .44).toFixed(2)},R*${((o.pupil ?? .44) + .07).toFixed(2)},q${o.slit ? '*mix(1.,2.3,abs(cos(w)))' : ''}));`, uniforms: { iris: { value: iris }, big: { value: o.big ?? .50 } }, key: 'eye' + (o.pupil ?? .44) + (o.slit ? 's' : '') });
  const ball = put(root, ballG, m), shell = (top) => { const a = r * 1.035, b = r * (top ? o.lid ?? 1.23 : 1.12), pts = [], n = 22; for (let i = 0; i <= n; i++) { const w = i / n * Math.PI * .5; pts.push([b * Math.sin(w), b * Math.cos(w)]); } for (let i = 1; i < 6; i++) { const w = i / 6 * Math.PI, c = (a + b) / 2, h = (b - a) / 2; pts.push([c + h * Math.cos(w), -h * 1.1 * Math.sin(w)]); } for (let i = n; i >= 0; i -= 2) { const w = i / n * Math.PI * .5; pts.push([a * Math.sin(w), a * Math.cos(w)]); } const g = new T.LatheGeometry(pts.map(p => new T.Vector2(Math.max(1e-4, p[0]), p[1])), 56); if (!top) g.rotateX(Math.PI); g.computeVertexNormals(); return g; };
  const up = new T.Group(), down = new T.Group(); root.add(up, down); const skin = clay(o.skin, { skin: 1, print: .5 }), U = put(up, shell(true), skin), L = put(down, shell(false), skin); void U; void L;
  if (o.lash) { const n = 13, line = Array.from({ length: n }, (_, i) => { const a = lerp(-1.18, 1.18, i / (n - 1)), q = r * (o.lid ?? 1.23); return [q * Math.sin(a) * 1.0, -.006, q * Math.cos(a) * 1.012]; }); put(up, tube(line, line.map((_, i) => .006 + r * .055 * Math.sin(Math.PI * i / (n - 1)) ** .5), 8, 3), clay(o.lash, { print: 0 })); if (o.flick) for (const s of [0, 1, 2]) { const a = (at[0] > 0 ? 1 : -1) * (.95 + s * .16), q = r * (o.lid ?? 1.23), p = [q * Math.sin(a), -.004, q * Math.cos(a)]; put(up, tube([p, [p[0] * 1.10, .012 + s * .010, p[2] * 1.04], [p[0] * 1.22, .045 + s * .016, p[2] * 1.02]], [r * .045, r * .035, r * .008], 6, 3), clay(o.lash, { print: 0 })); } }
  return { root, ball, set(open, gaze, squint = 0, tilt = 0) { const drop = lerp(-.42, .52, clamp(open, 0, 1.4)) + .28 * Math.max(-.6, gaze[1]) * clamp(open); up.rotation.set(-drop, 0, tilt); down.rotation.set(lerp(.42, .55, clamp(open)) - .30 * squint, 0, tilt * .5); ball.rotation.set(-gaze[1], gaze[0], 0); } };
}

/** A strand, a brow, a rope: clay rolled between the hands and pressed flat. points on it, wide and thick for each, up: which way its flat side looks */
export function strand(points, wide, thick, out, o = {}) {
  const c = new T.CatmullRomCurve3(points.map(p => V(...p)), false, 'centripetal'), n = o.fine ?? points.length * 7, M = 18, pick = (r, s) => { if (!Array.isArray(r)) return r; const q = s * (r.length - 1), k = Math.min(r.length - 2, q | 0); return lerp(r[k], r[k + 1], ease(q - k)); }, rings = [];
  for (let i = 0; i <= n; i++) { const s = i / n, u = c.getUtoTmapping(s), p = c.getPoint(u), t = c.getTangent(u), z = (typeof out === 'function' ? V(...out(p, s)) : V(...out)); z.addScaledVector(t, -z.dot(t)).normalize(); const x = t.clone().cross(z), w = pick(wide, s), h = pick(thick, s);
    rings.push(Array.from({ length: M }, (_, j) => { const a = j / M * 2 * Math.PI, groove = 1 - (o.lines ?? .10) * (Math.sin(a) > 0 ? .5 + .5 * Math.cos(a * 9 + (o.seed || 0)) : 0) - .07 * noise3(p.x * 9 + j * .3, p.y * 9, p.z * 9 + (o.seed || 0)); return p.clone().addScaledVector(x, Math.cos(a) * w * groove).addScaledVector(z, Math.sin(a) * h * groove).toArray(); })); }
  return loft(rings);
}
export { fbm3, merge, mat, limb, egg, melt, sculpt };
