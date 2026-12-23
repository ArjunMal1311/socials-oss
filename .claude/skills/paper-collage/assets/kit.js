/* Paper photo-collage: torn sheets, printed halftone, cut-outs with a white sticker edge, soft shadows, stop-motion wobble. */
KITS.paper = () => {
  const SERIF = "'EB Garamond'", DISPLAY = "'DM Serif Display'", INK = '#20333d';
  const speck = noiseSprite(540, 960, .09, 3);
  const k = { SERIF, DISPLAY, INK };

  /* printed paper: tint, blotches, fibres */
  k.texture = (c, w, h, seed = 1, amt = 1) => {
    const r = rng(seed); c.save(); c.globalCompositeOperation = 'source-atop';
    for (let i = 0; i < 26; i++) { const x = r() * w, y = r() * h, q = (.12 + r() * .3) * Math.max(w, h), g = c.createRadialGradient(x, y, 0, x, y, q); g.addColorStop(0, `rgba(${r() < .5 ? '255,250,235' : '60,45,20'},${.05 * amt})`); g.addColorStop(1, 'rgba(128,110,80,0)'); c.fillStyle = g; c.fillRect(0, 0, w, h); }
    c.lineWidth = 1; for (let i = 0; i < w * h / 2600; i++) { const x = r() * w, y = r() * h, a = r() * 6.3, l = 4 + r() * 14; c.strokeStyle = r() < .5 ? `rgba(255,255,255,${.16 * amt})` : `rgba(50,35,15,${.09 * amt})`; c.beginPath(); c.moveTo(x, y); c.quadraticCurveTo(x + Math.cos(a) * l, y + Math.sin(a) * l, x + Math.cos(a + .7) * l * 1.4, y + Math.sin(a + .7) * l * 1.4); c.stroke(); }
    c.drawImage(speck, 0, 0, Math.max(w, 540), Math.max(h, 960)); c.restore();
  };

  /* dots like a magazine print: darker areas get bigger dots */
  k.halftone = (s, { cell = 9, ink = '15,25,40', alpha = .26, angle = 35 } = {}) => {
    const w = s.width, h = s.height, c = s.getContext('2d'), d = c.getImageData(0, 0, w, h).data, a = angle * Math.PI / 180, R = Math.hypot(w, h) / 2;
    c.save(); c.globalCompositeOperation = 'source-atop'; c.fillStyle = `rgba(${ink},${alpha})`; c.beginPath();
    for (let u = -R; u < R; u += cell) for (let v = -R; v < R; v += cell) { const x = w / 2 + u * Math.cos(a) - v * Math.sin(a), y = h / 2 + u * Math.sin(a) + v * Math.cos(a), i = ((y | 0) * w + (x | 0)) * 4; if (x < 0 || y < 0 || x >= w || y >= h || d[i + 3] < 40) continue; const L = (d[i] * .3 + d[i + 1] * .59 + d[i + 2] * .11) / 255, q = cell * .62 * Math.sqrt(1 - L * .96); if (q > .8) { c.moveTo(x + q, y); c.arc(x, y, q, 0, 6.3); } }
    c.fill(); c.restore(); return s;
  };

  /* jagged outline of a w x h rectangle; sides: which edges are torn (t r b l) */
  function jag(c, w, h, seed, amp, pad, sides = 'trbl') {
    const n1 = wave(seed), n2 = wave(seed + 9), n3 = wave(seed + 21); let q = 0; const j = on => { q++; return on ? amp * (.55 * n1(q * .23) + .35 * n2(q * .8) + .35 * n3(q * 1.7)) : 0; }; const S = 6;
    c.beginPath(); c.moveTo(pad, pad);
    for (let x = 0; x <= w; x += S) c.lineTo(pad + x, pad + j(sides.includes('t'))); for (let y = 0; y <= h; y += S) c.lineTo(pad + w + j(sides.includes('r')), pad + y);
    for (let x = w; x >= 0; x -= S) c.lineTo(pad + x, pad + h + j(sides.includes('b'))); for (let y = h; y >= 0; y -= S) c.lineTo(pad + j(sides.includes('l')), pad + y); c.closePath();
  }
  /* a torn sheet: the white core shows along the tear */
  k.torn = (w, h, { color = '#efe6cf', seed = 1, amp = 7, core = 5, sides, draw, dots } = {}) => { const pad = 26, s = sprite(w + pad * 2, h + pad * 2, c => {
      c.fillStyle = '#fbf8f0'; jag(c, w, h, seed, amp * 1.25, pad, sides); c.fill(); });
    const top = sprite(w + pad * 2, h + pad * 2, c => { c.save(); c.translate(core, core); jag(c, w - core * 2, h - core * 2, seed + 5, amp, pad, sides); c.restore(); c.fillStyle = color; c.fill(); if (draw) { c.save(); c.globalCompositeOperation = 'source-atop'; c.translate(pad, pad); draw(c, w, h); c.restore(); } });
    if (dots) k.halftone(top, dots); const c = s.getContext('2d'); c.drawImage(top, 0, 0); k.texture(c, s.width, s.height, seed); return k.lift(s, { blur: 10, dy: 7, alpha: .34 }); };

  /* add a soft shadow under a sprite */
  k.lift = (s, { blur = 16, dx = 4, dy = 12, alpha = .4 } = {}) => { const m = blur * 2 + Math.max(dx, dy); return sprite(s.width + m * 2, s.height + m * 2, c => { c.shadowColor = `rgba(15,20,30,${alpha})`; c.shadowBlur = blur * 2; c.shadowOffsetX = dx; c.shadowOffsetY = dy; c.drawImage(s, m, m); }); };

  /* cut something out of a printed page. draw(c) paints the art on a w x h area; photos work too (c.drawImage). */
  k.cutout = (w, h, draw, { edge = 13, dots = {}, seed = 4, shadow } = {}) => {
    const art = sprite(w, h, draw); if (dots) k.halftone(art, dots); k.texture(art.getContext('2d'), w, h, seed, .7);
    const p = edge + 4, sil = sprite(w, h, c => { c.drawImage(art, 0, 0); c.globalCompositeOperation = 'source-in'; c.fillStyle = '#f8f4ea'; c.fillRect(0, 0, w, h); }), n = wave(seed);
    const s = sprite(w + p * 2, h + p * 2, c => { for (let i = 0; i < 40; i++) { const a = i / 40 * Math.PI * 2, e = edge * (1 + .16 * n(i * .7)); c.drawImage(sil, p + Math.cos(a) * e, p + Math.sin(a) * e); } k.texture(c, w, h, seed + 1, .5); c.drawImage(art, p, p); });
    return k.lift(s, shadow); };

  /* tag: torn card with a bold word, a yellow marker swipe and one short fact. put with k.putTag(c, tag, x, y, t - start) */
  k.tag = (title, fact, { seed = 1, tape = -1, min = 300 } = {}) => {
    const m = mk(9, 9).getContext('2d'); m.font = `58px ${DISPLAY}`; const tw = m.measureText(title).width; m.font = `italic 500 38px ${SERIF}`; const w = Math.max(min, tw + 64, m.measureText(fact).width + 64), h = 142;
    const base = k.torn(w, h, { seed, color: '#fff6df' }), tp = sprite(130, 44, c => { c.fillStyle = 'rgba(226,205,140,.82)'; c.beginPath(); c.moveTo(3, 3); c.lineTo(127, 0); for (let y = 0; y <= 44; y += 6) c.lineTo(126 + (y / 6 % 2) * 4, y); for (let y = 44; y >= 0; y -= 6) c.lineTo((y / 6 % 2) * 4, y); c.fill(); c.fillStyle = 'rgba(255,255,255,.2)'; c.fillRect(0, 8, 130, 7); });
    return { base, tp, tape, title, fact, w, h, tw, seed }; };
  k.putTag = (c, g, x, y, age, rot = -2) => { if (age < 0) return; const a = step(age), p = prog(a, 0, .25, 'back'), r = rng(g.seed + Math.floor(a * 6)), o = a < .1 ? .75 : 1;
    c.save(); c.translate(x, y); c.rotate((rot + (1 - p) * -9 + (r() - .5) * .9) * Math.PI / 180); c.scale(lerp(1.35, 1, p), lerp(1.35, 1, p)); c.globalAlpha = o; put(c, g.base, 0, 0);
    const L = -g.w / 2 + 32, m = prog(age, .3, .62, 'inout'); if (m > 0) { c.fillStyle = '#f6da2c'; c.beginPath(); c.moveTo(L - 12, -47); c.lineTo(L - 12 + (g.tw + 24) * m, -51); c.lineTo(L - 10 + (g.tw + 22) * m, 9); c.lineTo(L - 9, 12); c.fill(); }
    c.fillStyle = '#1d1a16'; c.font = `58px ${DISPLAY}`; c.fillText(g.title, L, -2); c.font = `italic 500 38px ${SERIF}`; c.fillStyle = '#3a332a'; c.fillText(g.fact, L + 2, 46);
    put(c, g.tp, g.tape * (g.w / 2 - 24), -g.h / 2 + 4, { rot: g.tape * 32 }); c.restore(); };

  /* thread from a red pin on the subject to a tag */
  k.thread = (c, from, bend, to, p) => { if (p <= 0) return; const f = quad(from, bend, to); c.save(); c.lineCap = 'round'; c.strokeStyle = 'rgba(0,0,0,.18)'; c.lineWidth = 5; c.translate(3, 6); trace(c, f, 0, p); c.stroke(); c.translate(-3, -6); c.strokeStyle = '#26282b'; c.lineWidth = 4; trace(c, f, 0, p); c.stroke(); c.restore(); };
  k.pin = (c, x, y, p) => { if (p <= 0) return; c.save(); c.translate(x, y); const s = EASE.back(clamp(p)); c.scale(s, s); c.shadowColor = 'rgba(0,0,0,.45)'; c.shadowBlur = 8; c.shadowOffsetY = 4; c.fillStyle = '#fff'; c.beginPath(); c.arc(0, 0, 17, 0, 7); c.fill(); c.shadowColor = 'transparent'; c.fillStyle = '#e23c22'; c.beginPath(); c.arc(0, 0, 12, 0, 7); c.fill(); c.fillStyle = 'rgba(255,255,255,.55)'; c.beginPath(); c.arc(-4, -4, 3.5, 0, 7); c.fill(); c.restore(); };
  /* ink arrow drawn by hand */
  k.arrow = (c, a, m, b, p, w = 7) => { if (p <= 0) return; const f = quad(a, m, b); c.save(); c.strokeStyle = INK; c.lineWidth = w; c.lineCap = c.lineJoin = 'round'; trace(c, f, 0, Math.min(1, p * 1.2)); c.stroke(); if (p > .83) { const q = (p - .83) / .17, z = f(1), y = f(.94), an = Math.atan2(z[1] - y[1], z[0] - y[0]); for (const d of [2.55, -2.5]) { c.beginPath(); c.moveTo(z[0], z[1]); c.lineTo(z[0] + Math.cos(an + d) * 48 * q, z[1] + Math.sin(an + d) * 48 * q); c.stroke(); } } c.restore(); };
  /* words printed straight on the background */
  k.words = (c, text, x, y, { size = 150, italic = false, color = INK, weight = 500, p = 1, spacing = 0 } = {}) => { if (p <= 0) return; c.save(); c.font = `${italic ? 'italic ' : ''}${weight} ${size}px ${SERIF}`; c.letterSpacing = spacing + 'px'; c.fillStyle = color; const n = text.length, seen = Math.ceil(n * clamp(p)); let X = x; for (let i = 0; i < seen; i++) { const q = clamp((p * n - i) * .8); c.save(); c.globalAlpha *= clamp(q * 2); c.fillText(text[i], X, y + (1 - q) * 26); c.restore(); X = x + c.measureText(text.slice(0, i + 1)).width; } c.restore(); };

  /* background pieces */
  k.sky = (a = '#7ea9b2', b = '#d9e3d6') => sprite(W, H, c => { const g = c.createLinearGradient(0, 0, 0, H * .75); g.addColorStop(0, a); g.addColorStop(1, b); c.fillStyle = g; c.fillRect(0, 0, W, H); k.halftone(c.canvas, { cell: 11, alpha: .13, ink: '20,60,80', angle: 20 }); k.texture(c, W, H, 11, 1.2); });
  /* a cloud torn out of a printed sky */
  k.cloud = (w, h, seed) => { const r = rng(seed), n = wave(seed + 2), puffs = Array.from({ length: 7 }, (_, i) => { const u = (i + .5) / 7, q = h * (.24 + .3 * Math.sin(u * Math.PI) * (.6 + r() * .6)); return [30 + u * w, h * .72 - q * .35, q]; });
    const top = x => { let y = h * .8; for (const [px, py, q] of puffs) { const d = Math.abs(x - px) / q; if (d < 1) y = Math.min(y, py - q * Math.sqrt(1 - d * d)); } return y; };
    const out = (c, d) => { c.beginPath(); for (let x = d; x <= w + 60 - d; x += 5) { const e = Math.min(1, Math.min(x - d, w + 60 - d - x) / 40); c.lineTo(x, 20 + lerp(h * .8, top(x), e) + d + 5 * n(x * .16)); } for (let x = w + 60 - d; x >= d; x -= 5) { const e = Math.min(1, Math.min(x - d, w + 60 - d - x) / 60); c.lineTo(x, 20 + h * .8 + h * .14 * e - d + 5 * n(x * .13 + 90)); } c.closePath(); };
    const art = sprite(w + 60, h + 60, c => { out(c, 6); c.clip(); const g = c.createLinearGradient(0, 20, 0, h + 20); g.addColorStop(.25, '#fbf9f2'); g.addColorStop(1, '#a9bec4'); c.fillStyle = g; c.fillRect(0, 0, w + 60, h + 60); }); k.halftone(art, { cell: 8, alpha: .2 });
    return k.lift(sprite(w + 60, h + 60, c => { c.fillStyle = '#fdfaf2'; out(c, 0); c.fill(); c.drawImage(art, 0, 0); }), { blur: 9, dy: 8, alpha: .28 }); };
  /* a mountain or hill torn from a printed photo: rough 0 = rolling hills, 1 = sharp peaks */
  k.ridge = ({ h = 700, seed = 1, light = '#dfe6e4', dark = '#3f6172', rough = 1, amp = 260, lean = 0, glint = '250,250,244' }) => { const w = W + 160, n = wave(seed), n2 = wave(seed + 3), n3 = wave(seed + 7), top = x => 60 + amp * (.5 - .5 * n(x / 260)) + rough * (46 * n2(x / 62) + 17 * n3(x / 21)) + lean * x;
    const path = (c, d) => { c.beginPath(); c.moveTo(0, h + 40); for (let x = 0; x <= w; x += 5) c.lineTo(x, Math.max(6, top(x) + d + 4 * n3(x / 7 + d))); c.lineTo(w, h + 40); c.closePath(); };
    const art = sprite(w, h, c => { path(c, 12); c.clip(); const g = c.createLinearGradient(0, 40, 0, h); g.addColorStop(0, light); g.addColorStop(.75, dark); c.fillStyle = g; c.fillRect(0, 0, w, h); const r = rng(seed + 40);
      for (let i = 0; i < 260 * rough; i++) { const x = r() * w, y = top(x) + 20 + r() * r() * h * .75, l = 30 + r() * 120, up = r() < .5; c.fillStyle = up ? `rgba(${glint},${.1 + r() * .3})` : `rgba(25,50,66,${.08 + r() * .2})`; c.beginPath(); c.moveTo(x, y); c.lineTo(x + (up ? -1 : 1) * l * .55, y + l); c.lineTo(x + (up ? .1 : .16) * l, y + l * (.6 + r() * .5)); c.closePath(); c.fill(); } });
    k.halftone(art, { cell: 9, alpha: .3 }); return k.lift(sprite(w, h, c => { c.fillStyle = '#f7f4ea'; path(c, 0); c.fill(); c.drawImage(art, 0, 0); k.texture(c, w, h, seed); }), { blur: 14, dy: -6, dx: 0, alpha: .35 }); };

  const vig = sprite(W, H, c => { const g = c.createRadialGradient(W / 2, H * .46, H * .32, W / 2, H * .5, H * .72); g.addColorStop(0, 'rgba(30,25,15,0)'); g.addColorStop(1, 'rgba(30,25,15,.38)'); c.fillStyle = g; c.fillRect(0, 0, W, H); });
  k.finish = c => { c.drawImage(vig, 0, 0); };
  return k;
};
