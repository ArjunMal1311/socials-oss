/* Draws a one-take product film. take.py opens this page, calls start(film) once and then frame(t) for every frame.
   There is always one "thing" on the stage: the dot, a button, a card, a page. Every step starts from the exact picture the
   step before ended with, so there is no cut, and the last frame is the first one again. A frame depends only on t. */
const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x)), lerp = (a, b, p) => a + (b - a) * p, mix = (a, b, p) => a.map((x, i) => lerp(x, b[i], p));
const E = { out: p => 1 - (1 - p) ** 3, out5: p => 1 - (1 - p) ** 5, inout: p => p < .5 ? 4 * p ** 3 : 1 - (-2 * p + 2) ** 3 / 2, sine: p => .5 - .5 * Math.cos(Math.PI * p), back: p => 1 + 1.9 * (p - 1) ** 3 + .9 * (p - 1) ** 2,
  move: p => p < .5 ? 8 * p ** 4 : 1 - (-2 * p + 2) ** 4 / 2, grow: p => 1 - (1 - p * p * (3 - 2 * p)) ** 2.4 };
const prog = (t, a, d, e = E.out) => e(clamp((t - a) / d));
let F, W, H, S, c, main, sub, tall, INK, PAPER;
const pics = new Map();
const load = url => { if (!pics.has(url)) pics.set(url, new Promise((ok, no) => { const i = new Image(); i.onload = () => i.decode().then(() => ok(i), () => ok(i)); i.onerror = () => no(Error('cannot open ' + url)); i.src = url; })); return pics.get(url); };
const canvas = (w, h) => Object.assign(document.createElement('canvas'), { width: w, height: h });

/* ---- what is shown: a part of a screenshot, or a clip that plays */
async function picture(m, t) {
  if (m.shot) return load(F.shots[m.shot]);
  const f = F.clips[m.clip]; return load(`${f.frames}/${String(1 + Math.floor((t % (f.count / 30)) * 30) % f.count).padStart(4, '0')}.jpg`);
}
const whole = m => m.shot ? m.look : [0, 0, F.clips[m.clip].w, F.clips[m.clip].h];
/* the part of `box` that fills a rectangle of another shape without stretching */
function cover([x, y, w, h], rw, rh) { const k = Math.min(w / rw, h / rh); return [x + (w - rw * k) / 2, y + (h - rh * k) / 2, rw * k, rh * k]; }
function round(x, y, w, h, r) { c.beginPath(); c.roundRect(x, y, w, h, Math.min(r, w / 2, h / 2)); }
function shadow(rect, r, a) { if (a <= 0) return; c.save(); c.globalAlpha *= a; c.shadowColor = 'rgba(40,30,25,.30)'; c.shadowBlur = S * .06; c.shadowOffsetY = S * .022; c.fillStyle = '#fff'; round(...rect, r); c.fill(); c.restore(); }
function draw(img, crop, [x, y, w, h]) { /* crop may reach past the picture: only the part that exists is drawn */
  const iw = img.naturalWidth || img.width, ih = img.naturalHeight || img.height, [cx, cy, cw, ch] = crop, k = w / cw, q = h / ch, a = Math.max(0, cx), b = Math.max(0, cy), e = Math.min(iw, cx + cw), f = Math.min(ih, cy + ch);
  if (e > a && f > b) c.drawImage(img, a, b, e - a, f - b, x + (a - cx) * k, y + (b - cy) * q, (e - a) * k, (f - b) * q);
}

