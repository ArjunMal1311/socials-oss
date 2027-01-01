// What happens when the roof of soil lets go: it is cut into lumps, and lumps and garden things fall, hit each other, roll and come to rest.
// Everything is worked out once at the start and then only looked up, so any frame can be drawn on its own.
import * as T from 'three';
import { V, clamp, lerp, random } from './lens.js';
import { wall, dug } from './ground.js';

const hash = (x, y, z) => { const s = Math.sin(x * 127.1 + y * 311.7 + z * 74.7) * 43758.5453; return s - Math.floor(s); };
const noise = (x, y, z) => { const i = Math.floor(x), j = Math.floor(y), k = Math.floor(z), f = q => q * q * (3 - 2 * q), a = f(x - i), b = f(y - j), c = f(z - k); let v = 0; for (let n = 0; n < 8; n++) { const p = n & 1, q = n >> 1 & 1, r = n >> 2; v += hash(i + p, j + q, k + r) * (p ? a : 1 - a) * (q ? b : 1 - b) * (r ? c : 1 - c); } return v; };

/** A closed skin around everything where f < 0 (surface nets). home: also store where each point was cut from. */
function skin(f, [x0, y0, z0, x1, y1, z1], s) {
  const nx = Math.ceil((x1 - x0) / s) + 1, ny = Math.ceil((y1 - y0) / s) + 1, nz = Math.ceil((z1 - z0) / s) + 1, v = new Float32Array(nx * ny * nz), at = (i, j, k) => i + nx * (j + ny * k);
  for (let k = 0; k < nz; k++) for (let j = 0; j < ny; j++) for (let i = 0; i < nx; i++) v[at(i, j, k)] = f(x0 + i * s, y0 + j * s, z0 + k * s);
  const id = new Int32Array(v.length).fill(-1), P = [], I = [], E = [[0, 1], [2, 3], [4, 5], [6, 7], [0, 2], [1, 3], [4, 6], [5, 7], [0, 4], [1, 5], [2, 6], [3, 7]], c = new Float32Array(8);
  for (let k = 0; k < nz - 1; k++) for (let j = 0; j < ny - 1; j++) for (let i = 0; i < nx - 1; i++) {
    let m = 0; for (let q = 0; q < 8; q++) { c[q] = v[at(i + (q & 1), j + (q >> 1 & 1), k + (q >> 2))]; m += c[q] < 0; } if (!m || m === 8) continue;
    let X = 0, Y = 0, Z = 0, n = 0; for (const [a, b] of E) if (c[a] < 0 !== c[b] < 0) { const t = c[a] / (c[a] - c[b]); X += lerp(a & 1, b & 1, t); Y += lerp(a >> 1 & 1, b >> 1 & 1, t); Z += lerp(a >> 2, b >> 2, t); n++; }
    id[at(i, j, k)] = P.length / 3; P.push(x0 + (i + X / n) * s, y0 + (j + Y / n) * s, z0 + (k + Z / n) * s);
  }
  for (let k = 1; k < nz - 1; k++) for (let j = 1; j < ny - 1; j++) for (let i = 1; i < nx - 1; i++) { const a = v[at(i, j, k)] < 0; for (const [di, dj, dk, p, q] of [[1, 0, 0, [0, 1, 0], [0, 0, 1]], [0, 1, 0, [0, 0, 1], [1, 0, 0]], [0, 0, 1, [1, 0, 0], [0, 1, 0]]]) { if (a === v[at(i + di, j + dj, k + dk)] < 0) continue; const o = [id[at(i, j, k)], id[at(i - p[0], j - p[1], k - p[2])], id[at(i - p[0] - q[0], j - p[1] - q[1], k - p[2] - q[2])], id[at(i - q[0], j - q[1], k - q[2])]]; if (o.some(w => w < 0)) continue; a ? I.push(o[0], o[1], o[2], o[0], o[2], o[3]) : I.push(o[0], o[2], o[1], o[0], o[3], o[2]); } }
  const g = new T.BufferGeometry(); g.setAttribute('position', new T.Float32BufferAttribute(P, 3)); g.setAttribute('home', new T.Float32BufferAttribute(P.slice(), 3)); g.setIndex(I); g.computeVertexNormals(); return g;
}

