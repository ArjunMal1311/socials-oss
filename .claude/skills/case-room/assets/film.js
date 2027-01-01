// Plays a scene file. film.py has already turned every "when the voice says ..." into seconds, so here is only: what does second t look like?
import * as T from 'three';
import { V, clamp, lerp, ease, along, glide, random, studio, LAMPS } from './lens.js';
import { makeRoom, THINGS as INSIDE } from './rooms.js';
import { THINGS as OUTSIDE, makeGround } from './outside.js';
import { makePerson } from './figure.js';

let film, eye, set, out, ctx, W, H, KINDS, places = {}, now, motes;
const RAD = Math.PI / 180, turnOf = r => new T.Euler((r?.[1] ?? 0) * RAD, (r?.[0] ?? 0) * RAD, (r?.[2] ?? 0) * RAD, 'YXZ'), seen = (o, t) => t >= (o.from ?? -9) && t < (o.until ?? 1e9);

/** A dark room with a few bright windows: only for what shiny things mirror. */
function mirrorRoom(R, warm, cool) {
  const s = new T.Scene(), add = (w, h, c, k, at) => { const m = new T.Mesh(new T.PlaneGeometry(w, h), new T.MeshBasicMaterial({ color: new T.Color(c).multiplyScalar(k), side: T.DoubleSide })); m.position.set(...at); m.lookAt(0, 0, 0); s.add(m); };
  s.add(new T.Mesh(new T.SphereGeometry(20, 24, 16), new T.ShaderMaterial({ side: T.BackSide, vertexShader: 'varying vec3 p;void main(){p=position;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}', fragmentShader: 'varying vec3 p;void main(){float h=p.y/20.;gl_FragColor=vec4(mix(vec3(.012,.013,.016),vec3(.035,.050,.075),smoothstep(-.4,.8,h)),1.);}' })));
  add(6, 1.4, warm, 7, [-8, 6, 6]); add(1.2, 8, cool, 5, [11, 3, 2]); add(9, 1.0, '#dfeaff', 6, [1, 11, -2]); add(1.6, 5, cool, 3.2, [-10, 2, -6]); add(1, 1, '#ffffff', 14, [3, 8, 9]); add(5, .6, cool, 4, [4, 2, -11]);
  const g = new T.PMREMGenerator(R), t = g.fromScene(s, .012).texture; g.dispose(); return t;
}

function makePlace(scene, name, o) {
  const g = new T.Group(); g.visible = false; scene.add(g); const P = { name, o, g, things: new Map(), people: [], ground: null, moving: [] };
  for (const r of o.rooms || []) { const m = makeRoom(g, r); P.moving.push({ g: m.group, o: r }); }
  if (o.ground) { P.ground = makeGround(g, o.ground); }
  for (const x of o.things || []) { const make = KINDS[x.is]; if (!make) throw new Error(`there is no model called "${x.is}"`); const m = make(x, eye); g.add(m.group); m.group.rotation.order = 'YXZ'; const box = new T.Group(); box.rotation.order = 'YXZ'; g.add(box); box.add(m.group); P.things.set(x.name, { ...m, o: x, box }); if (x.size) box.scale.setScalar(x.size); }
  for (const x of o.people || []) P.people.push(makePerson(g, x));
  return P;
}

