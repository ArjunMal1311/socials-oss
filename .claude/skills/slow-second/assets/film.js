// Plays a scene file. film.py has already turned every "when the voice says ..." into seconds. There are two times here: t, the seconds of the film, and ms,
// the milliseconds of the blink itself. The clock in the picture and everything that moves in the blink read the same ms, so the clock can't be wrong.
import * as T from 'three';
import { V, U, clamp, lerp, ease, along, glide, studio } from './lens.js';
import { stage } from './stage.js';

const KINDS = ['models/kernel.js'];
let film, eye, set, hero, S, out, ctx, W, H, face, dial;

async function start(data) {
  film = data; W = film.w; H = film.h; const gl = document.getElementById('gl'), o = document.getElementById('out'); gl.width = o.width = W; gl.height = o.height = H; out = o; ctx = o.getContext('2d'); await document.fonts.load('900 80px Inter');
  face = Object.assign(document.createElement('canvas'), { width: W, height: H }); dial = face.getContext('2d');
  const makers = {}; for (const f of [...KINDS, ...(film.models ? [film.models] : [])]) Object.assign(makers, (await import(new URL(f, import.meta.url).href)).MODELS);
  const spec = film.subject, make = makers[spec.is]; if (!make) throw new Error(`NO MODEL: there is no "${spec.is}". There are ${Object.keys(makers).join(', ')}`);
  hero = make({ others: film.place.others, ...(spec.with || {}) }); S = stage(film.place, hero); eye = studio(gl, W, H, S.air, face); S.lamp = { light: new T.DirectionalLight(S.look.key, S.look.power * .8) }; S.air2 = { light: new T.DirectionalLight(S.look.soft, 1.6) };
  for (const [l, n] of [[S.lamp.light, 2048], [S.air2.light, 1024]]) { l.castShadow = true; l.shadow.mapSize.set(n, n); S.scene.add(l, l.target); }
  if (hero.meshes) { const s = new T.Scene(), m = S.shader('varying vec3 d;void main(){d=position;gl_Position=projectionMatrix*modelViewMatrix*vec4(position*50.,1.);}', 'varying vec3 d;void main(){vec3 v=normalize(d);gl_FragColor=vec4(min(v.y<0.?BODY*KEY*.25:room(v),vec3(9.)),1.);}', {}, { side: T.BackSide }); s.add(new T.Mesh(new T.SphereGeometry(1, 48, 32), m)); const g = new T.PMREMGenerator(eye.R); S.scene.environment = g.fromScene(s, .01, .1, 200).texture; g.dispose(); }
  hero.build(S); set = { scene: S.scene, oil: S.oil, sun: { light: S.lamp.light, dir: S.sun, size: .045 }, sky: { light: S.air2.light }, casts: !!hero.meshes, pose };
  return {};
}

/** The time of the blink, in milliseconds, at second t of the film. */
function blink(t) { for (const r of film.real) if (t >= r.at && t < r.until) return Math.min(r.to, r.from + (t - r.at) * 1000); return glide(film.clock.filter((r, i, a) => !film.real.some(q => r[0] > q.at && r[0] < q.until)).map(([s, ms]) => [s, [ms]]), t)[0]; }

function pose(t, v, R) {
  const ms = blink(t); U.t.value = t; U.ms.value = ms; if ('see' in hero) hero.see = along(film.subject.see ?? 0, t);
  hero.pose(ms, t, R); S.pose(ms, t, v, hero.foot?.(ms), hero.kick); S.blow(hero.jets?.(ms, t) ?? []);
}

/** The camera goes round the subject from row to row, on one smooth curve; "follow" lets it rise and fall with the thing. */
function view(t) {
  const c = film.camera; let a = 0; for (let i = 0; i < c.length; i++) if (c[i].cut && c[i].at <= t + 1e-6) a = i; let b = a; while (b + 1 < c.length && !c[b + 1].cut) b++;
  const rows = c.slice(a, b + 1).map(r => [r.at, [Math.log(r.far), r.round, r.up, r.fov, r.lens, r.follow, ...r.look, r.roll]]), [ld, round, up, fov, lens, follow, x, y, z, roll] = rows.length > 1 ? glide(rows, t) : rows[0][1];
  const d = Math.exp(ld), g = round * Math.PI / 180, u = up * Math.PI / 180, ms = blink(t), base = hero.at ? hero.at(0) : V(), at = hero.at ? hero.at(ms).sub(base).multiplyScalar(follow).add(base) : V(), look = at.add(V(x, y, z)), hand = d * .0030;
  const pos = look.clone().add(V(Math.sin(g) * Math.cos(u), Math.sin(u), Math.cos(g) * Math.cos(u)).multiplyScalar(d)); pos.x += hand * (Math.sin(t * .9) + .35 * Math.sin(t * 2.3 + 1)); pos.y = Math.max(.16, pos.y + hand * .7 * Math.sin(t * 1.1 + 2)); let lean = roll * Math.PI / 180;
  for (const s of film.shakes) { const q = t - s.at, k = q > 0 ? s.by * Math.min(1, q / .03) * Math.exp(-q * (s.fade ?? 5)) : 0; if (k > .002) { look.x += k * d * .006 * Math.sin(q * 57); look.y += k * d * .008 * Math.sin(q * 69 + 1); lean += k * .006 * Math.sin(q * 51 + 2); } }
  const fast = film.real.some(r => t > r.at - .05 && t < r.until && blink(t) < r.to); return { pos, look, fov, roll: lean, focus: d, lens, ex: along(film.light, t), moves: fast ? 24 : 1, shutter: fast ? 1 / 110 : 0, more: 2.4, glint: 7 };
}