/** Cut the roof above `hollow` into n lumps. throat: the hole that will be there afterwards. -> [{geometry, c, balls, site}] */
export function cutRoof(hollow, throat, lawnY, n = 17, seed = 8) {
  const r = random(seed), W = throat.rx * 1.05, B = throat.rz * 1.02, sites = [];
  for (let tries = 0, gap = Math.sqrt(2 * W * B / n) * .86; sites.length < n && tries < 6000; tries++) { if (tries % 400 === 399) gap *= .9; const x = throat.x + (r() * 2 - 1) * W, z = -r() * B; if (-z > dug([throat], x, -.05) - .12) continue; if (sites.every(s => Math.hypot(s[0] - x, s[1] - z) > gap * (.75 + .5 * r()))) sites.push([x, z, (r() - .5) * .35, (r() - .5) * .35]); }
  const under = (x, z) => { const s = Math.abs((x - hollow.x) / hollow.rx) ** hollow.box + Math.abs(z / hollow.rz) ** hollow.box; return s >= 1 ? -1.25 : Math.max(-1.25, hollow.y + hollow.ry * (1 - s) ** (1 / hollow.box)); };
  return sites.map((s, k) => {
    const near = sites.map((o, j) => [o, j]).filter(([o, j]) => j !== k && Math.hypot(o[0] - s[0], o[1] - s[1]) < 2.6), R = 1.25;
    const f = (x, y, z) => {
      const e = (noise(x * 3.1 + k * 9, y * 3.1, z * 3.1) - .5) * .20 + (noise(x * 9, y * 9 + k, z * 9) - .5) * .07, down = clamp(-y * 3); let d = Math.max(y - lawnY(x, z) - .002, under(x, z) - y + e * .8, z + .02 + e * .25 * down, wall([throat], x, Math.min(y, -.05), Math.min(z, 0)));
      for (const [o] of near) { const mx = (s[0] + o[0]) / 2 + (s[2] + o[2]) * .5 * y, mz = (s[1] + o[1]) / 2 + (s[3] + o[3]) * .5 * y, dx = o[0] - s[0], dz = o[1] - s[1], l = Math.hypot(dx, dz); d = Math.max(d, ((x - mx) * dx + (z - mz) * dz) / l + .006 + e * .55 * down * .6); } return d;
    };
    const g = skin(f, [s[0] - R, -1.4, Math.max(-B - .3, s[1] - R), s[0] + R, .14, Math.min(.1, s[1] + R)], .055), p = g.attributes.position; if (p.count < 60) return null;
    const c = V(); for (let i = 0; i < p.count; i++) c.add(V().fromBufferAttribute(p, i)); c.multiplyScalar(1 / p.count);
    const pts = []; for (let i = 0; i < p.count; i += 3) pts.push(V().fromBufferAttribute(p, i).sub(c)); const pick = [pts.reduce((a, b) => b.lengthSq() > a.lengthSq() ? b : a)]; while (pick.length < 9) pick.push(pts.reduce((a, b) => { const q = v => Math.min(...pick.map(w => w.distanceToSquared(v))); return q(b) > q(a) ? b : a; }));
    const size = Math.sqrt(pts.reduce((a, b) => a + b.lengthSq(), 0) / pts.length), br = clamp(size * .30, .06, .16); g.translate(-c.x, -c.y, -c.z);
    return { geometry: g, c, site: s, size, balls: pick.map(v => ({ p: v.clone().multiplyScalar(Math.max(.2, 1 - br / v.length())), r: br })).concat([{ p: V(), r: size * .45 }]) };
  }).filter(Boolean);
}

