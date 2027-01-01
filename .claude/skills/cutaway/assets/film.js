// Plays a scene file. film.py has already turned every "when the voice says ..." into seconds, so here is only: what does second t look like?
import * as T from 'three';
import { V, clamp, lerp, ease, along, glide, random, studio } from './lens.js';
import { makeGround, makeGrass, makeBits, dug, HOLES } from './ground.js';
import { house, tree, hedge, bush, fence, behind, leaves, path, sky } from './garden.js';
import { THINGS, pipe, water, leak, crumbs, dust, rain, arrow } from './things.js';
import { cutRoof, drop } from './fall.js';

let film, eye, set, out, ctx, W, H, S = {};
const span = (a, t, soft = .25) => ease((t - a.at) / soft) * (1 - ease((t - (a.until ?? 1e9)) / soft));

/** The holes at second t, always in the same places of the list. */
function holesAt(t) {
  const list = [];
  for (const a of film.acts) {
    if (a.do === 'hollow') { const [rx, ry, rz] = along(a.grow, t), [x, y] = along(a.place, t); list.push({ id: a.id, x, y, rx, ry, rz, box: a.box ?? 2.3, rough: Math.min(a.rough ?? .12, rx * .3) }); }
    if (a.do === 'gap') list.push({ id: a.id, gap: true, x: a.place[0], y: a.place[1], rx: a.wide / 2, ry: a.high / 2, rz: a.back ?? .5, box: 2, rough: a.rough ?? .05 });
    if (a.do === 'dig') { const deep = along(a.deep, t); list.push(deep > .01 ? { id: a.id, x: a.x, y: (.5 - deep) / 2, rx: a.wide / 2, ry: (.5 + deep) / 2, rz: a.back, box: a.box ?? 7, rough: a.rough ?? .05 } : null); }
    if (a.do === 'collapse') { const h = S.after; list.push(t >= a.at && h ? h : null); }
  }
  for (const o of S.things || []) if (o.spec.pocket && !(t < (o.spec.from ?? -1) || t >= (o.spec.until ?? 1e9))) { const [x, y, z] = along(o.place, t), [w, h, d] = o.size; list.push(y < -.02 ? { x, y: y + h / 2, rx: w / 2 + .05, ry: h / 2 + .05, rz: d + .1 - z - d / 2, box: 14, rough: .015 } : null); }
  return list;
}
const floorOf = holes => (x, z) => {   // the lowest open point under x, z; a narrow gap doesn't count, things only trickle into it
  let y = 99; for (const h of holes) if (h && h.rx > .02 && !h.gap) { const s = Math.abs((x - h.x) / h.rx) ** h.box + Math.abs(z / h.rz) ** h.box; if (s < 1) y = Math.min(y, h.y - h.ry * (1 - s) ** (1 / h.box)); } return y > 90 ? -99 : y;
};

