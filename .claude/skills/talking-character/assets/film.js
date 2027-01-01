// Plays a scene file. film.py has already turned every "when the voice says ..." into seconds and the voice into mouths, so here is only: what does second t look like?
import * as T from 'three';
import { V, clamp, lerp, ease, along, glide, random, studio } from './lens.js';
import { head, REST } from './head.js';
import { person } from './people.js';
import { LIGHT, clay } from './clay.js';
import { put, sculpt, egg, noise3 } from './stuff.js';
import { place, mirrorRoom } from './places.js';

let film, eye, set, out, ctx, W, H, S; const KEYS = ['jaw', 'gap', 'wide', 'round', 'press', 'tuck', 'tongue', 'teeth'], HOLD = 1 / 15, wave = (t, s) => Math.sin(t * 1.31 + s) * .55 + Math.sin(t * .47 + s * 2.3) * .45;

async function start(data) {
  film = data; W = film.w; H = film.h; const gl = document.getElementById('gl'), o = document.getElementById('out'); gl.width = o.width = W; gl.height = o.height = H; out = o; ctx = o.getContext('2d'); await document.fonts.load('900 80px Inter');
  eye = studio(gl, W, H); const scene = new T.Scene(); S = { scene, who: {}, places: {}, H: new T.Group() }; scene.environment = mirrorRoom(eye.R); scene.environmentIntensity = .42;
  S.neck = new T.Group(); S.neck.position.set(0, -1.05, -.2); S.H.position.set(0, 1.05, .2); S.neck.add(S.H); scene.add(S.neck); S.head = head(); S.H.add(S.head.root); S.bodies = new T.Group(); scene.add(S.bodies);
  for (const k in film.who) { const w = film.who[k], p = S.who[k] = person(k, w, film); S.H.add(p.on); S.bodies.add(p.body); const n = w.place; if (!S.places[n]) { S.places[n] = place(n, film.places?.[n]); scene.add(S.places[n].group); } }
  S.lump = put(S.neck, sculpt((x, y, z) => egg(x, y, z, [0, .05, .1], [1.0, .55, .9]) - .06 * noise3(x * 3, y * 3, z * 3), [-1.2, -.7, -1], [1.2, .8, 1.2], .06), clay('#fff', { print: 1.5 })); S.tint = Object.fromEntries(Object.keys(film.who).map(k => [k, new T.Color(S.who[k].spec.color)]));
  const lamp = (size) => { const l = new T.DirectionalLight('#fff', 1); l.castShadow = true; l.shadow.mapSize.set(size, size); l.shadow.bias = -.0007; l.shadow.normalBias = .020; Object.assign(l.shadow.camera, { near: .5, far: 44 }); scene.add(l, l.target); return l; };
  const key = lamp(2048), dome = lamp(2048), small = Array.from({ length: 5 }, () => { const l = new T.PointLight('#fff', 0, 14, 2); scene.add(l); return l; }); S.key = key;
  set = { scene, small, lamps: () => S.lamps, within: (now, t) => { S.frame = t; return now; }, key: { light: key, at: [-5, 5, 9], size: 1.4 }, rim: { at: [6, 5, -8], size: 1.5, color: '#8fb4ff', by: 1 }, dome: { light: dome, by: 1, axis: new T.Quaternion().setFromUnitVectors(V(0, 0, 1), V(0, .55, .84).normalize()), tint: () => [1, 1, 1] }, pose };
  return Object.keys(S.who);
}

/** Who is there at second t: { a, b, k }: k is how far a has been pressed into b */
function there(t) { const n = film.turns; let i = 0; while (i < n.length - 1 && t >= n[i + 1][0]) i++; const next = n[i + 1]; if (next && t > n[i][1]) return { a: n[i][2], b: next[2], k: (t - n[i][1]) / (next[0] - n[i][1]) }; return { a: n[i][2], b: null, k: 0 }; }
function mouthAt(t) { if (S.force) return { ...REST, ...S.force }; const m = film.mouth, x = clamp(t * film.rate, 0, m.length - 1.001), i = x | 0, f = x - i, o = {}; KEYS.forEach((k, n) => { o[k] = lerp(m[i][n], m[i + 1][n], f); }); o.smile = along(film.smile || [[0, 0]], t); return o; }
const shot = () => film.camera;

