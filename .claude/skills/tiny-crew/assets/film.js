// Plays a scene file. film.py has already turned every "when the voice says ..." into seconds, so here is only: what does second t look like?
import * as T from 'three';
import { V, clamp, lerp, ease, along, glide, random, studio } from './lens.js';
import { mirrorRoom } from './stuff.js';
import { makeWorld } from './world.js';
import { makeWorker } from './crew.js';
import { plugKind, heap, intoSeat } from './plugs.js';

const T0 = new T.Quaternion(); let film, eye, set, out, ctx, W, H, S = {};
const span = (a, t, soft = .25) => ease((t - a.at) / soft) * (1 - ease((t - (a.until ?? 1e9)) / soft)), WARM = k => new T.Color(k), acts = k => film.acts.filter(a => a.do === k);

async function start(data) {
  film = data; W = film.w; H = film.h; const gl = document.getElementById('gl'), o = document.getElementById('out'); gl.width = o.width = W; gl.height = o.height = H; out = o; ctx = o.getContext('2d'); await document.fonts.load('900 80px Inter');
  eye = studio(gl, W, H); const scene = new T.Scene(), world = makeWorld(scene, film.world, eye.R), look = world.look; S = { scene, world, kinds: {}, plugs: [], crew: [] };
  scene.environment = mirrorRoom(eye.R, look.key || '#ffb070', look.cool); scene.environmentIntensity = .5; scene.fog = new T.FogExp2(new T.Color(look.far).multiplyScalar(1.1), film.fog ?? .052);

  // every plug of the film, from the acts: into a seat, out of it, onto the pile
  const r = random(17), kinds = film.plugs || {}, lists = Object.fromEntries(Object.keys(kinds).map(k => [k, []])), sits = world.seats.map(() => []), add = q => { q.i = lists[q.kind].length; lists[q.kind].push(q); S.plugs.push(q); return q; };
  const above = s => V(s.p.x + (r() - .5) * 2.6, s.p.y + 3.2 + r() * 2, s.p.z + 2.0 + r() * 2.2), heaps = acts('pile').map(a => { const list = []; let have = 0; for (const [t0, n0, t1, n1] of a.rows.slice(1).map((q, i) => [...a.rows[i], ...q])) for (let i = Math.round(n0); i < Math.round(n1); i++) list.push({ at: lerp(t0, t1, (i - n0 + .5) / Math.max(1, n1 - n0)) }); for (let i = 0; i < a.rows[0][1]; i++) list.unshift({ at: a.rows[0][0] - 2.5 - i * .035 }); have = list.length; list.forEach(b => { const q = Math.sqrt(r()) * (a.wide ?? 1.1), w = r() * 6.283; b.from = [a.place[0] + q * Math.cos(w), (a.high ?? 3.4) + r() * 1.4 + (b.at < a.rows[0][0] - 1 ? r() * 2 : 0), a.place[1] + q * Math.sin(w) * .8]; }); void have; return { a, list }; });
  const seatsOf = a => a.seats === 'all' ? world.seats.map((_, i) => i) : a.seats === 'free' ? world.seats.map((_, i) => i).filter(i => !sits[i].some(q => q.dock < a.at + 1e-6 && (q.gone ?? 1e9) > a.at)) : a.seats;
  for (const a of [...film.acts].sort((p, q) => p.at - q.at)) {
    if (a.do === 'dock') { let ids = seatsOf(a).filter(i => world.seats[i]); if (a.mix !== false && ids.length > 6) ids = ids.map(i => [(i * 7.31 + 3.7) % 5.3, i]).sort((p, q) => p[0] - q[0]).map(p => p[1]); ids.forEach((id, n) => { const long = a.long ?? .9, dock = a.at + n * (a.every ?? .12), h = a.from === 'pile' ? heaps.find(q => q.a.kind === a.kind) : null, q = { kind: a.kind, seat: id, dock, go: dock - long, long, by: a.by, light: a.light ?? kinds[a.kind].light ?? 0, size: kinds[a.kind].size ?? 1 }; if (h) q.heap = h; else q.from = Array.isArray(a.from) ? V(...a.from) : above(world.seats[id]); q.turn = new T.Quaternion().setFromEuler(new T.Euler(r() * 2 - 1, r() * 6, r() * 2 - 1)); sits[id].push(add(q)); }); }
    if (a.do === 'bump') add({ kind: a.kind, seat: a.seat, bump: a, go: a.at, dock: a.until, size: kinds[a.kind].size ?? 1, by: a.by, turn: T0 });
    if (a.do === 'undock') { const ids = a.seats === 'all' ? world.seats.map((_, i) => i) : a.seats; ids.map(i => sits[i]?.filter(q => q.dock <= a.at && q.gone === undefined && (!a.kind || q.kind === a.kind)).at(-1)).filter(Boolean).forEach((q, n) => { q.gone = a.at + n * (a.cut ? 0 : a.every ?? .1); q.cut = a.cut; q.away = V((r() - .5) * 1.2, .5 + .5 * r(), 1.3 + .8 * r()); if (a.away) { q.away = V(...a.away); q.aimed = true; } q.spin = V(r() * 4 - 2, r() * 3 - 1.5, r() * 4 - 2); }); }
  }
  for (const [i, c] of (film.crew || []).entries()) S.crew.push(makeWorker(scene, c, c.is ?? i));
  // plugs taken from the pile leave it from the top
  const slab = (x, z) => world.floor(clamp(x, -6, 6), clamp(z, -.1, 7)), F = new Map(), floor = (x, z) => { const i = Math.round(x * 8), j = Math.round(z * 8), k = i * 999 + j; if (!F.has(k)) F.set(k, slab(i / 8, j / 8)); return F.get(k); }, face = (x, y) => -1.7 + .045 * x * x + .016 * y * y + (y < 1.5 ? 1.5 - Math.sqrt(Math.max(0, 2.25 - (1.5 - y) ** 2)) : 0) + .12;
  const cuts = film.camera.filter(c => c.cut).map(c => c.at), snap = at => cuts.some(c => Math.abs(c - at) < .03); for (const c of film.crew || []) { for (const q of c.acts || []) if (snap(q[0])) q[2] = { blend: .001, ...q[2] }; if (Array.isArray(c.face)) for (const q of c.face) if (snap(q[0])) q[2] = .001; }
  for (const q of S.plugs) if (q.by) q.since = Math.max(-99, ...cuts.filter(c => c <= q.go));
  // a plug that pops out may pass the lens, but not cover it: of some ways to fall it takes the first that stays 1.9 away from the camera, or the best
  const r2 = random(29); for (const q of S.plugs) if (q.gone !== undefined && !q.cut && !q.aimed) { let best = -1; for (let n = 0, way = q.away; n < 16 && best < 1.9; n++, way = V(r2() * 3.2 - 1.6, .3 + .7 * r2(), .7 + 1.3 * r2())) { let d = 9; for (let u = 0; u < 1.8; u += .06) d = Math.min(d, flight({ ...q, away: way }, world.seats[q.seat], u).distanceTo(stand(q.gone + u))); if (d > best) { best = d; q.away = way; } } }
  for (const h of heaps) { const take = S.plugs.filter(q => q.heap === h).sort((p, q) => p.go - q.go); take.forEach(q => { const b = h.list.filter(o => o.leave === undefined && o.at < q.go - 1).at(-1); if (b) { q.body = b; b.leave = q.go; } else q.from = above(world.seats[q.seat]); }); const run = heap(h.list, { floor, wall: face, avoid: t => S.crew.map(c => { const p = c.where(Math.max(0, t)).p; return [p[0], p[2] ?? 0, p[1], .30 * c.size]; }), seconds: film.seconds + .1, rush: h.a.rush, size: h.a.size ?? .8, seed: 7, never: [...(h.a.keep || []), ...film.camera.filter(c => c.v[1] < 1.7 && c.v[2] < 5).map(c => [c.v[0], c.v[2], .42])] }); h.run = run; h.first = lists[h.a.kind].length; h.list.forEach((b, i) => { b.i = h.first + i; b.body = run.bodies[i]; }); lists[h.a.kind].length += h.list.length; }
  for (const k in kinds) S.kinds[k] = plugKind(scene, kinds[k], Math.max(1, lists[k].length)); S.heaps = heaps; S.sits = sits; S.color = { on: WARM(look.light), off: WARM(look.dim) };

  const lamp = (color, power, size) => { const l = new T.DirectionalLight(color, power); l.castShadow = true; l.shadow.mapSize.set(size, size); l.shadow.bias = -.0006; l.shadow.normalBias = .012; Object.assign(l.shadow.camera, { near: .5, far: 44 }); scene.add(l, l.target); return l; };
  const key = lamp(look.key || '#ffd0a0', 1, 2048), dome = lamp('#ffffff', 1, 1536), rim = new T.DirectionalLight(look.cool, 1), low = new T.HemisphereLight(look.cool, look.flesh, .25); rim.position.set(3, 5, -8); scene.add(rim, rim.target, low); const small = Array.from({ length: 6 }, () => { const l = new T.PointLight('#fff', 0, 9, 2); scene.add(l); return l; });
  S.key = key; S.dome = dome; S.rim = rim; S.low = low;
  set = { scene, small, lamps: () => S.lamps, within: (now, t) => { let a = -99, b = 1e9; for (const c of film.camera) if (c.cut) { if (c.at <= t + 1e-6) a = c.at; else { b = c.at; break; } } return clamp(now, a + 1e-4, b - 1e-4); }, key: { light: key, at: film.world.key || [-5, 9, 11], size: 1.6 }, dome: { light: dome, axis: new T.Quaternion().setFromUnitVectors(V(0, 0, 1), V(0, .62, .78)), tint: d => { const k = clamp(d.y * .5 + .5); return [lerp(.95, .55, k), lerp(.62, .78, k), lerp(.72, 1.25, k)]; } }, pose };
  return { seats: world.seats.length, plugs: S.plugs.length, seatAt: world.seats.map(q => q.p.toArray().map(x => +x.toFixed(2))) };
}