async function start(data) {
  film = data; W = film.w; H = film.h; const gl = document.getElementById('gl'), o = document.getElementById('out'); gl.width = o.width = W; gl.height = o.height = H; out = o; ctx = o.getContext('2d'); await document.fonts.load('900 80px Inter');
  eye = studio(gl, W, H); const scene = new T.Scene(), g = makeGround(scene, film.ground), y = film.garden, act = k => film.acts.filter(a => a.do === k);
  S = { scene, g, things: [], arrows: [], after: null }; const sunAt = y.sun || [-9, 13, 13]; S.sky = sky(scene, eye.R, { sun: sunAt });
  if (film.acts.filter(a => ['hollow', 'gap', 'dig', 'collapse'].includes(a.do)).length + (film.things || []).filter(t => t.pocket).length > HOLES) throw new Error(`more than ${HOLES} holes`);

  // the garden
  if (y.house !== false) house(scene, y.house || {});
  if (y.tree !== false) tree(scene, y.tree || {});
  if (y.fence !== false) { const c = y.fence || {}; fence(scene, [-9.5, -9.4], [9.5, -9.4], c); fence(scene, [-4.9, -9.4], [-4.9, -1.0], c); }
  if (y.hedge !== false) hedge(scene, 5.4, 5.9, -2.6, 1.0, 31, 5200);
  if (y.beds !== false) { for (const [x, R, s, f] of [[-3.7, .34, 71, ['#e8edf2', '#ffffff']], [-2.75, .30, 72, 0], [-1.75, .30, 73, ['#c03048', '#ef7f95']], [1.75, .32, 74, 0], [2.55, .34, 75, ['#e2a52a', '#ffd968']], [3.3, .32, 76, 0]]) bush(scene, x, -4.45 - (x > 0 ? .75 : 0) + (x < 0 ? .15 : 0), R, s, f); }
  if (y.daisies !== false) { const r = random(83), at = []; while (at.length < 150) { const x = (r() * 2 - 1) * 5, z = -.3 - r() * 4.2; if (Math.abs(x) > 3.1 || z < -4) at.push([x, .075 + .02 * r(), z, .017]); } leaves(scene, at, 1500, .030, ['#ffffff', '#f3efe2'], 84, .3); leaves(scene, at.map(a => [a[0], a[1] + .008, a[2], .006]), 450, .014, ['#f0b323', '#d99a10'], 85); }
  behind(scene); const slabs = y.path === false ? [] : path(scene, ...(y.path || [[.42, -4.55], [-2.35, -.55], 7]), g);
  S.slabs = slabs.map(m => ({ group: m, size: [m.userData.w, .07, m.userData.d], home: m.position.clone(), turn: m.quaternion.clone(), balls: [-1, 1].flatMap(a => [-1, 1].map(b => ({ p: V(a * (m.userData.w / 2 - .05), 0, b * (m.userData.d / 2 - .05)), r: .04 }))) }));

  // things, by what the scene calls them
  for (const spec of film.things || []) {
    if (spec.is === 'pipe') { pipe(scene, spec); continue; }
    const made = THINGS[spec.is](spec); scene.add(made.group); S.things.push({ ...made, spec, place: spec.at, turn: (spec.turn || [0, 0, 0]).map(d => d * Math.PI / 180) });
  }

  // the moment the roof lets go: work it all out before the first frame
  const c = act('collapse')[0]; let lumpOf = () => -1; S.lumps = [];
  if (c) {
    const before = holesAt(c.at).find(h => h && h.id === c.under), [ox, wide, back] = c.open; S.after = { id: 'throat', x: ox, y: before.y * .5, rx: wide / 2, ry: Math.abs(before.y) * .5 + .62, rz: back, box: 2.7, rough: .24 };
    const lumps = cutRoof(before, S.after, g.lawnY, c.lumps ?? 17, c.seed ?? 8), free = holesAt(c.at + .001).filter(Boolean), inside = (x, z) => -z < dug([S.after], x, -.012);
    // the lists differ in their place, and the place shifts the rough edge a little: use the same place as the shader
    const placed = holesAt(c.at + .001), k = placed.indexOf(S.after), only = placed.map((h, i) => i === k ? h : null); S.inside = (x, z) => -z < dug(only, x, -.012);
    for (const l of lumps) { const m = new T.Mesh(l.geometry, g.lumpSkin); m.castShadow = m.receiveShadow = true; m.frustumCulled = false; scene.add(m); l.group = m; const d = Math.hypot(l.site[0] - ox, l.site[1] + back * .35) / Math.max(wide, back); l.at = .02 + d * .34; }
    const roll = (q, x, z) => { const dx = ox - x, dz = -back * .4 - z, l = Math.hypot(dx, dz), v = q.spec.push ?? 1.1, R = q.size[1] / 2; return { at: q.spec.falls - c.at, spin: [dz / l * v / R, 0, -dx / l * v / R], push: V(dx / l * v, 0, dz / l * v) }; };   // a thing that waits at the edge and goes in later
    const extra = [...S.things.filter(q => { const [x, py, z] = along(q.place, c.at); return py > -.05 && (q.spec.falls !== undefined || S.inside(x, z)); }).map(q => { const [x, py, z] = along(q.place, c.at); return Object.assign(q, { c: V(x, py + g.lawnY(x, z), z), q: new T.Quaternion().setFromEuler(new T.Euler(...q.turn)), at: .06, mass: .10 * q.size[0], spin: [.25, .1, -.5], ...(q.spec.falls === undefined ? {} : roll(q, x, z)) }); }), ...S.slabs.filter(q => S.inside(q.home.x, q.home.z)).map(q => Object.assign(q, { c: q.home, q: q.turn, at: .10, mass: .05 }))].map(q => { const mid = q.balls.reduce((a, b) => a.add(b.p), V()).multiplyScalar(1 / q.balls.length); q.mid = mid; q.c = q.c.clone().add(mid.clone().applyQuaternion(q.q)); q.balls = q.balls.map(b => ({ p: b.p.clone().sub(mid), r: b.r })); q.sizeR = Math.max(...q.size) / 2.4; return q; });
    const bodies = [...lumps, ...extra.map(q => { const b = { c: q.c, q: q.q, balls: q.balls, size: q.sizeR, at: q.at, mass: q.mass, spin: q.spin, push: q.push }; q.body = b; return b; })];
    drop(bodies, free, g.lawnY, Math.min(film.seconds - c.at + .2, 10)); S.lumps = lumps; S.fallen = extra; S.c = c;
    lumpOf = (x, z) => { if (!S.inside(x, z - .16) || !S.inside(x - .15, z - .05) || !S.inside(x + .15, z - .05)) return -1; let b = -1, d = 9; lumps.forEach((l, i) => { const q = Math.hypot(l.site[0] - x, l.site[1] - z); if (q < d) { d = q; b = i; } }); return b; };
    const end = bodies.map(b => ({ b, ...b.track(3) })), balls = end.filter(e => e.b.geometry).flatMap(e => e.b.balls.map(q => ({ p: q.p.clone().applyQuaternion(e.q).add(e.p), r: q.r }))), bowl = floorOf(free);
    const rest = (x, z) => { let y = bowl(x, z); if (y < -90) y = g.lawnY(x, z); for (const q of balls) { const d = Math.hypot(q.p.x - x, q.p.z - z); if (d < q.r) y = Math.max(y, q.p.y + Math.sqrt(q.r * q.r - d * d)); } return y; };
    S.rest = rest; S.crumbs = crumbs(scene, g, { at: c.at, throat: S.after, hollow: before, rest }); S.dust = dust(scene, { at: c.at + .10, x: ox, wide: wide * .5, back, low: before.y - before.ry * .3, by: c.dust ?? 1 });
  }
  const n = Math.max(1, S.lumps.length), tex = new T.DataTexture(new Float32Array(n * 4 * 4), 4, n, T.RGBAFormat, T.FloatType); g.u.lumps.value = tex; g.u.lumpN.value = n; S.tex = tex;
  const front = y.house === false ? -99 : (y.house?.at?.[1] ?? -5.6);
  makeGrass(scene, g, { free: (x, z) => z > front + .9 && !S.slabs.some(q => Math.abs(x - q.home.x) < q.size[0] / 2 && Math.abs(z - q.home.z) < q.size[2] / 2), lump: lumpOf, thick: y.grass ?? 1 });
  S.bits = makeBits(scene, g, film.ground); S.bits.plan(holesAt, film.seconds);
  S.leaks = act('leak').map(a => ({ a, pose: leak(scene, { ...a, at: a.from }) })); S.rain = act('rain').length ? rain(scene) : null; S.arrows = act('arrow').map(a => ({ a, pose: arrow(scene, a) })); if (act('water').length) S.water = water(scene, g);

  // the light: one sun, one lamp that stands for the whole sky
  const lamp = (color, power, size) => { const l = new T.DirectionalLight(color, power); l.castShadow = true; l.shadow.mapSize.set(size, size); l.shadow.bias = -.0005; l.shadow.normalBias = .018; scene.add(l, l.target); return l; };
  const sun = lamp('#ffeccc', 4.0, 3072), air = lamp('#cfe0ff', 1.8, 1536); Object.assign(sun.shadow.camera, { left: -9, right: 9, top: 9.5, bottom: -8.5, near: 1, far: 60 }); Object.assign(air.shadow.camera, { left: -11, right: 11, top: 11, bottom: -11, near: 1, far: 60 });
  const back = new T.HemisphereLight('#bcd3f2', '#8a6a48', .52); scene.add(back);
  set = { scene, sun: { light: sun, at: sunAt, size: .75 }, sky: { light: air, tint: d => { const k = clamp(d[1]), w = clamp(d[0] * -.45 + d[2] * .45 + .35); return [lerp(.95, .62, k) + .35 * w, lerp(.98, .78, k) + .22 * w, 1.05]; } }, pose };
  return { cues: film.acts.length, lumps: S.lumps.length };
}

