/* Shared engine: a scene is drawn on a canvas as a pure function of time, so the same file plays in a browser and renders
   frame by frame. The same copy lives in paper-collage, flat-glow, storybook and type-it-reel. */
const W = 1080, H = 1920, SCENES = [], KITS = {};
const clamp = (x, a = 0, b = 1) => Math.max(a, Math.min(b, x));
const lerp = (a, b, p) => a + (b - a) * p;
const EASE = {
  linear: p => p, out: p => 1 - Math.pow(1 - p, 3), in: p => p * p * p,
  inout: p => p < .5 ? 4 * p * p * p : 1 - Math.pow(-2 * p + 2, 3) / 2,
  back: p => 1 + 2.7 * Math.pow(p - 1, 3) + 1.7 * Math.pow(p - 1, 2),
  sine: p => .5 - Math.cos(Math.PI * p) / 2,
};
/* progress 0..1 of t between a and b, eased */
const prog = (t, a, b, e = 'out') => EASE[e](clamp((t - a) / (b - a)));
/* hold time on 12 frames a second: the stop-motion look */
const step = (t, fps = 12) => Math.floor(t * fps + 1e-6) / fps;
function rng(seed) { let a = (seed * 2654435761) >>> 0 || 1; return () => { a = (a + 0x6D2B79F5) >>> 0; let t = a; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; }
function mk(w, h) { const c = document.createElement('canvas'); c.width = Math.max(1, Math.ceil(w)); c.height = Math.max(1, Math.ceil(h)); return c; }
function sprite(w, h, draw) { const s = mk(w, h); draw(s.getContext('2d'), w, h); return s; }
/* smooth 1-D noise, about -1..1 */
function wave(seed) { const r = rng(seed), v = Array.from({ length: 512 }, () => r() * 2 - 1); return x => { x = ((x % 512) + 512) % 512; const i = Math.floor(x), f = x - i, s = f * f * (3 - 2 * f); return lerp(v[i], v[(i + 1) % 512], s); }; }
/* draw a sprite centred on x,y */
function put(c, s, x, y, o = {}) {
  const { rot = 0, scale = 1, alpha = 1, ax = .5, ay = .5 } = o; if (alpha <= 0 || scale <= 0) return;
  c.save(); c.globalAlpha *= alpha; c.translate(x, y); c.rotate(rot * Math.PI / 180); c.scale(o.sx ?? scale, o.sy ?? scale); c.drawImage(s, -s.width * ax, -s.height * ay); c.restore();
}
function noiseSprite(w, h, amp, seed, mono = true) {
  return sprite(w, h, c => { const im = c.createImageData(w, h), d = im.data, r = rng(seed);
    for (let i = 0; i < d.length; i += 4) { const n = r(); d[i] = d[i + 1] = d[i + 2] = n < .5 ? 0 : 255; d[i + 3] = Math.abs(n - .5) * 2 * amp * 255; } c.putImageData(im, 0, 0); });
}
/* point at fraction p of a polyline/curve given as a function */
const quad = (a, m, b) => p => [(1 - p) ** 2 * a[0] + 2 * (1 - p) * p * m[0] + p * p * b[0], (1 - p) ** 2 * a[1] + 2 * (1 - p) * p * m[1] + p * p * b[1]];
function trace(c, fn, a, b, n = 40) { c.beginPath(); for (let i = 0; i <= n; i++) { const [x, y] = fn(lerp(a, b, i / n)); i ? c.lineTo(x, y) : c.moveTo(x, y); } }
function closed(c, pts) { /* smooth closed curve through points */
  const n = pts.length; c.beginPath(); for (let i = 0; i < n; i++) { const p = pts[i], q = pts[(i + 1) % n], m = [(p[0] + q[0]) / 2, (p[1] + q[1]) / 2]; if (!i) { const z = pts[n - 1]; c.moveTo((z[0] + p[0]) / 2, (z[1] + p[1]) / 2); } c.quadraticCurveTo(p[0], p[1], m[0], m[1]); } c.closePath(); }

/* scene('paper', {duration, cues: [[seconds, 'sound name'], ...], setup(k) -> sprites, draw(k, c, t, s)}) */
function scene(style, def) { SCENES.push({ style, duration: 6, cues: [], ...def }); }
function prepare(s) { s.k = KITS[s.style](); s.s = s.setup ? s.setup(s.k) : {}; s.paint = (c, t) => { c.save(); s.draw(s.k, c, t, s.s); c.restore(); if (s.k.finish) s.k.finish(c, t); }; return s; }

async function start(make) {
  try {
    await Promise.all([...document.fonts].map(f => f.load())); await document.fonts.ready;
    const cv = document.getElementById('stage'), c = cv.getContext('2d'); cv.width = W; cv.height = H;
    const film = make();
    window.DURATION = film.duration; window.CUES = film.cues;
    window.render = t => { c.setTransform(1, 0, 0, 1, 0, 0); c.globalAlpha = 1; c.clearRect(0, 0, W, H); film.paint(c, t); };
    window.shot = t => { window.render(t); return cv.toDataURL('image/jpeg', .96).slice(23); };
    window.render(0); window.ready = true;
    if (window.__RENDERER__) return;
    const au = document.getElementById('sound'); let t0 = performance.now(), on = false;
    const hint = document.getElementById('hint'); if (au && hint) hint.style.display = 'block';
    document.body.onclick = () => { if (!au) { t0 = performance.now(); return; } on = true; hint.style.display = 'none'; au.currentTime = 0; au.play(); };
    (function tick() { const n = performance.now(); let t = on ? au.currentTime : ((n - t0) / 1000) % (film.duration + .8); if (on && au.ended) { au.currentTime = 0; au.play(); } window.render(Math.min(t, film.duration)); requestAnimationFrame(tick); })();
  } catch (e) { window.renderError = String(e && e.stack || e); console.error(e); }
}