/* ---- where things rest */
const room = s => { const top = s.text ? (tall ? .2 : .175) : .08; return [W * (tall ? .06 : .07), H * top, W * (tall ? .88 : .86), H * (tall ? .74 - top + .06 : .92 - top)]; };
function fitted(w, h, [x, y, rw, rh]) { const k = Math.min(rw / w, rh / h); return [x + (rw - w * k) / 2, y + (rh - h * k) / 2, w * k, h * k]; }
/* the settled view of a step: rectangle on the stage, corner, and the crop of the picture inside it */
function view(k, t) {
  const s = F.steps[k];
  if (s.do === 'open') {
    if (s.clip) { const [, , w, h] = whole(s), a = w / h / (W / H); if (a > .74 && a < 1.35) { const rect = [0, 0, W, H]; return { m: s, rect, r: 0, crop: cover(whole(s), W, H), full: true }; } const rect = fitted(w, h, room(s)); return { m: s, rect, r: S * .03, crop: whole(s), glow: true }; }
    const rect = fitted(s.look[2], s.look[3], room(s)); return { m: s, rect, r: S * .024, crop: s.look };
  }
  if (s.do === 'page') { const crop = around(s.look, s.shot); return { m: s, rect: [0, 0, W, H], r: 0, crop, full: true, patch: { box: s.at, clip: F.steps[s.from].clip, r: s.round } }; }
  if (s.do === 'click') { const v = view(s.of, t); if (!v) return v; const p = prog(t, s.t0 + s.wait, s.d - s.wait - .25, E.inout);
    if (!v.full && !s.to) { const z = lerp(1, s.push, p), [bx, by, bw, bh] = onStage(v, s.box), ox = lerp(W / 2, bx + bw / 2, .35), oy = lerp(H / 2, by + bh / 2, .35), r = v.rect; return { ...v, rect: [ox + (r[0] - ox) * z, oy + (r[1] - oy) * z, r[2] * z, r[3] * z], r: v.r * z }; } /* a card comes closer as a whole */
    const to = s.to ? around(s.to, v.m.shot) : near(v.crop, s.box, s.push), crop = zoom(v.crop, to, p); if (v.full) return { ...v, crop };
    const rect = mix(v.rect, [0, 0, W, H], p), h = crop[2] * rect[3] / rect[2]; /* a card opens up to the whole stage, and the page keeps its shape */
    return { ...v, rect, r: v.r * (1 - p), crop: [crop[0], crop[1] + (crop[3] - h) / 2, crop[2], h], full: p >= 1 }; }
}
/* the camera frames this part of a page, and stays on the page if it can */
function around([x, y, w, h], shot) { const k = Math.max(w / W, h / H), [pw, ph] = F.sizes[shot], stay = (a, n, all) => n <= all ? clamp(a, 0, all - n) : a; return [stay(x + w / 2 - W * k / 2, W * k, pw), stay(y + h / 2 - H * k / 2, H * k, ph), W * k, H * k]; }
function near([x, y, w, h], [bx, by, bw, bh], push) { const nw = w / push, nh = h / push, cx = bx + bw / 2, cy = by + bh / 2; return [clamp(cx - nw / 2, x, x + w - nw), clamp(cy - nh / 2, y, y + h - nh), nw, nh]; }
function zoom(a, b, p) { /* a camera that zooms evenly and heads straight for its goal */
  const s = a[2] * (b[2] / a[2]) ** p, q = Math.abs(b[2] - a[2]) < 1e-3 * a[2] ? p : (s - a[2]) / (b[2] - a[2]), cx = lerp(a[0] + a[2] / 2, b[0] + b[2] / 2, q), cy = lerp(a[1] + a[3] / 2, b[1] + b[3] / 2, q), h = s * lerp(a[3] / a[2], b[3] / b[2], p); return [cx - s / 2, cy - h / 2, s, h];
}
const onStage = (v, [x, y, w, h]) => { const k = v.rect[2] / v.crop[2], q = v.rect[3] / v.crop[3]; return [v.rect[0] + (x - v.crop[0]) * k, v.rect[1] + (y - v.crop[1]) * q, w * k, h * q]; };

