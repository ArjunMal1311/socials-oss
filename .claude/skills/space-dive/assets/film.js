// Plays a scene file. film.py has already turned every "when the voice says ..." into seconds, so here is only: what does second t look like?
import * as T from 'three';
import { V, clamp, lerp, ease, along, glide, studio } from './lens.js';
import { radius, speed, inside, dark, spaced, LIGHT } from './true.js';
import { sparks } from './bodies.js';

const rad = Math.PI / 180, PLACES = { hole: './hole.js' };
let film, eye, set, out, ctx, W, H, S = {};

async function start(data) {
  film = data; W = film.w; H = film.h; const gl = document.getElementById('gl'), o = document.getElementById('out'); gl.width = o.width = W; gl.height = o.height = H; out = o; ctx = o.getContext('2d'); await document.fonts.load('900 80px Inter');
  eye = studio(gl, W, H); const R = eye.R, p = film.place, scene = new T.Scene(), made = (await import(new URL(PLACES[p.is] || p.is, import.meta.url).href)).place(R, W, H, p);
  const cube = new T.WebGLCubeRenderTarget(128, { type: T.HalfFloatType, depthBuffer: false }), pm = new T.PMREMGenerator(R); S = { scene, made, bodies: [] }; Object.assign(SHOW, made.show);
  const key = new T.DirectionalLight('#ffb27a', 1), fill = new T.DirectionalLight('#8fb4ff', .3); key.castShadow = true; key.shadow.mapSize.set(2048, 2048); key.shadow.normalBias = .01; scene.add(key, key.target, fill, fill.target); fill.position.set(-2, 3, 4); S.key = key; S.fill = fill;
  const makers = {}; for (const f of ['./bodies.js', ...(film.models ? [film.models] : [])]) Object.assign(makers, (await import(new URL(f, import.meta.url).href)).MODELS);
  for (const b of film.bodies || []) { if (!makers[b.is]) throw new Error(`NO MODEL: there is no "${b.is}". There are ${Object.keys(makers).join(', ')}`); const m = makers[b.is](b.with || {}), root = new T.Group(); root.add(m.group); root.rotation.order = 'YXZ'; scene.add(root); S.bodies.push({ spec: b, m, root }); }
  S.marks = (film.lines || []).map(l => { const r = ribbon(); scene.add(r.mesh); return [r, l]; });
  S.dust = sparks(film.sparks || {}); scene.add(S.dust.mesh);
  set = { scene, pose, behind: (to, t, j) => made.draw(to, state(t), t, j), first: t => { made.around(cube, state(t), t); S.env?.dispose(); S.env = pm.fromCubemap(cube.texture); scene.environment = S.env.texture; scene.environmentIntensity = along(film.shine ?? 1, t); } };
  return { place: p.is };
}

/** Where the camera is and where it looks at second t. Lengths in radii of the hole (or of the planet). */
export function state(t) {
  const c = film.camera, [over, round, turn, tilt, roll, fov] = glide(c.map(q => [q.at, q.v]), t), k = film.clock, left = k && t >= k.from ? k.seconds * clamp(1 - (t - k.from) / (k.until - k.from)) : null;
  let r = Math.exp(glide(film.fall.map(q => [q[0], [Math.log(q[1])]]), Math.min(t, k ? k.from : 1e9))[0]); if (left !== null) r = Math.min(r, inside(left, k.seconds));
  const a = over * rad, b = round * rad, at = V(Math.cos(a) * Math.sin(b), Math.sin(a), Math.cos(a) * Math.cos(b)), up = V(0, 1, 0).addScaledVector(at, -at.y).normalize(), right = up.clone().cross(at).normalize();
  let shake = 0, lean = 0; for (const s of film.shakes || []) { const u = t - s.at, q = u > 0 ? (s.by ?? 1) * Math.min(1, u / (s.rise ?? .05)) * Math.exp(-Math.max(0, u - (s.long ?? 0)) * 3) : 0; shake += q * .0045 * Math.sin(u * 47); lean += q * .0055 * Math.sin(u * 59 + 1); }
  const axes = new T.Matrix4().makeBasis(right, up, at).multiply(new T.Matrix4().makeRotationFromEuler(new T.Euler((tilt + .5 * Math.sin(t * .7)) * rad + lean, (turn + .6 * Math.sin(t * .53 + 1)) * rad + shake, (roll + .5 * Math.sin(t * .41)) * rad, 'YXZ')));
  return { r, left, at, axes, spot: { over, round, turn, tilt, roll }, wide: Math.tan(fov * rad / 4), lit: along(film.gas ?? 1, t), starry: along(film.stars ?? 1, t) };
}