async function start(data) {
  film = data; W = film.w; H = film.h; const gl = document.getElementById('gl'), o = document.getElementById('out'); gl.width = o.width = W; gl.height = o.height = H; out = o; ctx = o.getContext('2d'); await document.fonts.load('900 80px Inter');
  KINDS = { ...INSIDE, ...OUTSIDE, ...(film.models ? (await import(film.models)).MODELS : {}) };
  eye = studio(gl, W, H); const scene = new T.Scene(), look = film.look; scene.environment = mirrorRoom(eye.R, look.warm, look.cool); eye.env = scene.environment; scene.environmentIntensity = look.shine ?? .8;
  for (const k in film.places) places[k] = makePlace(scene, k, film.places[k]);
  const sky = new T.DirectionalLight('#fff', 1); sky.castShadow = true; sky.shadow.mapSize.set(1536, 1536); scene.add(sky, sky.target);
  const spots = Array.from({ length: LAMPS }, () => { const l = new T.SpotLight('#fff', 1, 0, .5, .5, 2); l.castShadow = true; l.shadow.mapSize.set(1280, 1280); scene.add(l, l.target); return l; }), small = Array.from({ length: 3 }, () => { const l = new T.PointLight('#fff', 0, 0, 2); scene.add(l); return l; });
  const cool = new T.Color(look.sky);
  { const n = 520, r = random(9), m = new T.InstancedMesh(new T.IcosahedronGeometry(1, 0), new T.MeshStandardMaterial({ color: '#c9c4ba', roughness: 1 }), n); m.frustumCulled = false; m.receiveShadow = true; scene.add(m); motes = { m, rows: Array.from({ length: n }, () => [r(), r(), r(), r(), r() * 9]) }; }
  set = { scene, spots, small, sky: { light: sky, tint: d => { const k = .35 + .65 * d[1]; return [cool.r * k * 1.6, cool.g * k * 1.6, cool.b * k * 1.6]; } }, pose,
    within: (at, t) => { let a = -99, b = 1e9; for (const c of film.camera) if (c.cut) { if (c.at <= t + 1e-6) a = c.at; else { b = c.at; break; } } return clamp(at, a + 1e-4, b - 1e-4); }, now: () => now };
  return { misses: misses() };
}

const find = (P, who) => (q, t) => {
  if (Array.isArray(q)) return { p: V(...q), n: V(0, 1, 0), f: V(0, 0, 1) };
  if (typeof q === 'object') { const m = who.root.matrixWorld; return { p: V(...q.own).applyMatrix4(m), n: V(...(q.n || [0, 0, 1])).transformDirection(m), f: V(...(q.f || [0, 1, 0])).transformDirection(m) }; }
  const [a, b] = q.split('.'), man = P.people.find(x => x.spec.name === a); if (man) return { p: man.root.localToWorld(V(0, 1.62, .06)), n: V(0, 1, 0), f: V(0, 0, 1) };
  const x = P.things.get(a); if (!x) throw new Error(`there is no "${a}" in ${P.name}`); if (b && !x.spots?.[b]) throw new Error(`"${a}" has no spot "${b}", only ${Object.keys(x.spots || {}).join(', ')}`); x.box.updateMatrixWorld(true); const s = b ? x.spots[b] : { p: V(), n: V(0, 1, 0), f: V(0, 0, 1) }, m = (s.in || x.group).matrixWorld; return { p: s.p.clone().applyMatrix4(m), n: s.n.clone().transformDirection(m), f: s.f.clone().transformDirection(m) };
};
const shotAt = t => { const rows = film.camera; let a = 0; rows.forEach((c, i) => { if (c.cut && t >= c.at - 1e-6) a = i; }); let b = a + 1; while (b < rows.length && !rows[b].cut) b++; return rows.slice(a, b); };

