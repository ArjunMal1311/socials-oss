// Plays a scene file. film.py has already turned every "when the voice says ..." into seconds, so here is only: what does second t look like?
import * as T from 'three';
import { V, clamp, lerp, ease, along, glide, studio } from './lens.js';
import { ground, at, north } from './map.js';
import { things, alive } from './things.js';

let film, eye, set, map, out, ctx, W, H, keys; const RAD = Math.PI / 180, OPEN = 36;
/** The camera at second t: where it looks, how many degrees of the map are as wide as the picture, how far it leans back and turns. It is never still. */
function state(t) {
  const [lw, tilt, turn] = glide(keys.map(k => [k.at, [Math.log(k.wide), k.tilt, k.turn]]), t); let i = 0; while (i < keys.length - 2 && t >= keys[i + 1].at) i++;
  const a = keys[i], b = keys[i + 1] || a, w = Math.exp(lw), far = Math.abs(Math.log(b.wide / a.wide)), [px, py] = glide(keys.map(k => [k.at, [k.x, k.y]]), t), f = far > .05 ? clamp((w - a.wide) / (b.wide - a.wide)) : 0, z = ease((far - .5) / .6), x = lerp(px, lerp(a.x, b.x, f), z), y = lerp(py, lerp(a.y, b.y, f), z);
  let sx = 0, sy = 0; for (const h of film.hits || []) { const d = t - h[0]; if (d >= 0 && d < .5) { const e = Math.exp(-d * 9) * (h[1] ?? 1); sx += Math.sin(d * 71 + h[0] * 9) * e; sy += Math.cos(d * 83 + h[0] * 5) * e; } }
  const live = film.sway ?? 1; return { x: x + w * (.010 * live * Math.sin(t * .9) + .012 * sx), y: y + w * (.012 * live * Math.cos(t * .7) + .012 * sy), wide: w * (1 - .012 * live * Math.sin(t * 1.3)), tilt: (tilt + live * Math.sin(t * .8)) * RAD, turn: (turn + 1.1 * live * Math.sin(t * .6 + 1) + .25 * sx) * RAD, wrap(p) { return 360 * Math.round((this.x - p) / 360); }, near(q, unit) { const p = at(q.spot); p.x += this.wrap(p.x); const [dx, dy] = q.shift || [0, 0], c = Math.cos(this.turn), s = Math.sin(this.turn); return p.add(V((dx * c - dy * s) * unit, (dx * s + dy * c) * unit, 0)); } };
}
function look(cam, s) { const d = s.wide / 2 / (Math.tan(OPEN * RAD / 2) * W / H), back = V(Math.sin(s.turn), -Math.cos(s.turn), 0).multiplyScalar(Math.sin(s.tilt)).add(V(0, 0, Math.cos(s.tilt))); cam.fov = OPEN; cam.near = d * .05; cam.far = d * 30; cam.up.set(-Math.sin(s.turn), Math.cos(s.turn), 0); cam.position.set(s.x, s.y, 0).addScaledVector(back, d); cam.lookAt(s.x, s.y, 0); cam.updateMatrixWorld(); cam.updateProjectionMatrix(); }

async function start(data) {
  film = data; W = film.w; H = film.h; const gl = document.getElementById('gl'); out = document.getElementById('out'); gl.width = out.width = W; gl.height = out.height = H; ctx = out.getContext('2d'); await Promise.all(['80px Black', '80px Poppins', '800 80px Playfair', '800 80px Inter'].map(f => document.fonts.load(f)));
  keys = film.camera.map(k => ({ ...k, x: k.lon, y: north(k.lat) })); eye = studio(gl, W, H); const scene = new T.Scene(); map = await ground(film, scene); const more = things(film, scene, t => Math.exp(glide(keys.map(k => [k.at, [Math.log(k.wide)]]), t)[0]));
  set = { scene, first() {}, pose(t) { t = Math.max(0, t); const s = state(t); look(eye.cam, s); map(t, s); more(t, s); } }; return true;
}