function pose(t) {
  for (const { spec, m, root } of S.bodies) {
    const on = t >= (spec.from ?? -9) && t < (spec.until ?? 1e9); root.visible = on; if (!on) continue;
    const [x, y, far, yaw, nose, lean] = glide(spec.path.map(q => [q[0], [...q[1], ...(q[2] || [0, 0, 0])]]), t), hh = Math.tan(eye.cam.fov * rad / 2) * far; root.position.set((x * 2 - 1) * hh * W / H, (1 - y * 2) * hh, -far); root.rotation.set(nose * rad, yaw * rad, lean * rad); m.pose?.(t, { red: along(spec.red ?? 0, t), dim: along(spec.dim ?? 1, t) });
    const L = spec.light || [-.75, .55, -.55]; S.key.target.position.copy(root.position); S.key.position.copy(root.position).add(V(...L).normalize().multiplyScalar(6)); Object.assign(S.key.shadow.camera, { left: -1.6, right: 1.6, top: 1.6, bottom: -1.6, near: 1, far: 12 }); S.key.shadow.camera.updateProjectionMatrix(); S.key.intensity = along(spec.power ?? 3, t); S.fill.intensity = along(spec.fill ?? .4, t);
  }
  for (const [r, l] of S.marks) r.pose(l, t);
  S.dust.pose(t, along(film.sparks?.amount ?? 1, t), H);
}

/** The marked edge of the dark disc: a thin ribbon of light, far behind everything that floats in front of it. */
function ribbon() {
  const n = 360, g = new T.BufferGeometry(), at = new Float32Array((n + 1) * 6), I = []; for (let i = 0; i < n; i++) { const a = i * 2; I.push(a, a + 1, a + 2, a + 2, a + 1, a + 3); } g.setAttribute('position', new T.BufferAttribute(at, 3)); g.setIndex(I);
  const m = new T.Mesh(g, new T.MeshBasicMaterial({ color: new T.Color(.62, 1.35, 1.55), side: T.DoubleSide, transparent: true, depthWrite: false })); m.frustumCulled = false;
  return { mesh: m, pose(l, t) {
    const on = ease((t - l.at) / .2) * (1 - ease((t - l.until) / .35)); m.visible = on > .01; if (!m.visible) return; m.material.opacity = on;
    const s = state(t), back = s.axes.clone().invert(), to = s.at.clone().negate(), side = V(0, 1, 0).cross(to).normalize(), top = to.clone().cross(side), a = Math.min(179, dark(s.r) + along(l.off ?? .35, t)) * rad, grow = 1 - (1 - clamp((t - l.at) / (l.long ?? .9))) ** 2, hh = Math.tan(eye.cam.fov * rad / 2) * 900, wide = (l.wide ?? 5) / 1080 * W / 2;
    const P = Array.from({ length: n + 1 }, (_, i) => { const b = -Math.PI / 2 + (i / n * 2 - 1) * grow * Math.PI; return screen(to.clone().multiplyScalar(Math.cos(a)).addScaledVector(side, Math.sin(a) * Math.cos(b)).addScaledVector(top, Math.sin(a) * Math.sin(b)).transformDirection(back), s.wide); });
    P.forEach((p, i) => { const q = P[Math.max(0, i - 1)], r = P[Math.min(n, i + 1)], dx = r[0] - q[0], dy = r[1] - q[1], k = wide / (Math.hypot(dx, dy) || 1); [[1, 0], [-1, 3]].forEach(([w, o]) => { at[i * 6 + o] = ((p[0] - w * dy * k) / W * 2 - 1) * hh * W / H; at[i * 6 + o + 1] = (1 - (p[1] + w * dx * k) / H * 2) * hh; at[i * 6 + o + 2] = -900; }); }); g.attributes.position.needsUpdate = true;
  } };
}

