// Plays a scene file. film.py has already turned every "when the voice says ..." into seconds, so here is only: what does second t look like?
import * as T from 'three';
import { V, clamp, lerp, ease, along, glide, studio } from './lens.js';
import { LOOKS, toSun, setAir, sky, mirrorSky, flat } from './place.js';
import { person } from './person.js';
import { measure } from './stuff.js';

const KINDS = ['models/alive.js', 'models/built.js'], AXES = { wide: 0, high: 1, long: 2 }, rad = Math.PI / 180;
let film, eye, set, out, ctx, W, H, S = {};

async function start(data) {
  film = data; W = film.w; H = film.h; const gl = document.getElementById('gl'), o = document.getElementById('out'); gl.width = o.width = W; gl.height = o.height = H; out = o; ctx = o.getContext('2d'); await document.fonts.load('900 80px Inter');
  const look = { ...LOOKS[film.place?.look || 'evening'], ...(film.place?.colors || {}) }; if (film.place?.sun) look.sun = film.place.sun; const at = toSun(look.sun), code = setAir(look, at), scene = new T.Scene(); scene.fog = new T.Fog('#fff');
  eye = studio(gl, W, H); scene.environment = mirrorSky(eye.R, code, look); scene.environmentIntensity = look.shine ?? .62;
  const lamp = (color, power, size) => { const l = new T.DirectionalLight(color, power); l.castShadow = true; l.shadow.mapSize.set(size, size); scene.add(l, l.target); return l; };
  const sun = lamp(look.light, look.power, 3072), air = lamp(look.air, look.shade, 1536), dome = sky(code, look), ground = flat(look, film.place), tint = new T.Color(look.air), warm = new T.Color(look.near); scene.add(dome.mesh, ground.mesh);
  S = { scene, dome, ground, things: [], sizes: {} };
  if (film.person !== false) { const p = film.person || {}; S.person = person(p); S.person.group.position.set(p.at?.[0] ?? 0, 0, p.at?.[1] ?? 0); S.person.group.rotation.y = (p.turn ?? 180) * rad; scene.add(S.person.group); S.sizes.person = measure(S.person.group).size; }
  const makers = {}; for (const f of [...KINDS, ...(film.models ? [film.models] : [])]) Object.assign(makers, (await import(new URL(f, import.meta.url).href)).MODELS);
  for (const spec of film.things) {
    if (!makers[spec.is]) throw new Error(`NO MODEL: there is no "${spec.is}". There are ${Object.keys(makers).join(', ')}`);
    const made = makers[spec.is](spec.with || {}), box = measure(made.group), root = new T.Group(); root.add(made.group); root.rotation.order = 'YXZ'; scene.add(root); S.sizes[spec.name] = box.size;
    S.things.push({ spec, made, box, root, big: Math.max(...box.size), at: V() });
  }
  set = { scene, ground, sun: { light: sun, dir: at, size: .020 }, sky: { light: air, tint: d => { const w = clamp(.5 + .5 * (d[0] * at.x + d[2] * at.z)), k = 1 - .35 * d[1]; return [lerp(tint.r, warm.r, w * .55) * k, lerp(tint.g, warm.g, w * .55) * k, lerp(tint.b, warm.b, w * .55) * k]; } }, pose };
  return { sizes: S.sizes };
}

/** Where a thing is at second t: [x, y, z, turn, nose up, lean]. A little life of its own on top. */
function spot(o, t) { const p = o.spec.path, v = p.length > 1 ? glide(p, t) : [...p[0][1]], b = o.made.bob ?? 0, k = o.big * b; if (b) { v[0] += k * Math.sin(t * 1.3 + 1); v[1] += k * (Math.sin(t * 2.1) + .5 * Math.sin(t * 3.7)); v[4] += b * 40 * Math.sin(t * 1.7); v[5] += b * 70 * Math.sin(t * 1.1 + 2); } return v; }

function pose(t, v) {
  S.dome.u.t.value = t;
  for (const o of S.things) {
    const live = t >= (o.spec.from ?? -9) && t < (o.spec.until ?? 1e9), p = spot(o, t); o.root.position.set(p[0], p[1], p[2]); o.root.rotation.set(-p[4] * rad, p[3] * rad, p[5] * rad); o.at.set(p[0], p[1], p[2]);
    const px = o.big / Math.max(.3 * o.big, v.pos.distanceTo(o.at) - o.big * .4) * H; o.root.visible = live && px > 1.2; if (!o.root.visible) continue;
    for (const f of o.made.fur || []) f.visible = px > H * .035; o.made.pose?.(t, { beat: along(o.spec.beat ?? 1, t) });
  }
  if (S.person) {
    const rows = film.person?.look || [], q = S.person.group, eyes = S.person.eyes.clone().applyMatrix4(q.matrixWorld), to = n => { const o = S.things.find(x => x.spec.name === n); return (Array.isArray(n) ? V(...n) : o ? o.at.clone() : V(0, 1.6, -30)).sub(eyes).normalize(); };
    q.updateMatrixWorld(); let i = rows.length - 1; while (i > 0 && rows[i][0] > t) i--; let d = null; if (rows.length) { d = to(rows[i][1]); if (i) d.lerp(to(rows[i - 1][1]), 1 - ease((t - rows[i][0]) / .7)); d.normalize().applyQuaternion(q.quaternion.clone().invert()); } S.person.pose(t, d); q.visible = S.person.group.position.distanceTo(v.pos) < 2600;
  }
}

