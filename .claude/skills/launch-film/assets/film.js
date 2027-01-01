/* Draws a launch film, one frame at a time. film.py opens this page, calls open(film) once and then frame(t) for every frame.
   A frame depends only on t, so parts can be drawn in any order and in several tabs. */
import * as THREE from 'three';
import { makeLens, makeHalo } from './glass.js';
import { makeGallery, makeTurn, plate } from './room.js';

export const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x)), lerp = (a, b, p) => a + (b - a) * p;
export const E = { out: p => 1 - (1 - p) ** 3, out5: p => 1 - (1 - p) ** 5, inout: p => p < .5 ? 4 * p ** 3 : 1 - (-2 * p + 2) ** 3 / 2, sine: p => .5 - .5 * Math.cos(Math.PI * p),
  back: p => 1 + 2.2 * (p - 1) ** 3 + 1.2 * (p - 1) ** 2 };
export const prog = (t, a, d, e = E.out) => e(clamp((t - a) / d));
export const rng = s => () => { s |= 0; s = s + 0x6D2B79F5 | 0; let t = Math.imul(s ^ s >>> 15, 1 | s); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; };

let W, H, S, F, C, c, R, lens, halo, gallery, turn, grain, tall;      /* S: the short side, all sizes hang on it */
const pics = new Map();

const load = url => { if (!pics.has(url)) pics.set(url, new Promise((ok, no) => { const i = new Image(); i.onload = () => i.decode().then(() => ok(i), () => ok(i)); i.onerror = () => no(Error('cannot open ' + url)); i.src = url; })); return pics.get(url); };
const canvas = (w, h) => Object.assign(document.createElement('canvas'), { width: w, height: h });

/* ---- words */
const type = (size, weight = 600, family = 'Manrope') => { c.font = `${weight} ${size}px ${family}, Arial, sans-serif`; c.letterSpacing = `${family === 'Manrope' ? -size * .032 : 0}px`; };
const wide = s => c.measureText(s).width;
function fit(text, size, max, weight = 600) { type(size, weight); const w = wide(text); return w > max ? size * max / w : size; }

/* break into lines of about the same length, so no word is left alone on the last one */
function wrap(words, max) {
  const cut = m => { const out = [[]]; for (const w of words) { const l = out.at(-1); if (l.length && wide([...l, w].join(' ')) > m) out.push([w]); else l.push(w); } return out; };
  let best = cut(max); for (let m = max; m > max * .4; m *= .96) { const l = cut(m); if (l.length > best.length) break; best = l; } return best;
}
/* a line that grows word by word and stays centred while it grows */
function growing(text, at, u, y, { size, color = '#fff', max = W * .86, gone = 1e9 } = {}) {
  type(size); let k = 0; const lines = wrap(text.split(' '), max).map(l => l.map(w => ({ w, k: k++ })));
  const gap = wide(' '), high = size * 1.22;
  lines.forEach((l, n) => { const ps = l.map(x => prog(u, at[x.k] ?? 0, .42, E.out5)), ws = l.map(x => wide(x.w));
    let x = W / 2 - ps.reduce((a, p, i) => a + p * (ws[i] + (i ? gap : 0)), 0) / 2;
    l.forEach((w, i) => { const p = ps[i]; x += i ? gap * p : 0; if (p > .001) { c.save(); c.globalAlpha *= clamp(p * 1.4) * (1 - prog(u, gone, .2)); if (p < .97) c.filter = `blur(${((1 - p) * size * .16).toFixed(1)}px)`; c.fillStyle = color; c.textAlign = 'left'; c.textBaseline = 'middle';
      c.fillText(w.w, x, y + (n - (lines.length - 1) / 2) * high + (1 - p) * size * .25); c.restore(); } x += ws[i] * p; }); });
}

