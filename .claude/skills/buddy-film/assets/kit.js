/* The parts every scene is built from: easing, words that sweep in, the buddy, cards, icons, grounds.
   Everything is measured for a frame whose short side is 1080. A frame depends only on its time, never on the one before. */
const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x)), lerp = (a, b, p) => a + (b - a) * p;
const E = { out: p => 1 - (1 - p) ** 3, out5: p => 1 - (1 - p) ** 5, in: p => p * p, in3: p => p ** 3, inout: p => p < .5 ? 4 * p ** 3 : 1 - (-2 * p + 2) ** 3 / 2, sine: p => .5 - .5 * Math.cos(Math.PI * p), lin: p => p };
const prog = (t, a, d, e = E.out) => e(clamp((t - a) / d));
const spring = (u, f = 1.9, z = .5) => u <= 0 ? 0 : 1 - Math.exp(-z * f * 6.283 * u) * Math.cos(f * 6.283 * Math.sqrt(1 - z * z) * u);
const rand = n => { const x = Math.sin(n * 127.1 + 311.7) * 43758.5453; return x - Math.floor(x); };
let F, W, H, tall, wideish, c, LAYER, INK, BRAND, WHITE = '#fdfdfd', T0 = 0, NOW = 0, probe = null;

/* ---- colour */
const rgb = h => { const x = h.replace('#', ''), f = x.length === 3 ? [...x].map(q => q + q).join('') : x; return [0, 2, 4].map(i => parseInt(f.slice(i, i + 2), 16)); };
const hex = a => '#' + a.map(x => Math.round(clamp(x, 0, 255)).toString(16).padStart(2, '0')).join('');
const blend = (a, b, p) => { const x = rgb(a), y = rgb(b); return hex(x.map((v, i) => lerp(v, y[i], p))); };
const alpha = (h, a) => `rgba(${rgb(h)},${a})`;
const light = h => { const [r, g, b] = rgb(h).map(v => (v /= 255) <= .03928 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4); return .2126 * r + .7152 * g + .0722 * b; };
const contrast = (a, b) => { const x = light(a), y = light(b); return (Math.max(x, y) + .05) / (Math.min(x, y) + .05); };
const onto = bg => contrast('#ffffff', bg) >= 3 ? '#ffffff' : INK; /* words that can be read on this colour */
function turnHue(h, by) { let [r, g, b] = rgb(h).map(v => v / 255); const mx = Math.max(r, g, b), mn = Math.min(r, g, b), d = mx - mn; let hue = !d ? 0 : mx === r ? ((g - b) / d + 6) % 6 : mx === g ? (b - r) / d + 2 : (r - g) / d + 4; hue = (hue * 60 + by) % 360; const s = .72, l = .5, k = n => (n + hue / 30) % 12, f = n => l - s * Math.min(l, 1 - l) * Math.max(-1, Math.min(k(n) - 3, 9 - k(n), 1)); return hex([f(0), f(8), f(4)].map(v => v * 255)); }
const GREEN = '#17b365';

/* ---- pictures and clips */
const pics = new Map();
const load = url => { if (!pics.has(url)) pics.set(url, new Promise((ok, no) => { const i = new Image(); i.onload = () => i.decode().then(() => ok(i), () => ok(i)); i.onerror = () => no(Error('cannot open ' + url)); i.src = url; })); return pics.get(url); };
const ready = new Map(); /* what a scene needs is loaded before it is drawn, so drawing itself never waits */
const frameOf = (m, t) => { const f = F.clips[m.clip]; return `${f.frames}/${String(1 + Math.floor((t % (f.count / 30)) * 30) % f.count).padStart(4, '0')}.jpg`; };
async function need(m, t) { const url = m.url || frameOf(m, t), i = await load(url); ready.set(m, i); }
const cover = ([x, y, w, h], rw, rh, top) => { const k = Math.min(w / rw, h / rh); return [x + (w - rw * k) / 2, top ? y : y + (h - rh * k) / 2, rw * k, rh * k]; };
function media(m, x, y, w, h, top) { const i = ready.get(m); if (!i) return; c.drawImage(i, ...cover(m.crop || [0, 0, i.naturalWidth, i.naturalHeight], w, h, top), x, y, w, h); }
const shapeOf = m => { const b = m.crop || (m.clip ? [0, 0, F.clips[m.clip].w, F.clips[m.clip].h] : m.size && [0, 0, ...m.size]); return b ? b[2] / b[3] : 1.4; };

