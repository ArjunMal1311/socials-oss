// Shots on a table: a graph that draws itself, a notebook that opens, a note on a nail, photos, a newspaper, a telegraph.
import { T, V, clamp, lerp, ease, out, span, random } from '../lens.js';
import { clad, surface, page, inked, sheet, curl, put, solid, spot, gobo, room, dust, typed, lines } from '../stuff.js';
import { pencil, pen, brass, telegraph, nugget, turn } from '../things.js';
import { print, develop } from './prints.js';

const wobble = (t, k = 1) => V(Math.sin(t * 1.1) * .006 + Math.sin(t * 2.3 + 1) * .003, Math.sin(t * .9 + 2) * .004, Math.cos(t * 1.3) * .006).multiplyScalar(k);
export function tabletop(S, kind, o = {}, w = 13, h = 9) { const m = solid(new T.PlaneGeometry(w, h).rotateX(-Math.PI / 2), clad(S, kind, w, h, { px: 4096, relief: .10, ...o }), false); return m; }
export const lead = (g, w = 3, c = '#2a1c12') => { g.strokeStyle = c; g.lineWidth = w; g.lineCap = g.lineJoin = 'round'; };

/** an old sheet with a graph that draws itself. points: [x, y] from 0 to 1; marks: [x, "text"]; peak: [x, y, "text"] */
function graph(S, f) {
  const L = f.seconds, scene = new T.Scene(), W = 3.1, H = 2.12, pts = f.points; room(S, scene, { by: .25 });
  scene.add(tabletop(S, 'cloth', { tone: f.cloth || [.085, .17, .105], seed: 4, relief: .05 }));
  const ink = page(2480, 1696, (g, w, h, t = 0) => {
    const x0 = 330, x1 = 2230, y0 = 1390, y1 = 560, X = x => lerp(x0, x1, x), Y = y => lerp(y0, y1, y), a = ease(span(t, .1, .9)), k = span(t, .7, L * .66), kk = k < .5 ? 2 * k * k : 1 - 2 * (1 - k) ** 2;
    lead(g, 3.2, 'rgba(110,60,35,.42)'); for (let i = 0; i <= 38; i++) { const x = lerp(x0, x1, i / 38); g.globalAlpha = i % 5 ? .55 : 1; g.beginPath(); g.moveTo(x, y1 - 40); g.lineTo(x, y0); g.stroke(); } for (let i = 0; i <= 20; i++) { const y = lerp(y0, y1 - 40, i / 20); g.globalAlpha = i % 5 ? .55 : 1; g.beginPath(); g.moveTo(x0, y); g.lineTo(x1, y); g.stroke(); } g.globalAlpha = 1;
    g.fillStyle = '#2a1c12'; g.textAlign = 'center'; g.font = '700 142px Book'; g.letterSpacing = '12px'; g.fillText(f.title || '', w / 2, 228); g.letterSpacing = '0px'; g.font = 'italic 500 90px Book'; g.fillText(f.note || '', w / 2, 334);
    lead(g, 11); g.beginPath(); g.moveTo(x0, lerp(y0, y1 - 70, a)); g.lineTo(x0, y0); g.lineTo(lerp(x0, x1 + 40, a), y0); g.stroke();
    g.font = '600 82px Book'; (f.marks || []).forEach(([x, s]) => { g.globalAlpha = span(t, .3 + x * .6, .6 + x * .6); g.fillText(s, X(x), y0 + 104); g.fillRect(X(x) - 3, y0 - 4, 6, 24); }); g.textAlign = 'right'; (f.levels || []).forEach(([y, s]) => { g.globalAlpha = a; g.fillText(s, x0 - 30, Y(y) + 18); g.fillRect(x0 - 16, Y(y) - 3, 22, 6); }); g.globalAlpha = 1;
    // the curve, up to the pen
    const all = []; for (let i = 0; i < pts.length - 1; i++) for (let j = 0; j < 40; j++) { const u = j / 40, p0 = pts[Math.max(0, i - 1)], p1 = pts[i], p2 = pts[i + 1], p3 = pts[Math.min(pts.length - 1, i + 2)], m1 = f.sharp ? 0 : (p2[1] - p0[1]) / 2, m2 = f.sharp ? 0 : (p3[1] - p1[1]) / 2, h = u * u * (3 - 2 * u); all.push([X(lerp(p1[0], p2[0], u)), Y(f.sharp ? lerp(p1[1], p2[1], u) : p1[1] * (1 - h) + p2[1] * h + u * (1 - u) * (1 - u) * m1 - u * u * (1 - u) * m2)]); } all.push([X(pts.at(-1)[0]), Y(pts.at(-1)[1])]);
    const far = all.slice(1).reduce((s, p, i) => (s.push(s[i] + Math.hypot(p[0] - all[i][0], p[1] - all[i][1])), s), [0]), end = far.at(-1) * kk; let n = 0; while (n < far.length - 1 && far[n + 1] < end) n++; const tip = n < all.length - 1 ? [0, 1].map(i => lerp(all[n][i], all[n + 1][i], (end - far[n]) / (far[n + 1] - far[n] || 1))) : all.at(-1), on = [...all.slice(0, n + 1), tip];
    if (kk > 0) { g.save(); g.beginPath(); g.moveTo(on[0][0], y0); on.forEach(p => g.lineTo(...p)); g.lineTo(tip[0], y0); g.clip(); g.fillStyle = f.fill || 'rgba(150,30,20,.13)'; g.fillRect(0, 0, w, h); lead(g, 2.4, f.color || '#8f1d14'); g.globalAlpha = .34; for (let x = -h; x < w; x += 21) { g.beginPath(); g.moveTo(x, y0); g.lineTo(x + h, y0 - h); g.stroke(); } g.restore();
      lead(g, 19, f.color || '#8f1d14'); g.beginPath(); on.forEach((p, i) => g[i ? 'lineTo' : 'moveTo'](...p)); g.stroke(); }
    if (f.peak) { const z = span(t, L * .66, L * .66 + .5); if (z > 0) { const [px, py, s] = f.peak; g.save(); g.globalAlpha = z; lead(g, 6, f.color || '#8f1d14'); g.beginPath(); g.arc(X(px), Y(py), 34, -.6, -.6 + z * 6.6); g.stroke(); g.fillStyle = f.color || '#8f1d14'; g.textAlign = px > .55 ? 'right' : 'left'; g.font = '700 190px Hand'; g.fillText(s, X(px) + (px > .55 ? -64 : 64), Y(py) + 60); g.restore(); } }
  });
  const paper = sheet(W, H, curl(W, H, .13, 5), inked(clad(S, 'paper', W, H, { tone: [.76, .69, .55], age: .75, torn: .75, folds: 1, crumple: .55, seed: 12, relief: .10 }, { side: T.DoubleSide, alphaTest: .5 }), ink.tex)); paper.rotation.y = .045; scene.add(paper);
  const p = pencil(S); put(p, 1.35, .062, .62, Math.PI / 2, 0, .0); p.rotation.set(Math.PI / 2, 0, 0); const holder = new T.Group(); holder.add(p); p.position.set(0, .04, -.6); put(holder, 1.92, 0, .55, 0, -.42, 0); scene.add(holder);
  const pin = solid(new T.SphereGeometry(.05, 24, 16), brass(S)); put(pin, -1.40, .06, -.93); scene.add(pin);
  const key = { light: spot(scene, '#ffe6c4', 235, .62, { soft: .8 }), at: V(-3.6, 4.6, -3.2), to: V(.1, 0, 0), size: .34 }; key.light.map = gobo('window', 9);
  const fill = { light: spot(scene, '#ffe0b8', 26, .7, { soft: 1 }), at: V(-2.4, 5.4, -1.2), to: V(0, 0, 0), size: .6 };
  return { scene, lamps: [key, fill], dome: { by: .42, top: [.62, .78, 1], side: [1, .72, .45], reach: 3.4 }, draw: t => ink.redraw(t),
    view: t => { const k = t / L; return { pos: V(lerp(.35, -.12, k), lerp(3.75, 3.2, k), lerp(1.62, 1.18, k)).add(wobble(t)), look: V(lerp(.05, .06, k), 0, lerp(.06, .0, k)), fov: 38, focus: V(.1, 0, .05), lens: .075, roll: lerp(-.05, -.025, k) }; },
    film: { ex: .98, sat: .90 } };
}

