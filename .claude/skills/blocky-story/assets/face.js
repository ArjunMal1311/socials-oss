// The face: drawn flat like on a toy, but in detail. Every look is a row of numbers, so one look can turn into another.
import * as T from 'three';
import { clamp, lerp } from './lens.js';

export const LOOKS = {   // open: eye, low: cheeks push up, tilt: brows angry + or sad -, up: brows, big: iris, mouth: [open, width, curve, skew], teeth, tongue, blush
  calm: { open: .82, low: .05, tilt: .1, up: 0, big: 1, mouth: [0, .15, .25, 0], teeth: 0, tongue: 0, blush: .5 },
  smile: { open: .9, low: .22, tilt: 0, up: .25, big: 1.05, mouth: [0, .22, .8, 0], teeth: 0, tongue: 0, blush: .9 },
  happy: { open: .95, low: .15, tilt: -.1, up: .5, big: 1.1, mouth: [.62, .25, .8, 0], teeth: 1, tongue: 1, blush: 1 },
  proud: { open: .74, low: .2, tilt: .55, up: -.1, big: 1, mouth: [.28, .24, .75, .5], teeth: 1, tongue: 0, blush: .6 },
  smirk: { open: .58, low: .22, tilt: .5, up: .05, big: .95, mouth: [0, .22, .5, .9], teeth: 0, tongue: 0, blush: .4 },
  flat: { open: .56, low: .08, tilt: 0, up: -.05, big: .92, mouth: [0, .16, -.12, 0], teeth: 0, tongue: 0, blush: .5 },
  sad: { open: .7, low: .1, tilt: -.85, up: .15, big: 1.12, mouth: [0, .16, -.8, 0], teeth: 0, tongue: 0, blush: .8, wet: 1 },
  cry: { open: .62, low: .3, tilt: -1, up: .1, big: 1.15, mouth: [.35, .2, -.7, 0], teeth: 1, tongue: 0, blush: 1, wet: 1 },
  shock: { open: 1.16, low: -.05, tilt: -.35, up: .9, big: .62, mouth: [.6, .13, 0, 0], teeth: 0, tongue: 1, blush: .3 },
  scared: { open: 1.1, low: 0, tilt: -.9, up: .7, big: .55, mouth: [.4, .26, -.45, 0], teeth: 1, tongue: 0, blush: .3 },
  angry: { open: .68, low: .2, tilt: 1, up: -.3, big: .92, mouth: [.32, .22, -.35, 0], teeth: 1, tongue: 0, blush: .4 },
  brave: { open: .78, low: .12, tilt: .85, up: -.15, big: 1, mouth: [0, .19, .12, .35], teeth: 0, tongue: 0, blush: .5 },
  wonder: { open: 1.08, low: 0, tilt: -.15, up: .75, big: 1.12, mouth: [.24, .1, .1, 0], teeth: 0, tongue: 0, blush: .8 },
  laugh: { open: -.6, low: .3, tilt: -.1, up: .6, big: 1, mouth: [.9, .28, .9, 0], teeth: 1, tongue: 1, blush: 1 },
  sleep: { open: -.05, low: 0, tilt: -.1, up: 0, big: 1, mouth: [0, .1, .2, 0], teeth: 0, tongue: 0, blush: .7 },
};
export const mixLook = (a, b, k) => { const o = {}; for (const q of new Set([...Object.keys(a), ...Object.keys(b)])) { const x = a[q] ?? 0, y = b[q] ?? 0; o[q] = Array.isArray(x) ? x.map((v, i) => lerp(v, y[i], k)) : lerp(x, y, k); } return o; };
const TAU = Math.PI * 2, shade = (c, k) => { const q = new T.Color(c); q.multiplyScalar(k); return `#${q.getHexString()}`; }, mix = (a, b, k) => `#${new T.Color(a).lerp(new T.Color(b), k).getHexString()}`;