/* ---- drawing */
const rr = (x, y, w, h, r) => { c.beginPath(); c.roundRect(x, y, w, h, Math.min(r, w / 2, h / 2)); };
function box(x, y, w, h, r, fill, { shade = .16, line } = {}) { c.save(); if (shade) { c.shadowColor = `rgba(35,25,20,${shade})`; c.shadowBlur = 34; c.shadowOffsetY = 12; } c.fillStyle = fill; rr(x, y, w, h, r); c.fill(); c.shadowColor = 'transparent'; if (line) { c.strokeStyle = line; c.lineWidth = 2; c.stroke(); } c.restore(); }
function at(x, y, fn, { s = 1, r = 0, a = 1, blur = 0 } = {}) { if (a <= .003 || s <= .003) return; c.save(); c.globalAlpha *= clamp(a); c.translate(x, y); c.rotate(r); c.scale(s, s); if (blur > .3) c.filter = `blur(${blur.toFixed(1)}px)`; fn(); c.restore(); }

/* ---- words. A line sweeps in from the left: every letter rises out of a blur in the product's colour, then turns to ink */
const type = (size, weight = 520) => { c.font = `${weight} ${size}px Film, Arial, sans-serif`; c.letterSpacing = `${(-size * .028).toFixed(2)}px`; c.textRendering = 'geometricPrecision'; c.textBaseline = 'alphabetic'; c.textAlign = 'left'; };
const wide = (s, size, weight) => { type(size, weight); return c.measureText(s).width; };
const fit = (s, size, max, weight) => { const w = Math.max(...s.split('\n').map(l => wide(l, size, weight))); return w > max ? size * max / w : size; };
const sweepTime = n => clamp(.16 + n * .026, .3, .75);
function note(s, x, y, w, size, color, bg, role) { if (!probe || c.globalAlpha < .9) return; const m = c.getTransform(), k = Math.hypot(m.a, m.b); probe.push({ text: s, x: m.e + x * m.a + y * m.c, y: m.f + x * m.b + (y - size * .74) * m.d, w: w * k, h: size * .94 * k, size: size * k, color, bg: bg || ground.now, role: role || 'head' }); }
function line(s, x, y, size, u, { color = c.ink || INK, weight = 520, from = BRAND, align = 'center', quick = 1, bg, role } = {}) {
  if (u <= 0) return; type(size, weight); const w = c.measureText(s).width, n = s.length, soft = Math.max(3.2, n * .24), T = sweepTime(n) / quick, front = u / T * (n + soft); x -= align === 'center' ? w / 2 : align === 'right' ? w : 0;
  const late = front > n + soft * 3.2; if (late) { c.fillStyle = color; c.fillText(s, x, y); note(s, x, y, w, size, color, bg, role); return; }
  for (let i = 0; i < n; i++) { const p = clamp((front - i) / soft), q = clamp((front - i) / (soft * 2.6)); if (p <= 0 || s[i] === ' ') continue; const e = E.out(p), gx = x + c.measureText(s.slice(0, i + 1)).width - c.measureText(s[i]).width; c.save(); c.globalAlpha *= e; if (p < .85) c.filter = `blur(${((1 - e) * size * .11).toFixed(1)}px)`; c.fillStyle = blend(from, color, E.sine(q)); c.fillText(s[i], gx, y + (1 - e) * size * .3); c.restore(); }
  if (front > n + soft) note(s, x, y, w, size, color, bg, role);
}
/* several lines around a centre; returns the box they fill */
function say(s, x, y, size, u, o = {}) { const L = s.split('\n'), lh = size * 1.06; let d = 0; L.forEach((l, i) => { line(l, x, y + (i - (L.length - 1) / 2) * lh + size * .35, size, u - d, o); d += .12; }); }
const extent = (s, size, weight) => { const L = s.split('\n'); return [Math.max(...L.map(l => wide(l, size, weight))), L.length * size * 1.06]; };

