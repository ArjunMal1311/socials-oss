// Old photographs: a shot of this skill, or a picture file of the user's own, printed in black and white on card with a white border.
import { T, clamp, random } from '../lens.js';
import { clad, page, inked, sheet } from '../stuff.js';
const free = o => o.traverse(m => { const l = [].concat(m.material || []); m.geometry?.dispose(); l.forEach(q => { for (const k of ['map', 'normalMap', 'roughnessMap', 'emissiveMap']) q[k]?.dispose?.(); q.dispose(); }); });
/** -> a canvas with the picture. what: { file } or { kind, at, ...fields of that shot } */
export async function develop(S, what, w = 1200, h = 800) {
  const c = document.createElement('canvas'); c.width = w; c.height = h; const g = c.getContext('2d'); let src, sw, sh;
  if (what.file) { src = await S.picture(what.file); sw = src.width; sh = src.height; } else { const set = await S.SHOTS[what.kind](S, { seconds: 5, ...what, film: { mono: 1, contrast: .5, grain: .05, dark: .7, ...(what.film || {}) } }); S.shoot(set, what.at ?? 2, 10); src = S.R.domElement; sw = src.width; sh = src.height; g.drawImage(src, 0, 0, 1, 1); setTimeout(() => {}, 0); set.after = () => free(set.scene); }
  const z = what.zoom || 1, k = Math.max(w / sw, h / sh) * z, dx = (what.x ?? .5), dy = (what.y ?? .5); g.filter = 'grayscale(1) contrast(1.12) brightness(1.06)'; g.drawImage(src, (w - sw * k) * dx, (h - sh * k) * dy, sw * k, sh * k); g.filter = 'none';
  const r = random(what.seed || 9); g.globalAlpha = .5; g.strokeStyle = '#eee'; for (let i = 0; i < 16; i++) { g.lineWidth = .6 + r(); const x = r() * w; g.globalAlpha = .12 + r() * .25; g.beginPath(); g.moveTo(x, r() * h * .5); g.lineTo(x + (r() - .5) * 50, h * (.5 + r() * .5)); g.stroke(); } g.fillStyle = '#f5f0e2'; for (let i = 0; i < 90; i++) { g.globalAlpha = .25 + r() * .5; g.beginPath(); g.arc(r() * w, r() * h, r() ** 3 * 3 + .5, 0, 7); g.fill(); } g.globalAlpha = 1;
  const v = g.createRadialGradient(w / 2, h / 2, h * .35, w / 2, h / 2, w * .66); v.addColorStop(0, 'rgba(0,0,0,0)'); v.addColorStop(1, 'rgba(12,8,4,.45)'); g.fillStyle = v; g.fillRect(0, 0, w, h); return c;
}
export async function print(S, what, { w = 2.4, h = 1.7, seed = 3, bend = .07 } = {}) {
  const pic = await develop(S, what), ink = page(1500, Math.round(1500 * h / w), (g, a, b) => { const m = 62, iw = a - 2 * m, ih = b - 2 * m - (what.caption ? 90 : 0), k = Math.max(iw / pic.width, ih / pic.height); g.save(); g.beginPath(); g.rect(m, m, iw, ih); g.clip(); g.drawImage(pic, m + (iw - pic.width * k) / 2, m + (ih - pic.height * k) / 2, pic.width * k, pic.height * k); g.restore(); if (what.caption) { g.fillStyle = '#241c14'; g.font = '600 92px Hand'; g.fillText(what.caption, m + 10, b - 52); } });
  const card = inked(clad(S, 'paper', w, h, { tone: [.86, .82, .72], age: .45, torn: .10, crumple: .25, seed: seed + 50, px: 1024, relief: .03 }, { side: T.DoubleSide }), ink.tex, { worn: 0, run: .0004 }); card.roughnessMap = null; card.roughness = .42;
  const r = random(seed * 13 + 1), a = r() * 3; return sheet(w, h, (x, z) => .015 + bend * Math.max(0, x / w * Math.cos(a) + z / h * Math.sin(a)) ** 2 * .7, card, 30, 22);
}