/* yellow words at the bottom, as in an old television film */
function subtitle(s, u) {
  const now = (s.subs || []).find(b => u >= b.from && u < b.to); if (!now) return;
  const size = tall ? W * .052 : W * .0265; type(size, 400, 'Arimo'); const lines = wrap(now.text.split(' '), W * (tall ? .8 : .7)).map(l => l.join(' '));
  if (s.kind === 'screen') { const y = H * (tall ? .765 : .905) - (lines.length - 1) * size * .6, g = c.createLinearGradient(0, y - size * 2.6, 0, y + size * 2.6); g.addColorStop(0, 'rgba(0,0,0,0)'); g.addColorStop(.42, 'rgba(0,0,0,.72)'); g.addColorStop(.62, 'rgba(0,0,0,.72)'); g.addColorStop(1, tall ? 'rgba(0,0,0,0)' : 'rgba(0,0,0,.6)'); c.fillStyle = g; c.fillRect(0, y - size * 2.6, W, size * 5.2); }
  c.save(); c.textAlign = 'center'; c.textBaseline = 'middle'; c.shadowColor = 'rgba(0,0,0,.95)'; c.fillStyle = '#f6ec45';
  lines.forEach((l, i) => { const y = H * (tall ? .765 : .905) + (i - lines.length + 1) * size * 1.25; c.lineJoin = 'round'; c.strokeStyle = 'rgba(0,0,0,.55)'; c.lineWidth = size * .13; c.shadowBlur = size * .5; c.strokeText(l, W / 2, y); c.shadowBlur = 0; c.fillText(l, W / 2, y); }); c.restore();
}

/* ---- pictures and old film */
function cover(i, { focus = [.5, .5], zoom = 1, x = 0, y = 0, w = W, h = H } = {}) {
  const iw = i.naturalWidth || i.width, ih = i.naturalHeight || i.height, k = Math.max(w / iw, h / ih) * zoom, sw = w / k, sh = h / k;
  c.drawImage(i, clamp(focus[0] * iw - sw / 2, 0, iw - sw), clamp(focus[1] * ih - sh / 2, 0, ih - sh), sw, sh, x, y, w, h);
}
const still = async (m, u) => { if (!m.frames) return load(m.url); return load(`${m.frames}/${String(1 + Math.min(m.count - 1, Math.floor(u * m.fps) % m.count)).padStart(4, '0')}.jpg`); };
const shade = (a, col = '0,0,0') => { c.fillStyle = `rgba(${col},${a})`; c.fillRect(0, 0, W, H); };
function film(t, a) { /* grain and a little flicker for old material */
  const r = rng(Math.floor(t * 24) + 7), x = Math.floor(r() * 256), y = Math.floor(r() * 256); c.save(); c.globalCompositeOperation = 'overlay'; c.globalAlpha = a; c.fillStyle = c.createPattern(grain, 'repeat'); c.translate(-x, -y); c.fillRect(x, y, W, H); c.restore(); shade(.05 * r());
}