/* ---- icons: simple strokes on a 24 grid */
const ICON = { check: 'M5 12.5l4.6 4.6L19 7.5', x: 'M6 6l12 12M18 6L6 18', mail: 'M3.5 6h17v12.5h-17zM3.5 7l8.5 6.4L20.5 7', chat: 'M4 5h16v11.5h-8.5L7 20.5v-4H4z', heart: 'M12 20S3.8 15 3.8 9.2A4.3 4.3 0 0 1 12 7.4a4.3 4.3 0 0 1 8.2 1.8C20.2 15 12 20 12 20z', play: 'M8 5.2v13.6L19 12z', star: 'M12 3.6l2.6 5.4 5.9.8-4.3 4.1 1 5.9-5.2-2.8-5.2 2.8 1-5.9L3.5 9.8l5.9-.8z', bell: 'M6.5 16V10.5a5.5 5.5 0 0 1 11 0V16l1.7 1.8H4.8zM10 20.5h4', calendar: 'M4 6h16v14H4zM4 10.3h16M8.3 3.6V7.5M15.7 3.6V7.5', chart: 'M4.5 19.5h15M7 16v-4.5M12 16V6.5M17 16v-7', doc: 'M6 3.5h8l4 4v13H6zM14 3.5v4h4M9 12.5h6M9 16h6', folder: 'M3.5 6h6l2 2.5h9V19h-17z', search: 'M10.7 17.2a6.5 6.5 0 1 0 0-13 6.5 6.5 0 0 0 0 13zM15.5 15.5l4.8 4.8', lock: 'M5.5 10.5h13V20h-13zM8.3 10.5V7.7a3.7 3.7 0 0 1 7.4 0v2.8', bolt: 'M13 3L5.5 13.5h5.7L10.5 21 18.5 10h-6z', globe: 'M12 20.5a8.5 8.5 0 1 0 0-17 8.5 8.5 0 0 0 0 17zM3.5 12h17M12 3.5c3 3 3 14 0 17M12 3.5c-3 3-3 14 0 17', person: 'M12 11.5a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM4.5 20.5c.6-4.5 3.4-6.3 7.5-6.3s6.9 1.8 7.5 6.3', camera: 'M3.5 7.5h4L9 5h6l1.5 2.5h4V19h-17zM12 16.2a3.4 3.4 0 1 0 0-6.8 3.4 3.4 0 0 0 0 6.8z', music: 'M9 18V5.5l10-2V16M9 18a2.6 2.6 0 1 1-5.2 0A2.6 2.6 0 0 1 9 18zM19 16a2.6 2.6 0 1 1-5.2 0A2.6 2.6 0 0 1 19 16z', cart: 'M3 4.5h2.5l2.3 11h9.7l2.2-8H6.5M9 20.3v.1M16.5 20.3v.1', code: 'M8.5 7L3.5 12l5 5M15.5 7l5 5-5 5', pen: 'M4 20l1-4.5L16 4.5l3.5 3.5-11 11z', clock: 'M12 20.5a8.5 8.5 0 1 0 0-17 8.5 8.5 0 0 0 0 17zM12 7v5.3l3.5 2', back: 'M9.5 6L5 10.5 9.5 15M5.5 10.5H15a4 4 0 0 1 0 8h-3', question: 'M8.5 9a3.5 3.5 0 1 1 5 3.2c-1.1.6-1.5 1.2-1.5 2.3M12 18.3v.1', phone: 'M7.5 3.5h9v17h-9zM11 17.7h2', plus: 'M12 5v14M5 12h14', film: 'M4 5h16v14H4zM8 5v14M16 5v14M4 12h16' };
function icon(i, x, y, size, color) { if (i.pic) { const q = ready.get(i.pic); if (q) { const a = q.naturalWidth / q.naturalHeight, w = a > 1 ? size : size * a, h = a > 1 ? size / a : size; c.drawImage(q, x - w / 2, y - h / 2, w, h); } return; } const d = ICON[i.icon || i]; if (!d) return; c.save(); c.translate(x - size / 2, y - size / 2); c.scale(size / 24, size / 24); c.strokeStyle = color; c.lineWidth = 2.1; c.lineCap = c.lineJoin = 'round'; c.stroke(new Path2D(d)); c.restore(); }
function badge(i, x, y, size, { fill = '#fff', color = INK, round: r = .3, shade = .16 } = {}) { box(x - size / 2, y - size / 2, size, size, size * r, fill, { shade }); icon(i, x, y, size * .56, color); }

