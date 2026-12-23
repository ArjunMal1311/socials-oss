/* Facts: a virus attaches to a cell to get in; the infected cell sends out alarm signals (interferons); white blood cells
   (phagocytes) swallow and digest the virus; antibodies, usually days later in a first infection, stick to the rest and
   block them from entering cells (NCBI Bookshelf NBK8423, Cleveland Clinic). */
scene('glow', {
  duration: 6,
  cues: [[0, 'whoosh'], [.75, 'stick'], [.8, 'pop'], [1.2, 'beam'], [1.95, 'pop'], [2.35, 'gulp'], [3.1, 'beam'], [3.6, 'pop'], [3.75, 'tick'], [3.95, 'tick'], [4.2, 'sparkle']],
  draw(k, c, t) {
    const C = k.C, cam = 1.06 - .06 * prog(t, 0, 1.2) + .02 * Math.sin(t * .5); k.space(c, t);
    c.save(); c.translate(W / 2, 1000); c.scale(cam, cam); c.translate(-W / 2, -1000);
    /* red blood cells far behind */
    for (const [x, y, r, s, v] of [[960, 250, 120, 3, 9], [120, 760, 70, 5, 14], [820, 700, 78, 7, 12], [1010, 1500, 130, 8, 8], [640, 560, 46, 2, 16]]) { const X = x + Math.sin(t * .5 + s) * 14, Y = y - t * v; c.save(); c.globalAlpha = .5; k.blob(c, X, Y, r, t, { seed: s, sy: .86 }); k.flat(c, X, Y, r, { fill: '#b03670', rim: '#7d2257', glow: '#e0408c', halo: 30, hi: false }); c.fillStyle = 'rgba(80,16,70,.55)'; k.blob(c, X, Y, r * .45, t, { seed: s + 1, sy: .8 }); c.fill(); c.restore(); }
    /* the body cell */
    const alarm = clamp((t - 1.0) / .3) * (1 - clamp((t - 2.6) / .8)), cx = 330, cy = 1370, cr = 430; k.light(c, cx, cy, cr * 1.7, alarm > .02 ? '#ffb347' : '#ff7a7a', .35 + .45 * alarm * (.6 + .4 * Math.sin(t * 16)));
    k.blob(c, cx, cy, cr, t, { seed: 12, wob: .018, n: 18 }); k.flat(c, cx, cy, cr, { fill: '#ff9183', rim: '#e5626b', glow: '#ff6f7e', halo: 80 });
    for (let i = 0; i < 15; i++) { const a = -1.45 + i * .125, x = cx + Math.cos(a) * cr, y = cy + Math.sin(a) * cr; c.fillStyle = '#ffc9ae'; c.beginPath(); c.arc(x, y, 15, 0, 7); c.fill(); }
    k.blob(c, cx - 30, cy + 40, 150, t, { seed: 4, wob: .05 }); k.flat(c, cx - 30, cy + 40, 150, { fill: '#d94f86', rim: '#b23273', glow: '#ff5fa0', halo: 26 });
    for (const [x, y, a] of [[130, 1180, .5], [500, 1290, -.4], [470, 1610, .9], [90, 1530, -1.1], [330, 1120, .1]]) { c.save(); c.translate(x, y + Math.sin(t * 1.4 + x) * 6); c.rotate(a); c.fillStyle = '#ffb8a2'; c.beginPath(); c.roundRect(-46, -21, 92, 42, 21); c.fill(); c.strokeStyle = '#e87870'; c.lineWidth = 5; for (let i = -2; i < 3; i++) { c.beginPath(); c.moveTo(i * 15, -10); c.lineTo(i * 15, 10); c.stroke(); } c.restore(); }

    /* step 1: the virus docks on the cell */
    const dock = [cx + Math.cos(-.72) * (cr + 62), cy + Math.sin(-.72) * (cr + 62)], fly = prog(t, 0, .75, 'in'), inside = prog(t, 2.05, 2.75, 'inout'), wx = lerp(1330, 800, prog(t, 1.75, 2.35, 'inout')) + 10 * Math.sin(t * 1.3), wy = 1080 + 10 * Math.cos(t * 1.1);
    const v1 = [lerp(lerp(1170, dock[0], fly), wx - 40, inside), lerp(lerp(960, dock[1], fly) - Math.sin(fly * 3.1) * 110, wy + 10, inside)], eaten = prog(t, 2.6, 3.25, 'inout');
    const cellv = () => k.spiky(c, v1[0], v1[1], lerp(74, 46, inside) * (1 - eaten * .7), t, { alpha: 1 - eaten });
    /* two more viruses drift about until the antibodies tag them */
    const others = [[190, 760, 58, 3.75], [905, 640, 50, 3.95]];

    /* step 2: a white blood cell reaches out and swallows it */
    const grab = Math.sin(clamp((t - 2.0) / .75) * Math.PI), wr = 235; if (inside < .35) cellv();
    k.light(c, wx, wy, wr * 2, '#cfd4ff', .5); k.blob(c, wx - grab * 34, wy + grab * 8, wr, t * 1.5, { seed: 20, wob: .075, sx: 1.05 + grab * .13 }); k.flat(c, wx, wy, wr * 1.1, { fill: '#f7f4ff', rim: '#c5c4f3', glow: '#dfe2ff', halo: 80, hi: false });
    if (inside >= .35) { c.save(); c.globalAlpha = 1 - prog(t, 3.0, 3.35); c.fillStyle = 'rgba(154,107,255,.25)'; c.strokeStyle = '#8f76f0'; c.lineWidth = 6; c.beginPath(); c.arc(v1[0], v1[1], 88, 0, 7); c.fill(); c.stroke(); c.restore(); cellv(); if (eaten > 0 && eaten < 1) for (let i = 0; i < 12; i++) { const a = i * .52 + t, d = eaten * 76; c.fillStyle = k.rgba(C.mint, 1 - eaten); c.beginPath(); c.arc(v1[0] + Math.cos(a) * d, v1[1] + Math.sin(a) * d, 9 * (1 - eaten) + 2, 0, 7); c.fill(); } }
    for (const [x, y, r] of [[60, 44, 52], [112, 12, 46], [122, 78, 44]]) { c.fillStyle = '#7f52e6'; c.beginPath(); c.arc(wx + x, wy + y + 5, r, 0, 7); c.fill(); } for (const [x, y, r] of [[60, 44, 48], [112, 12, 42], [122, 78, 40]]) { c.fillStyle = '#a47dff'; c.beginPath(); c.arc(wx + x - 3, wy + y, r, 0, 7); c.fill(); }
    k.burst(c, dock[0] - 30, dock[1] + 30, (t - .75) / .6, C.pink); k.beam(c, [dock[0] - 40, dock[1] + 30], [700, 1420], [wx - 40, wy + 60], (t - 1.2) / .62, C.yellow); k.burst(c, wx - 40, wy + 60, (t - 1.85) / .55, C.yellow, 230);

    /* step 3: antibodies lock on to the others */
    for (const [i, [x0, y0, r, hit]] of others.entries()) { const x = x0 + Math.sin(t * .8 + i * 2) * 14, y = y0 + Math.cos(t * .7 + i) * 14, g = prog(t, hit + .1, hit + .5); k.spiky(c, x, y, r, t, { grey: g, rot: i }); k.beam(c, [wx, wy - 120], [lerp(wx, x, .5) + (i ? 120 : -60), 860], [x, y], (t - 3.1 - i * .15) / .55, '#7fe3ff'); k.burst(c, x, y, (t - hit) / .55, '#7fe3ff', 150);
      for (let j = 0; j < 6; j++) { const a = j * Math.PI / 3 + .3 + i, q = prog(t, hit - .35 + j * .035, hit + .12 + j * .035, 'inout'); if (q <= 0) continue; const d = lerp(420, r * 1.62, q), X = x + Math.cos(a + (1 - q) * 1.4) * d, Y = y + Math.sin(a + (1 - q) * 1.4) * d; c.save(); c.translate(X, Y); c.rotate(a + Math.PI / 2); c.globalAlpha = clamp(q * 3); c.strokeStyle = '#8fe9ff'; c.shadowColor = '#4fd2ff'; c.shadowBlur = 16; c.lineWidth = 10; c.lineCap = 'round'; c.beginPath(); c.moveTo(0, -34); c.lineTo(0, -4); c.moveTo(0, -4); c.lineTo(-18, 20); c.moveTo(0, -4); c.lineTo(18, 20); c.stroke(); c.restore(); } }
    for (const [x, y, r, a] of [[610, 1530, 34, 4.2], [980, 930, 40, 4.32], [500, 860, 26, 4.45], [860, 1400, 24, 4.55]]) k.sparkle(c, x, y, r * (1 + .15 * Math.sin(t * 6 + x)), prog(t, a, a + .25) * (.65 + .35 * Math.sin(t * 5 + y)));
    c.restore();
    k.title(c, [[['Your body']], [['vs. a '], ['virus', C.mint]]], 330, prog(t, 0, .6, 'linear') + (t <= 0 ? .35 : 0));
    k.pill(c, 'A virus latches on', 440, 850, prog(t, .8, 1.1, 'linear') * (1 - prog(t, 3.3, 3.5, 'linear')), { num: 1, color: C.pink, to: [lerp(dock[0], v1[0], inside) - 20, lerp(dock[1], v1[1], inside) - 60] });
    k.pill(c, 'White cell eats it', 740, 1385, prog(t, 1.95, 2.25, 'linear'), { num: 2, color: C.yellow, to: [wx - 10, wy + 170] });
    k.pill(c, 'Antibodies block the rest', 470, 900, prog(t, 3.6, 3.9, 'linear'), { num: 3, color: '#7fe3ff', to: [215, 815] });
  },
});