const KIND = {
  async line(s, u) {
    const light = s.light; c.fillStyle = light ? '#fdfcfb' : '#040405'; c.fillRect(0, 0, W, H);
    if (s.shots && u < s.each * s.shots.length) { const k = Math.floor(u / s.each); cover(await still(s.shots[k], u), { focus: s.shots[k].focus, zoom: (s.shots[k].zoom || 1) * (1.25 - (u % s.each) * 1.4) }); film(u, .2); return; }
    if (s.halo) c.drawImage(halo(u + 2, { tint: C.tint, tint2: C.tint2, size: .44 + u * .02, flash: 0 }), 0, 0, W, H);
    growing(s.text, s.at, u, H / 2, { size: s.size ? s.size * S : W * (tall ? .078 : .041), color: light ? '#121113' : '#fff' });
  },
  async montage(s, u) {
    const k = Math.min(s.shots.length - 1, Math.floor(u / s.each)), m = s.shots[k], v = u - k * s.each; c.fillStyle = '#000'; c.fillRect(0, 0, W, H);
    cover(await still(m, v + (m.from || 0)), { focus: m.focus, zoom: (m.zoom || 1) * (1.03 + v * .1) }); shade(.24); film(u + s.t0, .16);
    if (s.word) { const size = fit(s.word, tall ? W * .24 : W * .155, W * (tall ? .88 : .84)); type(size); c.textAlign = 'center'; c.textBaseline = 'middle'; c.fillStyle = '#fff'; c.shadowColor = 'rgba(0,0,0,.35)'; c.shadowBlur = size * .25; c.fillText(s.word, W / 2, H / 2); c.shadowBlur = 0; c.shadowColor = 'transparent'; }
  },
  async pinboard(s, u) {
    c.fillStyle = '#030304'; c.fillRect(0, 0, W, H);
    const spot = tall ? [[.24, .17, -9], [.76, .13, 7], [.5, .31, 3], [.23, .82, 8], [.77, .86, -7], [.52, .71, -4]] : [[.13, .2, -11], [.44, .11, 2], [.83, .17, 8], [.2, .84, -7], [.55, .88, 5], [.87, .79, -6]];
    for (const [i, m] of s.shots.entries()) { const [x, y, r] = spot[i % 6], p = prog(u, s.arrive[i], .75, E.out5); if (p <= 0) continue; const img = await still(m, u - s.arrive[i]), w = (tall ? .43 : .235) * W * (m.zoom || 1), iw = img.naturalWidth, ih = img.naturalHeight, h = Math.min(w * ih / iw, w * .8);
      const dx = (x - .5) * W, dy = (y - .5) * H, far = 1 + (1 - p) * 1.1, sway = Math.sin(u * .7 + i * 2) * .5; c.save(); c.translate(W / 2 + dx * far, H / 2 + dy * far - u * S * .004); c.rotate((r + (1 - p) * r * 3 + sway) * Math.PI / 180); c.shadowColor = 'rgba(0,0,0,.8)'; c.shadowBlur = S * .04; c.fillStyle = '#111'; c.fillRect(-w / 2, -h / 2, w, h); c.shadowBlur = 0; c.beginPath(); c.rect(-w / 2, -h / 2, w, h); c.clip(); cover(img, { focus: m.focus, x: -w / 2, y: -h / 2, w, h }); shade(0); c.restore(); }
    growing(s.text, s.at, u, H / 2, { size: W * (tall ? .078 : .041) });
  },
  async footage(s, u) {
    c.fillStyle = '#000'; c.fillRect(0, 0, W, H); const k = s.cuts.findLastIndex(x => u >= x), v = u - s.cuts[k], m = s.shots[k], img = await still(m, v + (m.from || 0));
    if (s.window) { const w = tall ? W * .9 : W * .54, h = w * .74, x = (W - w) / 2, y = tall ? H * .24 : H * .11; c.save(); c.beginPath(); c.rect(x, y, w, h); c.clip(); cover(img, { focus: m.focus, zoom: 1.02 + v * .012, x, y, w, h }); film(u + s.t0, .22); c.restore(); }
    else { cover(img, { focus: m.focus, zoom: (m.zoom || 1) * (1.02 + v * (m.frames ? .02 : .055)) }); shade(.12); film(u + s.t0, .2); const g = c.createRadialGradient(W / 2, H / 2, S * .35, W / 2, H / 2, Math.hypot(W, H) * .56); g.addColorStop(0, 'rgba(0,0,0,0)'); g.addColorStop(1, 'rgba(0,0,0,.7)'); c.fillStyle = g; c.fillRect(0, 0, W, H); }
  },
  /* the camera close to an old monitor: bent glass, moving rings, yellow marker */
  async screen(s, u) { c.drawImage(lens(await shot(s.shot), s, u, true), 0, 0, W, H); },
  /* the real product, bright and sharp */
  async app(s, u) { const pic = await staged(s, u); c.drawImage(lens(pic, s, u, false), 0, 0, W, H); if (s.click) cursor(s, u); },
  async turn(s, u) {
    const g = c.createLinearGradient(0, 0, 0, H); g.addColorStop(0, '#15161a'); g.addColorStop(.55, '#050506'); g.addColorStop(1, '#000'); c.fillStyle = g; c.fillRect(0, 0, W, H);
    const go = s.build, size = W * (tall ? .13 : .066), shrink = prog(u, go - .35, .5, E.inout);
    if (u > go) c.drawImage(turn(u - go, s.d - go), 0, 0, W, H);
    if (shrink < 1) { c.save(); c.translate(W / 2, H / 2); c.scale(1 - shrink * .75, 1 - shrink * .75); c.translate(-W / 2, -H / 2); c.globalAlpha = 1 - shrink ** 2; growing(s.text, s.at, u, H / 2, { size }); c.restore(); }
  },
  async halo(s, u) {
    c.fillStyle = '#fdfcfb'; c.fillRect(0, 0, W, H); let k = 0; while (k < s.cards.length - 1 && u >= s.cards[k + 1].at) k++; const a = s.cards[k], v = u - a.at, last = k === s.cards.length - 1 ? s.d : s.cards[k + 1].at;
    c.drawImage(halo(u, { tint: C.tint, tint2: C.tint2, size: .3 + .13 * prog(v, 0, .8, E.out5) + v * .012, flash: k ? 1 - prog(v, 0, .7) : 0 }), 0, 0, W, H);
    const p = prog(v, .05, .6, E.out5), out = prog(u, last - .16, .16, E.sine), i = await shot(a.shot), [bx, by, bw, bh] = a.box, wmax = W * (tall ? .88 : .52), hmax = H * (tall ? .42 : .56), q = Math.min(wmax / bw, hmax / bh), w = bw * q, h = bh * q, z = lerp(.78, 1, p) * (1 + v * .012) * (1 - out * .12);
    c.save(); c.globalAlpha = clamp(p * 1.5) * (1 - out); c.translate(W / 2, H * (tall ? .44 : .44)); c.scale(z, z); if (p < .9) c.filter = `blur(${((1 - p) * S * .014).toFixed(1)}px)`; c.shadowColor = C.shadow; c.shadowBlur = S * .07; c.shadowOffsetY = S * .025; c.beginPath(); c.roundRect(-w / 2, -h / 2, w, h, S * .018); c.fillStyle = '#fff'; c.fill(); c.shadowColor = 'transparent'; c.clip(); c.imageSmoothingQuality = 'high'; c.drawImage(i, bx, by, bw, bh, -w / 2, -h / 2, w, h); c.restore();
    c.globalAlpha = 1 - out; growing(a.text, a.words, v, H * (tall ? .715 : .845), { size: W * (tall ? .07 : .036), color: '#141215' }); c.globalAlpha = 1;
  },
  async gallery(s, u) { c.drawImage(gallery(s, u), 0, 0, W, H); },
  async end(s, u) {
    c.fillStyle = '#fdfcfb'; c.fillRect(0, 0, W, H); const p = prog(u, 0, .7, E.back), z = S * (tall ? .24 : .2), y = tall ? H * .42 : H / 2, size = tall ? W * .06 : W * .027, icon = await load(F.icon), pin = 1 + .012 * Math.sin(u * 2.2);
    c.save(); c.translate(W / 2, y); c.scale(lerp(.7, 1, p) * pin, lerp(.7, 1, p) * pin); c.shadowColor = C.shadow; c.shadowBlur = S * .06; c.shadowOffsetY = S * .02; c.drawImage(icon, -z / 2, -z / 2, z, z); c.restore();
    type(size, 600); c.fillStyle = '#141215'; c.textBaseline = 'middle'; const w1 = wide(F.product.ask), w2 = wide(F.product.url), a = prog(u, .25, .6, E.out5), b = prog(u, .45, .6, E.out5), g = z * .5 + size * 1.6;
    const say = (t, x, yy, q, align) => { c.save(); c.globalAlpha = q; c.textAlign = align; if (q < .96) c.filter = `blur(${((1 - q) * size * .2).toFixed(1)}px)`; c.fillText(t, x, yy); c.restore(); }; let ux, uy;
    if (tall) { say(F.product.ask, W / 2, y + z * .5 + size * 2.1, a, 'center'); say(F.product.url, W / 2, y + z * .5 + size * 3.6, b, 'center'); ux = W / 2 - w2 / 2; uy = y + z * .5 + size * 4.35; } else { say(F.product.ask, W / 2 - g - (1 - a) * -40, y, a, 'right'); say(F.product.url, W / 2 + g - (1 - b) * 40, y, b, 'left'); ux = W / 2 + g; uy = y + size * .78; }
    const q = prog(u, .95, .55, E.inout), r = rng(5); if (q > 0) { c.save(); c.strokeStyle = F.product.color; c.lineWidth = size * .09; c.lineCap = 'round'; c.beginPath(); for (let i = 0; i <= 24 * q; i++) { const x = ux + w2 * i / 24, yy = uy + (r() - .5) * size * .07 + Math.sin(i / 24 * 3) * size * .05; i ? c.lineTo(x, yy) : c.moveTo(x, yy); } c.stroke(); c.restore(); }
    if (F.product.note) { type(size * .46, 500); c.textAlign = 'center'; c.fillStyle = '#8b8689'; c.globalAlpha = prog(u, 1.1, .6); c.fillText(F.product.note, W / 2, tall ? H * .72 : H * .93); c.globalAlpha = 1; }
  },
};