/* ---- cards: a small thing from the product's world. Centre at 0,0; returns its size */
const ROOM = { words: [250, 168], list: [250, 236], number: [290, 190], icon: [150, 150], button: [280, 176] };
const kind = d => d.media ? 'media' : d.icon ? 'icon' : d.value ? 'number' : d.rows ? 'list' : d.button ? 'button' : 'words';
function sizeOfCard(d, area = 46000) { const k = kind(d); if (k !== 'media') return ROOM[k]; const a = clamp(shapeOf(d.media), .5, 2); return [Math.sqrt(area * a), Math.sqrt(area / a)]; }
function card(d, i = 0, t = 0) {
  const k = kind(d), [w, h] = sizeOfCard(d), x = -w / 2, y = -h / 2, dark = d.look ? d.look === 'dark' : i % 3 === 1 && k !== 'icon' && k !== 'media', bright = d.look === 'color', fill = bright ? BRAND : dark ? '#141416' : '#ffffff', ink = bright ? onto(BRAND) : dark ? '#ffffff' : INK, quiet = alpha(ink, .16);
  if (k === 'media') { box(x - 6, y - 6, w + 12, h + 12, 22, '#ffffff'); c.save(); rr(x, y, w, h, 17); c.clip(); media(d.media, x, y, w, h, true); c.restore(); return; }
  if (k === 'icon') { box(x, y, w, h, 34, i % 2 ? blend(BRAND, '#ffffff', .84) : '#ffffff'); icon(d.icon, 0, 0, 78, i % 2 ? BRAND : INK); return; }
  box(x, y, w, h, 20, fill); const bar = (yy, ww, col = quiet) => { c.fillStyle = col; rr(x + 24, yy, ww, 9, 5); c.fill(); };
  const put = (s, size, yy, weight = 600, color = ink) => { const z = fit(s, size, w - 48, weight); line(s, x + 24, yy, z, 9, { align: 'left', weight, color, bg: fill, role: 'prop' }); };
  if (k === 'number') { put(d.title || '', 24, y + 42, 520, alpha(ink, .6)); put(d.value, 56, y + 98, 640); for (let j = 0; j < 7; j++) { const g = 14 + 36 * (j / 6) ** 1.4 * (.75 + .25 * rand(j)); c.fillStyle = j === 6 ? BRAND : quiet; rr(x + 24 + j * 35, y + h - 20 - g, 26, g, 5); c.fill(); } return; }
  put(d.title || d.text || '', 29, y + 48);
  if (k === 'list') { d.rows.slice(0, 4).forEach((s, j) => { const yy = y + 86 + j * 37, on = j < (d.done ?? 1); c.beginPath(); c.arc(x + 36, yy, 11, 0, 7); if (on) { c.fillStyle = bright ? ink : BRAND; c.fill(); icon('check', x + 36, yy, 15, bright ? BRAND : '#fff'); } else { c.strokeStyle = quiet; c.lineWidth = 3; c.stroke(); } const z = fit(s, 23, w - 84, 480); line(s, x + 60, yy + z * .34, z, 9, { align: 'left', weight: 480, color: ink, bg: fill, role: 'prop' }); }); return; }
  if (k === 'button') { bar(y + 72, w * .62); const z = 24, bw = wide(d.button, z, 600) + 44; c.fillStyle = dark ? '#fff' : INK; rr(x + 24, y + h - 68, bw, 46, 23); c.fill(); line(d.button, x + 24 + bw / 2, y + h - 37, z, 9, { weight: 600, color: dark ? INK : '#fff', bg: dark ? '#ffffff' : INK, role: 'prop' }); return; }
  bar(y + 78, w * .7); bar(y + 101, w * .56); bar(y + 124, w * .34, bright ? ink : BRAND);
}
/* a small label with words: what people say, what is done */
function chipSize(s, z = 42) { return [wide(s, z, 540) + z * 1.3, z * 1.62]; }
function chip(s, style, z = 42) { const done = s.startsWith('✓'), txt = done ? s.slice(1).trim() : s, [w0, h] = chipSize(txt, z), w = w0 + (done ? z * .95 : 0), fill = style === 'color' ? BRAND : style === 'dark' ? '#141416' : style === 'night' ? '#26262b' : '#ffffff', ink = style === 'color' ? onto(BRAND) : style === 'white' ? INK : '#ffffff'; box(-w / 2, -h / 2, w, h, h / 2, fill, { shade: style === 'night' ? 0 : .15 }); if (done) icon('check', -w / 2 + z * .98, 0, z * .82, style === 'color' ? ink : GREEN); line(txt, done ? z * .47 : 0, z * .345, z, 9, { weight: 540, color: ink, bg: fill, role: 'prop' }); return [w, h]; }

