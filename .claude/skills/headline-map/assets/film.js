// Plays a scene file. film.py has already turned every "when the voice says ..." into seconds and every clock into true hours, so here is only: what does second t look like?
import * as T from 'three';
import { V, clamp, lerp, ease, along, glide, studio } from './lens.js';
import { sun, unit, wall, RAD, EARTH } from './true.js';
import { globe } from './globe.js';
import { strips, fireworks, arc, trace } from './party.js';

let film, eye, set, out, ctx, W, H, S = {}, paint;
const GOLD = '#ffc65c', COOL = '#a9d2ff', span = (a, t, f = .2) => ease((t - a.at) / f + (a.at <= 0 ? 1 : 0)) * (1 - ease((t - (a.until ?? 1e9)) / f)), rgb = c => { const q = new T.Color(c); return [q.r, q.g, q.b]; };

async function start(data) {
  film = data; W = film.w; H = film.h; const gl = document.getElementById('gl'), o = document.getElementById('out'); gl.width = o.width = W; gl.height = o.height = H; out = o; ctx = o.getContext('2d'); await document.fonts.load('900 80px Inter');
  eye = studio(gl, W, H); paint = await globe(eye.R, W, H, film); const scene = new T.Scene(), bits = strips(); bits.size(W, H); scene.add(bits.mesh); for (const a of [...film.arcs || [], ...film.lines || []]) a.rgb = rgb(a.color || GOLD); let fires = [];
  set = { scene, first() {}, pose(t) { const s = state(t); bits.clear(); fires = []; for (const p of film.parties || []) if (t >= p.from - (p.early || 0) && t < p.until + 2.4) fires.push(...fireworks(p, t, s, bits, W)); for (const a of film.arcs || []) if (t >= a.at && t < a.until + .4) arc(a, t, s, bits, W, span); for (const l of film.lines || []) if (t >= l.at && t < l.until + .4) trace(l, t, s, bits, W, span); fires.sort((a, b) => b.v - a.v); bits.done(); }, behind: (to, t, j) => paint(to, state(t), t, j, fires) };
  return { islands: (film.islands || []).length };
}

/** The camera at second t. It looks at a place on the ground from `km` away; tilt 0 looks straight down, 70 sees the horizon. Lengths are in radii of the earth. */
export function state(t) {
  const [lat, lon, far, tilt, turn, lift, wide] = glide(film.camera.map(q => [q.at, [q.v[0], q.v[1], Math.log(q.v[2]), ...q.v.slice(3)]]), t), a = lat * RAD, b = lon * RAD, h = (turn + .5 * Math.sin(t * .45)) * RAD, i = (tilt + .3 * Math.sin(t * .6 + 1)) * RAD, d = Math.exp(far) / EARTH;
  const n = V(...unit(lat, lon)), e = V(-Math.sin(b), 0, -Math.cos(b)), o = V(-Math.sin(a) * Math.cos(b), Math.cos(a), Math.sin(a) * Math.sin(b)), f = o.clone().multiplyScalar(Math.cos(h)).addScaledVector(e, Math.sin(h)), r = e.clone().multiplyScalar(Math.cos(h)).addScaledVector(o, -Math.sin(h)), back = n.clone().multiplyScalar(Math.cos(i)).addScaledVector(f, -Math.sin(i)), up = f.clone().multiplyScalar(Math.cos(i)).addScaledVector(n, Math.sin(i));
  const ro = n.clone().addScaledVector(back, d), c = d * Math.cos(i), alt = (d * d + 2 * c) / (1 + Math.sqrt(1 + d * d + 2 * c)), axes = new T.Matrix4().makeBasis(r, up, back), tan = Math.tan(wide * RAD / 2), hour = glide(film.clock.map(q => [q[0], [q[1]]]), t)[0], z = sun(film.base + hour * 36e5), near = 1 - ease((alt - .25) / .9);
  const moon = V(...along(film.moon ?? [-.62, .60, .50], t)).lerp(V(...along(film.moonNear ?? [-.55, .62, -.10], t)), near).normalize().transformDirection(axes), inv = axes.clone().invert();
  const on = p => { const q = p.clone().sub(ro), l = q.length(), u = q.clone().divideScalar(l), k = ro.dot(u), m = k * k - alt * (2 + alt); if (m > 0 && k < 0 && -k - Math.sqrt(m) < l - 2e-5 - .002 * d) return null; q.transformDirection(inv).multiplyScalar(l); if (q.z > -1e-6) return null; return [(q.x / -q.z / (tan * W / H) * .5 + .5) * W, (.5 - (q.y / -q.z / tan * .5 + lift)) * H]; };
  return { ro, alt, axes, tan, lift, hour, moon, on, span, sun: V(...unit(z.lat, z.lon)), bright: along(film.light ?? 1, t), lamps: along(film.lamps ?? 1, t), edge: along(film.edge ?? 1, t) };
}