/** The camera goes from row to row. Distance grows by the same share every moment, so a bee and an airship fit into one move, and the place it looks at moves along with it. */
function view(t) {
  const c = film.camera; let a = 0; for (let i = 0; i < c.length; i++) if (c[i].cut && c[i].at <= t + 1e-6) a = i; let b = a; while (b + 1 < c.length && !c[b + 1].cut) b++;
  const shot = c.slice(a, b + 1), rows = shot.map(r => { const [x, y, z, lx, ly, lz, fov, lens] = r.v, d = Math.hypot(x - lx, y - ly, z - lz); return [r.at, [Math.log(d), Math.atan2(x - lx, z - lz), Math.asin((y - ly) / d), fov, Math.log(lens || .0001), r.roll || 0]]; });
  for (let i = 1; i < rows.length; i++) { const p = rows[i - 1][1], q = rows[i][1]; while (q[1] - p[1] > Math.PI) q[1] -= 2 * Math.PI; while (p[1] - q[1] > Math.PI) q[1] += 2 * Math.PI; }
  const [ld, yaw, up, fov, lens, roll] = rows.length > 1 ? glide(rows, t) : rows[0][1], d = Math.exp(ld); let i = 0; while (i < shot.length - 2 && t >= shot[i + 1].at) i++;
  let look = V(...shot[i].v.slice(3, 6)); if (shot[i + 1]) { const [p, q] = [rows[i], rows[i + 1]], d0 = Math.exp(p[1][0]), d1 = Math.exp(q[1][0]), h = ease((t - p[0]) / (q[0] - p[0])), far = Math.abs(p[1][0] - q[1][0]), k = far < .02 ? h : lerp(h, clamp((d - d0) / (d1 - d0)), clamp(far / .5)); look.lerp(V(...shot[i + 1].v.slice(3, 6)), k); }
  const pos = look.clone().add(V(Math.sin(yaw) * Math.cos(up), Math.sin(up), Math.cos(yaw) * Math.cos(up)).multiplyScalar(d)), hand = d * .0035; let lean = roll * rad;
  pos.x += hand * (Math.sin(t * .9) + .35 * Math.sin(t * 2.3 + 1)); pos.y += hand * .7 * Math.sin(t * 1.1 + 2); pos.y = Math.max(pos.y, .05);
  for (const s of film.shakes || []) { const u = t - s.at, k = u > 0 ? (s.by ?? 1) * Math.min(1, u / (s.rise ?? .05)) * Math.exp(-Math.max(0, u - (s.long ?? 0)) * 3) : 0; if (k > .002) { look.x += k * d * .0045 * Math.sin(u * 47); look.y += k * d * .0055 * Math.sin(u * 59 + 1); lean += k * .004 * Math.sin(u * 41 + 2); } }
  return { pos, look, fov, roll: lean, focus: d, lens: Math.exp(lens), ex: film.light ?? 1, more: d < .16 ? 7 : d < .5 ? 5 : d < 3 ? 2 : 1, moves: d < .4 ? 96 : 24, glint: d < .5 ? 1.7 : 9 };
}

const words = (text, x, y, size, o = {}) => { ctx.font = `${o.weight || 900} ${size}px Inter`; ctx.textAlign = o.align || 'center'; ctx.textBaseline = 'middle'; ctx.lineJoin = 'round'; ctx.letterSpacing = `${-size * .02}px`; ctx.save(); ctx.shadowColor = 'rgba(8,10,24,.6)'; ctx.shadowBlur = size * .25; ctx.shadowOffsetY = size * .05; ctx.strokeStyle = 'rgba(10,12,26,.88)'; ctx.lineWidth = size * (o.line ?? .14); ctx.strokeText(text, x, y); ctx.restore(); ctx.fillStyle = o.color || '#fff'; ctx.fillText(text, x, y); };
const screen = p => { const q = p.clone().project(eye.cam), front = p.clone().sub(eye.cam.position).dot(eye.cam.getWorldDirection(V())) > eye.cam.near; return front ? [(q.x * .5 + .5) * W, (.5 - q.y * .5) * H] : null; };
/** The two ends that the size is measured between. Wings count as lying flat, so the line stays quiet while they beat. */
function ends(o) { const a = AXES[o.spec.axis], { min, max } = o.box, mid = min.map((m, i) => (m + max[i]) / 2); if (o.made.tipZ !== undefined) { mid[1] = 0; mid[2] = o.made.tipZ; } if (a === 1) mid[0] = max[0]; return [min[a], max[a]].map(q => { const p = [...mid]; p[a] = q; return V(...p).applyMatrix4(o.root.matrixWorld); }); }