/* ---- pointer with a name */
function pointer(x, y, color, name, press = 0, size = 46) { c.save(); c.translate(x, y); const z = size / 24 * (1 - .14 * press); c.save(); c.scale(z, z); c.shadowColor = 'rgba(0,0,0,.3)'; c.shadowBlur = 10; c.shadowOffsetY = 4; c.beginPath(); c.moveTo(0, 0); c.lineTo(5.6, 19.5); c.lineTo(9.7, 11.8); c.lineTo(18.2, 9.2); c.closePath(); c.lineJoin = 'round'; c.fillStyle = color; c.strokeStyle = '#fff'; c.lineWidth = 2.4; c.stroke(); c.shadowColor = 'transparent'; c.fill(); c.restore(); if (name) { const q = 27, w = wide(name, q, 620) + 26, h = 44; box(size * .55, size * .8, w, h, 14, color, { shade: .14 }); line(name, size * .55 + w / 2, size * .8 + 31, q, 9, { weight: 620, color: onto(color), bg: color, role: 'prop' }); } c.restore(); }
function ring(x, y, u, r = 150, color = BRAND) { if (u <= 0 || u >= .55) return; const p = u / .55; c.save(); c.globalAlpha *= (1 - p) * .7; c.strokeStyle = color; c.lineWidth = 9 * (1 - p * .7); c.beginPath(); c.arc(x, y, 14 + r * E.out(p), 0, 7); c.stroke(); c.restore(); }

/* ---- the ground: soft colour with a little dust, white, the product's colour, or night */
let dust;
const ground = { now: '#f5f1ec', flat: { paper: () => blend(BRAND, '#f6f6f5', .93), white: () => WHITE, color: () => BRAND, dark: () => '#0e0d10', split: () => '#f8f7f5' } };
function makeDust() { const d = new OffscreenCanvas(W, H), q = d.getContext('2d'), g = 9; for (let y = 0; y < H; y += g) for (let x = 0; x < W; x += g) { const cl = rand(Math.floor(x / 54) * 7.3 + Math.floor(y / 36) * 131.7), fine = rand(x * 1.7 + y * 3.1); if (cl > .74 && fine > .42) { q.globalAlpha = .1 + .16 * fine; q.fillStyle = '#7d6f66'; q.fillRect(x, y, 2.6, 2.6); } } const e = new OffscreenCanvas(g, g), k = e.getContext('2d'); k.fillStyle = BRAND; k.fillRect(0, 0, 3.4, 3.4); dust = { d, dots: e, tmp: new OffscreenCanvas(W, H) }; }
function paint(kind, ripple) {
  const g = c.createLinearGradient(0, 0, 0, H);
  if (kind === 'paper' || kind === 'split') { g.addColorStop(0, '#f2f4f4'); g.addColorStop(.45, '#f5f2ee'); g.addColorStop(1, blend(BRAND, '#fbf6f1', .82)); c.fillStyle = g; c.fillRect(0, 0, W, H); c.drawImage(dust.d, 0, 0); }
  else if (kind === 'white') { c.fillStyle = WHITE; c.fillRect(0, 0, W, H); }
  else { const col = kind === 'color' ? BRAND : '#0e0d10', r = c.createRadialGradient(W * .56, H * .34, 0, W * .56, H * .4, Math.max(W, H) * .75); r.addColorStop(0, kind === 'color' ? blend(BRAND, '#ffffff', .14) : '#201d21'); r.addColorStop(1, kind === 'color' ? blend(BRAND, '#000000', .1) : '#0a090b'); c.fillStyle = r; c.fillRect(0, 0, W, H); if (kind === 'dark') { c.globalAlpha = .2; c.drawImage(dust.d, 0, 0); c.globalAlpha = 1; } }
  for (const w of ripple || []) { const p = w.u / 1.1; if (p <= 0 || p >= 1) continue; const q = dust.tmp.getContext('2d'), R = 60 + 560 * E.out(p); q.globalCompositeOperation = 'source-over'; q.clearRect(0, 0, W, H); q.fillStyle = q.createPattern(dust.dots, 'repeat'); q.fillRect(w.x - R - 90, w.y - R - 90, 2 * R + 180, 2 * R + 180); q.globalCompositeOperation = 'destination-in'; const m = q.createRadialGradient(w.x, w.y, Math.max(0, R - 170), w.x, w.y, R + 60); m.addColorStop(0, 'rgba(0,0,0,0)'); m.addColorStop(.7, 'rgba(0,0,0,.55)'); m.addColorStop(1, 'rgba(0,0,0,0)'); q.fillStyle = m; q.fillRect(0, 0, W, H); c.save(); c.globalAlpha = (1 - p) * .7; c.drawImage(dust.tmp, 0, 0); c.restore(); }
}