const words = (text, x, y, size, o = {}) => { ctx.font = `${o.weight || 900} ${size}px Inter`; ctx.textAlign = o.align || 'center'; ctx.textBaseline = 'middle'; ctx.lineJoin = 'round'; ctx.letterSpacing = `${size * (o.air ?? -.02)}px`; if (o.line !== 0) { ctx.save(); ctx.shadowColor = 'rgba(0,0,0,.6)'; ctx.shadowBlur = size * .25; ctx.shadowOffsetY = size * .04; ctx.strokeStyle = 'rgba(4,6,14,.88)'; ctx.lineWidth = size * (o.line ?? .13); ctx.strokeText(text, x, y); ctx.restore(); } ctx.fillStyle = o.color || '#fff'; ctx.fillText(text, x, y); };
const long = (text, size, weight = 900, air = -.02) => { ctx.font = `${weight} ${size}px Inter`; ctx.letterSpacing = `${size * air}px`; return ctx.measureText(text).width; };
/** Numbers whose digits stay in their places while they run. */
const steps = (text, size) => { ctx.font = `800 ${size}px Inter`; ctx.letterSpacing = '0px'; return [...text].map(c => /\d/.test(c) ? size * .635 : c === ' ' ? size * .24 : ctx.measureText(c).width + size * .01); };
function digits(text, x, y, size, o = {}) { const w = steps(text, size); let a = x - (o.align === 'left' ? 0 : w.reduce((p, q) => p + q, 0) / 2); [...text].forEach((c, i) => { if (c.trim()) words(c, a + w[i] / 2, y - (c === ':' ? size * .05 : 0), size, { weight: 800, air: 0, ...o, align: 'center' }); a += w[i]; }); }
/** A small dark plate with a place, its clock and its date. Blue: the old day. Gold: the new one. */
function plate(p, t, s, k) {
  const on = span(p, t, .18); if (on < .01) return; const w = p.clock ? wall(film.base + s.hour * 36e5, p.off) : null, fresh = film.front ? s.hour >= p.midnight - 1e-6 : false, tone = w && !fresh ? COOL : GOLD, big = p.big ?? 1, a = 33 * k * big, b = 96 * k * big, c = 35 * k * big, pad = 26 * k, name = p.name.toUpperCase();
  const wide = Math.max(long(name, a, 800, .09), w ? steps(w.time, b).reduce((x, y) => x + y, 0) : 0, w ? long(w.date, c, 800, .02) + 30 * k : p.note ? long(p.note, c, 700, 0) : 0) + pad * 2, tall = pad * 1.3 + a + (w ? b * .98 + c * 1.55 : p.note ? c * 1.4 : 0), x = p.card[0] * W, y = p.card[1] * H + (1 - on) * 14 * k, q = s.on(V(...unit(...p.spot))); ctx.globalAlpha = on;
  if (q) { const ex = clamp(q[0], x - wide * .36, x + wide * .36), ey = q[1] > y ? y + tall / 2 : y - tall / 2; ctx.strokeStyle = tone; ctx.lineWidth = 4 * k; ctx.lineCap = 'round'; ctx.shadowColor = 'rgba(0,0,0,.7)'; ctx.shadowBlur = 8 * k; const g = ease((t - p.at) / .3 + (p.at <= 0 ? 1 : 0)); ctx.beginPath(); ctx.moveTo(q[0], q[1]); ctx.lineTo(lerp(q[0], ex, g), lerp(q[1], ey, g)); ctx.stroke(); ctx.fillStyle = '#fff'; ctx.beginPath(); ctx.arc(q[0], q[1], 8 * k, 0, 7); ctx.fill(); const z = (t * 1.1) % 1; ctx.globalAlpha = on * (1 - z); ctx.lineWidth = 4 * k * (1 - z); ctx.beginPath(); ctx.arc(q[0], q[1], (10 + 40 * z) * k, 0, 7); ctx.stroke(); ctx.globalAlpha = on; ctx.shadowBlur = 0; }
  const X = x - wide / 2, Y = y - tall / 2, r = 20 * k, sheen = ctx.createLinearGradient(X, Y, X, Y + tall); sheen.addColorStop(0, 'rgba(26,36,60,.90)'); sheen.addColorStop(1, 'rgba(8,12,24,.90)'); ctx.save(); ctx.shadowColor = 'rgba(0,0,0,.55)'; ctx.shadowBlur = 26 * k; ctx.shadowOffsetY = 8 * k; ctx.fillStyle = sheen; ctx.beginPath(); ctx.roundRect(X, Y, wide, tall, r); ctx.fill(); ctx.restore(); ctx.strokeStyle = tone; ctx.globalAlpha = on * .75; ctx.lineWidth = 2.5 * k; ctx.stroke(); ctx.globalAlpha = on;
  let at = Y + pad * .75 + a / 2; words(name, x, at, a, { weight: 800, air: .09, line: 0, color: '#fff' }); if (w) { at += a / 2 + b * .53; digits(w.time, x, at, b, { line: 0 }); at += b * .47 + c * .62; const m = long(w.date, c, 800, .02) + 30 * k; ctx.fillStyle = tone; ctx.beginPath(); ctx.roundRect(x - m / 2, at - c * .68, m, c * 1.36, c * .5); ctx.fill(); words(w.date, x, at + c * .03, c, { weight: 800, air: .02, line: 0, color: '#0a1020' }); } else if (p.note) words(p.note, x, at + a / 2 + c * .75, c, { weight: 700, air: 0, line: 0, color: tone });
  ctx.globalAlpha = 1;
}
function counter(d, t, s, k) {
  const on = span(d, t, .18); if (on < .01) return; ctx.globalAlpha = on; let text, unitText = d.unit || ''; if (d.since !== undefined) { const m = Math.max(0, Math.round((s.hour - d.since) * 60)); text = `+${Math.floor(m / 60)}:${String(m % 60).padStart(2, '0')}`; unitText = d.unit ?? 'hours'; } else { const u = clamp((t - d.at) / (d.long ?? 1.2)), v = lerp(d.from ?? 0, d.to, 1 - (1 - u) ** 3); text = v.toLocaleString('en-US', { maximumFractionDigits: d.digits ?? 0, minimumFractionDigits: d.digits ?? 0 }); }
  const y = H * (d.y ?? .165), big = (d.big ?? 116) * k, u = unitText ? long(unitText, big * .42, 700, 0) + big * .16 : 0, w = steps(text, big).reduce((a, b) => a + b, 0); words(d.says.toUpperCase(), W / 2, y - big * .82, 34 * k, { weight: 800, air: .12, color: d.color || GOLD, line: .2 }); digits(text, W / 2 - u / 2, y, big, {}); if (u) words(unitText, W / 2 + w / 2 - u / 2 + big * .16, y + big * .16, big * .42, { weight: 700, air: 0, align: 'left', line: .16 }); ctx.globalAlpha = 1;
}
function overlay(t) {
  const k = W / 1080, s = state(t); for (const p of film.pins || []) plate(p, t, s, k); for (const d of film.counters || []) counter(d, t, s, k);
  for (const n of film.notes || []) { const on = span(n, t, .2), q = s.on(V(...unit(...n.spot))); if (on > .01 && q) { ctx.globalAlpha = on; words(n.says, q[0] + (n.shift?.[0] ?? 0) * k, q[1] + (n.shift?.[1] ?? 0) * k, (n.big ?? 34) * k, { weight: 800, air: .06, color: n.color || GOLD, line: .22 }); ctx.globalAlpha = 1; } }
  const c = film.captions.find(q => t >= q[0] && t < q[1]); if (c) { const u = clamp((t - c[0]) / .10), z = .82 + .18 * (1 - (1 - u) ** 3); let size = 112 * k; const w = long(c[2], size); if (w > 880 * k) size *= 880 * k / w; ctx.save(); ctx.translate(W / 2, H * along(film.captionAt ?? .735, t)); ctx.scale(z, z); words(c[2], 0, 0, size); ctx.restore(); }
}
function draw(t, samples) { eye.shoot(set, t, samples || film.samples, { ex: along(film.exposure ?? 1, t), veil: along(film.glow ?? 1, t) }); ctx.drawImage(eye.R.domElement, 0, 0); overlay(t); }
window.start = start;
window.frame = async (t, samples) => { draw(t, samples); const b = await new Promise(r => out.toBlob(r, 'image/jpeg', .95)), a = new Uint8Array(await b.arrayBuffer()); let s = ''; for (let i = 0; i < a.length; i += 32768) s += String.fromCharCode.apply(null, a.subarray(i, i + 32768)); return btoa(s); };
window.loaded = true;