/** bodies: [{c, q, balls: [{p, r}], size, at, mass, spin}] -> each gets track(t) -> {p, q}. holes: the shape they fall into. */
export function drop(bodies, holes, lawnY, seconds, seed = 4) {
  const r = random(seed), dt = 1 / 300, keep = 3, steps = Math.ceil(seconds / dt), rows = Math.floor(steps / keep) + 1, w = V(), n = V(), a = V(), b = V(), dq = new T.Quaternion();
  for (const o of bodies) { o.p = o.c.clone(); o.q = (o.q || new T.Quaternion()).clone(); o.v = o.push ? o.push.clone() : V(); o.w = V(...(o.spin || [(r() - .5) * 1.1, (r() - .5) * .6, (r() - .5) * 1.1])); o.m = o.mass || o.size ** 3; o.I = .4 * o.m * o.size ** 2 * 1.6; o.log = new Float32Array(rows * 7); o.world = o.balls.map(() => V()); o.still = 0; }
  const hit = (o, at, n, deep, u, v, bounce, grip) => {   // one push at one point, against something with speed v
    a.copy(at).sub(o.p); w.crossVectors(o.w, a).add(o.v).sub(v); const vn = w.dot(n); const k = b.crossVectors(a, n).lengthSq() / o.I + 1 / o.m; if (vn < 0) { const j = -(1 + (vn < -.8 ? bounce : 0)) * vn / k * u; o.v.addScaledVector(n, j / o.m); o.w.addScaledVector(b.crossVectors(a, n), j / o.I);
      const s = w.addScaledVector(n, -vn), sl = s.length(); if (sl > 1e-4) { s.multiplyScalar(1 / sl); const ks = b.crossVectors(a, s).lengthSq() / o.I + 1 / o.m, f = Math.min(sl / ks, grip * j); o.v.addScaledVector(s, -f / o.m); o.w.addScaledVector(b.crossVectors(a, s), -f / o.I); } } o.p.addScaledVector(n, Math.min(deep, .03) * .35 * u);
  };
  const zero = V(), foot = V();   // foot: where a ball touches
  for (let i = 0; i < steps; i++) {
    const t = i * dt;
    for (const o of bodies) if (t >= o.at) { o.v.y -= 9.81 * dt; o.v.multiplyScalar(.9995); o.w.multiplyScalar(.998); o.p.addScaledVector(o.v, dt); const l = o.w.length(); if (l > 9) o.w.multiplyScalar(9 / l); dq.setFromAxisAngle(l > 1e-6 ? w.copy(o.w).multiplyScalar(1 / l) : V(1, 0, 0), Math.min(l, 9) * dt); o.q.premultiply(dq).normalize(); }
    for (const o of bodies) o.balls.forEach((q, k) => o.world[k].copy(q.p).applyQuaternion(o.q).add(o.p));
    for (const o of bodies) if (t >= o.at) o.balls.forEach((q, k) => {
      const p = o.world[k]; if (p.z > -q.r * .3 - .02) { n.set(0, 0, -1); hit(o, foot.copy(p).addScaledVector(n, -q.r), n, p.z + q.r * .3 + .02, 1, zero, .1, .1); }
      const top = lawnY(p.x, p.z); if (p.y - q.r > top + .3) return; const z = Math.min(p.z, 0), g = wall(holes, p.x, p.y, z); if (g + q.r <= 0) return;
      const e = .03; n.set(wall(holes, p.x + e, p.y, z) - wall(holes, p.x - e, p.y, z), wall(holes, p.x, p.y + e, z) - wall(holes, p.x, p.y - e, z), wall(holes, p.x, p.y, z + e) - wall(holes, p.x, p.y, z - e)).multiplyScalar(-1); if (n.lengthSq() < 1e-9) n.set(0, 1, 0); n.normalize();
      const up = top - (p.y - q.r); let deep = g + q.r; if (up < deep || g > .5) { if (up <= 0) return; deep = up; n.set(0, 1, 0); } hit(o, foot.copy(p).addScaledVector(n, -q.r), n, deep, 1, zero, .12, .75);
    });
    for (let x = 0; x < bodies.length; x++) for (let y = x + 1; y < bodies.length; y++) { const o = bodies[x], q = bodies[y]; if (t < o.at && t < q.at) continue; const far = o.reach + q.reach || (o.reach = Math.max(...o.balls.map(b => b.p.length() + b.r))) + (q.reach = Math.max(...q.balls.map(b => b.p.length() + b.r))); if (o.p.distanceToSquared(q.p) > far * far) continue;
      for (let i = 0; i < o.balls.length; i++) for (let j = 0; j < q.balls.length; j++) { const A = o.world[i], B = q.world[j], R = o.balls[i].r + q.balls[j].r, d = A.distanceToSquared(B); if (d >= R * R || d < 1e-9) continue; const l = Math.sqrt(d), m = A.clone().sub(B).multiplyScalar(1 / l), at = B.clone().addScaledVector(m, q.balls[j].r), s = o.m + q.m, vo = o.w.clone().cross(at.clone().sub(o.p)).add(o.v), vq = q.w.clone().cross(at.clone().sub(q.p)).add(q.v); if (t >= o.at) hit(o, at, m, R - l, t >= q.at ? q.m / s : 1, vq, .05, .6); if (t >= q.at) hit(q, at, m.clone().negate(), R - l, t >= o.at ? o.m / s : 1, vo, .05, .6); } }
    for (const o of bodies) if (t >= o.at) { const slow = o.v.lengthSq() + o.w.lengthSq() * o.size ** 2 < .05; o.still = slow ? o.still + dt : 0; if (o.still > .12) { o.v.multiplyScalar(.93); o.w.multiplyScalar(.90); } }
    if (i % keep === 0) { const k = i / keep * 7; for (const o of bodies) { o.log.set([o.p.x, o.p.y, o.p.z, o.q.x, o.q.y, o.q.z, o.q.w], k); } }
  }
  const Q = new T.Quaternion(), S = new T.Quaternion();
  for (const o of bodies) o.track = t => { const f = clamp(t / dt / keep, 0, rows - 2), i = Math.floor(f), k = f - i, l = o.log, a = i * 7, b = a + 7; return { p: V(lerp(l[a], l[b], k), lerp(l[a + 1], l[b + 1], k), lerp(l[a + 2], l[b + 2], k)), q: Q.set(l[a + 3], l[a + 4], l[a + 5], l[a + 6]).clone().slerp(S.set(l[b + 3], l[b + 4], l[b + 5], l[b + 6]), k) }; };
  return bodies;
}