const words = (text, x, y, size, o = {}) => { ctx.font = `${size}px ${o.font || 'Poppins'}`; ctx.textAlign = 'center'; ctx.textBaseline = 'middle'; ctx.letterSpacing = `${size * (o.air ?? -.01)}px`; ctx.save(); ctx.shadowColor = `rgba(0,0,0,${o.dark ?? .75})`; ctx.shadowBlur = size * (o.blur ?? .22); ctx.shadowOffsetY = size * .05; ctx.fillStyle = o.color || '#fff'; ctx.fillText(text, x, y); ctx.fillText(text, x, y); ctx.restore(); ctx.fillStyle = o.color || '#fff'; ctx.fillText(text, x, y); };
function chip(c, t, s, k) {
  const on = alive(c, t, .12, .12); if (on < .01) return; const p = at(c.spot); p.x += s.wrap(p.x); p.project(eye.cam); const X = (p.x * .5 + .5) * W, Y = (.5 - p.y * .5) * H, u = c.at <= 0 ? 1 : clamp((t - c.at) / .22), z = (1 + .35 * Math.sin(u * Math.PI) * (1 - u)) * (c.big ?? 1) * k; ctx.save(); ctx.globalAlpha = on;
  if (c.dot !== false) { const r = (t * 1.3) % 1; ctx.fillStyle = ctx.strokeStyle = '#fff'; ctx.shadowColor = 'rgba(0,0,0,.7)'; ctx.shadowBlur = 8 * k; ctx.beginPath(); ctx.arc(X, Y, 8 * k, 0, 7); ctx.fill(); ctx.lineWidth = 4 * k * (1 - r); ctx.globalAlpha = on * (1 - r); ctx.beginPath(); ctx.arc(X, Y, (8 + 34 * r) * k, 0, 7); ctx.stroke(); ctx.globalAlpha = on; }
  ctx.translate(X + (c.shift?.[0] ?? 0) * W, Y - (c.shift?.[1] ?? .06) * W); ctx.scale(z, z); ctx.font = '34px Black'; ctx.letterSpacing = '1.5px'; const w = ctx.measureText(c.says).width + 34; ctx.shadowColor = 'rgba(0,0,0,.55)'; ctx.shadowBlur = 16 * k; ctx.shadowOffsetY = 6 * k; ctx.fillStyle = c.color || '#fff'; ctx.fillRect(-w / 2, -29, w, 58); ctx.shadowColor = 'transparent'; ctx.fillStyle = c.ink || '#0b0b0c'; ctx.textAlign = 'center'; ctx.textBaseline = 'middle'; ctx.fillText(c.says, 1, 2); ctx.restore();
}
/** How high a caption stands: where no label and no small coloured island is in its way from its first to its last moment. */
function free(c, k) {
  if (c[3]) return c[3]; const base = along(film.captionAt ?? .752, c[0]); ctx.font = `${62 * k}px Poppins`; const half = Math.min(ctx.measureText(c[2]).width, 860 * k) / 2 + 16 * k, boxes = [];
  for (const t of [c[0] + .05, (c[0] + c[1]) / 2, c[1] - .05]) { const s = state(t); look(eye.cam, s); for (const [a, b, d, e] of map.coloured(t)) { const w = s.wrap((a + d) / 2), z = [[a, b], [d, b], [a, e], [d, e]].map(([x, y]) => { const p = V(x + w, y, 0).project(eye.cam); return [(p.x * .5 + .5) * W, (.5 - p.y * .5) * H]; }), x = z.map(q => q[0]), y = z.map(q => q[1]), wide = Math.max(...x) - Math.min(...x); if (wide < W * .34) boxes.push([(Math.max(...x) + Math.min(...x)) / 2, (Math.max(...y) + Math.min(...y)) / 2, wide / 2, (Math.max(...y) - Math.min(...y)) / 2 + 50 * k]); } for (const q of film.chips || []) if (alive(q, t, .12, .12) > .1) { const p = at(q.spot); p.x += s.wrap(p.x); p.project(eye.cam); ctx.font = `${34 * k}px Black`; boxes.push([(p.x * .5 + .5 + (q.shift?.[0] ?? 0)) * W, (.5 - p.y * .5) * H - (q.shift?.[1] ?? .06) * W, ctx.measureText(q.says).width / 2 + 34 * k, 78 * k]); } }
  return c[3] = [base, base + .02, base + .037, base - .03, base - .06, base - .09].find(y => !boxes.some(([x, z, w, h]) => Math.abs(x - W / 2) < half + w && Math.abs(z - y * H) < h)) ?? base;
}
function overlay(t) {
  const k = W / 1080, s = state(t); look(eye.cam, s); for (const c of film.chips || []) chip(c, t, s, k);
  for (const c of film.titles || []) { const on = alive(c, t, .1, .1); if (on < .01) continue; const u = clamp((t - c.at) / .24), z = 1 + .35 * (1 - u) ** 3 + .03 * (t - c.at), size = (c.big ?? 170) * k, rows = c.says.split('\n'); ctx.save(); ctx.globalAlpha = on; ctx.translate(W / 2, H * (c.y ?? .47)); ctx.scale(z, z); rows.forEach((r, i) => words(r, 0, (i - (rows.length - 1) / 2) * size * 1.08, size, { font: 'Black', air: -.025, blur: .16, dark: .6 })); ctx.restore(); }
  const c = film.captions.find(q => t >= q[0] && t < q[1]); if (c && !(film.titles || []).some(q => alive(q, t) > .05)) { const u = clamp((t - c[0]) / .08); ctx.save(); const y = free(c, k); look(eye.cam, s); ctx.translate(W / 2, H * y); ctx.scale(.9 + .1 * u, .9 + .1 * u); let size = 62 * k; ctx.font = `${size}px Poppins`; const w = ctx.measureText(c[2]).width; if (w > 860 * k) size *= 860 * k / w; words(c[2], 0, 0, size); ctx.restore(); }
}
function draw(t, samples) { const mist = Math.max(0, ...(film.titles || []).map(q => alive({ at: q.at - .12, until: (q.until ?? 1e9) - .02 }, t, .22, .22) * (t >= q.at - .12 ? 1 : 0))), flash = Math.max(0, ...(film.hits || []).map(h => t >= h[0] && t < h[0] + .2 ? .16 * (h[1] ?? 1) * (1 - (t - h[0]) / .2) : 0)); eye.shoot(set, t, samples || film.samples, { ex: along(film.exposure ?? 1, t), veil: along(film.glow ?? 1, t), mist, flash }, film.shutter ?? 1 / 45); ctx.drawImage(eye.R.domElement, 0, 0); overlay(t); }
window.start = start;
window.frame = async (t, samples) => { draw(t, samples); const b = await new Promise(r => out.toBlob(r, 'image/jpeg', .95)), a = new Uint8Array(await b.arrayBuffer()); let s = ''; for (let i = 0; i < a.length; i += 32768) s += String.fromCharCode.apply(null, a.subarray(i, i + 32768)); return btoa(s); };
window.loaded = true;