/** a leather notebook that opens by itself. year, line, page2 */
function notebook(S, f) {
  const L = f.seconds, scene = new T.Scene(), w = 1.5, h = 2.05, deep = .22; room(S, scene, { by: .3 });
  scene.add(tabletop(S, 'wood', { tone: f.wood || [.34, .185, .09], plank: 1.35, seed: 3, relief: .13 }));
  const hide = { tone: f.leather || [.21, .085, .035], age: 1, relief: .10, px: 1536 }, cover = clad(S, 'leather', w, h, { ...hide, seed: 5 }), inner = clad(S, 'paper', w, h, { tone: [.62, .48, .31], age: 1, seed: 8, px: 1024 });
  const book = new T.Group(); scene.add(book); put(book, -.08, 0, 0, 0, .06, 0);
  const slab = (m1, m2, ww = w + .09, hh = h + .12, d = .045) => { const s = new T.Shape(), r = .07; s.moveTo(0, -hh / 2); s.lineTo(ww - r, -hh / 2); s.quadraticCurveTo(ww, -hh / 2, ww, -hh / 2 + r); s.lineTo(ww, hh / 2 - r); s.quadraticCurveTo(ww, hh / 2, ww - r, hh / 2); s.lineTo(0, hh / 2); const g = new T.ExtrudeGeometry(s, { depth: d, bevelThickness: .012, bevelSize: .012, bevelSegments: 3 }), p = g.attributes.position, uv = g.attributes.uv; for (let i = 0; i < p.count; i++) uv.setXY(i, clamp(p.getX(i) / ww), clamp(p.getY(i) / hh + .5)); g.rotateX(-Math.PI / 2); return solid(g, m1); };
  const back = slab(cover); book.add(back);
  // the block of pages: its edges show every sheet
  const edge = page(64, 256, (g, a, b) => { const r = random(4); for (let y = 0; y < b; y += 2) { const q = 150 + r() * 80; g.fillStyle = `rgb(${q},${q * .84},${q * .62})`; g.fillRect(0, y, a, 2); } }), em = new T.MeshStandardMaterial({ map: edge.tex, roughness: .95 });
  const lined = (draw, seed) => { const ink = page(1200, 1640, (g, a, b, t = 0) => { lead(g, 2, 'rgba(70,90,120,.32)'); for (let y = 250; y < b - 90; y += 74) { g.beginPath(); g.moveTo(70, y); g.lineTo(a - 70, y); g.stroke(); } draw?.(g, a, b, t); }); const m = inked(clad(S, 'paper', w, h, { tone: [.79, .72, .57], age: .75, seed, crumple: .35, px: 1536, relief: .07 }, { side: T.DoubleSide }), ink.tex, { worn: .22 }); return { m, ink }; };
  const hand = (g, s, x, y, size, k = 1, c = '#1d1a2b', weight = 600) => { g.save(); g.font = `${weight} ${size}px Hand`; g.fillStyle = c; const n = g.measureText(s).width; g.beginPath(); g.rect(x - 30, y - size, (n + 60) * k, size * 1.5); g.clip(); g.fillText(s, x, y); g.restore(); };
  const show = 1.95, right = lined((g, a, b, t) => { const k = ease(span(t, show, show + .9)); g.save(); g.translate(a / 2, 640); g.rotate(-.05); g.font = '700 460px Hand'; const n = g.measureText(f.year).width; hand(g, f.year, -n / 2, 130, 460, k, '#1b1828', 700); lead(g, 12, '#8f1d14'); const u = ease(span(t, show + .8, show + 1.25)); if (u > 0) { g.beginPath(); g.moveTo(-n / 2 - 20, 215); g.quadraticCurveTo(0, 175, lerp(-n / 2 - 20, n / 2 + 40, u), 205); g.stroke(); } g.restore(); (f.lines || []).forEach((s, i) => { g.save(); g.rotate(-.03); hand(g, s, 110, 1080 + i * 148, 118, ease(span(t, show + 1 + i * .45, show + 1.6 + i * .45))); g.restore(); }); }, 21);
  const left = lined((g, a, b) => { g.translate(a, 0); g.scale(-1, 1); (f.left || []).forEach((s, i) => hand(g, s, 100, 330 + i * 148, 104)); }, 27);
  const block = solid(new T.BoxGeometry(w, deep, h), [em, em, em, em, em, em]); block.position.set(w / 2, .045 + deep / 2, 0); book.add(block);
  const swell = (x, k = .05) => k * Math.sin(clamp(x / w) * Math.PI) ** .8 * (1 - x / w * .6), y0 = .045 + deep + .004;
  const top = sheet(w, h, null, right.m, 50, 6); top.position.set(w / 2, 0, 0); book.add(top);
  // the pages that turn: each bends while it flies
  const flying = [0, 1, 2, 3].map(i => { const q = lined(null, 40 + i), m = sheet(w, h, null, i === 3 ? left.m : q.m, 44, 6); book.add(m); m.from = .95 + i * .22; m.long = .85; m.i = i; return m; });
  let puffed = 0; const leaf = (m, a, y) => { const n = 45, bow = Math.sin(a) * .9, seg = w / (n - 1); const X = [0], Y = [0]; for (let i = 1; i < n; i++) { const s = i / (n - 1), th = a + bow * (.5 - s) * 1.2; X.push(X[i - 1] + Math.cos(th) * seg); Y.push(Y[i - 1] + Math.sin(th) * seg); } m.bend((x, z) => { const i = Math.round((x + w / 2) / seg); return [X[i], y + Y[i] + (a < .02 ? swell(X[i]) * puffed : a > 3.12 ? swell(-X[i], .045) : 0), z]; }); };
  const lid = new T.Group(); lid.position.set(-.01, deep + .06, 0); const flap = slab(cover); lid.add(flap); const end = sheet(w - .02, h - .02, null, inner, 2, 2); put(end, w / 2, -.014, 0, Math.PI, 0, 0); lid.add(end); book.add(lid);
  const strap = solid(new T.BoxGeometry(.13, .016, h + .16), clad(S, 'leather', .3, 2, { ...hide, tone: [.10, .04, .02], px: 512 })); strap.position.set(w * .74, .075, 0); lid.add(strap); const stud = solid(new T.SphereGeometry(.05, 24, 14), brass(S)); stud.scale.y = .5; stud.position.set(w * .74, .09, .0); lid.add(stud);
  const spine = solid(new T.CylinderGeometry(.15, .15, h + .12, 30, 1, false, Math.PI, Math.PI), cover); spine.rotation.x = Math.PI / 2; spine.position.set(-.005, .15, 0); spine.scale.set(.55, 1, 1); book.add(spine);
  const p = pen(S), hold = new T.Group(); p.rotation.x = -Math.PI / 2; p.position.set(0, .06, .9); hold.add(p); put(hold, 2.12, 0, -.05, 0, .24, 0); scene.add(hold);
  const pose = t => { const a = ease(span(t, .35, 1.55)), puff = ease(span(a, .35, .8)); puffed = puff; top.bend((x, z) => y0 + swell(x + w / 2) * puff); lid.rotation.z = a * (Math.PI - .02); lid.position.y = lerp(deep + .06, .075, a); lid.position.x = lerp(-.01, -.06, a); flying.forEach(m => { const k = ease(span(t, m.from, m.from + m.long)); leaf(m, .001 + k * 3.1405, k > .5 ? .09 + m.i * .012 : y0 + .012 * (4 - m.i) * (1 - k)); }); };
  const key = { light: spot(scene, '#ffe2bd', 270, .6, { soft: .9 }), at: V(-3.8, 4.7, -2.6), to: V(.2, 0, 0), size: .36 }; key.light.map = gobo('leaves', 21);
  return { scene, lamps: [key], dome: { by: .30, top: [.6, .74, 1], side: [1, .7, .45], reach: 3.6 }, pose, draw: t => right.ink.redraw(t),
    view: t => { const k = ease(t / L * .9 + .05), q = ease(span(t, .3, 2)); return { pos: V(lerp(.62, .34, q), lerp(4.15, 3.55, k), lerp(1.95, 1.45, k)).add(wobble(t)), look: V(lerp(.62, .14, q), .1, lerp(.05, .02, k)), fov: 40, focus: V(.7, .3, .1), lens: .075, roll: lerp(.05, .015, k) }; }, film: { ex: 1.0, sat: .88 } };
}