function pose(t) {
  const P = places[shotAt(t)[0].in]; for (const k in places) places[k].g.visible = places[k] === P; for (const m of P.moving) m.g.visible = seen(m.o, t); const values = x => Object.fromEntries(Object.entries(x.o.set || {}).map(([k, r]) => [k, along(r, t)]));
  const lay = (x, at, r) => { x.box.position.set(...at); x.box.rotation.copy(turnOf(r)); };
  for (const x of P.things.values()) { x.box.visible = seen(x.o, t); if (x.o.held) continue; const q = x.o.path ? along(x.o.path, t) : null; lay(x, q ? q.slice(0, 3) : x.o.at || [0, 0, 0], q ? q.slice(3) : x.o.turn === undefined ? null : Array.isArray(x.o.turn) ? x.o.turn : [x.o.turn]); x.pose?.(t, values(x)); }
  P.g.updateMatrixWorld(true);
  for (const m of P.people) { m.root.visible = seen(m.spec, t); m.pose(t, find(P, m)); }
  for (const x of P.things.values()) { const h = x.o.held; if (!h) continue; const m = P.people.find(q => q.spec.name === h.by), g = m.grips[h.hand || 'R'], p = V().setFromMatrixPosition(g); x.box.position.copy(p); if (h.to) { const a = find(P, m)(typeof h.to === 'string' ? h.to : along(h.to, t), t).p; x.box.up.set(0, 1, 0); x.box.lookAt(a); } else if (h.how === 'grip') x.box.quaternion.setFromRotationMatrix(g); else x.box.rotation.set(0, m.root.rotation.y + (h.turn ?? 90) * RAD, 0); const s = x.spots?.grip; if (s) x.box.position.sub(s.p.clone().multiplyScalar(x.o.size ?? 1).applyQuaternion(x.box.quaternion)); x.pose?.(t, values(x)); }
  P.g.updateMatrixWorld(true);
  const place = (q, name) => q[name] === undefined ? null : find(P, null)(Array.isArray(q[name]) && Array.isArray(q[name][0]) ? along(q[name], t) : q[name], t);
  const lamps = [], glows = []; for (const l of P.o.lamps || []) { const by = seen(l, t) ? along(l.power, t) * (l.flicker ? 1 - l.flicker * Math.max(0, Math.sin(t * 31) * Math.sin(t * 17.3) * Math.sin(t * 7.1)) : 1) : 0; if (by < .001) continue; const s = place(l, 'on') || place(l, 'at'), to = place(l, 'to')?.p || s.p.clone().add(s.n); lamps.push({ p: s.p, to, c: new T.Color(l.color || film.look.warm), by, angle: (l.angle ?? 40) * RAD, soft: l.soft, size: l.size ?? .03, air: l.air ?? 1, near: l.near }); }
  for (const l of P.o.glows || []) { const by = seen(l, t) ? along(l.power, t) : 0; if (by > .001) glows.push({ p: (place(l, 'on') || place(l, 'at')).p, c: new T.Color(l.color || film.look.warm), by, r: l.size ?? .05 }); }
  const v = view(t, t), far = clamp(v.reach * .9, .5, 7), I = new T.Matrix4(); motes.m.visible = (P.o.air ?? 1) > 0; motes.rows.forEach(([a, b, c, d, e], i) => { const w = (q, k, m) => { const s = far * 2, x = q * s + k, o = m - far; return o + ((x - o) % s + s) % s; }, k = (.0006 + .0016 * d * d) * clamp(far * .55, .35, 2.2); I.makeScale(k, k, k).setPosition(w(a, .05 * Math.sin(t * .4 + e) + t * .02, v.look.x), w(b, .05 * Math.sin(t * .5 + e * 2) - t * .015, v.look.y), w(c, .05 * Math.cos(t * .45 + e) + t * .012, v.look.z)); motes.m.setMatrixAt(i, I); }); motes.m.instanceMatrix.needsUpdate = true;
  now = { lamps, glows, sky: along(P.o.sky ?? 1, t), air: along(P.o.air ?? 1, t), ground: P.ground?.u ? P.ground : null };
}

/** Hands that don't reach what they should hold: [[second, who, which hand, how far off in cm]] */
function misses() { const bad = new Map(); for (let t = .05; t < film.seconds; t += .1) { pose(t); const P = places[shotAt(t)[0].in]; for (const m of P.people) if (m.root.visible) for (const h of ['R', 'L']) if (m.gap[h] > .02) { const k = m.spec.name + h, was = bad.get(k); if (!was || was[3] < m.gap[h] * 100) bad.set(k, [t, m.spec.name, h === 'R' ? 'right' : 'left', m.gap[h] * 100]); } } return [...bad.values()]; }