function pose(t) {
  const { g } = S, holes = holesAt(t), floor = S.c && t > S.c.at + .8 ? S.rest : floorOf(holes), wet = [], bare = [], sag = { x: 0, z: 0, r: 1, by: 0 };
  for (const a of film.acts) {
    if (a.do === 'wet') wet.push({ x: a.place[0], y: a.place[1], z: a.place[2] ?? 0, r: Array.isArray(a.r) ? along(a.r, t) : a.r, by: a.by === undefined ? 1 : along(a.by, t) });
    if (a.do === 'sag') Object.assign(sag, { x: a.place[0], z: a.place[1], r: a.r, by: S.c && t >= S.c.at ? 0 : along(a.by, t) });
    if (a.do === 'dig') { const m = Math.max(...a.deep.filter(r => r[0] <= t).map(r => r[1]), along(a.deep, t)); if (m > .02) bare.push({ x: a.x, z: 0, rx: a.wide / 2 + .05, rz: a.back + .05, by: 1 }); }
  }
  g.set(holes, sag, wet, bare, t); S.sky.uniforms.t.value = t; const live = holes.map(h => h || null);
  S.bits.pose(t, live, floorOf(holes));
  for (const o of S.things) { o.group.visible = t >= (o.spec.from ?? -1) && t < (o.spec.until ?? 1e9); if (o.body && t >= S.c.at) continue; const [x, y, z] = along(o.place, t); o.group.position.set(x, y + (y > -.02 ? g.lawnY(x, z) : 0), z); o.group.rotation.set(...o.turn); }
  if (S.c) {
    const on = t >= S.c.at, u = t - S.c.at, d = S.tex.image.data, m = new T.Matrix4(), b = new T.Matrix4();
    S.lumps.forEach((l, i) => { l.group.visible = on; if (on) { const k = l.track(u); l.group.position.copy(k.p); l.group.quaternion.copy(k.q); m.compose(k.p, k.q, V(1, 1, 1)).multiply(b.makeTranslation(-l.c.x, -l.c.y, -l.c.z)); } else m.identity(); const e = m.elements; for (let r = 0; r < 3; r++) for (let q = 0; q < 4; q++) d[i * 16 + r * 4 + q] = e[r + q * 4]; }); S.tex.needsUpdate = true;
    for (const o of S.fallen) if (on) { const k = o.body.track(u); o.group.quaternion.copy(k.q); o.group.position.copy(k.p).sub(o.mid.clone().applyQuaternion(k.q)); } else if (o.home) { o.group.position.copy(o.home); o.group.quaternion.copy(o.turn); }
    S.crumbs(t); S.dust(t);
  }
  for (const { a, pose: p } of S.leaks) p(t, along(a.by ?? 1, t) * span(a, t), S.c && t > S.c.at ? null : holes.find(h => h && h.id === a.into), floor);
  if (S.water) { const w = film.acts.filter(a => a.do === 'water').find(a => t >= a.at && t < (a.until ?? 1e9)); w ? S.water.set(along(w.level, t), w.from, w.to) : S.water.set(-99); }
  if (S.rain) S.rain(t, film.acts.filter(a => a.do === 'rain').reduce((s, a) => Math.max(s, span(a, t, .5) * (a.by ?? 1)), 0));
  for (const { a, pose: p } of S.arrows) { const every = a.every ?? 1.4, k = ((t - a.at) % every) / every, run = a.still ? ease((t - a.at) / .5) : k * 1.35; p(a.still ? 0 : Math.max(0, run - .55), Math.min(1, run), span(a, t) * (a.still ? 1 : 1 - ease((k - .85) / .15)) * (t >= a.at ? 1 : 0)); }
}

