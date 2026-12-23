/* Facts: IATA, December 2026 outlook. Fuel is 31.9% of airline costs in 2026, labour is the next biggest bill,
   and airlines keep about $4.30 for each passenger in 2026. */
scene('paper', {
  duration: 6,
  cues: [[0, 'whoosh'], [.35, 'slap'], [.55, 'plane'], [1.15, 'scribble'], [1.65, 'slap'], [2.0, 'marker'], [2.0, 'pin'], [2.55, 'slap'], [2.9, 'marker'], [2.9, 'pin'], [3.45, 'slap'], [3.8, 'marker'], [3.8, 'pin']],
  setup(k) {
    const RED = '#d8432a', NAVY = '#22485a';
    /* the plane: drawn like a printed photo, 1040 x 470, nose to the right */
    const plane = lit => k.cutout(1040, 480, c => {
      const G = (x0, y0, x1, y1, ...s) => { const g = c.createLinearGradient(x0, y0, x1, y1); s.forEach((v, i) => g.addColorStop(i / (s.length - 1), v)); return g; };
      const P = (d, f) => { const p = new Path2D(d); if (f) { c.fillStyle = f; c.fill(p); } return p; };
      P('M560 178 L450 26 Q444 16 460 18 L520 28 L720 176 Z', G(450, 20, 640, 180, '#8b979d', '#dfe4e3'));                    // far wing
      P('M150 214 L20 232 Q8 236 16 244 L60 262 L220 262 Z', G(20, 230, 200, 262, '#7f8b92', '#c3cbcc'));                      // far tailplane
      P('M96 214 L38 34 Q36 22 50 22 L124 26 Q138 28 148 40 L286 184 Z', G(40, 20, 260, 210, '#f0634a', RED, '#a92f1b'));       // fin
      P('M100 120 L190 118 L214 144 L108 146 Z', '#f6efe0');
      const body = P('M60 236 Q60 206 120 200 L300 178 Q600 156 806 160 Q920 164 990 206 Q1022 226 1010 244 Q990 274 880 288 Q640 316 420 312 Q220 306 116 270 Q64 252 60 236 Z', G(0, 156, 0, 314, '#ffffff', '#f3f1ea', '#c9cdca', '#8f999c'));
      c.save(); c.clip(body); P('M40 262 Q400 268 700 252 Q880 242 1040 214 L1040 330 L40 330 Z', G(0, 230, 0, 312, '#ef5a3f', RED, '#9c2a17')); P('M40 252 Q400 258 700 242 Q880 232 1040 204 L1040 214 Q880 242 700 252 Q400 268 40 262 Z', NAVY);
      c.fillStyle = 'rgba(255,255,255,.5)'; c.fillRect(200, 172, 640, 7); c.restore();
      c.strokeStyle = 'rgba(40,60,70,.55)'; c.lineWidth = 3; for (const x of [262, 846]) { c.beginPath(); c.roundRect(x, 190, 30, 50, 6); c.stroke(); }
      for (let i = 0; i < 22; i++) { const x = 314 + i * 24, y = 203 - i * .55; c.fillStyle = lit === 'seat' && i === 13 ? '#ffd21f' : '#26414f'; c.beginPath(); c.roundRect(x, y, 13, 20, 6); c.fill(); c.fillStyle = 'rgba(255,255,255,.35)'; c.fillRect(x + 2, y + 3, 4, 7); }
      P('M902 184 Q944 190 972 208 L914 212 Q900 206 902 184 Z', lit === 'crew' ? '#ffd21f' : G(900, 184, 960, 212, '#1a2f3b', '#46687a')); c.strokeStyle = '#f4f2ea'; c.lineWidth = 4; c.beginPath(); c.moveTo(932, 186); c.lineTo(936, 212); c.stroke();
      P('M160 246 L44 330 Q38 338 50 338 L110 332 L270 256 Z', G(60, 340, 240, 250, '#8d999e', '#e6e9e6'));                   // near tailplane
      P('M640 338 Q640 312 672 310 L748 306 Q778 306 780 336 Q780 366 748 368 L672 368 Q642 364 640 338 Z', G(0, 306, 0, 368, '#f7f6f1', '#a9b3b5', '#6e7b80')); P('M756 306 Q782 308 782 337 Q782 366 756 368 Q740 340 756 306 Z', RED); P('M762 314 Q775 318 775 337 Q775 356 762 361 Q750 338 762 314 Z', '#1d2c34');
      const wing = P('M690 268 L330 452 Q318 464 338 464 L404 456 L520 398 Q700 330 806 262 Z', G(340, 460, 720, 260, '#8b979c', '#d7dcda', '#f4f4ef'));
      if (lit === 'fuel') { c.save(); c.clip(wing); P('M660 288 L392 424 L452 416 L540 372 Q680 318 752 274 Z', '#ffd21f'); c.restore(); }
      c.strokeStyle = 'rgba(50,70,80,.5)'; c.lineWidth = 3; c.beginPath(); c.moveTo(706, 290); c.lineTo(404, 442); c.stroke();
    }, { edge: 13, dots: { cell: 8, alpha: .24 } });
    return {
      sky: k.sky('#6f9fab', '#dfe6d6'), far: k.ridge({ h: 900, seed: 21, light: '#eef1ec', dark: '#6d94a3', amp: 300 }), mid: k.ridge({ h: 760, seed: 5, light: '#e4eae6', dark: '#33586b', amp: 300 }), near: k.ridge({ h: 470, seed: 33, light: '#a9764c', dark: '#4d2f1f', amp: 130, rough: .45, glint: '214,160,104' }),
      clouds: [k.cloud(400, 170, 2), k.cloud(330, 140, 8), k.cloud(470, 190, 14)],
      planes: { none: plane(), fuel: plane('fuel'), crew: plane('crew'), seat: plane('seat') },
      ribbon: k.torn(420, 118, { color: '#d8432a', seed: 6, sides: 'trb', dots: { cell: 7, alpha: .16, ink: '90,10,0' } }),
      tags: [k.tag('Fuel', 'about a third of the cost', { seed: 3 }), k.tag('Crew and staff', 'the next biggest bill', { seed: 12, tape: 1 }), k.tag('Profit', 'about $4 a passenger', { seed: 19 })],
    };
  },
  draw(k, c, t, s) {
    const T = step(t), r = rng(1 + Math.floor(t * 8)), j = a => (r() - .5) * a, drift = t * 9;
    c.drawImage(s.sky, 0, 0);
    put(c, s.clouds[0], 150 + drift * 2.2, 190 + j(2), { rot: -2 }); put(c, s.clouds[2], 930 + drift * 1.5, 560 + j(2), { rot: 1.5 });
    put(c, s.far, W / 2 - drift * .7, 1330 + (1 - prog(T, 0, .5)) * 300, {}); put(c, s.mid, W / 2 + 40 - drift * 1.4, 1610 + (1 - prog(T, .08, .58)) * 380, {});
    put(c, s.clouds[1], 180 - drift * 1.2, 930 + j(2), { rot: 2 });
    /* the headline sits behind the plane */
    k.words(c, 'Why flights', 62, 318, { size: 138, color: '#3c6473', p: prog(t, .05, .5, 'linear') });
    k.words(c, 'cost', 196, 622, { size: 430, italic: true, weight: 600, color: '#24404d', spacing: -8, p: prog(t, .2, .75, 'linear') });
    put(c, s.ribbon, lerp(-320, 196, prog(T, .35, .7)), 698 + j(1.5), { rot: -1.6 }); c.save(); c.translate(lerp(-460, 74, prog(T, .35, .7)), 720); c.rotate(-.028); c.font = "500 74px 'EB Garamond'"; c.fillStyle = '#fff8ec'; c.fillText('so much', 0, 0); c.restore();
    /* the plane flies in and hovers; the part a tag talks about turns yellow */
    const p = prog(T, .3, 1.15, 'out'), x = lerp(-700, 545, p), y = 950 + Math.sin(T * 2.1) * 9 + (1 - p) * 90, rot = -5.5 + (1 - p) * -5 + j(.7), on = (a, b) => t > a && t < b && Math.floor((t - a) * 7) % 2 === 0;
    const lit = (t > 2 && t < 2.55 && !on(2.12, 2.4)) ? 'fuel' : (t > 2.9 && t < 3.45 && !on(3.02, 3.3)) ? 'crew' : (t > 3.8 && !on(3.92, 4.2)) ? 'seat' : 'none';
    put(c, s.planes[lit], x, y, { rot, scale: .98 });
    k.arrow(c, [905, 330], [1080, 490], [975, 790], prog(t, 1.15, 1.6, 'inout'));
    const at = (px, py) => { const a = rot * Math.PI / 180, u = (px - 520) * .98, v = (py - 240) * .98; return [x + u * Math.cos(a) - v * Math.sin(a), y + u * Math.sin(a) + v * Math.cos(a)]; };
    const A = at(470, 398), B = at(936, 200), C = at(632, 206);
    k.thread(c, A, [A[0] - 60, A[1] + 60], [300, 1190], prog(t, 1.95, 2.2)); k.thread(c, B, [B[0] + 60, B[1] + 240], [800, 1330], prog(t, 2.85, 3.1)); k.thread(c, C, [C[0] + 90, C[1] + 330], [420, 1490], prog(t, 3.75, 4.0));
    k.putTag(c, s.tags[0], 306, 1252, t - 1.65, -2.4); k.putTag(c, s.tags[1], 738, 1384, t - 2.55, 1.8); k.putTag(c, s.tags[2], 318, 1516, t - 3.45, -1.5);
    k.pin(c, ...A, prog(t, 1.95, 2.15, 'linear')); k.pin(c, ...B, prog(t, 2.85, 3.05, 'linear')); k.pin(c, ...C, prog(t, 3.75, 3.95, 'linear'));
    put(c, s.near, W / 2 - drift * 1.3, 1830 + (1 - prog(T, .15, .65)) * 300, {});
    c.save(); c.globalAlpha = .75 * prog(t, 4, 4.4); c.font = "italic 500 30px 'EB Garamond'"; c.fillStyle = '#fff6e4'; c.textAlign = 'center'; c.fillText('Source: IATA, December 2026', W / 2, 1880); c.restore();
  },
});