function pose(t) {
  const tp = (Math.floor(S.frame / HOLD + 1e-4) + .5) * HOLD, now = there(t), m = mouthAt(t), A = S.who[now.a], B = now.b && S.who[now.b]; LIGHT.pose.value = Math.floor(S.frame / HOLD + 1e-4) % 97;
  const kp = B ? clamp(there(tp).b ? there(tp).k : tp < t ? 0 : 1) : 0, s = state(tp, now), lump = B ? Math.sin(Math.PI * clamp(kp)) ** .65 : 0, P = S.places, q = B ? ease((now.k - .12) / .76) : 0;
  s.yaw += lump * .5 * Math.sin(kp * 9); s.pitch += lump * .10 * Math.sin(kp * 14); s.roll += lump * .08 * Math.sin(kp * 11 + 1);
  const sway = lerp(P[A.spec.place].sway || 0, B ? P[B.spec.place].sway || 0 : 0, q) * Math.sin(t * .95); S.sway = sway;
  S.neck.rotation.set(s.pitch, s.yaw, s.roll, 'YXZ'); S.neck.position.y = -1.05 + .012 * s.breath - .16 * lump; S.bodies.rotation.y = s.yaw * .22; S.neck.position.x = s.x; S.bodies.position.set(s.x, .015 * s.breath, 0); S.bodies.scale.set(1 + .006 * s.breath, 1, 1 + .012 * s.breath);
  const mix_ = B ? ease((kp - .28) / .44) : 0; LIGHT.fuzz.value = lerp(A.face.look.fur || 0, B ? B.face.look.fur || 0 : 0, mix_); S.head.set(A.face, m, B ? B.face : null, mix_, B ? thumbs(kp, lump) : pulled(A, tp));
  for (const k in S.who) { const w = S.who[k], a = w === A, b = w === B, on = a ? (B ? 1 - ease(kp / .34) : 1) : b ? ease((kp - .60) / .36) : 0; w.on.visible = on > .02; w.on.scale.setScalar(lerp(.52, 1, on) * (b ? 1 + .07 * Math.sin(Math.PI * clamp((kp - .6) / .4)) : 1)); w.on.position.y = -.10 * (1 - on); const bo = a ? (B && kp > .5 ? 0 : 1) : b && kp > .5 ? 1 : 0; w.body.visible = bo > 0; const sq = B ? 1 - .34 * Math.sin(Math.PI * clamp(kp)) ** 2 : 1; w.body.scale.set(1 + (1 - sq) * .35, sq, 1 + (1 - sq) * .4); w.body.position.y = -1.9 * (1 - sq);
    if (a || b) { w.arms.pose(handsOf(k, a, tp), tp, s.beat); features(w, { ...s, open: (b ? 1 : s.open) * (w.spec.open ?? 1) }, m); } }
  S.lump.visible = lump > .12; if (B) { S.lump.scale.setScalar(clamp((lump - .1) * 1.5)); S.lump.rotation.y = kp * 5; S.lump.material.color.copy(S.tint[now.a]).lerp(S.tint[now.b], mix_); }
  for (const k in P) { const a = k === A.spec.place, b = B && k === B.spec.place, same = a && b; P[k].group.visible = !!(a || b); P[k].group.position.x = same ? 0 : a ? -8.5 * q : b ? 8.5 * (1 - q) : 0; if (a || b) P[k].set?.(t, tp); }
  light(P[A.spec.place], B ? P[B.spec.place] : null, q);
}
/** somebody pulls at a nose, a cheek, an ear: how far it is out at second t. It stretches, slips out of the fingers and wobbles */
const far = (x, t) => { const u = (t - x.at) / (x.until - x.at), v = t - x.until; return u < 0 ? 0 : v < 0 ? .12 + .88 * ease(u * 1.15) : Math.exp(-7 * v) * Math.cos(v * 24); }, WHERE = { nose: [0, -.13, 1.02], cheek: [-.52, -.28, .72] };
const pulls = t => (film.acts || []).filter(x => x.do === 'pull' && t > x.at && t < x.until + .8);
function pulled(A, t) { const L = pulls(t).filter(x => !x.who || S.who[x.who] === A).map(x => ({ p: WHERE[x.what || 'nose'], by: (x.by || [-.34, -.05, .26]).map(v => v * far(x, t)), r: x.what === 'cheek' ? .075 : .036 })); if (!L.length) return null; const f = (x, y, z) => { for (const { p, by, r } of L) { const k = Math.exp(-((x - p[0]) ** 2 + (y - p[1]) ** 2 + (z - p[2]) ** 2 * .6) / r); x += by[0] * k; y += by[1] * k; z += by[2] * k; } return [x, y, z]; }; f.keep = true; return f; }
const handsOf = (k, a, t) => (film.acts || []).filter(x => (x.do === 'hand' || x.do === 'pull') && (x.who === undefined ? a : x.who === k)).map(x => x.do === 'hand' ? x : { ...x, at: x.at - .30, side: x.side || 'right', hold: 'nose', grab: WHERE[x.what || 'nose'].map((v, i) => v + (x.by || [-.34, -.05, .26])[i] * clamp(far(x, Math.min(t, x.until - .01))) ) });
/** What two thumbs do to a head that becomes another: it is pressed into a lump, twisted, dented, and pulled up again */
function thumbs(k, L) { const dents = [0, 1, 2].map(i => { const a = i * 2.1 + Math.floor(k * 11) * 1.7; return [Math.sin(a) * .85, .55 * Math.sin(a * 1.9 + i), .35 + .75 * Math.abs(Math.cos(a))]; }), ball_ = ease(L * 1.15) * .86, turn = L * 1.5 * Math.sin(k * 7); return (x, y, z) => { const r = Math.hypot(x, y * .95, z) || 1, R = 1.02 + .05 * Math.sin(x * 5 + y * 3 + k * 20), f = lerp(1, R / r, y > -1.15 ? ball_ : ball_ * .2); let X = x * f, Y = y * f, Z = z * f; for (const d of dents) { const q = (X - d[0]) ** 2 + (Y - d[1]) ** 2 + (Z - d[2]) ** 2, w = L * .30 * Math.exp(-q / .085); X -= w * X; Y -= w * Y; Z -= w * Z; } const a = turn * (Y + .6) * .8, c = Math.cos(a), s = Math.sin(a); return [(X * c + Z * s) * (1 + .10 * L), Y * (1 - .16 * L), (Z * c - X * s) * (1 + .10 * L)]; }; }
function features(p, s, m) {
  p.eyes.forEach((e, i) => e.set(s.wink === i ? s.shut : s.open, s.gaze, s.squint + .35 * Math.max(0, m.wide)));
  p.brows.forEach(g => { const q = g.userData; g.position.set(q.mid[0], q.mid[1] + .075 * s.brow + .010 * m.jaw, q.mid[2] - .012 * s.brow); g.rotation.z = q.s * (.22 * s.frown - .12 * s.worry); g.position.x = q.mid[0] - q.s * .025 * Math.max(0, s.frown); });
  p.jawed.position.set(0, -.20 * m.jaw, -.055 * m.jaw); p.lipped.position.set(0, .03 * m.teeth - .012 * m.press, .06 * m.round);
}
/** The body and the eyes: everything that is held for two pictures */
function state(t, now) {
  const s = { pitch: .02 * wave(t, 1), yaw: .05 * wave(t * .8, 3), roll: .025 * wave(t * .7, 5), open: 1, gaze: [0, 0], squint: 0, brow: 0, frown: 0, worry: 0, breath: Math.sin(t * 2.1), beat: 0, x: 0 };
  for (const [b, k] of film.beats || []) { const u = t - b; if (u > -.2 && u < .5) { const q = Math.exp(-(((u - .03) / .10) ** 2)); s.pitch += .055 * k * q; s.brow += .35 * k * q; s.beat = Math.max(s.beat, k * q); } }
  for (const x of film.acts || []) if (x.who === undefined || x.who === now.a) ACTS[x.do]?.(s, x, t); for (const b of film.blinks || []) { const u = t - b; if (u >= -.01 && u < .22) s.open = Math.min(s.open, u < .055 ? .35 : u < .125 ? 0 : .6); }
  const g = s.gaze; g[0] -= s.yaw * .85; g[1] += s.pitch * .75; g[0] = clamp(g[0], -.5, .5); g[1] = clamp(g[1], -.42, .42); return s;
}
const hump = (x, t, a = .16, b = .2) => ease((t - x.at) / a) * (1 - ease((t - (x.until ?? 1e9)) / b)), ACTS = {
  look(s, x, t) { const k = hump(x, t, .09, .09); s.gaze[0] += (x.to?.[0] ?? 0) * k; s.gaze[1] += (x.to?.[1] ?? 0) * k; const h = hump({ at: x.at + .05, until: x.until }, t, .22, .25) * (x.head ?? .5); s.yaw += (x.to?.[0] ?? 0) * h; s.pitch -= (x.to?.[1] ?? 0) * h; },
  turn(s, x, t) { const k = hump(x, t, .25, .3); s.yaw += (x.yaw ?? 0) * k; s.pitch += (x.pitch ?? 0) * k; s.roll += (x.roll ?? 0) * k; s.x += (x.x ?? 0) * k; },
  face(s, x, t) { const k = hump(x, t, .12, .2); for (const q of ['brow', 'frown', 'worry', 'squint']) s[q] += (x[q] ?? 0) * k; s.open += (x.open ?? 0) * k; },
  hand() {}, pull(s, x, t) { const k = far(x, t) * (t < x.until ? 1 : .6); s.yaw -= .16 * k; s.pitch += .04 * k; s.squint += .5 * clamp(k); s.brow += .5 * clamp(k); s.gaze[0] -= .20 * clamp(k); s.gaze[1] -= .22 * clamp(k); }, wink(s, x, t) { const u = t - x.at; if (u > 0 && u < .42) { s.wink = x.side === 'left' ? 1 : 0; s.shut = u < .07 ? .5 : u < .30 ? 0 : .6; s.squint += .4; } }, shake(s, x, t) { const u = t - x.at; if (u > 0 && u < .9) s.yaw += .13 * (x.by ?? 1) * Math.sin(u * 13) * Math.sin(Math.PI * u / .9); },
};
function light(P, Q, k) {
  const a = P.light, b = Q ? Q.light : a, n = (x, y) => lerp(x, y, k), v = (x, y) => x.map((q, i) => lerp(q, y[i], k)), c = (x, y) => new T.Color(x).lerp(new T.Color(y), k); if (!Q) k = 0;
  set.key.at = v(a.key.at, b.key.at); set.key.size = n(a.key.size, b.key.size); S.key.color.copy(c(a.key.color, b.key.color)); S.key.intensity = n(a.key.by, b.key.by); Object.assign(set.rim, { at: v(a.rim.at, b.rim.at), size: n(a.rim.size, b.rim.size), color: c(a.rim.color, b.rim.color), by: n(a.rim.by, b.rim.by) });
  set.dome.by = n(a.dome.by, b.dome.by); const lo = v(a.dome.low, b.dome.low), hi = v(a.dome.high, b.dome.high); set.dome.tint = d => lo.map((x, i) => lerp(x, hi[i], clamp(d.y * .5 + .5))); S.ex = n(a.ex, b.ex);
  const with_ = (p, w) => p.lamps.map(l => ({ ...l, p: l.p.clone().add(V(p.group.position.x, 0, 0)), by: l.by * w })); S.lamps = Q && Q !== P ? [...with_(P, 1 - k), ...with_(Q, k)] : P.lamps; S.scene.background = c(P.back, (Q || P).back);
}