/* ---- the product on screen */
const shot = name => load(F.shots[name].url);
const stages = new Map();
async function staged(s, u) { /* the picture of the page, with the parts named in "show" arriving one after the other */
  const img = await shot(s.shot); if (!s.show?.length) return img; const key = s.t0; let st = stages.get(key);
  if (!st) { const base = canvas(img.naturalWidth, img.naturalHeight), b = base.getContext('2d', { willReadFrequently: true }); b.drawImage(img, 0, 0); for (const x of s.show) { const [px, py] = [Math.max(0, x.box[0] - 6), x.box[1] + x.box[3] / 2], d = b.getImageData(px, py, 1, 1).data; b.fillStyle = `rgb(${d[0]},${d[1]},${d[2]})`; b.fillRect(...x.box); } const cv = canvas(base.width, base.height); st = { base, cv, g: cv.getContext('2d'), done: -1 }; stages.set(key, st); }
  const all = s.show.every(x => u > x.at + .8); if (all && st.done === 1) return img; if (all) { st.done = 1; return img; }
  st.g.globalAlpha = 1; st.g.drawImage(st.base, 0, 0); for (const x of s.show) { const p = prog(u, x.at, .6, E.out5); if (p > 0) { st.g.globalAlpha = p; st.g.drawImage(img, ...x.box, x.box[0], x.box[1] + (1 - p) * x.box[3] * .5, x.box[2], x.box[3]); } } st.g.globalAlpha = 1; st.cv.version = (st.cv.version || 0) + 1; return st.cv;
}
function cursor(s, u) {
  const k = s.click, p = prog(u, k.at - .95, .95, E.inout), [x1, y1] = lens.where(k.box[0] + k.box[2] * .62, k.box[1] + k.box[3] * .62), x = lerp(W * 1.06, x1, p), y = lerp(H * .92, y1, p) - Math.sin(p * Math.PI) * S * .07, press = 1 - .16 * Math.sin(Math.PI * clamp((u - k.at) / .26)), z = S * .075 * press; if (p <= 0) return;
  const q = clamp((u - k.at - .06) / .55); if (q > 0 && q < 1) { c.save(); c.globalAlpha = (1 - q) * .5; c.strokeStyle = F.product.color; c.lineWidth = S * .006; c.beginPath(); c.arc(x1, y1, S * (.02 + .1 * E.out(q)), 0, 7); c.stroke(); c.restore(); }
  c.save(); c.translate(x, y); c.rotate(-.1 + (1 - p) * .5); c.scale(z / 24, z / 24); c.shadowColor = 'rgba(0,0,0,.35)'; c.shadowBlur = z * .35; c.shadowOffsetY = z * .14; c.beginPath(); c.moveTo(0, 0); c.lineTo(0, 25.5); c.lineTo(6.1, 19.9); c.lineTo(10.1, 29); c.lineTo(14.6, 27); c.lineTo(10.6, 18.2); c.lineTo(18.6, 17.6); c.closePath(); c.fillStyle = '#fff'; c.lineJoin = 'round'; c.fill(); c.shadowColor = 'transparent'; c.strokeStyle = '#161316'; c.lineWidth = 2.1; c.stroke(); c.restore();
}