/** A direction in the camera's frame, as a point on the picture. */
const screen = (d, wide) => { const k = 1 / Math.max(1e-3, 1 - d.z) / wide; return [(d.x * k * H / W * .5 + .5) * W, (.5 - d.y * k * .5) * H]; };
const words = (text, x, y, size, o = {}) => { ctx.font = `${o.weight || 900} ${size}px Inter`; ctx.textAlign = o.align || 'center'; ctx.textBaseline = 'middle'; ctx.lineJoin = 'round'; ctx.letterSpacing = `${size * (o.air ?? -.02)}px`; ctx.save(); ctx.shadowColor = 'rgba(0,0,0,.6)'; ctx.shadowBlur = size * .25; ctx.shadowOffsetY = size * .04; ctx.strokeStyle = 'rgba(4,5,10,.85)'; ctx.lineWidth = size * (o.line ?? .13); ctx.strokeText(text, x, y); ctx.restore(); ctx.fillStyle = o.color || '#fff'; ctx.fillText(text, x, y); };
/** Numbers whose digits stay in their places while they run. */
function digits(text, x, y, size, o = {}) { ctx.font = `800 ${size}px Inter`; ctx.letterSpacing = '0px'; const w = [...text].map(c => /\d/.test(c) ? size * .635 : c === '\u2009' ? size * .22 : ctx.measureText(c).width + size * .02); let a = x - w.reduce((p, q) => p + q, 0) / 2; [...text].forEach((c, i) => { if (c.trim()) words(c, a + w[i] / 2, y, size, { weight: 800, air: 0, ...o }); a += w[i]; }); }

const SHOW = {
  distance: s => [spaced(Math.max(0, s.r - 1) * radius(film.place.suns), 3), 'km'],
  speed: s => [String(Math.round(Math.min(1, speed(s.r)) * 100)), '% of light speed'],
  left: s => [(s.left ?? film.clock.seconds).toFixed(1), 'seconds'],
};
function overlay(t) {
  const k = W / 1080, s = state(t);
  for (const d of film.dials || []) {
    const on = ease((t - d.at) / .18) * (1 - ease((t - d.until) / .18)); if (on < .01) continue; ctx.globalAlpha = on; const [n, unit] = SHOW[d.show] ? SHOW[d.show](s) : [d.show, d.unit || ''], y = H * (d.y ?? .105), big = (d.big ?? 84) * k, warm = d.color || '#ffd9a0';
    words(d.says.toUpperCase(), W / 2, y - big * .82, 34 * k, { weight: 700, air: .16, color: warm, line: .16 }); digits(n, W / 2, y, big, {}); if (unit) words(unit, W / 2, y + big * .74, 36 * k, { weight: 700, air: 0, color: 'rgba(255,255,255,.92)', line: .16 }); ctx.globalAlpha = 1;
  }
  const c = film.captions.find(q => t >= q[0] && t < q[1]); if (c) { const u = clamp((t - c[0]) / .10), z = .82 + .18 * (1 - (1 - u) ** 3); let size = 112 * k; ctx.font = `900 ${size}px Inter`; ctx.letterSpacing = `${-size * .02}px`; const w = ctx.measureText(c[2]).width; if (w > 860 * k) size *= 860 * k / w; ctx.save(); ctx.translate(W / 2, H * along(film.captionAt ?? .79, t)); ctx.scale(z, z); words(c[2], 0, 0, size); ctx.restore(); }
  const f = along(film.black ?? 0, t); if (f > .001) { ctx.fillStyle = `rgba(0,0,0,${f})`; ctx.fillRect(0, 0, W, H); }
}

function draw(t, samples) { eye.shoot(set, t, samples || film.samples, { ex: along(film.light ?? 1, t), veil: along(film.glow ?? 1, t) }); ctx.drawImage(eye.R.domElement, 0, 0); overlay(t); }
window.start = start;
window.frame = async (t, samples) => { draw(t, samples); const b = await new Promise(r => out.toBlob(r, 'image/jpeg', .95)), a = new Uint8Array(await b.arrayBuffer()); let s = ''; for (let i = 0; i < a.length; i += 32768) s += String.fromCharCode.apply(null, a.subarray(i, i + 32768)); return btoa(s); };
window.loaded = true;
