// Plays a scene file. film.py has turned every "when the voice says ..." into seconds, so here is only: what does second t look like?
import * as T from 'three';
import { V, clamp, lerp, ease, out as fast, along, glide, random, studio } from './lens.js';
import { mirrorRoom, put, mat, used } from './stuff.js';
import { makePerson, round } from './people.js';
import { acting } from './moves.js';
import { PLACES } from './places.js';
import { makeSword, makeBeast, makeCat, burstOf, slash, hot, drift, noShade } from './things.js';

let film, eye, ctx, out, W, H, scene; const people = {}, swords = {}, places = {}, fx = {}, envs = {}, RAD = Math.PI / 180;
const lapse = [], place = k => places[k] ??= (() => { const g = new T.Group(); scene.add(g); return Object.assign(PLACES[k](g), { g }); })();

async function start(data) {
  film = data; W = film.w; H = film.h; const gl = document.getElementById('gl'), o = document.getElementById('out'); gl.width = o.width = W; gl.height = o.height = H; out = o; ctx = o.getContext('2d'); await document.fonts.load('900 80px Nunito'); scene = new T.Scene(); eye = studio(gl, W, H, scene); scene.fog = new T.FogExp2('#000', .01);
  for (const [k, c] of Object.entries(film.people)) { people[k] = makePerson(c, !!c.far); scene.add(people[k].root); people[k].root.visible = false; }
  for (const [k, c] of Object.entries(film.swords)) { swords[k] = makeSword(c); }
  if (film.shots.some(s => s.beast)) { fx.beast = makeBeast(film.beast || {}); scene.add(fx.beast.root); } if (film.shots.some(s => s.pet)) { fx.pet = makeCat(film.pet || {}); scene.add(fx.pet.root); }
  fx.steel = burstOf(scene, 46, new T.MeshPhysicalMaterial({ color: '#dfe8f5', roughness: .12, metalness: .9, envMapIntensity: 1.6, side: T.DoubleSide }), { size: .16, speed: 4.2, up: 2.6, thin: .12, seed: 4 }); fx.sparks = burstOf(scene, 60, hot('#ffd98a', 6), { size: .05, speed: 8, up: 2.5, thin: 1, seed: 8 });
  fx.grass = burstOf(scene, 130, mat('#6fdc3a', .6, { side: T.DoubleSide, emissive: new T.Color('#3f9a1f'), emissiveIntensity: .25 }), { size: .15, speed: 5.4, up: 4.2, fall: 7, thin: .08, seed: 6 }); fx.light = burstOf(scene, 150, hot(film.beast?.core || '#ff7a2f', 6), { size: .22, speed: 15, up: 4, fall: 5, thin: 1, seed: 9, spread: V(1, 1, .8) }); fx.slash = slash(scene, film.glow || '#b06bff');
  fx.ring = noShade(new T.Mesh(new T.RingGeometry(.86, 1, 80).rotateX(-Math.PI / 2), new T.MeshBasicMaterial({ color: new T.Color(film.glow || '#b06bff').multiplyScalar(5), transparent: true, blending: T.AdditiveBlending, depthWrite: false, side: T.DoubleSide, fog: false }))); scene.add(fx.ring);
}
const shotAt = t => { let i = 0; while (i < film.shots.length - 1 && t >= film.shots[i + 1].at) i++; return film.shots[i]; };
const at = (rows, t) => typeof rows?.[0] === 'number' ? rows : along(rows, t, x => x);