/* ---- from one scene to the next */
async function draw(k, u) { const s = F.scenes[k]; c.save(); await KIND[s.kind](s, u); if (s.subs) subtitle(s, u); c.restore(); }
const copy = () => { const x = canvas(W, H); x.getContext('2d').drawImage(C.stage, 0, 0); return x; };
async function between(k, u, how) {
  const T = { burst: .8, rise: .75, fade: .45 }[how], p = clamp(u / T); await draw(k - 1, F.scenes[k - 1].d - 1e-3 + (how === 'burst' ? 0 : u)); const old = copy(); c.clearRect(0, 0, W, H); await draw(k, u); if (p >= 1) return; const now = copy();
  if (how === 'fade') { c.globalAlpha = 1 - E.sine(p); c.drawImage(old, 0, 0); c.globalAlpha = 1; }
  if (how === 'rise') { const q = E.inout(p); c.drawImage(old, 0, -H * q); c.drawImage(now, 0, H * (1 - q)); }
  if (how === 'burst') { const r = Math.hypot(W, H) * .62 * E.inout(p) + S * .02; c.drawImage(old, 0, 0); c.save(); c.globalCompositeOperation = 'lighter'; for (const [col, k2, w] of [['#ff3b12', 1.16, .09], ['#1b62ff', 1.1, .08], ['#ffd9a0', 1.03, .06]]) { c.filter = `blur(${S * .02}px)`; c.strokeStyle = col; c.lineWidth = r * w * 2; c.beginPath(); c.arc(W / 2, H / 2, r * k2, 0, 7); c.stroke(); } c.restore(); c.save(); c.beginPath(); c.arc(W / 2, H / 2, r, 0, 7); c.clip(); c.drawImage(now, 0, 0); shade(1 - E.sine(p), '255,253,250'); c.restore(); }
}

