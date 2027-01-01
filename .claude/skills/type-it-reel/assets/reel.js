/* The "type it, get it" reel: a phone types a command, the answer card grows to full screen and plays the scene, next one,
   then a comment card. REEL is filled in by scripts/reel.py; all times come from the voice. */
function reel(R) {
  const ACC = '#ff5a3c', BG = '#111111', F = (w, s, f = 'Inter') => `${w} ${s}px '${f}'`, MONO = 'JetBrains Mono';
  const scenes = SCENES.map(prepare), buf = mk(W, H), bc = buf.getContext('2d');
  const rr = (c, x, y, w, h, r, fill) => { c.beginPath(); c.roundRect(x, y, w, h, r); c.fillStyle = fill; c.fill(); };
  const T = (c, s, x, y, font, col, al = 'left') => { c.font = font; c.fillStyle = col; c.textAlign = al; c.textBaseline = 'middle'; c.fillText(s, x, y); return c.measureText(s).width; };
  const star = (c, x, y, r, col = ACC, rot = 0) => { c.save(); c.translate(x, y); c.rotate(rot); c.fillStyle = col; c.beginPath(); c.moveTo(0, -r); for (let i = 1; i <= 4; i++) { const a = i * Math.PI / 2 - Math.PI / 2, m = a - Math.PI / 4; c.quadraticCurveTo(Math.cos(m) * r * .16, Math.sin(m) * r * .16, Math.cos(a) * r, Math.sin(a) * r); } c.fill(); c.restore(); };
  const play = (i, t) => { bc.setTransform(1, 0, 0, 1, 0, 0); bc.clearRect(0, 0, W, H); scenes[i].paint(bc, clamp(t, 0, scenes[i].duration)); return buf; };
  const thumbs = scenes.map((s, i) => sprite(330, 587, c => { c.imageSmoothingQuality = 'high'; c.beginPath(); c.roundRect(0, 0, 330, 587, 26); c.clip(); c.drawImage(play(i, R.segments[i].show), 0, 0, 330, 587); }));

  const ROWS = ['qwertyuiop', 'asdfghjkl', 'zxcvbnm'], KW = 94, KH = 96, KY = [1444, 1560, 1676], pos = {};
  ROWS.forEach((r, j) => [...r].forEach((ch, i) => { pos[ch] = [W / 2 + (i - (r.length - 1) / 2) * 106, KY[j] + KH / 2]; })); pos[' '] = [585, 1840];
  const keyboard = sprite(W, H, c => { rr(c, 0, 1350, W, 700, 0, '#1c1c1d'); for (const r of ROWS) for (const ch of r) { const [x, y] = pos[ch]; rr(c, x - KW / 2, y - KH / 2, KW, KH, 14, '#434345'); T(c, ch, x, y + 1, F(400, 44), '#f2f2f2', 'center'); }
    for (const [x, w, y, s] of [[14, 122, 1724, '⇧'], [944, 122, 1724, '⌫'], [14, 150, 1840, '123'], [918, 148, 1840, 'return']]) { rr(c, x, y - KH / 2, w, KH, 14, '#2c2c2e'); T(c, s, x + w / 2, y + 1, F(400, s.length > 2 ? 30 : 40), '#e8e8e8', 'center'); } rr(c, 180, 1840 - KH / 2, 722, KH, 14, '#434345'); T(c, 'space', 541, 1841, F(400, 32), '#f2f2f2', 'center'); });

  function top(c, i, over) { if (!over) { T(c, '9:41', 72, 54, F(700, 36), '#fff'); for (let q = 0; q < 3; q++) { c.beginPath(); c.arc(906 + q * 19, 54, 7, 0, 7); c.fill(); } c.strokeStyle = '#fff'; c.lineWidth = 3; c.beginPath(); c.roundRect(970, 42, 40, 23, 7); c.stroke(); rr(c, 975, 47, 28, 13, 3, '#fff'); }
    c.font = F(700, 27, MONO); const a = R.series, b = `${i + 1}/${R.segments.length}`, w = c.measureText(a).width + 48; rr(c, 66, 114, w, 60, 30, over ? 'rgba(15,15,20,.5)' : '#242425'); T(c, a, 90, 145, F(700, 27, MONO), '#f1f1f1');
    if (!over) { rr(c, 440, 114, 236, 60, 30, '#1f1f20'); T(c, 'Chat', 490, 145, F(500, 30), '#a4a4a4', 'center'); rr(c, 540, 114, 136, 60, 30, '#3a3a3c'); T(c, 'Code', 608, 145, F(700, 30), '#fff', 'center'); }
    rr(c, 920, 114, 94, 60, 30, over ? 'rgba(15,15,20,.5)' : '#2c2c2e'); T(c, b, 967, 145, F(700, 29), '#fff', 'center'); }

  function phone(c, i, t) { const s = R.segments[i], cmd = '/' + s.command, full = cmd + ' ' + s.topic; c.fillStyle = BG; c.fillRect(0, 0, W, H); top(c, i);
    let n = 0; while (n < s.keys.length && s.keys[n] <= t) n++; const sent = t >= s.send, down = prog(t, s.send + .05, s.send + .4, 'inout'), dy = down * 640; const txt = sent ? '' : full.slice(0, n);
    /* message bubble and status */
    if (sent) { const p = prog(t, s.send, s.send + .28, 'back'), size = 34; c.font = F(600, size); const w1 = c.measureText(cmd + ' ').width; c.font = F(500, size); const w = w1 + c.measureText(s.topic).width + 56; c.save(); c.translate(W - 66, 1000 * (1 - clamp(p)) + 248); c.scale(lerp(.8, 1, p), lerp(.8, 1, p)); rr(c, -w, -40, w, 80, 26, '#2b2b2d'); T(c, cmd, -w + 28, 1, F(600, size), ACC); T(c, s.topic, -w + 28 + w1, 1, F(500, size), '#f4f4f4'); c.restore();
      const q = clamp((t - s.send - .15) / .15); c.globalAlpha = q; star(c, 92, 352, 19 + 4 * Math.sin(t * 12), ACC, t * 3); T(c, `Running /${s.command}…`, 126, 353, F(500, 33), '#a9a9a9'); c.globalAlpha = 1; }
    /* suggestion and input */
    const sug = !sent && n > 0 && n <= cmd.length; if (sug) { rr(c, 66, 1004, 948, 122, 30, '#2a1b17'); star(c, 124, 1066, 25); T(c, cmd, 174, 1046, F(700, 38), ACC); T(c, s.desc, 174, 1093, F(400, 27), '#b09a94'); }
    rr(c, 66, 1146 + dy, 948, 176, 36, '#212122'); const y = 1204 + dy; if (!txt) T(c, 'Reply…', 102, y, F(400, 38), '#7c7c7e'); else { const a = txt.slice(0, cmd.length); let sz = 40; c.font = F(500, sz); while (c.measureText(full).width > 850) c.font = F(500, --sz); const w = T(c, a, 102, y, F(700, sz), ACC); const w2 = T(c, txt.slice(cmd.length), 102 + w, y, F(500, sz), '#fff'); rr(c, 106 + w + w2, y - 26, 5, 52, 2, ACC); }
    T(c, '+', 116, 1276 + dy, F(400, 44), '#b8b8ba', 'center'); const press = 1 - .18 * Math.sin(clamp((t - s.send + .08) / .2) * Math.PI); c.beginPath(); c.arc(958, 1268 + dy, 31 * press, 0, 7); c.fillStyle = n ? ACC : '#4a4a4c'; c.fill(); c.strokeStyle = '#fff'; c.lineWidth = 6; c.lineCap = c.lineJoin = 'round'; c.beginPath(); c.moveTo(958, 1282 + dy); c.lineTo(958, 1255 + dy); c.moveTo(946, 1267 + dy); c.lineTo(958, 1255 + dy); c.lineTo(970, 1267 + dy); c.stroke();
    c.save(); c.translate(0, dy * 1.15); c.drawImage(keyboard, 0, 0); if (txt) T(c, `“${txt.split(' ').pop()}”`, W / 2, 1396, F(400, 32), '#d0d0d0', 'center');
    if (!sent && n && t - s.keys[n - 1] < .11) { const ch = full[n - 1].toLowerCase(), q = pos[ch]; if (q && ch !== ' ') { c.shadowColor = 'rgba(0,0,0,.5)'; c.shadowBlur = 20; rr(c, q[0] - 58, q[1] - 170, 116, 218, 24, '#6b6b6e'); c.shadowColor = 'transparent'; T(c, ch, q[0], q[1] - 108, F(400, 72), '#fff', 'center'); } else if (ch === ' ') rr(c, 180, 1840 - KH / 2, 722, KH, 14, '#6b6b6e'); } c.restore(); }

  function label(c, s, a) { if (a <= 0) return; c.save(); c.globalAlpha = a; const g = c.createLinearGradient(0, 1630, 0, 1790); g.addColorStop(0, 'rgba(8,8,10,0)'); g.addColorStop(.22, 'rgba(8,8,10,.74)'); g.addColorStop(.78, 'rgba(8,8,10,.74)'); g.addColorStop(1, 'rgba(8,8,10,0)'); c.fillStyle = g; c.fillRect(0, 1630, W, 160); T(c, s.label, W / 2, 1690, F(800, 46), '#fff', 'center'); c.font = "italic 500 42px 'EB Garamond'"; c.fillStyle = '#e4e0d8'; c.fillText(R.made, W / 2, 1741); c.restore(); }

  function end(c, t) { c.fillStyle = BG; c.fillRect(0, 0, W, H); const P = (a, d = .35, e = 'back') => prog(t, a, a + d, e), al = a => clamp((t - a) / .15), E = R.end;
    c.save(); c.globalAlpha = al(0); star(c, W / 2, 330, 46 * P(0), ACC, (1 - P(0, .6, 'out')) * 2.5 + Math.sin(t * 2) * .08); c.restore();
    c.save(); c.globalAlpha = al(.05); T(c, 'Comment', W / 2, 462 + (1 - P(.05)) * 40, F(900, 96), '#fff', 'center'); c.restore();
    c.save(); const q = P(E.word, .3), beat = 1 + .025 * Math.max(0, Math.sin((t - E.word) * 6)); c.globalAlpha = al(E.word); c.translate(W / 2, 602); c.scale(lerp(.6, 1, q) * beat, lerp(.6, 1, q) * beat); c.letterSpacing = '-4px'; T(c, `“${R.keyword}”`, 0, 0, F(900, 150), ACC, 'center'); c.restore();
    c.save(); c.globalAlpha = al(E.send); T(c, R.offer, W / 2, 728 + (1 - P(E.send)) * 30, F(800, 56), '#fff', 'center'); c.restore();
    const N = thumbs.length, z = Math.min(1, 3 / N); thumbs.forEach((s, i) => { const p = P(.25 + i * .12, .45), x = W / 2 + (i - (N - 1) / 2) * 335 * z; c.save(); c.globalAlpha = al(.25 + i * .12); c.shadowColor = 'rgba(0,0,0,.6)'; c.shadowBlur = 40; c.shadowOffsetY = 18; put(c, s, x, 1130 + (1 - p) * 260 + Math.sin(t * 1.6 + i) * 6, { scale: .93 * z, rot: (i - (N - 1) / 2) * 4 * p - 1 }); c.restore(); });
    c.save(); c.globalAlpha = al(.9); T(c, R.follow, W / 2, 1494, F(600, 42), '#d6d6d6', 'center'); c.font = F(800, 40); const w = c.measureText(R.handle).width + 64; rr(c, W / 2 - w / 2, 1554, w, 78, 39, ACC); T(c, R.handle, W / 2, 1594, F(800, 40), '#fff', 'center'); c.restore(); }

  const cues = []; R.segments.forEach((s, i) => { s.keys.forEach(k => cues.push([k, 'key'])); cues.push([s.send, 'send'], [s.grow, 'grow']); for (const [t, n] of SCENES[i].cues) if (s.grow + t > s.grow + .3 && s.grow + t < s.end - .15) cues.push([s.grow + t, n]); }); cues.push([R.end.at + .05, 'end'], [R.end.at + R.end.word, 'pop']); cues.sort((a, b) => a[0] - b[0]);
  return { duration: R.duration, cues, paint(c, t) {
    const i = R.segments.findIndex(s => t < s.end); if (i < 0) return end(c, t - R.end.at); const s = R.segments[i]; if (t < s.grow) return phone(c, i, t);
    const a = prog(t, s.grow, s.grow + .3, 'back'), g = prog(t, s.grow + .3, s.grow + .72, 'inout'), pic = play(i, t - s.grow); if (g < 1) { phone(c, i, t); c.fillStyle = `rgba(17,17,17,${.75 * g})`; c.fillRect(0, 0, W, H); }
    const z = lerp(.585 * lerp(.86, 1, a), 1, g), y = lerp(1000, H / 2, g), w = W * z, h = H * z, r = 46 * (1 - g); c.save(); c.globalAlpha = clamp((t - s.grow) / .12); if (g < 1) { c.shadowColor = 'rgba(0,0,0,.7)'; c.shadowBlur = 60; rr(c, W / 2 - w / 2, y - h / 2, w, h, r, '#000'); c.shadowColor = 'transparent'; } c.beginPath(); c.roundRect(W / 2 - w / 2, y - h / 2, w, h, r); c.clip(); c.drawImage(pic, W / 2 - w / 2, y - h / 2, w, h); c.restore(); if (g > .6) { c.save(); c.globalAlpha = (g - .6) / .4; top(c, i, true); c.restore(); } label(c, s, clamp((g - .7) / .3)); } };
}