function overlay(t) {
  const k = W / 1080;
  for (const o of S.things) for (const l of o.spec.labels || []) {
    const on = ease((t - l.at) / .22) * (1 - ease((t - l.until) / .22)); if (on < .01) continue; ctx.globalAlpha = on; const [A, B] = ends(o).map(screen), grow = 1 - (1 - clamp((t - l.at) / .55)) ** 3; let x = W * (l.place?.[0] ?? .5), y = H * (l.place?.[1] ?? .2);
    if (A && B && l.line !== false) {
      const dx = B[0] - A[0], dy = B[1] - A[1], n = Math.hypot(dx, dy) || 1, off = (l.off ?? 60) * k, px = -dy / n * off, py = dx / n * off, m = [(A[0] + B[0]) / 2 + px, (A[1] + B[1]) / 2 + py], e = [A, B].map(p => [lerp(m[0], p[0] + px, grow), lerp(m[1], p[1] + py, grow)]), q = 20 * k; ctx.lineCap = 'round';
      const draw = () => { ctx.beginPath(); ctx.moveTo(...e[0]); ctx.lineTo(...e[1]); for (const p of e) { ctx.moveTo(p[0] - px / off * q, p[1] - py / off * q); ctx.lineTo(p[0] + px / off * q, p[1] + py / off * q); } ctx.stroke(); }; ctx.strokeStyle = 'rgba(10,12,26,.75)'; ctx.lineWidth = 13 * k; draw(); ctx.strokeStyle = '#fff'; ctx.lineWidth = 6 * k; draw(); if (!l.place) { x = m[0] + px * 1.7; y = m[1] + py * 1.7; }
    }
    if (l.small) words(l.text || `${o.spec.says}`, x, y, 40 * k, { weight: 800, line: .2 });
    else { const s = .86 + .14 * (1 - (1 - clamp((t - l.at) / .16)) ** 3); ctx.save(); ctx.translate(x, y); ctx.scale(s, s); let a = 62 * k; ctx.font = `800 ${a}px Inter`; const w = ctx.measureText(o.spec.says).width; if (w > 900 * k) a *= 900 * k / w; words(o.spec.says, 0, -72 * k, a, { weight: 800 }); words(o.spec.size, 0, 22 * k, 124 * k, { color: '#ffd76a' }); ctx.restore(); }
    ctx.globalAlpha = 1;
  }
  for (const a of film.notes || []) { const on = ease((t - a.at) / .22) * (1 - ease((t - a.until) / .22)); if (on < .01) continue; const p = screen(V(...a.to)); if (!p) continue; ctx.globalAlpha = on; const dx = (a.shift?.[0] ?? 120) * k, dy = (a.shift?.[1] ?? -110) * k, e = ease((t - a.at) / .3); for (const [c, w] of [['rgba(10,12,26,.75)', 11], ['#fff', 5]]) { ctx.strokeStyle = c; ctx.lineWidth = w * k; ctx.lineCap = 'round'; ctx.beginPath(); ctx.moveTo(p[0], p[1]); ctx.lineTo(p[0] + dx * e, p[1] + dy * e); ctx.stroke(); } words(a.text, p[0] + dx, p[1] + dy + (dy < 0 ? -30 : 32) * k, 46 * k, { weight: 800, line: .2 }); ctx.globalAlpha = 1; }
  const c = film.captions.find(q => t >= q[0] && t < q[1]); if (c) { const u = clamp((t - c[0]) / .10), s = .82 + .18 * (1 - (1 - u) ** 3); let size = 112 * k; ctx.font = `900 ${size}px Inter`; ctx.letterSpacing = `${-size * .02}px`; const w = ctx.measureText(c[2]).width; if (w > 860 * k) size *= 860 * k / w; ctx.save(); ctx.translate(W / 2, H * along(film.captionAt ?? .79, t)); ctx.scale(s, s); words(c[2], 0, 0, size); ctx.restore(); }
}

function draw(t, samples) { eye.shoot(set, t, samples || film.samples, view); ctx.drawImage(eye.R.domElement, 0, 0); overlay(t); }
window.start = start;
window.frame = async (t, samples) => { draw(t, samples); const b = await new Promise(r => out.toBlob(r, 'image/jpeg', .95)), a = new Uint8Array(await b.arrayBuffer()); let s = ''; for (let i = 0; i < a.length; i += 32768) s += String.fromCharCode.apply(null, a.subarray(i, i + 32768)); return btoa(s); };
/** How far the camera is from each thing, in lengths of the thing: for the sound. */
window.nearness = step => ({ step, kinds: S.things.map(o => o.made.sound || ''), rows: Array.from({ length: Math.ceil(film.seconds / step) + 2 }, (_, i) => i * step).map(t => { const v = view(t); return S.things.map(o => { const p = spot(o, t), d = Math.hypot(p[0] - v.pos.x, p[1] - v.pos.y, p[2] - v.pos.z), r = V(p[0] - v.pos.x, 0, p[2] - v.pos.z).normalize(), f = v.look.clone().sub(v.pos).setY(0).normalize(); return [+(d / o.big).toFixed(3), +(r.x * -f.z + r.z * f.x).toFixed(2)]; }); }) });
window.loaded = true;
