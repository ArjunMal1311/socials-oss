/* Hand-painted storybook: everything is built from bristle strokes in a few colours, on canvas grain, with captions on torn
   paper strips and a camera that starts close and pulls back. */
KITS.paint = () => {
  const SERIF = "'EB Garamond'", k = { SERIF };
  const hex = h => { const n = parseInt(h.slice(1), 16); return [n >> 16, n >> 8 & 255, n & 255]; };
  k.shade = (h, a) => `rgb(${hex(h).map(v => Math.round(clamp(v + a, 0, 255))).join()})`;

  /* one brush stroke: a bundle of thin hairs with paint running out at the end */
  k.stroke = (c, x, y, len, wid, ang, color, r, { alpha = .5, bend = .12 } = {}) => {
    const hairs = Math.max(4, Math.round(wid / 3)), cs = Math.cos(ang), sn = Math.sin(ang), b = (r() - .5) * 2 * bend * len, [R, G, B] = hex(color); c.lineCap = 'round';
    for (let i = 0; i < hairs; i++) { const o = (i / (hairs - 1) - .5) * wid, l = len * (.72 + r() * .28), s = r() * len * .08, d = (r() - .5) * 26; c.strokeStyle = `rgba(${R + d | 0},${G + d | 0},${B + d | 0},${alpha * (.45 + r() * .55)})`; c.lineWidth = wid / hairs * (.8 + r() * 1.1);
      const P = (u, v) => [x + u * cs - v * sn, y + u * sn + v * cs]; c.beginPath(); c.moveTo(...P(s - len / 2, o)); c.quadraticCurveTo(...P(0, o + b), ...P(l - len / 2, o + b * .2)); c.stroke(); } };
  /* cover an area with strokes. field(x, y) -> {color, ang} lets the strokes follow a form */
  k.cover = (c, x, y, w, h, colors, { len = 130, wid = 26, ang = 0, spread = .25, density = 1, alpha = .5, seed = 1, field } = {}) => { const r = rng(seed), n = Math.round(w * h / (len * wid) * 2.1 * density);
    for (let i = 0; i < n; i++) { const X = x + r() * w, Y = y + r() * h, f = field ? field(X, Y, r) : {}; k.stroke(c, X, Y, len * (.6 + r() * .8), wid * (.6 + r() * .7), (f.ang ?? ang) + (r() - .5) * 2 * spread, f.color || colors[Math.floor(r() * colors.length)], r, { alpha }); } };
  /* a painted shape as a sprite: path(c) builds the outline, edges stay a little uneven, light comes from the upper left */
  k.shape = (w, h, path, colors, { seed = 1, len = 70, wid = 16, ang = .1, edge = true, density = 1.2, spread, field, after } = {}) => sprite(w, h, c => {
    c.save(); path(c); c.fillStyle = colors[0]; c.fill(); c.clip(); k.cover(c, 0, 0, w, h, colors, { len, wid, ang, density, seed, alpha: .6, spread, field }); if (after) after(c); c.restore();
    if (edge) { const n = wave(seed + 70); c.save(); path(c); c.globalCompositeOperation = 'source-atop'; c.lineWidth = 9; c.strokeStyle = k.shade(colors[0], -62).replace('rgb', 'rgba').replace(')', ',.38)'); c.stroke(); c.lineWidth = 3; c.setLineDash([60, 9, 24, 14]); c.lineDashOffset = n(3) * 50; c.strokeStyle = k.shade(colors[0], -92).replace('rgb', 'rgba').replace(')', ',.5)'); c.stroke(); c.restore(); } });

  /* torn paper caption */
  k.strip = (text, { size = 66, seed = 1, max = 940 } = {}) => { const m = mk(9, 9).getContext('2d'); do { m.font = `italic 600 ${size}px ${SERIF}`; size -= 2; } while (m.measureText(text).width + 72 > max); size += 2; const w = m.measureText(text).width + 72, h = size * 1.5, p = 22, n = wave(seed), n2 = wave(seed + 4);
    const tear = (c, d, a) => { let i = 0; const j = () => { i++; return a * (.6 * n(i * .3) + .5 * n2(i * 1.1)); }; c.beginPath(); for (let x = d; x <= w - d; x += 6) c.lineTo(p + x, p + d + j()); for (let y = d; y <= h - d; y += 6) c.lineTo(p + w - d + j(), p + y); for (let x = w - d; x >= d; x -= 6) c.lineTo(p + x, p + h - d + j()); for (let y = h - d; y >= d; y -= 6) c.lineTo(p + d + j(), p + y); c.closePath(); };
    return sprite(w + p * 2, h + p * 2 + 8, c => { c.save(); c.shadowColor = 'rgba(50,25,5,.5)'; c.shadowBlur = 14; c.shadowOffsetY = 7; c.fillStyle = '#fffaf0'; tear(c, 0, 6); c.fill(); c.restore(); c.save(); tear(c, 4, 5); c.clip(); c.fillStyle = '#f3e7cb'; c.fillRect(0, 0, w + 60, h + 60); k.cover(c, 0, 0, w + 44, h + 44, ['#f7edd6', '#ecdcba', '#f4e6c8'], { len: 90, wid: 18, seed, alpha: .35 }); c.restore(); c.font = `italic 600 ${size}px ${SERIF}`; c.fillStyle = '#3c2412'; c.fillText(text, p + 36, p + h * .67); }); };
  k.putStrip = (c, s, x, y, age, rot = -1) => { if (age <= 0) return; const p = prog(age, 0, .4, 'back'); put(c, s, x + (1 - p) * -120, y, { ax: 0, rot: rot + (1 - p) * -5, alpha: clamp(age * 7) }); };

  /* camera: keys = [[time, centre x, centre y, zoom], ...] in world units; call k.look, draw the world, then c.restore() */
  k.look = (c, t, keys, depth = 1) => { let a = keys[0], b = a; for (const q of keys) { if (q[0] <= t) a = b = q; else { b = q; break; } } const p = a === b ? 0 : EASE.inout(clamp((t - a[0]) / (b[0] - a[0]))), z = Math.exp(lerp(Math.log(a[3]), Math.log(b[3]), p)), base = keys[keys.length - 1][3], u = Math.abs(a[3] - b[3]) < 1e-4 ? p : (1 / a[3] - 1 / z) / (1 / a[3] - 1 / b[3]), x = lerp(a[1], b[1], u), y = lerp(a[2], b[2], u), Z = base * Math.pow(z / base, depth); c.save(); c.translate(W / 2, H / 2); c.scale(Z, Z); c.translate(-(keys[keys.length - 1][1] + (x - keys[keys.length - 1][1]) * depth), -(keys[keys.length - 1][2] + (y - keys[keys.length - 1][2]) * depth)); return Z; };

  /* canvas weave and warm edges over the finished picture */
  const weave = sprite(W, H, c => { const r = rng(5); for (let y = 0; y < H; y += 4) { c.fillStyle = `rgba(60,30,5,${.03 + r() * .06})`; c.fillRect(0, y, W, 1.6); c.fillStyle = `rgba(255,245,220,${.03 + r() * .06})`; c.fillRect(0, y + 2, W, 1.4); } for (let x = 0; x < W; x += 4) { c.fillStyle = `rgba(60,30,5,${.03 + r() * .06})`; c.fillRect(x, 0, 1.6, H); c.fillStyle = `rgba(255,245,220,${.03 + r() * .05})`; c.fillRect(x + 2, 0, 1.4, H); } c.drawImage(noiseSprite(W, H, .07, 8), 0, 0); const g = c.createRadialGradient(W / 2, H * .47, H * .3, W / 2, H / 2, H * .68); g.addColorStop(0, 'rgba(70,30,5,0)'); g.addColorStop(1, 'rgba(70,30,5,.42)'); c.fillStyle = g; c.fillRect(0, 0, W, H); });
  k.finish = c => c.drawImage(weave, 0, 0);
  return k;
};