const words = (c, text, x, y, size, o = {}) => { c.font = `${o.weight || 900} ${size}px Inter`; c.textAlign = o.align || 'center'; c.textBaseline = o.base || 'middle'; c.lineJoin = 'round'; c.letterSpacing = `${-size * .02}px`; if (o.line !== 0) { c.save(); c.shadowColor = 'rgba(6,4,2,.6)'; c.shadowBlur = size * .25; c.shadowOffsetY = size * .05; c.strokeStyle = 'rgba(14,8,3,.88)'; c.lineWidth = size * (o.line ?? .14); c.strokeText(text, x, y); c.restore(); } c.fillStyle = o.color || '#fff'; c.fillText(text, x, y); };
/** The clock stands in the room, behind the thing and in front of the kitchen: steam and drops pass before it. Every digit has its own place, so nothing jumps. */
function clock(t) {
  const c = dial, k = W / 1080, ms = blink(t), y = H * (film.dial?.y ?? .165), size = 250 * k, step = size * .625; c.clearRect(0, 0, W, H); const on = along(film.dial?.on ?? 1, t); if (on < .01) return; c.globalAlpha = on;
  const text = Math.max(0, ms).toFixed(1), wide = [...text].reduce((s, q) => s + (q === '.' ? .30 : .625) * size, 0), unit = size * .72; let x = W / 2 - (wide + unit) / 2; c.shadowColor = film.dial?.glow ?? 'rgba(255,150,40,.55)'; c.shadowBlur = 34 * k; const warm = film.dial?.color ?? '#ffe6b8';
  for (const q of text) { const w = (q === '.' ? .30 : .625) * size; words(c, q, x + w / 2, y, size, { line: 0, color: warm, base: 'alphabetic' }); x += w; } words(c, 'ms', x + unit * .56, y, size * .40, { line: 0, color: warm, weight: 800, base: 'alphabetic' });
  // the ruler: every tick is a moment that was measured
  const L = W * .13, w = W * .74, h = y + 46 * k, end = film.dial?.end ?? Math.max(...film.marks.map(m => m.ms)) * 1.06; c.shadowBlur = 0; c.fillStyle = 'rgba(255,236,205,.26)'; c.fillRect(L, h, w, 6 * k); c.fillStyle = warm; c.fillRect(L, h, w * clamp(ms / end), 6 * k);
  let now = null; for (const m of film.marks) { const past = ms >= m.ms - 1e-3; c.fillStyle = past ? film.dial?.mark ?? '#ff8c12' : 'rgba(255,236,205,.55)'; c.fillRect(L + w * m.ms / end - 3 * k, h - 13 * k, 6 * k, 32 * k); if (past) now = m; }
  if (now?.says && ms < (now.until ?? 1e9)) words(c, now.says, W / 2, h + 74 * k, 64 * k, { line: 0, color: film.dial?.mark ?? '#ff9418', weight: 900 }); c.globalAlpha = 1;
}
const screen = p => { const q = p.clone().project(eye.cam); return [(q.x * .5 + .5) * W, (.5 - q.y * .5) * H]; };
function overlay(t) {
  const k = W / 1080, ms = blink(t);
  for (const a of film.notes) { const on = ease((t - a.at) / .2) * (1 - ease((t - a.until) / .2)); if (on < .01) continue; const p = screen((hero.at?.(ms) ?? V()).clone().add(V(...(a.to || [0, 0, 0])))), dy = a.shift[1] * k, e = ease((t - a.at) / .3); ctx.font = `800 ${46 * k}px Inter`; const half = Math.max(ctx.measureText(a.small || '').width / 2, 130 * k) + 46 * k, dx = clamp(p[0] + a.shift[0] * k, half, W - half) - p[0]; ctx.globalAlpha = on; for (const [c, w] of [['rgba(14,8,3,.75)', 11], ['#fff', 5]]) { ctx.strokeStyle = c; ctx.lineWidth = w * k; ctx.lineCap = 'round'; ctx.beginPath(); ctx.moveTo(...p); ctx.lineTo(p[0] + dx * e, p[1] + dy * e); ctx.stroke(); } const s = .85 + .15 * ease((t - a.at) / .18); ctx.save(); ctx.translate(p[0] + dx, p[1] + dy + (dy < 0 ? -1 : 1) * (a.small ? 62 : 74) * k); ctx.scale(s, s); words(ctx, a.text, 0, a.small ? -20 * k : 0, (a.big ?? 96) * k, { color: a.color ?? '#ffd27a' }); if (a.small) words(ctx, a.small, 0, 48 * k, 46 * k, { weight: 800, line: .2 }); ctx.restore(); ctx.globalAlpha = 1; }
  const c = film.captions.find(q => t >= q[0] && t < q[1]); if (c) { const u = clamp((t - c[0]) / .10), s = .82 + .18 * (1 - (1 - u) ** 3); let size = 112 * k; ctx.font = `900 ${size}px Inter`; ctx.letterSpacing = `${-size * .02}px`; const w = ctx.measureText(c[2]).width; if (w > 860 * k) size *= 860 * k / w; ctx.save(); ctx.translate(W / 2, H * along(film.captionAt, t)); ctx.scale(s, s); words(ctx, c[2], 0, 0, size); ctx.restore(); }
}

function draw(t, samples) { clock(t); eye.shoot(set, t, samples || film.samples, view); ctx.drawImage(eye.R.domElement, 0, 0); overlay(t); }
window.start = start;
window.blink = blink;
window.frame = async (t, samples) => { draw(t, samples); const b = await new Promise(r => out.toBlob(r, 'image/jpeg', .95)), a = new Uint8Array(await b.arrayBuffer()); let s = ''; for (let i = 0; i < a.length; i += 32768) s += String.fromCharCode.apply(null, a.subarray(i, i + 32768)); return btoa(s); };
window.loaded = true;