/** a note that hangs from a nail and sways. title, lines, sign */
function note(S, f) {
  const L = f.seconds, scene = new T.Scene(), W = 1.62, H = 2.15; room(S, scene, { by: .3 });
  const wall = tabletop(S, f.wall || 'wood', { tone: f.tone || [.47, .235, .085], plank: 1.7, seed: 6, relief: .14 }); wall.rotation.x = Math.PI / 2; scene.add(wall);
  const ink = page(1400, 1858, (g, w, h) => {
    g.textAlign = 'center'; g.fillStyle = '#1d140d'; g.font = '110px Script'; g.font = '700 205px Hand'; g.fillText(f.title, w / 2, 410); lead(g, 7, '#1d140d'); g.beginPath(); g.moveTo(w / 2 - 330, 455); g.quadraticCurveTo(w / 2, 425, w / 2 + 340, 448); g.stroke();
    g.textAlign = 'left'; g.font = '600 158px Hand'; (f.lines || []).forEach((s, i) => { g.save(); g.translate(180, 660 + i * 184); g.rotate((i % 2 ? .008 : -.010)); g.fillText(s, 0, 0); g.restore(); });
    if (f.sign) { g.fillStyle = '#8f1d14'; g.font = '700 220px Hand'; g.save(); g.translate(w / 2 + 40, h - 185); g.rotate(-.06); g.textAlign = 'center'; g.fillText(f.sign, 0, 0); g.restore(); }
  });
  const m = inked(clad(S, 'paper', W, H, { tone: [.83, .73, .54], age: .85, torn: 1, folds: 2, crumple: .7, seed: 31, relief: .13 }, { side: T.DoubleSide, alphaTest: .5 }), ink.tex);
  const hang = new T.Group(), body = sheet(W, H, null, m, 40, 60); body.rotation.x = Math.PI / 2; body.position.y = -H / 2 + .16; hang.add(body); hang.position.set(0, .98, .12); scene.add(hang);
  const nail = new T.Group(), iron = clad(S, 'metal', 1, 1, { tone: [.22, .2, .19], age: 1, px: 512 }); nail.add(put(solid(turnNail(), iron), 0, 0, 0, Math.PI / 2 - .35, 0, 0)); nail.position.set(0, .98, .02); scene.add(nail);
  const pose = t => { const s = Math.sin(t * 2 * Math.PI / L * 2) * .62 + Math.sin(t * 2 * Math.PI / L * 3 + 1) * .25; hang.rotation.z = -.03 + s * .125; const breeze = .5 + .5 * Math.sin(t * 2 * Math.PI / L * 3 + .6); body.bend((x, z) => { const v = z / H + .5, u = x / W; return .02 + (v * v) * (.10 + .16 * breeze) * (1 + .5 * Math.sin(u * 3 + t * 2 * Math.PI / L * 2)) + .10 * Math.abs(u) ** 2.2 * (.5 + v) + .02 * Math.sin(u * 7 + v * 4); }); };
  const key = { light: spot(scene, '#ffd6a4', 235, .58, { soft: .9 }), at: V(-3.4, 2.9, 4.2), to: V(.1, -.1, 0), size: .22 }; key.light.map = gobo('window', 3);
  return { scene, lamps: [key], dome: { by: .26, top: [1, .85, .65], side: [.8, .7, .6], reach: 3 }, pose,
    view: t => { const k = t / L; return { pos: V(lerp(.75, .30, k), lerp(-.25, .05, k), lerp(3.75, 3.35, k)).add(wobble(t)), look: V(.02, lerp(.0, .02, k), 0), fov: 38, focus: V(0, 0, .2), lens: .08, roll: lerp(-.02, .015, k) }; }, film: { ex: 1.0, sat: .95 } };
}
const turnNail = () => new T.LatheGeometry([[0, .26], [.055, .255], [.062, .24], [.05, .225], [.02, .215], [.018, 0], [.016, -.3], [0, -.3]].map(([r, y]) => new T.Vector2(r, y)), 24);