function pose(t) {
  const { world, kinds } = S, on = world.seats.map((q, i) => { const list = S.sits[i], last = list.filter(p => t >= p.dock && t < (p.gone ?? 1e9)).at(-1); let by = 1, squeeze = 0, rise = 0; const color = S.color.on.clone();
    if (last) { const u = t - last.dock, k = ease(u / .28); by = lerp(1, last.light, k); if (last.light > .5) by += .9 * Math.exp(-u * 5); else color.lerp(S.color.off, k); const w = Math.exp(-u * 8) * Math.cos(u * 30); squeeze = -.06 * w; rise = -.5 * w; if (last.light <= .5) by = Math.max(by, .10); } else { const g = list.filter(p => t >= (p.gone ?? 1e9)).at(-1); if (g && !g.cut) { const u = t - g.gone; by = lerp(g.light, 1, ease(u / .4)); squeeze = .10 * Math.exp(-u * 7) * Math.cos(u * 26); if (g.light < .5) color.lerp(S.color.off, 1 - ease(u / .3)); } }
    return { by: by * (.93 + .07 * Math.sin(t * 5 + i * 2.1)), color, squeeze, rise }; });
  const mean = on.length ? on.reduce((s, q) => s + Math.min(1, q.by), 0) / on.length : 1, mood = acts('mood')[0], wake = clamp(mood ? along(mood.rows, t) : mean); S.wake = wake; world.set(t, on, wake);
  for (const q of S.plugs) { const k = kinds[q.kind], seat = world.seats[q.seat];
    if (q.bump) { const a = q.bump, on = t >= a.at && t < a.until, every = a.every ?? .55, u = (t - a.at) / every, f = u - Math.floor(u), hit = f < .5 ? 1 - (f / .5) ** 3 : ease((f - .5) / .5), sq = Math.exp(-Math.abs(f - .5) * 16); q.p = on ? seat.p.clone().addScaledVector(seat.n, .86 + .42 * hit).add(V(0, .03 * Math.sin(t * 9), 0)) : null; k.set(q.i, q.p || V(), seat.turn, on ? q.size * (1 + .10 * sq) : 0, q.size * (1 - .16 * sq), .9); continue; } if (t < q.go - (q.by ? 9 : 0) || (q.by && t < q.since) || (q.body && t < q.go)) { k.set(q.i, V(), T0, 0); q.p = null; continue; }
    if (q.gone !== undefined && t >= q.gone) { const u = t - q.gone, p = flight(q, seat, u), turn = seat.turn.clone().premultiply(new T.Quaternion().setFromEuler(new T.Euler(q.spin.x * u, q.spin.y * u, q.spin.z * u))), w = Math.exp(-u * 9) * Math.cos(u * 30); q.p = p; k.set(q.i, p, turn, u > 3 || q.cut ? 0 : q.size * (1 - .15 * w), q.size * (1 + .2 * w), .4); continue; }
    let from = q.from, turn = q.turn; if (q.body) { const b = q.heap.run.at(q.body.body, q.go); if (b) { from = b.p; turn = b.q; } } const carrier = q.by && S.crew.find(c => c.spec.name === q.by);
    if (carrier) { const c = S.last?.get(carrier) || V(); if (t < q.go) { q.p = null; q.held = carrier; continue; } from = c.clone(); }
    const s = intoSeat(from, turn, seat, t - q.go, q.long, q.size), g = q.body ? lerp(q.heap.run.size, 1, ease((t - q.go) / q.long)) : ease((t - q.go) / .12); q.p = s.p; q.sits = s.in; const soon = q.gone && !q.cut ? clamp(1 - (q.gone - t) / .5) : 0; if (soon > 0) { s.p.addScaledVector(seat.n, .07 * soon * Math.abs(Math.sin(t * 34 + q.i))); s.q = s.q.clone().multiply(new T.Quaternion().setFromAxisAngle(V(1, 0, 0), .16 * soon * Math.sin(t * 41 + q.i))); } k.set(q.i, s.p, s.q, q.size * s.w * (q.body ? g : 1), q.size * s.h * (q.body ? g : 1), s.in ? lerp(1, .55, ease((t - q.dock) / .8)) : 1); }
  for (const h of S.heaps) for (const b of h.list) { const k = kinds[h.a.kind], s = t < b.at || t >= (b.leave ?? 1e9) ? null : h.run.at(b.body, t); if (s) { const g = h.run.size; k.set(b.i, s.p.addScaledVector(V(0, -.10 * g, 0).applyQuaternion(s.q), 1), s.q, g, g, .8); } else k.set(b.i, V(), T0, 0); }
  S.last ??= new Map();
  for (const c of S.crew) { c.reach.k = 0; const lit = c.spec.lamp === undefined ? 1 : along(c.spec.lamp, t); c.pose(t, world.floor, lit);
    const job = S.plugs.find(q => q.by === c.spec.name && (q.bump ? t >= q.go && t < q.dock : t < q.dock + .25 && t > Math.max(q.go - 9, q.since ?? -99))); if (job) { const seat = world.seats[job.seat]; let p; if (t < job.go) { p = c.body.localToWorld(V(0, .98, .06)); S.last.set(c, p.clone()); job.p = p; const q = job.turn.clone().slerp(T0, .7); kinds[job.kind].set(job.i, p, q, job.size, job.size, 1); } else p = job.p; if (p) { const side = V(1, 0, 0).applyQuaternion(c.root.quaternion), back = seat.n.clone().multiplyScalar(t < job.go ? 0 : .12), k = t < job.go ? 1 : 1 - ease((t - job.dock) / .25); c.reach.L = p.clone().addScaledVector(side, -.27).add(back).add(V(0, t < job.go ? -.02 : 0, 0)); c.reach.R = p.clone().addScaledVector(side, .27).add(back); c.reach.k = k; c.pose(t, world.floor, lit); } } }
  for (const k in kinds) kinds[k].done();
  const L = []; world.seats.forEach((q, i) => { const a = on[i]; L.push({ p: q.p.clone().addScaledVector(q.n, .22), c: a.color, by: a.by * (a.color.b > a.color.r ? .5 : .62), r: .16 }); }); for (const l of world.lamps) L.push({ ...l, by: l.by * .7 }); for (const c of S.crew) L.push(c.light); S.lamps = L;
  const m = film.brightness ?? {}; S.key.intensity = (m.key ?? 1.8) * lerp(.26, 1, wake); S.dome.intensity = (m.dome ?? .80) * lerp(.80, 1, wake); S.rim.intensity = (m.rim ?? 2.0) * lerp(1.1, 1, wake); S.low.intensity = (m.low ?? .16);
}