async function show(v, t, { rect = v.rect, r = v.r, crop = v.crop, press = 0, box } = {}) {
  c.save(); round(...rect, r); c.clip(); c.fillStyle = v.m.back || '#fff'; c.fillRect(...rect); const img = await picture(v.m, t); draw(img, crop, rect);
  const at = b => onStage({ rect, crop }, b);
  if (v.patch) { const [x, y, w, h] = at(v.patch.box), i = await picture({ clip: v.patch.clip }, t); c.save(); round(x, y, w, h, v.patch.r * w / v.patch.box[2]); c.clip(); draw(i, cover([0, 0, i.width, i.height], w, h), [x, y, w, h]); c.restore(); }
  if (press > 0 && box) { const [x, y, w, h] = at(box), z = 1 - .03 * press; c.save(); round(x, y, w, h, Math.min(h / 2, S * .016)); c.clip(); c.fillStyle = v.m.back || '#fff'; c.fillRect(x, y, w, h); draw(img, box, [x + w * (1 - z) / 2, y + h * (1 - z) / 2, w * z, h * z]); c.fillStyle = `rgba(0,0,0,${.06 * press})`; c.fillRect(x, y, w, h); c.restore(); }
  c.restore();
}
async function behind(v, t, a = 1) { /* a clip that does not fill the stage lights the room around it */
  if (!v.glow || a <= 0) return; const i = await picture(v.m, t), g = glowBox, q = g.getContext('2d'); q.filter = 'blur(3px) saturate(1.25)'; const [x, y, w, h] = cover([0, 0, i.width, i.height], g.width, g.height); q.drawImage(i, x, y, w, h, -4, -4, g.width + 8, g.height + 8);
  c.save(); c.globalAlpha = a; c.imageSmoothingQuality = 'high'; c.filter = `blur(${S * .05}px)`; c.drawImage(g, -S * .1, -S * .1, W + S * .2, H + S * .2); c.filter = 'none'; c.fillStyle = 'rgba(12,10,14,.34)'; c.fillRect(0, 0, W, H); c.restore();
}
let glowBox;
function paper() { c.fillStyle = PAPER; c.fillRect(0, 0, W, H); const g = c.createRadialGradient(W / 2, H * .42, 0, W / 2, H / 2, Math.hypot(W, H) * .56); g.addColorStop(0, 'rgba(255,255,255,.55)'); g.addColorStop(.6, 'rgba(255,255,255,0)'); g.addColorStop(1, 'rgba(0,0,0,.045)'); c.fillStyle = g; c.fillRect(0, 0, W, H); }

/* ---- words */
const type = (size, weight = 700) => { c.font = `${weight} ${size}px Manrope, Arial, sans-serif`; c.letterSpacing = `${-size * .035}px`; };
const wide = s => c.measureText(s).width;
function words(text, u, gone, y, light) {
  let size = W * (tall ? .062 : W > H ? .036 : .046); type(size); const w = wide(text); if (w > W * .88) { size *= W * .88 / w; type(size); }
  const gap = wide(' '); let x = W / 2 - wide(text) / 2;
  text.split(' ').forEach((w, i) => { const p = prog(u, .3 + i * .07, .5, E.out5), q = 1 - prog(u, gone, .22, E.sine); if (p > 0 && q > 0) { c.save(); c.globalAlpha = p * q; if (p < .97 || q < 1) c.filter = `blur(${((1 - p * q) * size * .22).toFixed(1)}px)`; c.fillStyle = light ? '#fff' : INK; if (light) { c.shadowColor = 'rgba(0,0,0,.4)'; c.shadowBlur = size * .4; } c.textAlign = 'left'; c.textBaseline = 'middle'; c.fillText(w, x, y + (1 - p) * size * .4); c.restore(); } x += wide(w) + gap; });
}
/* the name, with its full stop drawn as a real dot, because the dot is the hero */
function mark() { let size = Math.min(S * .27, H * .3); type(size, 800); const w = wide(F.product.name); if (w > W * .74) size *= W * .74 / w; type(size, 800); const n = wide(F.product.name), r = size * .098, x = W / 2 - (n + r * 2.5) / 2, y = H * .49; return { size, x, y, dot: [x + n + r * .55, y + size * .355 - r * 2, r * 2, r * 2], r }; }
function letters(p, side) { /* p: 1 all there, 0 gone */
  const m = mark(); type(m.size, 800); c.textAlign = 'left'; c.textBaseline = 'alphabetic'; const s = F.product.name; for (let i = 0; i < s.length; i++) { const q = E.sine(clamp(p * 1.9 - (side ? i : s.length - 1 - i) / s.length * .9)); if (q <= 0) continue; c.save(); c.globalAlpha = q; if (q < .98) c.filter = `blur(${((1 - q) * m.size * .09).toFixed(1)}px)`; c.fillStyle = INK; c.fillText(s[i], m.x + wide(s.slice(0, i + 1)) - wide(s[i]) + (1 - q) * m.size * (side ? .12 : -.1), m.y + m.size * .355); c.restore(); }
  if (F.product.line) { const z = m.size * .15; type(z, 500); c.save(); c.globalAlpha = clamp(p * 2 - 1); c.fillStyle = INK; c.textAlign = 'center'; c.fillText(F.product.line, W / 2, m.y + m.size * .355 + z * 2.6); c.restore(); }
}
function solid(rect, r, col = INK, a = 1) { c.save(); c.globalAlpha *= a; c.fillStyle = col; round(...rect, r); c.fill(); c.restore(); }
function pill() { const z = S * (tall ? .058 : .05); type(z, 650); const w = wide(F.steps[0].button) + z * 2.5, h = z * 2.5; return { z, rect: [W / 2 - w / 2, H / 2 - h / 2, w, h] }; }
function label(rect, a, z) { if (a <= 0) return; type(z, 650); c.save(); c.globalAlpha *= a; c.fillStyle = PAPER; c.textAlign = 'center'; c.textBaseline = 'middle'; c.fillText(F.steps[0].button, rect[0] + rect[2] / 2, rect[1] + rect[3] / 2 + z * .04); c.restore(); }
const pressing = (t, at) => clamp((t - at + .1) / .1) * (1 - clamp((t - at) / .16));