/** old photographs that slide over a dark table, one after the other. photos: [{ kind | file, at, caption }] */
async function photos(S, f) {
  const L = f.seconds, scene = new T.Scene(); room(S, scene, { by: .35 }); const list = [];
  for (let i = 0; i < f.photos.length; i++) list.push(await print(S, f.photos[i], { w: 2.5, h: 1.76, seed: i + 2, bend: .06 }));
  scene.add(tabletop(S, 'wood', { tone: [.085, .066, .052], plank: 1.5, seed: 9, relief: .12 }));
  const r = random(f.seed || 12), rest = list.map((m, i) => ({ x: i * 1.95, z: (i % 2 ? .22 : -.16) + (r() - .5) * .15, a: (i % 2 ? .10 : -.09) + (r() - .5) * .06, from: i * (L * .72 / list.length) - .32 })); list.forEach(m => scene.add(m));
  const pose = t => list.forEach((m, i) => { const q = rest[i], k = out(span(t, q.from, q.from + .75)); m.visible = t > q.from; m.position.set(lerp(q.x + 4.6, q.x, k), .045 * i + (1 - k) * .30, lerp(q.z + .9, q.z, k)); m.rotation.set(0, lerp(q.a - .9, q.a, k), 0); });
  const key = { light: spot(scene, '#fff0da', 250, .62, { soft: .9 }), at: V(-3, 4.8, -2.6), to: V(1, 0, 0), size: .34 }, end = (list.length - 1) * 1.95;
  const cam = t => lerp(.1, end - .35, ease(t / L) * .55 + t / L * .45);
  return { scene, lamps: [key], dome: { by: .24, top: [.7, .82, 1], side: [1, .85, .7], reach: 5 }, pose: t => { pose(t); const x = cam(t); key.at = V(x - 3.2, 4.8, -2.6); key.to = V(x + .3, 0, 0); },
    view: t => { const x = cam(t), k = t / L; return { pos: V(x - .15, lerp(3.35, 3.0, k), 1.75).add(wobble(t)), look: V(x + .12, 0, .05), fov: 38, lens: .08, focus: V(x, 0, .05), roll: lerp(.05, -.02, k) }; }, film: { ex: 1.12, sat: .55, contrast: .38, ...(f.film || {}) } };
}