/** where a plug is, u seconds after it popped out */
const flight = (q, seat, u) => seat.p.clone().addScaledVector(seat.n, .13 * q.size + .25 * ease(u / .12)).addScaledVector(q.away, u).add(V(0, -2.4 * u * u, 0));
/** where the camera stands at second t */
const stand = t => { const [x, y, z] = glide(shot(Math.max(0, t)).map(c => [c.at, c.v]), Math.max(0, t)); return V(x, y, z); };
/** the shot that runs at second t: camera rows up to the next one with "cut" */
function shot(t) { const rows = film.camera; let a = 0; rows.forEach((c, i) => { if (c.cut && t >= c.at - 1e-6) a = i; }); let b = a + 1; while (b < rows.length && !rows[b].cut) b++; return rows.slice(a, b); }
function view(t, frame) {
  const rows = shot(frame), g = glide(rows.map(c => [c.at, c.v]), t), [x, y, z, lx, ly, lz, fov, f, lens] = g, pos = V(x, y, z), at = V(lx, ly, lz); let roll = 0;
  pos.x += .014 * Math.sin(t * 1.1); pos.y += .012 * Math.sin(t * 1.35 + 2); at.x += .008 * Math.sin(t * .9 + 1);
  for (const a of acts('shake')) { const u = t - a.at, k = u > 0 ? (a.by ?? 1) * Math.exp(-u * (a.fade ?? 5)) : 0; at.x += k * .05 * Math.sin(u * 53); at.y += k * .07 * Math.sin(u * 61 + 1); roll += k * .008 * Math.sin(u * 47 + 2); }
  const d = pos.distanceTo(at), on = rows.filter((c, i) => !i || c.at <= t + 1e-6).at(-1).on, who = on && S.crew.find(c => c.spec.name === on), p = who && who.where(t).p, near = p ? Math.max(.5, pos.distanceTo(V(p[0], (p[2] ?? 0) + .8 * who.size, p[1])) - .28 * who.size) : 0; return { pos, look: at, fov, roll, focus: near || (f > 0 ? f : d), lens, ex: film.light ?? 1, haze: film.haze ?? 1, reach: clamp(d * 1.0 + 1.2, 2.2, 7.5) };
}