/* ---- the wall of clips */
function tiles(s) {
  const n = s.clips.length, a = F.clips[s.clips[0]].w / F.clips[s.clips[0]].h, [x, y, w, h] = room(s), gap = S * .022; let best = null;
  for (let cols = 1; cols <= n; cols++) { const rows = Math.ceil(n / cols), tw = Math.min((w - gap * (cols - 1)) / cols, (h - gap * (rows - 1)) / rows * a); if (!best || tw > best.tw) best = { cols, rows, tw }; }
  const { cols, rows, tw } = best, th = tw / a, y0 = y + (h - rows * th - (rows - 1) * gap) / 2; return s.clips.map((_, i) => { const row = Math.floor(i / cols), k = Math.min(cols, n - row * cols), x0 = W / 2 - (k * tw + (k - 1) * gap) / 2; return [x0 + (i % cols) * (tw + gap), y0 + row * (th + gap), tw, th]; });
}

const DO = {
  async name(s, u, t) {
    paper(); const go = s.hold, m = mark(), b = pill(); letters(1 - prog(u, go, .5, x => x), false);
    const p = prog(u, go + .05, .5, E.inout), q = prog(u, go + .5, .42, E.back), mid = [W / 2 - m.r * 1.3, H / 2 - m.r * 1.3, m.r * 2.6, m.r * 2.6], z = 1 - .05 * pressing(t, s.t1); let rect = u < go + .5 ? mix(m.dot, mid, p) : mix(mid, b.rect, q);
    if (u < go + .5) rect[1] -= Math.sin(p * Math.PI) * S * .05; rect = [rect[0] + rect[2] * (1 - z) / 2, rect[1] + rect[3] * (1 - z) / 2, rect[2] * z, rect[3] * z]; solid(rect, 9999); label(rect, prog(u, go + .72, .25), b.z * z);
  },
  async open(s, u, t, k) {
    const v = view(k, t), T = s.move, p = prog(u, 0, T, E.grow), prev = F.steps[k - 1]; paper(); let from, r0 = S * .016, old = null;
    if (prev.do === 'name') { from = pill().rect; r0 = from[3] / 2; } else if (prev.do === 'wall') { from = tiles(prev)[prev.pick]; r0 = S * .02; } else { old = view(k - 1, prev.t1); from = onStage(old, prev.box); r0 = Math.min(from[3] / 2, S * .016); }
    if (old && u < T) { await behind(old, t, 1 - prog(u, 0, .35, E.sine)); const z = 1 - .05 * p; c.save(); c.globalAlpha = 1 - prog(u, .04, T * .45, E.sine); c.translate(W / 2, H / 2); c.scale(z, z); c.translate(-W / 2, -H / 2); if (!old.full) shadow(old.rect, old.r, 1); await show(old, t); c.restore(); }
    if (prev.do === 'wall' && u < T) await wall(prev, prev.d, t, prev.pick, 1 - prog(u, .05, T * .6, E.sine));
    await behind(v, t, prog(u, T * .25, T * .7, E.sine)); let rect, r;
    if (prev.do === 'name') { const d = Math.max(from[3] * 1.9, S * .2), ball = [W / 2 - d / 2, H / 2 - d / 2, d, d], a = prog(u, 0, T * .36, E.inout), b = prog(u, T * .3, T * .7, E.inout); rect = mix(mix(from, ball, a), v.rect, b); r = lerp(lerp(r0, d / 2, a), v.r, b); }
    else { rect = mix(from, v.rect, p); r = lerp(r0, v.r, p); }
    if (!v.full || p < 1) shadow(rect, r, clamp(p * 1.5) * (v.full ? 1 - p : 1));
    const seen = prev.do === 'wall' ? 1 : prev.do === 'name' ? prog(u, .1, T * .42, E.sine) : prog(u, .02, T * .24, E.sine); if (seen < 1 && old) { const k = old.crop[2] / old.rect[2], j = old.crop[3] / old.rect[3]; await show(old, t, { rect, r, crop: [old.crop[0] + (rect[0] - old.rect[0]) * k, old.crop[1] + (rect[1] - old.rect[1]) * j, rect[2] * k, rect[3] * j] }); } if (seen < 1 && prev.do === 'name') solid(rect, r);
    c.save(); c.globalAlpha = seen; await show(v, t, { rect, r, crop: u < T ? cover(v.crop, rect[2], rect[3]) : v.crop }); c.restore(); if (prev.do === 'name') label(rect, 1 - prog(u, 0, .1), pill().z);
  },
  async click(s, u, t, k) { const v = view(k, t); if (F.steps[s.of].do === 'wall') return DO.wall(F.steps[s.of], t - F.steps[s.of].t0, t, s.of); paper(); await behind(v, t); if (!v.full) shadow(v.rect, v.r, 1); await show(v, t, { press: pressing(t, s.t1), box: s.box }); },
  async wall(s, u, t, k) {
    const T = s.move, v = view(k - 1, s.t0), p = prog(u, 0, T, E.move), me = s.clips.indexOf(F.steps[k - 1].clip), home = tiles(s); paper(); await behind({ ...v, rect: v.rect }, t, 1 - prog(u, 0, T * .8, E.sine)); await wall(s, u, t, me, 1);
    const rect = mix(v.rect, home[me], p); shadow(rect, S * .02, 1); await show(v, t, { rect, r: lerp(v.r, S * .02, p), crop: cover(whole(F.steps[k - 1]), rect[2], rect[3]) });
    if (s.pick !== me) await tile(s, s.pick, u, t, me, 1);
  },
  async page(s, u, t, k) {
    const v = view(k, t), T = s.move, p = prog(u, 0, T, E.inout), old = view(k - 1, s.t0), a = old.rect[2] / s.at[2], start = [s.at[0] - old.rect[0] / a, s.at[1] - (old.rect[1] + old.rect[3] / 2) / a + s.at[3] / 2, W / a, H / a], crop = zoom(start, v.crop, p); paper(); await behind(old, t, 1 - prog(u, 0, T * .5, E.sine));
    c.save(); c.globalAlpha = prog(u, 0, T * .45, E.sine); await show({ ...v, patch: null }, t, { crop }); c.restore(); const box = onStage({ rect: v.rect, crop }, s.at), rect = mix(old.rect, box, prog(u, 0, T * .6, E.sine)), r = lerp(old.r, s.round * box[2] / s.at[2], p); await show(old, t, { rect, r, crop: cover(whole(F.steps[s.from]), rect[2], rect[3]) });
  },
  async close(s, u, t, k) {
    const prev = F.steps[k - 1], old = view(k - 1, prev.t1), from = onStage(old, prev.box), m = mark(), b = pill(); paper(); const gone = 1 - prog(u, .08, .5, E.sine), z = 1 + .04 * prog(u, 0, .6);
    if (gone > 0) { c.save(); c.globalAlpha = gone; c.translate(W / 2, H / 2); c.scale(z, z); c.translate(-W / 2, -H / 2); await show(old, t); c.restore(); }
    const mid = [W / 2 - b.rect[2] / 2, H / 2 - b.rect[3] / 2, b.rect[2], b.rect[3]], one = prog(u, 0, .55, E.move), two = prog(u, .55, .4, E.inout), three = prog(u, .95, .5, E.inout), ball = [W / 2 - m.r * 1.3, H / 2 - m.r * 1.3, m.r * 2.6, m.r * 2.6]; let rect = u < .55 ? mix(from, mid, one) : u < .95 ? mix(mid, ball, two) : mix(ball, m.dot, three); if (u > .95) rect[1] -= Math.sin(three * Math.PI) * S * .05;
    letters(prog(u, 1.05, .6, x => x), true); const seen = prog(u, .05, .25, E.sine); if (seen < 1) await show(old, t, { rect, r: rect[3] / 2, crop: cover(prev.box, rect[2], rect[3]) }); solid(rect, 9999, INK, seen);
  },
};
async function tile(s, i, u, t, me, a) {
  const home = tiles(s), order = Math.hypot(home[i][0] - home[me][0], home[i][1] - home[me][1]) / S, p = i === me ? 1 : prog(u, s.move * .42 + order * .22, .6, E.back), over = i === s.pick ? prog(t, s.t1 - .5, .3) : 0; if (p <= 0 || a <= 0) return; let [x, y, w, h] = mix([home[me][0] + home[me][2] * .1, home[me][1] + home[me][3] * .1, home[me][2] * .8, home[me][3] * .8], home[i], p); const z = 1 + .07 * over - .04 * (i === s.pick ? pressing(t, s.t1) : 0); [x, y, w, h] = [x - w * (z - 1) / 2, y - h * (z - 1) / 2, w * z, h * z];
  const f = await picture({ clip: s.clips[i] }, t + i * .37 * (i === s.pick || i === me ? 0 : 1)); c.save(); c.globalAlpha = a * clamp(p * 3); shadow([x, y, w, h], S * .02, .8); round(x, y, w, h, S * .02); c.clip(); draw(f, cover([0, 0, f.width, f.height], w, h), [x, y, w, h]); const dim = i === s.pick ? 0 : prog(t, s.t1 - .5, .3) * .28; if (dim) { c.fillStyle = PAPER; c.globalAlpha = a * dim; c.fillRect(x, y, w, h); } c.restore();
}
async function wall(s, u, t, me, a) { for (let i = 0; i < s.clips.length; i++) if (i !== me && i !== s.pick || u >= s.d && i !== me) await tile(s, i, Math.min(u, s.d), t, s.clips.indexOf(F.steps[F.steps.indexOf(s) - 1].clip), a); }