/** a newspaper that lands on the table; the camera goes to the headline. paper, date, headline, sub, body: ["..."], photo */
async function newspaper(S, f) {
  const L = f.seconds, scene = new T.Scene(), W = 3.1, H = 4.1; room(S, scene, { by: .3 }); const pic = f.photo ? await develop(S, f.photo, 1200, 760) : null;
  scene.add(tabletop(S, 'wood', { tone: [.20, .105, .055], plank: 1.5, seed: 27, relief: .12 }));
  const ink = page(2325, 3075, (g, w, h) => {
    g.fillStyle = '#16120e'; g.textAlign = 'center'; const m = 120; let z = 330; do { g.font = `900 ${z}px News`; z -= 8; } while (g.measureText(f.paper).width > w - 2 * m - 40); g.fillText(f.paper, w / 2, 330); g.fillRect(m, 392, w - 2 * m, 7); g.fillRect(m, 474, w - 2 * m, 4); g.font = '600 46px Book'; g.textAlign = 'left'; g.fillText(f.left || 'No. 48', m, 450); g.textAlign = 'center'; g.fillText(f.date, w / 2, 450); g.textAlign = 'right'; g.fillText(f.right || 'Late edition', w - m, 450);
    g.textAlign = 'center'; const head = [].concat(f.headline); let y = 480; for (const s of head) { let q = 300; do { g.font = `900 ${q}px News`; q -= 6; } while (g.measureText(s).width > w - 2 * m); y += q * 1.02; g.fillText(s, w / 2, y); } y += 96; g.font = 'italic 500 78px Book'; if (f.sub) { g.fillText(f.sub, w / 2, y); y += 40; } g.fillRect(m, y, w - 2 * m, 4); y += 34;
    const col = (w - 2 * m - 80) / 3, x = i => m + i * (col + 40); if (pic) { const pw = 2 * col + 40, ph = pw * .62; g.drawImage(pic, x(0), y, pw, ph); const a = g.getImageData(x(0) | 0, y | 0, pw | 0, ph | 0), D = a.data, R = pw | 0; for (let j = 0; j < (ph | 0); j++) for (let i = 0; i < R; i++) { const u = (i + j) * .7071, v = (i - j) * .7071, d = .5 + .25 * (Math.cos(u * 1.05) + Math.cos(v * 1.05)), k = 4 * (j * R + i), l = D[k] / 255, q = clamp((l * 1.12 - d) * 2.4 + .62); D[k] = lerp(26, 250, q); D[k + 1] = lerp(21, 246, q); D[k + 2] = lerp(16, 238, q); } g.putImageData(a, x(0) | 0, y | 0); g.textAlign = 'left'; g.font = 'italic 500 48px Book'; g.fillText(f.caption || '', x(0), y + ph + 58); var low = y + ph + 128; }
    g.textAlign = 'left'; const text = (f.body || []).join(' '), W3 = text.split(/\s+/); g.font = '500 47px Book'; const lead1 = 58; let k = 0; const fill = (i, y0, y1) => { let yy = y0; while (yy < y1) { let row = []; while (g.measureText([...row, W3[k % W3.length]].join(' ')).width < col) row.push(W3[k++ % W3.length]); const gap = (col - row.reduce((s, q) => s + g.measureText(q).width, 0)) / Math.max(1, row.length - 1); let xx = x(i); for (const q of row) { g.fillText(q, xx, yy); xx += g.measureText(q).width + gap; } yy += lead1; } }; fill(2, y + 44, h - 130); fill(0, (low || y) + 30, h - 130); fill(1, (low || y) + 30, h - 130); g.globalAlpha = .5; for (const i of [1, 2]) g.fillRect(x(i) - 21, i === 2 ? y : (low || y), 2, h - 130 - (i === 2 ? y : (low || y))); g.globalAlpha = 1;
  });
  const m = inked(clad(S, 'paper', W, H, { tone: [.78, .71, .58], age: .6, torn: .16, folds: 2, crumple: .5, seed: 61, px: 3072, relief: .08 }, { side: T.DoubleSide, alphaTest: .5 }), ink.tex, { worn: .16, run: .0005 }), page1 = sheet(W, H, null, m, 50, 66), under = sheet(W, H, curl(W, H, .05, 8), clad(S, 'paper', W, H, { tone: [.66, .59, .47], age: .7, torn: .16, seed: 62, px: 1024 }, { side: T.DoubleSide, alphaTest: .5 }), 30, 40), all = new T.Group(); under.rotation.y = .018; under.position.set(.02, 0, .03); page1.position.y = .02; all.add(under, page1); scene.add(all); const rest = curl(W, H, .10, 6);
  const pose = t => { const k = out(span(t, -.42, .62)), land = clamp((t - .15) / .75), flap = Math.sin(land * 11) * Math.exp(-land * 5) * (1 - land) * .10; all.position.set(lerp(3.8, 0, k), (1 - k) ** 1.4 * 1.5, lerp(2.2, .55, k)); all.rotation.set((1 - k) * -.35, lerp(1.25, .035, k), (1 - k) * .28); page1.bend((x, z) => rest(x, z) + .03 + Math.abs(flap) * (Math.abs(x / W) * 2) ** 2 * 1.6 + (1 - k) * .35 * Math.sin((x / W + .5) * 3.1)); };
  const key = { light: spot(scene, '#ffe0b4', 330, .60, { soft: .9 }), at: V(-3.6, 4.9, -3.0), to: V(.1, 0, 0), size: .32 }; key.light.map = gobo('window', 31);
  return { scene, lamps: [key], dome: { by: .36, top: [.72, .84, 1], side: [1, .78, .55], reach: 4.5 }, pose,
    view: t => { const k = ease(t / L); return { pos: V(lerp(.25, -.08, k), lerp(4.1, 2.75, k), lerp(1.55, .42, k)).add(wobble(t)), look: V(lerp(.05, .0, k), 0, lerp(-.05, -.47, k)), fov: 38, lens: .06, focus: V(0, .05, -.5), roll: lerp(-.05, -.015, k), keep: .8 }; }, film: { ex: 1.05, sat: .86, ...(f.film || {}) } };
}