function stage(s) {   // who and what is there in this shot
  if (stage.now === s) return; stage.now = s; const p = place(s.place); for (const [k, q] of Object.entries(places)) q.g.visible = k === s.place; for (const q of Object.values(people)) q.root.visible = false; for (const q of Object.values(swords)) { q.root.removeFromParent(); q.root.visible = true; q.root.position.set(0, 0, 0); q.root.rotation.set(0, 0, 0); }
  for (const c of s.cast) { const q = people[c.who]; q.root.visible = true; for (const [side, name] of Object.entries(c.hold || {})) q.limbs['arm' + side].hold.add(swords[name].root); }
  for (const d of s.lay || []) { const w = swords[d.sword]; scene.add(w.root); w.root.position.set(...d.p); w.root.rotation.set(...(d.turn || [0, 0, 0]).map(x => x * RAD)); }
  const e = p.env; scene.environment = envs[s.place] ??= mirrorRoom(eye.R, e[0], e[1]); scene.environmentIntensity = e[2]; scene.fog.color.set(p.fog[0]); scene.fog.density = p.fog[1]; if (fx.beast) fx.beast.root.visible = !!s.beast; if (fx.pet) fx.pet.root.visible = !!s.pet;
}
function moment(now, t0) {
  const s = shotAt(t0), end = s.end, t = clamp(now, s.at, end - .001); stage(s); const p = place(s.place), set = {}; for (const [k, v] of Object.entries(s.set || {})) set[k] = Array.isArray(v) ? along(v, t) : v; p.tick(t, set);
  for (const c of s.cast) { const q = people[c.who], xy = at(c.at, t), yaw = Array.isArray(c.face) ? along(c.face, t) : c.face || 0, far = q.spec.far; if (!far) { const b = Math.max(s.at, t - .07); q.pose(acting(c.do, b), at(c.at, b), yaw, b, null); const was = q.headAt(); q.pose({ ...acting(c.do, t), ...(c.pose || {}) }, xy, yaw, t, t0); q.swayBy(was, c.wind || 0, t); } else { q.pose({ ...acting(c.do, t), ...(c.pose || {}) }, xy, yaw, t, t0); } for (const name of Object.values(c.hold || {})) { swords[name].tick(t, set.power ?? 1); } }
  for (const d of s.lay || []) { const w = swords[d.sword]; w.tick(t, set.power ?? 1); if (d.rise) { const k = along(d.rise, t); w.root.position.y = d.p[1] + k; w.root.rotation.y = (d.turn?.[1] || 0) * RAD + (t - s.at) * (d.spin || 0); } } for (const [k, w] of Object.entries(swords)) { if (w.root.userData.sign) w.root.userData.sign(set.sign ?? 0); if (w.root.userData.broken) w.root.userData.broken(s.broken === true || t >= (s.broken ?? 1e9)); }
  if (s.beast) { const b = s.beast; fx.beast.pose(at(b.at, t), b.face || 0, t, { walk: (b.walk ?? 4) * t, roar: b.roar ? along(b.roar, t) : 0, burst: b.burst !== undefined ? t - b.burst : -1, size: b.size || 1, lean: b.lean || 0 }); } if (s.pet) { const b = s.pet; fx.pet.pose(at(b.at, t), Array.isArray(b.face) ? along(b.face, t) : b.face || 0, t, { sit: b.sit || 0, wow: b.wow ? along(b.wow, t) : 0, look: b.look || [0, 0], up: b.hop !== undefined && t > b.hop ? 3 * Math.max(0, Math.sin((t - b.hop) * 7)) * (t - b.hop < .45) : 0 }); }
  const lit = k => (s.fx || []).filter(f => f.do === k), since = k => { const f = lit(k)[0]; return f ? [t - f.at, V(...(f.p || [0, 0, 0])), f] : [-1, V(), {}]; }; for (const k of ['steel', 'sparks', 'light']) { const [u, q] = since(k); fx[k](u, q); } { const f = lit('grass')[0]; if (f) { const T0 = 1.21, n = (t - f.at) / T0; fx.grass(n < 0 ? -1 : (n % 1) * T0, V(...f.p)); } else fx.grass(-1); }
  { const [u, q, f] = since('slash'); fx.slash.pose(u); if (u >= 0) { fx.slash.mesh.position.copy(q); fx.slash.mesh.rotation.set(...(f.turn || [0, 0, 0]).map(x => x * RAD)); fx.slash.mesh.scale.setScalar(f.size || 1); } } { const [u, q, f] = since('ring'); fx.ring.visible = u >= 0 && u < .7; fx.ring.position.copy(q); fx.ring.scale.setScalar(.2 + (f.size || 7) * fast(u / .6)); fx.ring.material.opacity = 1 - ease(u / .65); }
  // the camera: [second, from, to, fov, roll] rows, a hand that is never quite still, and jolts
  const v = glide(s.cam, t), shake = (s.fx || []).filter(f => f.do === 'shake' && t >= f.at).reduce((k, f) => k + (f.by || .1) * Math.exp(-(t - f.at) * (f.fade || 5)), 0), j = q => Math.sin(t * 41 + q) * .6 + Math.sin(t * 67 + q * 3) * .4, h = (q, w) => (Math.sin(t * 1.3 * w + q) + .5 * Math.sin(t * 2.9 * w + q * 2)) * .012, pos = V(v[0] + h(1, 1) + shake * j(1), v[1] + h(2, 1) + shake * j(2), v[2]), look = V(v[3] + h(3, .8) + shake * j(3) * .6, v[4] + h(4, .8), v[5]);
  const flash = lit('flash').reduce((k, f) => k + (t >= f.at ? (f.by ?? .9) * Math.exp(-(t - f.at) * (f.fade || 9)) : 0), 0), light = { ...p.light, ...(s.light || {}) }; let F = s.sharp ? pos.distanceTo(people[s.sharp] ? people[s.sharp].headAt() : V(...s.sharp)) : pos.distanceTo(look); if (light.pulse) light.points = light.points.map(q => ({ ...q, by: q.by * (.8 + .2 * Math.sin(t * 22)) }));
  if (s.lamp) { const f = s.lamp, k = Array.isArray(f.by) ? along(f.by, t) : f.by; if (f.angle) light.spot = { size: .2, soft: .8, ...f, by: k * (1 + .06 * Math.sin(t * 9)) }; else light.points = [{ ...f, by: k * (.9 + .1 * Math.sin(t * 23)) }, ...(light.points || [])].slice(0, 3); } if (s.more) light.points = [...(light.points || []), ...s.more.map(q => ({ ...q, by: Array.isArray(q.by) ? along(q.by, t) : q.by }))].slice(-3);
  return { pos, look, fov: v[6], roll: v[7] * RAD, focus: F, lens: s.lens ?? .032, reach: s.reach || 8, ex: (s.ex ?? 1) * (p.ex || 1), haze: s.haze ?? 1, flash: Math.min(.95, flash), low: p.low, light };
}