/* ---- the buddy: one simple shape with two eyes. It is squeezed by its own speed, blinks, and looks at what matters */
const SHAPE = {
  ball: p => p.arc(0, 0, 1, 0, 7), tile: p => p.roundRect(-.92, -.92, 1.84, 1.84, .56),
  play: p => { p.moveTo(-.86, 0); p.arcTo(-.86, -1.22, 1.3, 0, .42); p.arcTo(1.3, 0, -.86, 1.22, .42); p.arcTo(-.86, 1.22, -.86, 0, .42); p.closePath(); },
  drop: p => { p.moveTo(0, -1.3); p.bezierCurveTo(.3, -.78, .98, -.35, .98, .22); p.arc(0, .22, .98, 0, Math.PI); p.bezierCurveTo(-.98, -.35, -.3, -.78, 0, -1.3); p.closePath(); },
  ghost: p => { p.moveTo(-.86, .98); p.lineTo(-.86, -.1); p.arc(0, -.12, .86, Math.PI, 0); p.lineTo(.86, .98); p.quadraticCurveTo(.64, .7, .43, .98); p.quadraticCurveTo(.21, .7, 0, .98); p.quadraticCurveTo(-.21, .7, -.43, .98); p.quadraticCurveTo(-.64, .7, -.86, .98); p.closePath(); },
  flower: p => { for (let i = 0; i < 6; i++) { const a = i * Math.PI / 3 - Math.PI / 2, x = Math.cos(a) * .52, y = Math.sin(a) * .52; p.moveTo(x + .5, y); p.arc(x, y, .5, 0, 7); } },
};
const EYES = { play: [-.2, 0], drop: [0, .16], ghost: [0, -.16] };
let bodyPath, keys, blinks;
const body = bg => { let col = F.buddy.color; if (contrast(col, bg) < 1.75) col = light(bg) > .4 ? INK : '#ffffff'; return col; };
function face(x, y, r, { look = [0, 0], sx = 1, sy = 1, rot = 0, shut = 0, color, bg = ground.now, lift = 0, shape, shadow = true } = {}) {
  const col = color || body(bg), eye = contrast('#ffffff', col) > 2.2 ? '#ffffff' : INK, path = shape ? (() => { const p = new Path2D(); SHAPE[shape](p); return p; })() : bodyPath, dark = light(bg) < .1;
  if (shadow && !dark && lift < r * 4) { const k = clamp(1 - lift / (r * 3.5)); c.save(); c.translate(x, y + lift + r * 1.04); c.scale(1, .2); const g = c.createRadialGradient(0, 0, 0, 0, 0, r * (1.15 + .3 * (1 - k))); g.addColorStop(0, `rgba(40,25,18,${.34 * k})`); g.addColorStop(1, 'rgba(40,25,18,0)'); c.fillStyle = g; c.beginPath(); c.arc(0, 0, r * 1.5, 0, 7); c.fill(); c.restore(); }
  c.save(); c.translate(x, y + r * (1 - sy) * .9); c.scale(sx, sy); c.save(); c.rotate(rot); c.scale(r, r);
  if (F.buddy.pic && !shape) { const i = ready.get(F.buddy.pic); if (i) c.drawImage(i, -1, -1, 2, 2); }
  else { const g = c.createRadialGradient(-.36, -.5, 0, -.1, -.1, 1.5); g.addColorStop(0, blend(col, '#ffffff', light(col) < .05 ? .26 : .3)); g.addColorStop(.45, col); g.addColorStop(1, blend(col, '#000000', light(col) > .7 ? .16 : .34)); c.fillStyle = g; c.fill(path); }
  c.restore();
  if (F.buddy.pic && !shape && !F.buddy.eyes) { c.restore(); return; } /* a logo has no eyes, unless film.json says where */
  const [ex, ey] = F.buddy.eyes || EYES[shape || F.buddy.shape] || [0, 0], lx = clamp(look[0], -1, 1), ly = clamp(look[1], -1, 1), gap = .235; c.fillStyle = F.buddy.eye || eye;
  for (const s of [-1, 1]) { const px = (ex + lx * .33 + s * gap * (1 - .35 * Math.abs(lx))) * r, py = (ey + ly * .3 - .06 + s * lx * .02) * r, w = r * .15 * (1 - .22 * Math.abs(lx)), h = Math.max(r * .05, r * .42 * (1 - shut)); c.save(); c.translate(px, py); c.rotate(.12 * lx); rr(-w / 2, -h / 2, w, h, w / 2); c.fill(); c.restore(); }
  c.restore();
}
function where(t) { /* its place comes from stops: every scene says where it has to be, and when */
  let i = keys.findIndex(k => t < k.t); if (i < 0) i = keys.length; const a = keys[Math.max(0, i - 1)], b = keys[i]; let x = a.x, y = a.y, r = a.r, lift = 0, go = 0;
  if (b && i > 0 && t > b.t - b.d) { const p = (t - b.t + b.d) / b.d; go = p; if (b.fall) { x = b.x; r = b.r; y = lerp(a.y, b.y, E.in(p)); lift = b.y - y; } else { const e = b.ease ? E[b.ease](p) : E.sine(p); x = lerp(a.x, b.x, e); r = lerp(a.r, b.r, e); const h = (b.hop || 0) * 4 * p * (1 - p); y = lerp(a.y, b.y, e) - h; lift = h; } }
  if (a.swing && !go) { const u = t - a.t; x += a.swing[0] * Math.sin(u * 1.9); y += a.swing[1] * Math.sin(u * 2.7); }
  return { x, y, r, lift, a, b: go ? b : null, go };
}
function buddy(t, over = {}) {
  const p = where(t), h = 1 / 120, q = where(t - h), vx = (p.x - q.x) / h, vy = (p.y - q.y) / h, sp = clamp(Math.hypot(vx, vy) / 9000, 0, .26), up = Math.abs(vy) > Math.abs(vx); let sx = up ? 1 - sp : 1 + sp, sy = up ? 1 + sp : 1 - sp; if (p.r < 2) return p;
  const u = t - p.a.t; if (p.a.land && u < .7) { const k = p.a.land * Math.exp(-u * 7.5) * Math.cos(u * 21); sx *= 1 + .3 * k; sy *= 1 - .36 * k; }
  if (p.b && p.b.hop && p.go < .16) { const k = Math.sin(p.go / .16 * Math.PI) * .16; sx *= 1 + k; sy *= 1 - k; }
  const want = p.b ? [clamp(vx / 1500, -1, 1), clamp(vy / 1900, -1, 1)] : p.a.look || [.55, -.1], was = p.b ? p.a.look || [.55, -.1] : [clamp((p.a.vx || 0), -1, 1), 0], m = p.b ? clamp(p.go * 5) : clamp(u * 6), look = [lerp(was[0], want[0], m) + .1 * Math.sin(t * 1.3), lerp(was[1], want[1], m)]; let shut = 0; for (const b of blinks) { const d = Math.abs(t - b); if (d < .09) shut = Math.max(shut, 1 - d / .09); }
  face(p.x, p.y, p.r, { look, sx, sy, shut, lift: p.lift, rot: clamp(vx / 14000, -.3, .3), ...over }); return p;
}