/** a telegraph key that taps, with the paper strip running past. message (sent in Morse), card: ["...", "..."] */
const MORSE = { A: '.-', B: '-...', C: '-.-.', D: '-..', E: '.', F: '..-.', G: '--.', H: '....', I: '..', J: '.---', K: '-.-', L: '.-..', M: '--', N: '-.', O: '---', P: '.--.', Q: '--.-', R: '.-.', S: '...', T: '-', U: '..-', V: '...-', W: '.--', X: '-..-', Y: '-.--', Z: '--..', 0: '-----', 1: '.----', 2: '..---', 3: '...--', 4: '....-', 5: '.....', 6: '-....', 7: '--...', 8: '---..', 9: '----.' };
export const beats = s => { const o = []; let t = 0; for (const c of s.toUpperCase()) { if (c === ' ') { t += 4; continue; } for (const x of MORSE[c] || '') { const d = x === '-' ? 3 : 1; o.push([t, t + d]); t += d + 1; } t += 2; } return o; };
function wire(S, f) {
  const L = f.seconds, scene = new T.Scene(); room(S, scene, { by: .8 }); scene.add(tabletop(S, 'wood', { tone: [.26, .13, .06], plank: 1.6, seed: 33, relief: .12 }));
  const k = telegraph(S); put(k, -.15, 0, -.1, 0, .32, 0); scene.add(k); const code = beats(f.message || 'HELLO'), unit = .072, now = t => (t + .25) / unit;
  // the strip: every mark leaves the key and runs to the left
  const tape = page(4096, 128, (g, w, h, t = 0) => { g.fillStyle = '#17110c'; for (const [a, b] of code) for (let q = -1; q < 2; q++) { const n = now(t), all = code.at(-1)[1] + 8, x1 = (n - a - q * all) * 30, x0 = (n - b - q * all) * 30; if (n < a + q * all) continue; g.beginPath(); g.roundRect(w - x1, h * .36, Math.max(4, Math.min(x1, x1 - Math.max(0, x0))), h * .28, 12); g.fill(); } });
  const path = new T.CatmullRomCurve3([V(-9, .03, 1.42), V(-5, .03, 1.30), V(-3, .035, 1.18), V(-1.4, .10, 1.10), V(-.2, .05, 1.06), V(1.1, .16, .98), V(1.9, .55, .86), V(2.35, .62, .74)]), n = 260, g = new T.BufferGeometry(), pos = [], uv = [], ix = []; for (let i = 0; i <= n; i++) { const p = path.getPointAt(i / n); pos.push(p.x, p.y, p.z - .125, p.x, p.y, p.z + .125); uv.push(i / n, 1, i / n, 0); if (i < n) ix.push(i * 2, i * 2 + 1, i * 2 + 2, i * 2 + 1, i * 2 + 3, i * 2 + 2); } g.setAttribute('position', new T.Float32BufferAttribute(pos, 3)); g.setAttribute('uv', new T.Float32BufferAttribute(uv, 2)); g.setIndex(ix); g.computeVertexNormals();
  scene.add(solid(g, inked(clad(S, 'paper', 11, .25, { tone: [.86, .78, .60], age: .4, seed: 5, px: 4096, relief: .05 }, { side: T.DoubleSide }), tape.tex, { worn: .12, run: .0002 })));
  const m = brass(S, { age: .3 }), reel = new T.Group(); reel.add(put(solid(new T.CylinderGeometry(.52, .52, .24, 64), new T.MeshStandardMaterial({ color: '#cdb98d', roughness: .9 })), 0, 0, 0, Math.PI / 2), put(solid(new T.CylinderGeometry(.13, .13, .42, 28), m), 0, 0, 0, Math.PI / 2)); for (const z of [-.15, .15]) { reel.add(put(solid(new T.TorusGeometry(.66, .035, 14, 72), m), 0, 0, z)); for (let i = 0; i < 6; i++) { const a = i * Math.PI / 3; reel.add(put(solid(new T.CylinderGeometry(.02, .02, .60, 10), m), Math.cos(a) * .36, Math.sin(a) * .36, z, 0, 0, a + Math.PI / 2)); } } reel.position.set(2.62, .98, .72); scene.add(reel, put(solid(new T.BoxGeometry(.12, 1.0, .10), m), 2.62, .5, .42), put(solid(new T.BoxGeometry(1.0, .09, .9), new T.MeshStandardMaterial({ color: '#1a0f08', roughness: .4 })), 2.62, .045, .62));
  if (f.card) { const c = page(1100, 720, (g, w, h) => { lead(g, 5, '#3a2a1a'); g.strokeRect(46, 46, w - 92, h - 92); f.card.forEach((s, i) => typed(g, s, 104, 210 + i * 130, i ? 72 : 92)); }); const q = sheet(1.65, 1.08, curl(1.65, 1.08, .06, 4), inked(clad(S, 'paper', 1.65, 1.08, { tone: [.84, .75, .56], age: .7, seed: 71, px: 1024 }), c.tex)); q.scale.setScalar(1.25); put(q, -1.62, .0, -1.28, 0, .20, 0); scene.add(q); }
  const motes = dust(120, [-3, .2, -1.6, 6, 2.2, 3], { size: .008, by: 1.2 }); scene.add(motes);
  const key = { light: spot(scene, '#ffcf95', 230, .60, { soft: .8 }), at: V(-2.8, 4.0, -2.8), to: V(0, .1, .2), size: .26 }, rim = { light: spot(scene, '#a9c6ff', 60, .6, { soft: 1 }), at: V(3.8, 2.6, -2.8), to: V(0, .3, 0), size: .4 }; key.light.map = gobo('window', 6);
  return { scene, lamps: [key, rim], dome: { by: .22, top: [.7, .82, 1], side: [1, .75, .5], reach: 4 }, draw: t => tape.redraw(t), pose: t => { const all = code.at(-1)[1] + 8, u = now(t) % all; let d = 0; for (const [a, b] of code) d = Math.max(d, clamp((u - a) * 2.4 + .5) * clamp((b - u) * 2.4 + .5)); k.press(d); reel.rotation.z = t * 2.2; motes.pose(t); },
    view: t => { const q = t / L; return { pos: V(lerp(-2.25, -1.35, q), lerp(1.75, 1.42, q), lerp(3.65, 3.25, q)).add(wobble(t)), look: V(lerp(-.45, -.25, q), .22, .30), fov: 36, lens: .075, focus: V(-.55, .4, .35), roll: lerp(.03, 0, q), keep: .66 }; }, film: { ex: 1.12, sat: 1.0 } };
}
export const SHOTS = { graph, notebook, note, photos, newspaper, wire };