function words(t) {
  let c = null; for (const x of film.captions) if (t >= x[0] && t < x[1]) c = x; if (!c) return; const u = t - c[0], text = c[2].toUpperCase(), y = H * (film.captionAt ?? .215); let size = W * .148; ctx.font = `900 ${size}px Nunito`; const w = ctx.measureText(text).width, most = W * .84; if (w > most) size *= most / w; const k = u < .13 ? lerp(.72, 1.06, fast(u / .10)) - (u > .10 ? .06 * (u - .10) / .03 : 0) : 1;
  ctx.save(); ctx.translate(W / 2, y); ctx.scale(k, k); ctx.font = `900 ${size}px Nunito`; ctx.textAlign = 'center'; ctx.textBaseline = 'middle'; ctx.lineJoin = 'round'; ctx.shadowColor = 'rgba(0,0,0,.45)'; ctx.shadowBlur = size * .12; ctx.shadowOffsetY = size * .05; ctx.strokeStyle = '#08060a'; ctx.lineWidth = size * .30; ctx.strokeText(text, 0, 0); ctx.shadowColor = 'transparent'; ctx.fillStyle = ctx.strokeStyle = c[3] || '#ffffff'; ctx.lineWidth = size * .045; ctx.strokeText(text, 0, 0); ctx.fillText(text, 0, 0); ctx.restore();
}
function frame(t, samples = film.samples) { eye.shoot(t, samples, moment, 1 / 60, 8); ctx.drawImage(eye.R.domElement, 0, 0); words(t); return out.toDataURL('image/jpeg', .95).split(',')[1]; }
Object.assign(window, { start, frame, loaded: true });