window.start = async film => {
  F = film; [W, H] = F.size; S = Math.min(W, H); tall = H > W; C = { ...F.colors, stage: canvas(W, H) }; c = C.stage.getContext('2d', { alpha: false }); document.body.append(C.stage);
  await Promise.all([document.fonts.load('600 40px Manrope'), document.fonts.load('400 40px Arimo')]);
  R = new THREE.WebGLRenderer({ antialias: false, preserveDrawingBuffer: true, alpha: true, powerPreference: 'high-performance' }); R.setPixelRatio(1); R.setSize(W, H, false); R.localClippingEnabled = true;
  R.domElement.addEventListener('webglcontextlost', () => { C.lost = true; });
  grain = canvas(256, 256); { const g = grain.getContext('2d'), d = g.createImageData(256, 256), r = rng(3); for (let i = 0; i < d.data.length; i += 4) { d.data[i] = d.data[i + 1] = d.data[i + 2] = 60 + r() * 136; d.data[i + 3] = 255; } g.putImageData(d, 0, 0); }
  lens = makeLens(R, W, H, F.colors); halo = makeHalo(R, W, H); const has = k => F.scenes.some(s => s.kind === k);
  if (has('turn')) turn = await makeTurn(R, W, H, F); if (has('gallery')) gallery = await makeGallery(R, W, H, F);
  const urls = [F.icon, ...Object.values(F.shots).map(s => s.url)]; for (const s of F.scenes) for (const m of s.shots || []) if (m.url) urls.push(m.url); await Promise.all(urls.map(load));
  return { card: R.getContext().getParameter(R.getContext().RENDERER) };
};
window.frame = async (t, quality = .93) => {
  if (C.lost) throw Error('the graphics card stopped drawing');
  let k = F.scenes.findIndex(s => t < s.t1); if (k < 0) k = F.scenes.length - 1; const s = F.scenes[k], u = t - s.t0; c.setTransform(1, 0, 0, 1, 0, 0); c.globalAlpha = 1; c.filter = 'none';
  const T = { burst: .8, rise: .75, fade: .45 }[s.enter]; if (T && k && u < T) await between(k, u, s.enter); else await draw(k, u);
  for (const [url] of pics) if (/\/\d{4}\.jpg$/.test(url) && pics.size > 90) { pics.delete(url); if (pics.size <= 60) break; }
  return C.stage.toDataURL('image/jpeg', quality).slice(23);
};
window.loaded = true;