/** A canvas with the face on it, 1.4 units across. draw(look, gaze) paints it only when something changed. */
export function makeFace(c, px = 1024) {
  const S = 1024, cv = document.createElement('canvas'); cv.width = cv.height = px; const g = cv.getContext('2d'); g.scale(px / S, px / S); const t = new T.CanvasTexture(cv); t.colorSpace = T.SRGBColorSpace; t.anisotropy = 8; const U = S / 1.4, E = { x: .295, y: -.035, w: .29, h: .37, ...(c.eyes || {}) }; let was = '';
  function eye(s, L, gx, gy) {
    g.save(); g.translate(S / 2 + s * E.x * U, S / 2 - E.y * U); g.scale(s, 1); const w = E.w / 2 * U, h = E.h / 2 * U, o = L.open, low = h * (1 - .55 * clamp(L.low, -.2, 1)), ink = c.ink || '#1b1018', tilt = L.tilt * h * .22;
    if (o <= .06) {   // shut: a bow, upwards when laughing
      const up = o < -.3 ? -1 : 1; g.strokeStyle = ink; g.lineWidth = 19; g.lineCap = 'round'; g.beginPath(); g.moveTo(-w * .86, h * .12); g.quadraticCurveTo(0, h * .12 + up * h * .62, w * .96, h * .10); g.stroke(); if (up > 0) { g.lineWidth = 9; for (const k of [.45, .8]) { g.beginPath(); g.moveTo(w * k, h * (.42 - .16 * k)); g.lineTo(w * (k + .2), h * (.60 - .12 * k)); g.stroke(); } } g.restore(); return; }
    const top = -h * (o * 2 - 1), shape = () => { g.beginPath(); g.moveTo(-w * .92, h * .22); g.bezierCurveTo(-w * .98, top * .9 + tilt, -w * .42, top * 1.10 + tilt, w * .06, top * 1.06); g.bezierCurveTo(w * .72, top * 1.02 - tilt * .4, w * 1.05, top * .55, w * .99, h * .02); g.bezierCurveTo(w * .96, low * .72, w * .55, low * 1.02, 0, low); g.bezierCurveTo(-w * .5, low * 1.02, -w * .86, low * .75, -w * .92, h * .22); g.closePath(); };
    shape(); g.save(); g.clip(); let q = g.createLinearGradient(0, -h, 0, h); q.addColorStop(0, '#b9b4cc'); q.addColorStop(.34, '#fbf8ff'); q.addColorStop(1, '#ffffff'); g.fillStyle = q; g.fillRect(-w * 1.2, -h * 1.3, w * 2.4, h * 2.6);
    const ix = gx * s * w * .34 - w * .04, iy = -gy * h * .26 + h * .02, a = w * .74 * L.big, b = h * .84 * L.big; g.translate(ix, iy);                                                // the iris: dark above, light below
    q = g.createLinearGradient(0, -b, 0, b); q.addColorStop(0, shade(c.eye, .10)); q.addColorStop(.42, shade(c.eye, .55)); q.addColorStop(.74, c.eye); q.addColorStop(1, mix(c.eye, '#ffffff', .62)); g.fillStyle = q; g.beginPath(); g.ellipse(0, 0, a, b, 0, 0, TAU); g.fill();
    g.save(); g.clip(); for (let i = 0; i < 46; i++) { const w0 = i / 46 * TAU; g.strokeStyle = i % 2 ? 'rgba(255,255,255,.16)' : 'rgba(0,0,0,.13)'; g.lineWidth = 5; g.beginPath(); g.moveTo(Math.cos(w0) * a * .42, Math.sin(w0) * b * .42); g.lineTo(Math.cos(w0) * a, Math.sin(w0) * b); g.stroke(); } g.fillStyle = mix(c.eye, '#ffffff', .45); g.globalAlpha = .55; g.beginPath(); g.ellipse(0, b * .74, a * .62, b * .30, 0, 0, TAU); g.fill(); g.globalAlpha = 1; g.restore();
    g.strokeStyle = shade(c.eye, .13); g.lineWidth = 10; g.beginPath(); g.ellipse(0, 0, a - 4, b - 4, 0, 0, TAU); g.stroke(); g.fillStyle = shade(c.eye, .045); g.beginPath(); g.ellipse(0, -b * .04, a * .42, b * .46, 0, 0, TAU); g.fill();
    g.scale(s, 1); g.fillStyle = '#fff'; g.beginPath(); g.ellipse(-a * .34, -b * .42, a * .33, b * .27, -.25, 0, TAU); g.fill(); g.beginPath(); g.ellipse(a * .36, b * .36, a * .16, b * .13, 0, 0, TAU); g.fill(); g.beginPath(); g.ellipse(a * .42, -b * .12, a * .08, b * .07, 0, 0, TAU); g.fill(); g.scale(s, 1); g.translate(-ix, -iy);
    q = g.createLinearGradient(0, top, 0, top + h * .55); q.addColorStop(0, 'rgba(40,16,50,.55)'); q.addColorStop(1, 'rgba(40,16,50,0)'); g.fillStyle = q; g.fillRect(-w * 1.2, top - h * .4, w * 2.4, h * 1.1); if (L.wet > .1) { g.fillStyle = `rgba(235,248,255,${.75 * L.wet})`; g.beginPath(); g.ellipse(0, low * .92, w * .8, h * .13, 0, 0, TAU); g.fill(); } g.restore();
    // the lash line: thick, with a wing on the outside
    g.fillStyle = ink; g.beginPath(); g.moveTo(-w * 1.02, h * .16 + tilt * .4); g.bezierCurveTo(-w * 1.06, top * 1.06 + tilt, -w * .46, top * 1.30 + tilt, w * .06, top * 1.26); g.bezierCurveTo(w * .78, top * 1.24 - tilt * .4, w * 1.10, top * .78, w * 1.12, top * .36); g.lineTo(w * 1.36, top * .42 - h * .05); g.quadraticCurveTo(w * 1.24, h * .02, w * 1.00, h * .14); g.bezierCurveTo(w * 1.02, top * .52, w * .72, top * .92 - tilt * .4, w * .06, top * .97); g.bezierCurveTo(-w * .42, top * 1.0 + tilt, -w * .84, top * .82 + tilt, -w * .92, h * .26); g.closePath(); g.fill();
    g.strokeStyle = ink; g.lineCap = 'round'; g.lineWidth = 7; g.beginPath(); g.moveTo(w * .98, h * .30); g.bezierCurveTo(w * .90, low * .80, w * .60, low * 1.04, w * .10, low * 1.03); g.stroke(); g.globalAlpha = .35; g.lineWidth = 6; g.strokeStyle = shade(c.skin, .45); g.beginPath(); g.moveTo(-w * .62, top * 1.46 + tilt); g.quadraticCurveTo(w * .1, top * 1.68, w * .86, top * 1.20); g.stroke(); g.globalAlpha = 1; g.restore();
  }
  function brow(s, L) { const x = S / 2 + s * E.x * U, y = S / 2 - (E.y + E.h * .74 + L.up * .07 - Math.max(0, L.tilt) * .035) * U, w = E.w * .56 * U, k = c.brow ?? 1; g.save(); g.translate(x, y); g.scale(s, 1); g.rotate(-L.tilt * .36 * -1 * -1); g.fillStyle = c.browColor || shade(c.hair, .55); g.beginPath(); g.moveTo(-w, 13 * k); g.quadraticCurveTo(-w * .1, -30 * k, w * 1.02, 4); g.quadraticCurveTo(-w * .05, 2, -w * .94, 32 * k); g.closePath(); if (k > 0) g.fill(); g.restore(); }
  function mouth(L, talk) {
    let [o, w, cv0, sk] = L.mouth; o = Math.max(o, talk); w = w * U; const y = S / 2 + .345 * U - o * 26, x = S / 2 + sk * 16, cu = cv0 * w * .42, ink = c.lip || shade(c.skin, .20); g.save(); g.translate(x, y); g.lineCap = g.lineJoin = 'round';
    const l = [-w, -cu * .55 - (sk > 0 ? -7 * sk : 0)], r = [w, -cu * .55 - sk * 22];
    if (o < .05) { g.strokeStyle = ink; g.lineWidth = 14; g.beginPath(); g.moveTo(...l); g.quadraticCurveTo(w * .1 * sk, cu * 1.25, ...r); g.stroke(); if (cv0 > .3) { g.lineWidth = 8; g.beginPath(); g.moveTo(r[0] - 4, r[1] - 12); g.quadraticCurveTo(r[0] + 10, r[1] - 2, r[0] + 7, r[1] + 11); g.stroke(); } }
    else { const h = o * w * 1.25, path = () => { g.beginPath(); g.moveTo(...l); if (cv0 >= 0) { g.quadraticCurveTo(0, l[1] + 10 + cu * .25 * (1 - o), ...r); g.bezierCurveTo(w * 1.0, h * .95, w * .5, h * 1.12, 0, h * 1.12); g.bezierCurveTo(-w * .5, h * 1.12, -w * 1.0, h * .95, ...l); } else { g.bezierCurveTo(-w * .7, -h * .62, w * .7, -h * .62, ...r); g.bezierCurveTo(w * .8, h * .62, -w * .8, h * .62, ...l); } g.closePath(); }; path(); g.save(); g.clip(); const q = g.createLinearGradient(0, -h * .5, 0, h); q.addColorStop(0, '#4a0f1c'); q.addColorStop(1, '#8a1f2e'); g.fillStyle = q; g.fillRect(-w * 1.4, -h * 1.3, w * 2.8, h * 3);
      if (L.tongue > .3) { g.fillStyle = '#f0787f'; g.beginPath(); g.ellipse(0, h * 1.05, w * .62, h * .46, 0, 0, TAU); g.fill(); } if (L.teeth > .3) { g.fillStyle = '#fffdf6'; if (cv0 >= 0) { g.beginPath(); g.moveTo(-w * 1.2, l[1] - 30); g.lineTo(w * 1.2, r[1] - 30); g.lineTo(w * .95, r[1] + h * .22); g.quadraticCurveTo(0, h * .42, -w * .95, l[1] + h * .22); g.fill(); } else { g.beginPath(); g.roundRect(-w * .8, -h * .52, w * 1.6, h * .40, 12); g.fill(); g.strokeStyle = 'rgba(120,70,80,.35)'; g.lineWidth = 4; for (const k of [-.4, 0, .4]) { g.beginPath(); g.moveTo(k * w, -h * .5); g.lineTo(k * w, -h * .12); g.stroke(); } } } g.restore(); path(); g.strokeStyle = ink; g.lineWidth = 10; g.stroke(); }
    g.restore();
  }
  function draw(L, gx = 0, gy = 0, talk = 0) {
    const key = JSON.stringify([L, gx, gy, talk], (k, v) => typeof v === 'number' ? Math.round(v * 40) / 40 : v); if (key === was) return; was = key; const sk = new T.Color(c.skin); g.clearRect(0, 0, S, S); g.fillStyle = `rgba(${[sk.r, sk.g, sk.b].map(x => Math.round(255 * (x <= .0031 ? x * 12.92 : 1.055 * x ** (1 / 2.4) - .055))).join()},.004)`; g.fillRect(0, 0, S, S);
    for (const s of [-1, 1]) { const x = S / 2 + s * .47 * U, y = S / 2 + .23 * U, r = .115 * U, q = g.createRadialGradient(x, y, 0, x, y, r); q.addColorStop(0, `rgba(255,84,84,${.62 * L.blush})`); q.addColorStop(.6, `rgba(255,90,90,${.36 * L.blush})`); q.addColorStop(1, 'rgba(255,90,90,0)'); g.fillStyle = q; g.save(); g.translate(0, y * .35); g.scale(1, .65); g.fillRect(x - r, y - r, 2 * r, 2 * r); g.restore(); g.strokeStyle = `rgba(222,60,66,${.6 * L.blush})`; g.lineWidth = 7; g.lineCap = 'round'; for (const k of [-24, 0, 24]) { g.beginPath(); g.moveTo(x + k + 8, y - 12); g.lineTo(x + k - 8, y + 12); g.stroke(); } }
    if (c.freckles) { g.fillStyle = shade(c.skin, .55); g.globalAlpha = .55; for (const [a, b] of [[-.16, .16], [-.10, .20], [-.22, .20], [.16, .16], [.10, .20], [.22, .20]]) { g.beginPath(); g.arc(S / 2 + a * U, S / 2 + b * U, 7, 0, TAU); g.fill(); } g.globalAlpha = 1; }
    if (c.plaster) { g.save(); g.translate(S / 2 + .30 * U, S / 2 + .28 * U); g.rotate(-.35); g.fillStyle = '#f6d9a8'; g.beginPath(); g.roundRect(-58, -20, 116, 40, 18); g.fill(); g.fillStyle = '#e8bf82'; g.fillRect(-20, -20, 40, 40); g.fillStyle = '#c79a5a'; for (const x of [-8, 8]) for (const y of [-8, 8]) { g.beginPath(); g.arc(x, y, 3, 0, TAU); g.fill(); } g.restore(); }
    g.fillStyle = shade(c.skin, .62); g.globalAlpha = .5; g.beginPath(); g.ellipse(S / 2, S / 2 + .165 * U, 15, 7, 0, 0, TAU); g.fill(); g.globalAlpha = 1; for (const s of [-1, 1]) eye(s, L, gx, gy); for (const s of [-1, 1]) brow(s, L); mouth(L, talk); t.needsUpdate = true;
  }
  return { t, draw, E };
}