function view(t, frame) {
  const rows = shotAt(frame), [x, y, z, lx, ly, lz, fov, f, lens] = glide(rows.map(c => [c.at, c.v]), t), pos = V(x, y, z), at = V(lx, ly, lz), d = pos.distanceTo(at), k = Math.min(1, d * .5) * (film.hand ?? 1); let roll = 0;
  pos.x += .010 * k * Math.sin(t * 1.1); pos.y += .008 * k * Math.sin(t * 1.35 + 2); at.x += .010 * k * Math.sin(t * .9 + 1); at.y += .007 * k * Math.sin(t * 1.2);
  for (const a of film.shakes) { const u = t - a.at, e = u > 0 ? (a.by ?? 1) * Math.exp(-u * 6) * d * .12 : 0; at.x += e * .05 * Math.sin(u * 53); at.y += e * .07 * Math.sin(u * 61 + 1); roll += e * .006 * Math.sin(u * 47 + 2); }
  const P = film.places[rows[0].in]; return { pos, look: at, fov, roll, focus: f > 0 ? f : d, lens, ex: film.light * (P.light ?? 1), reach: clamp(d * 1.15 + .4, .6, 11), near: Math.min(.05, d * .05) };
}

const words = (text, x, y, size, o = {}) => { ctx.font = `900 ${size}px Inter`; ctx.textAlign = o.align || 'center'; ctx.textBaseline = 'middle'; ctx.lineJoin = 'round'; ctx.letterSpacing = `${-size * .02}px`; ctx.save(); ctx.shadowColor = 'rgba(0,0,0,.6)'; ctx.shadowBlur = size * .22; ctx.shadowOffsetY = size * .05; ctx.strokeStyle = 'rgba(6,8,12,.92)'; ctx.lineWidth = size * .15; ctx.strokeText(text, x, y); ctx.restore(); ctx.fillStyle = o.color || '#fff'; ctx.fillText(text, x, y); };
function overlay(t) {
  const k = W / 1080, P = places[shotAt(t)[0].in];
  for (const a of film.notes) { const on = ease((t - a.at) / .16) * (1 - ease((t - a.until) / .16)); if (on < .01) continue; const p = find(P, null)(a.to, t).p.project(eye.cam), x = (p.x * .5 + .5) * W, y = (.5 - p.y * .5) * H, dx = (a.shift?.[0] ?? 0) * k, dy = (a.shift?.[1] ?? -190) * k, e = ease((t - a.at) / .22); ctx.globalAlpha = on; ctx.strokeStyle = '#ffd9a0'; ctx.lineWidth = 5 * k; ctx.lineCap = 'round'; ctx.shadowColor = 'rgba(0,0,0,.7)'; ctx.shadowBlur = 10 * k; ctx.beginPath(); ctx.moveTo(x, y); ctx.lineTo(x + dx * e, y + dy * e); ctx.stroke(); ctx.beginPath(); ctx.arc(x, y, 10 * k, 0, 7); ctx.fillStyle = '#ffd9a0'; ctx.fill(); ctx.shadowBlur = 0; words(a.text, clamp(x + dx, 230 * k, W - 230 * k), y + dy + (dy < 0 ? -40 : 40) * k, 58 * k, { color: '#ffd9a0' }); ctx.globalAlpha = 1; }
  const c = film.captions.find(q => t >= q[0] && t < q[1]); if (c) { const u = clamp((t - c[0]) / .10), s = .82 + .18 * (1 - (1 - u) ** 3); let size = 112 * k; ctx.font = `900 ${size}px Inter`; ctx.letterSpacing = `${-size * .02}px`; const w = ctx.measureText(c[2]).width; if (w > 860 * k) size *= 860 * k / w; ctx.save(); ctx.translate(W / 2, H * along(film.captionAt, t, x => x < 1 ? 0 : 1)); ctx.scale(s, s); words(c[2], 0, 0, size); ctx.restore(); }
}

function draw(t, samples) { eye.shoot(set, t, samples || film.samples, view); ctx.drawImage(eye.R.domElement, 0, 0); overlay(t); }
window.start = start;
window.frame = async (t, samples) => { draw(t, samples); const b = await new Promise(r => out.toBlob(r, 'image/jpeg', .95)), a = new Uint8Array(await b.arrayBuffer()); let s = ''; for (let i = 0; i < a.length; i += 32768) s += String.fromCharCode.apply(null, a.subarray(i, i + 32768)); return btoa(s); };
window.loaded = true;