/* ---- the pointer: it goes to every place that is pressed, and ends where it began */
let stops;
function plan() {
  const home = [W * .8, H * (tall ? .72 : .82)]; stops = [{ t: 0, p: home }];
  F.steps.forEach((s, k) => { let b; if (s.do === 'name') b = pill().rect; if (s.do === 'click') b = onStage(view(k, s.t1), s.box); if (s.do === 'wall') b = tiles(s)[s.pick]; if (b) stops.push({ t: s.t1, p: [clamp(b[0] + b[2] * (b[2] > S * .5 ? .7 : .62), 0, W * .96), clamp(b[1] + b[3] * .62, 0, H * .96)], press: true }); }); stops.push({ t: F.seconds, p: home });
}
function pointer(t) {
  let i = stops.findIndex(s => t < s.t); if (i < 1) i = stops.length - 1; const a = stops[i - 1], b = stops[i], long = Math.min(1.05, (b.t - a.t) * .62), end = b.press ? b.t - .16 : b.t - .25, p = prog(t, end - long, long, E.inout), d = Math.hypot(b.p[0] - a.p[0], b.p[1] - a.p[1]), x = lerp(a.p[0], b.p[0], p) + Math.sin(p * Math.PI) * d * .06, y = lerp(a.p[1], b.p[1], p) - Math.sin(p * Math.PI) * d * .1, near = stops.reduce((m, s) => s.press ? Math.max(m, pressing(t, s.t)) : m, 0), z = S * .043 * (1 - .14 * near);
  for (const s of stops) if (s.press) { const q = clamp((t - s.t) / .5); if (q > 0 && q < 1) { c.save(); c.globalAlpha = (1 - q) * .55; c.strokeStyle = F.product.color; c.lineWidth = S * .006 * (1 - q * .6); c.beginPath(); c.arc(...s.p, S * (.012 + .085 * E.out(q)), 0, 7); c.stroke(); c.restore(); } }
  c.save(); c.translate(x, y); c.rotate(-.06); c.scale(z / 24, z / 24); c.shadowColor = 'rgba(0,0,0,.35)'; c.shadowBlur = z * .3; c.shadowOffsetY = z * .12; c.beginPath(); c.moveTo(0, 0); c.lineTo(0, 25.5); c.lineTo(6.1, 19.9); c.lineTo(10.1, 29); c.lineTo(14.6, 27); c.lineTo(10.6, 18.2); c.lineTo(18.6, 17.6); c.closePath(); c.lineJoin = 'round'; c.fillStyle = '#111'; c.fill(); c.shadowColor = 'transparent'; c.strokeStyle = '#fff'; c.lineWidth = 2; c.stroke(); c.restore();
}