const words = (text, x, y, size, o = {}) => { ctx.font = `900 ${size}px Inter`; ctx.textAlign = o.align || 'center'; ctx.textBaseline = 'middle'; ctx.lineJoin = 'round'; ctx.letterSpacing = `${-size * .02}px`; ctx.save(); ctx.shadowColor = 'rgba(0,0,0,.55)'; ctx.shadowBlur = size * .22; ctx.shadowOffsetY = size * .05; ctx.strokeStyle = 'rgba(8,6,14,.92)'; ctx.lineWidth = size * .15; ctx.strokeText(text, x, y); ctx.restore(); ctx.fillStyle = o.color || '#fff'; ctx.fillText(text, x, y); };
function overlay(t) {
  const k = W / 1080;
  for (const a of acts('label')) { const on = span(a, t, .16); if (on < .01) continue; let to = Array.isArray(a.to) ? V(...a.to) : a.to?.seat !== undefined ? S.world.seats[a.to.seat].p.clone().addScaledVector(S.world.seats[a.to.seat].n, .3) : S.crew.find(c => c.spec.name === a.to?.crew)?.body.localToWorld(V(0, .9, 0)); if (a.to?.plug) { const q = S.plugs.filter(p => p.kind === a.to.plug && p.p && (a.to.of === undefined || p.seat === a.to.of)).at(-1); to = q?.p; } if (!to) continue; const p = to.clone().project(eye.cam), x = (p.x * .5 + .5) * W, y = (.5 - p.y * .5) * H, dx = (a.shift?.[0] ?? 0) * k, dy = (a.shift?.[1] ?? -190) * k, e = ease((t - a.at) / .22); ctx.globalAlpha = on; ctx.strokeStyle = a.color || '#fff'; ctx.lineWidth = 6 * k; ctx.lineCap = 'round'; ctx.shadowColor = 'rgba(0,0,0,.6)'; ctx.shadowBlur = 10 * k; ctx.beginPath(); ctx.moveTo(x, y); ctx.lineTo(x + dx * e, y + dy * e); ctx.stroke(); ctx.beginPath(); ctx.arc(x, y, 11 * k, 0, 7); ctx.fillStyle = a.color || '#fff'; ctx.fill(); ctx.shadowBlur = 0; words(a.text, clamp(x + dx, 250 * k, W - 250 * k), y + dy + (dy < 0 ? -42 : 42) * k, 66 * k, { color: a.color }); ctx.globalAlpha = 1; }
  const c = film.captions.find(q => t >= q[0] && t < q[1]); if (c) { const u = clamp((t - c[0]) / .10), s = .82 + .18 * (1 - (1 - u) ** 3); let size = 118 * k; ctx.font = `900 ${size}px Inter`; ctx.letterSpacing = `${-size * .02}px`; const w = ctx.measureText(c[2]).width; if (w > 860 * k) size *= 860 * k / w; ctx.save(); ctx.translate(W / 2, H * along(film.captionAt ?? .68, t)); ctx.scale(s, s); words(c[2], 0, 0, size); ctx.restore(); }
}

function draw(t, samples) { eye.shoot(set, t, samples || film.samples, view); ctx.drawImage(eye.R.domElement, 0, 0); overlay(t); }
window.start = start;
window.frame = async (t, samples) => { draw(t, samples); const b = await new Promise(r => out.toBlob(r, 'image/jpeg', .95)), a = new Uint8Array(await b.arrayBuffer()); let s = ''; for (let i = 0; i < a.length; i += 32768) s += String.fromCharCode.apply(null, a.subarray(i, i + 32768)); return btoa(s); };
window.loaded = true;