function view(t) {
  const [x, y, z, lx, ly, lz, fov] = glide(film.camera, t), pos = V(x, y, z), look = V(lx, ly, lz); let roll = 0;
  pos.x += .035 * Math.sin(t * .9) + .012 * Math.sin(t * 2.3 + 1); pos.y += .025 * Math.sin(t * 1.1 + 2);
  for (const a of film.acts) if (a.do === 'collapse' || a.do === 'shake') { const u = t - a.at, k = u > 0 ? (a.shake ?? 1) * (Math.exp(-u * 2.6) + .5 * Math.exp(-((u - .75) ** 2) * 14)) : 0; look.x += k * .075 * Math.sin(u * 53); look.y += k * .10 * Math.sin(u * 61 + 1); roll += k * .0065 * Math.sin(u * 47 + 2); }
  const focus = film.focus ? along(film.focus, t) : Math.max(1, pos.z / Math.max(.2, pos.z - look.z) * pos.distanceTo(look)); return { pos, look, fov, roll, focus, lens: film.lens ?? .028, ex: film.light ?? 1 };
}

const words = (text, x, y, size, o = {}) => { ctx.font = `900 ${size}px Inter`; ctx.textAlign = o.align || 'center'; ctx.textBaseline = 'middle'; ctx.lineJoin = 'round'; ctx.letterSpacing = `${-size * .02}px`; ctx.save(); ctx.shadowColor = 'rgba(0,0,0,.55)'; ctx.shadowBlur = size * .22; ctx.shadowOffsetY = size * .05; ctx.strokeStyle = 'rgba(12,9,6,.92)'; ctx.lineWidth = size * .15; ctx.strokeText(text, x, y); ctx.restore(); ctx.fillStyle = o.color || '#fff'; ctx.fillText(text, x, y); };
function overlay(t) {
  const k = W / 1080;
  for (const a of film.acts) if (a.do === 'label') { const on = span(a, t, .2); if (on < .01) continue; const p = V(...a.to).project(eye.cam), x = (p.x * .5 + .5) * W, y = (.5 - p.y * .5) * H, dx = (a.shift?.[0] ?? 170) * k, dy = (a.shift?.[1] ?? -130) * k, e = ease((t - a.at) / .3); ctx.globalAlpha = on; ctx.strokeStyle = '#fff'; ctx.lineWidth = 5 * k; ctx.lineCap = 'round'; ctx.shadowColor = 'rgba(0,0,0,.6)'; ctx.shadowBlur = 10 * k; ctx.beginPath(); ctx.moveTo(x, y); ctx.lineTo(x + dx * e, y + dy * e); ctx.stroke(); ctx.beginPath(); ctx.arc(x, y, 10 * k, 0, 7); ctx.fillStyle = '#fff'; ctx.fill(); ctx.shadowBlur = 0; words(a.text, x + dx, y + dy + (dy < 0 ? -44 : 44) * k, 56 * k); ctx.globalAlpha = 1; }
  const c = film.captions.find(q => t >= q[0] && t < q[1]); if (c) { const u = clamp((t - c[0]) / .10), s = .82 + .18 * (1 - (1 - u) ** 3); let size = 118 * k; ctx.font = `900 ${size}px Inter`; ctx.letterSpacing = `${-size * .02}px`; const w = ctx.measureText(c[2]).width; if (w > 800 * k) size *= 800 * k / w; ctx.save(); ctx.translate(W / 2, H * (film.captionAt ?? .5)); ctx.scale(s, s); words(c[2], 0, 0, size); ctx.restore(); }
}

function draw(t, samples) { eye.shoot(set, t, samples || film.samples, view); ctx.drawImage(eye.R.domElement, 0, 0); overlay(t); }
window.start = start;
window.frame = async (t, samples) => { draw(t, samples); const b = await new Promise(r => out.toBlob(r, 'image/jpeg', .95)), a = new Uint8Array(await b.arrayBuffer()); let s = ''; for (let i = 0; i < a.length; i += 32768) s += String.fromCharCode.apply(null, a.subarray(i, i + 32768)); return btoa(s); };
window.holesAt = holesAt;
window.loaded = true;