async function one(t) {
  t = clamp(t, 0, F.seconds - 1e-4); let k = F.steps.findIndex(s => t < s.t1); if (k < 0) k = F.steps.length - 1; const s = F.steps[k]; c.setTransform(1, 0, 0, 1, 0, 0); c.globalAlpha = 1; c.filter = 'none'; await DO[s.do](s, t - s.t0, t, k);
  for (const x of F.steps) if (x.text && t >= x.t0 && t < x.till + .25) { const v = x.do === 'open' ? view(F.steps.indexOf(x), t) : null; words(x.text, t - x.t0, x.till - x.t0, H * (tall ? .14 : .1), v && (v.glow || v.full)); }
  pointer(t);
}
window.start = async film => {
  F = film; [W, H] = F.size; S = Math.min(W, H); tall = H > W * 1.2; INK = F.product.ink; PAPER = F.product.paper; main = canvas(W, H); sub = canvas(W, H); document.body.append(main); c = sub.getContext('2d', { alpha: false }); glowBox = canvas(Math.round(W / 24), Math.round(H / 24));
  await document.fonts.load('700 40px Manrope'); await document.fonts.load('800 40px Manrope'); await Promise.all(Object.values(F.shots).map(load)); plan(); return true;
};
/* fast moments are drawn several times and averaged, as an open shutter would see them */
window.frame = async (t, quality = .94) => {
  const s = F.steps.find(x => t < x.t1) || F.steps.at(-1), u = t - s.t0, moving = s.do === 'name' ? u > s.hold && u < s.hold + 1 : s.do === 'click' ? s.to || false : s.do === 'close' ? u < 1.6 : u < s.move + .1, n = moving ? F.shutter * (s.to ? 2 : 1) : 1, /* a long way across a page needs more of them */ m = main.getContext('2d', { alpha: false });
  for (let i = 0; i < n; i++) { await one(t + (n > 1 ? (i / n - .5) * .5 / F.fps : 0)); m.globalAlpha = 1 / (i + 1); m.drawImage(sub, 0, 0); }
  if (pics.size > 140) for (const [url] of pics) if (/\/\d{4}\.jpg$/.test(url)) { pics.delete(url); if (pics.size <= 90) break; }
  return main.toDataURL('image/jpeg', quality).slice(23);
};
window.loaded = true;