function view(t) { const rows = shot(t), g = glide(rows.map(c => [c.at, c.v]), t), [x, y, z, lx, ly, lz, fov, f, lens] = g, pos = V(x, y, z), at = V(lx, ly, lz); pos.x += .02 * Math.sin(t * .9); pos.y += .015 * Math.sin(t * 1.2 + 2); const d = pos.distanceTo(at); return { pos, look: at, fov, roll: S.sway || 0, focus: f > 0 ? f : d - .75, lens, ex: S.ex ?? 1, haze: .8, reach: 3.3 }; }

const words = (text, x, y, size) => { ctx.font = `900 ${size}px Inter`; ctx.textAlign = 'center'; ctx.textBaseline = 'middle'; ctx.lineJoin = 'round'; ctx.letterSpacing = `${-size * .02}px`; ctx.save(); ctx.shadowColor = 'rgba(0,0,0,.55)'; ctx.shadowBlur = size * .22; ctx.shadowOffsetY = size * .05; ctx.strokeStyle = 'rgba(8,6,14,.92)'; ctx.lineWidth = size * .15; ctx.strokeText(text, x, y); ctx.restore(); ctx.fillStyle = '#fff'; ctx.fillText(text, x, y); };
function overlay(t) { const k = W / 1080, c = !film.quiet && film.captions.find(q => t >= q[0] && t < q[1]); if (!c) return; const u = clamp((t - c[0]) / .10), s = .82 + .18 * (1 - (1 - u) ** 3); let size = 112 * k; ctx.font = `900 ${size}px Inter`; ctx.letterSpacing = `${-size * .02}px`; const w = ctx.measureText(c[2]).width; if (w > 860 * k) size *= 860 * k / w; ctx.save(); ctx.translate(W / 2, H * along(film.captionAt ?? .745, t)); ctx.scale(s, s); words(c[2], 0, 0, size); ctx.restore(); }

window.start = start; window.force = m => { S.force = m; };
window.frame = async (t, samples) => { eye.shoot(set, t, samples || film.samples, view, 1 / 60, there(t).b ? 6 : 4); ctx.drawImage(eye.R.domElement, 0, 0); overlay(t); const b = await new Promise(r => out.toBlob(r, 'image/jpeg', .95)), a = new Uint8Array(await b.arrayBuffer()); let s = ''; for (let i = 0; i < a.length; i += 32768) s += String.fromCharCode.apply(null, a.subarray(i, i + 32768)); return btoa(s); };
window.loaded = true;
