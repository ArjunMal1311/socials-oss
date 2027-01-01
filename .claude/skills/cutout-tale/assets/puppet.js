// A puppet: the parts of one person joined at neck, shoulders, elbows, wrists, hips and knees. Data in, person out.
'use strict'
let JIT = 0, SHADE = 1, LIFT = 1                                                                               // number of the picture, size of the shadows under a piece
const jit = (id, amp) => { const r = rng(id * 131 + JIT * 7919); return (r() - .5) * 2 * amp }
let PIECE = 0
function stick(g, S, x, y, rot = 0, sx = 1, sy = sx, lift = 1) {                                     // lay one piece down
  if (!S) return; const id = ++PIECE; g.save(); g.translate(x + jit(id, .55), y + jit(id + .5, .55)); g.rotate(rot + jit(id + .25, .0045)); g.scale(sx, sy)
  lift *= LIFT
  if (lift) { g.shadowColor = `rgba(9,7,10,${.50})`; g.shadowBlur = 9 * SHADE * lift; g.shadowOffsetX = 4 * SHADE * lift; g.shadowOffsetY = 7 * SHADE * lift }
  g.drawImage(S.c, S.x0, S.y0, S.w, S.h); g.restore()
}
const INK = '#1a191d'
function flatten(S) { if (!S) return S; const g = S.g; g.save(); g.setTransform(1, 0, 0, 1, 0, 0); g.globalCompositeOperation = 'source-atop'; g.fillStyle = css([32, 37, 46], .40); g.fillRect(0, 0, S.c.width, S.c.height); g.restore(); const keep = canvas(S.c.width, S.c.height); keep.g.drawImage(S.c, 0, 0); S.tile(g, TEX.mottle, 'soft-light', .5, .8); S.tile(g, TEX.speck, 'source-atop', .55, .9); S.tile(g, TEX.wear, 'source-atop', .22, .3); g.save(); g.setTransform(1, 0, 0, 1, 0, 0); g.globalCompositeOperation = 'destination-in'; g.drawImage(keep, 0, 0); g.restore(); return S }

const REST = { x: 0, y: 0, size: 1, face: 1, rot: 0, squash: 1, lean: 0, head: 0, chin: 0, hat: [0, 0, 0], hatOn: 1, lids: 2, look: [.5, .1], brow: 0, tash: 0, mouth: 0, armA: [.12, .1, 0], armB: [-.12, -.1, 0], handA: 'open', handB: 'open', frontB: 0, legA: [0, 0], legB: [0, 0], swing: 0, up: 0, flat: 0, lap: 0, pat: 0, alpha: 1, blush: 0 }
class Puppet {
  constructor(o, res) {
    this.o = o = { arm: 1, wide: 1, long: 470, leg: 1, ...o }; const f = o.ink ? flatten : S => S
    if (o.ink) o = this.o = { ...o, skin: '#454d5a', noseCol: o.noseCol || '#7d8894', coatCol: '#2e343f', collarCol: o.collarCol || '#545e6b', hairCol: '#2a3340', tashCol: '#b4bbc0', trousers: '#262b34', boots: '#1f2732', hatCol: o.hatCol || INK, button: o.button || '#6d7e92', handCol: '#525c69', cuff: o.cuff && '#545e6b', stubble: 0, blush: 0, patch: 0 }
    Sheet.pen = o.ink ? [132, 142, 154] : null; this.k = HEADS[o.head || 'block']
    this.p = { coat: f(coat(o, res)), collar: (this.o.collarCol === '#545e6b' ? f : S => S)(collar(this.o, res)), collarB: f(collar(o, res, 1)), head: f(head(o, res)), nose: (o.noseCol === '#7d8894' ? f : S => S)(nose(o, res)), hat: hat(o, res), tash: f(tash(o, res)), tag: o.tag ? tag(o, res) : null }
    if (o.hat && o.hat !== 'scarf') this.p.headH = f(head({ ...o, hatted: 1 }, res)); else this.p.headH = this.p.head
    this.eyes = this.k.eyes.map(([x, y, r], i) => ({ x, y, r, ball: ball(o, r, res, i), lids: Array.from({ length: LIDS }, (_, k) => f(lid(o, r, res, k, i + '' + k))), brow: f(brow(o, res, r * 1.06, i)) }))
    for (const s of ['A', 'B']) { const n = s === 'B' ? 1 : 0; this.p['up' + s] = f(sleeve(o, res, 0, n)); this.p['low' + s] = f(sleeve(o, res, 1, n)); this.p['thigh' + s] = f(leg(o, res, 0, n)); this.p['shin' + s] = f(leg(o, res, 1, n)); this['hand' + s] = Object.fromEntries(Object.keys(HANDS).map(k => [k, f(hand(o, res, k, n))])) }
    if (o.mouth) this.mouths = [0, 1, 2, 3].map(k => mouth(o, res, k)); Sheet.pen = null
  }
  arm(g, s, q) {
    const o = this.o, z = o.arm, [a, b, c] = q['arm' + s], sx = s === 'A' ? -1 : 1, X = sx * 118 * o.wide ** .8, Y = -o.long + 44, u = 142 * z, l = 124 * z
    g.save(); g.translate(X, Y); g.rotate(a); stick(g, this.p['up' + s], 0, 0); g.translate(0, u); g.rotate(b); g.save(); g.translate(0, l + 6); g.rotate(c); const h = q['hand' + s]; if (o.holds && o.holds[s]) o.holds[s](g, this, q); stick(g, this['hand' + s][h] || this['hand' + s].open, 0, 0, 0, s === 'A' ? 1 : -1, 1); g.restore(); stick(g, this.p['low' + s], 0, 0); g.restore()
  }
  leg(g, s, q) { const z = this.o.leg, [a, b] = q['leg' + s], X = (s === 'A' ? -1 : 1) * 46 * this.o.wide; g.save(); g.translate(X, -(166 * z - 20)); g.rotate(a); const T = this.p['thigh' + s]; stick(g, T, 0, 0, 0, 1, 1); g.translate(0, 72 * z); g.rotate(b); stick(g, this.p['shin' + s], 0, 0, 0, 1, z ? 1 : 1); g.restore() }
  draw(g, pose, extra) {
    const q = { ...REST, ...pose }, o = this.o, P = this.p, k = this.k, hip = o.leg ? -(166 * o.leg - 62) : 0
    if (q.alpha <= 0) return
    PIECE = seedOf(o.name) % 5000; g.save(); g.globalAlpha *= q.alpha; g.translate(q.x, q.y); g.rotate(q.rot); g.scale(q.size * q.face, q.size * q.squash)
    if (q.shear) g.transform(1, 0, q.shear, 1, 0, 0)
    if (o.leg && !q.lap) { this.leg(g, 'B', q); this.leg(g, 'A', q) }
    g.translate(0, hip + q.up); g.rotate(q.lean)
    if (!q.frontB) this.arm(g, 'B', q)
    stick(g, P.collarB, 0, -o.long + 20); stick(g, P.coat, 0, 0)
    if (o.leg && q.lap) { g.save(); g.translate(0, -hip - q.lap); this.leg(g, 'B', q); this.leg(g, 'A', q); g.restore() }              // somebody who sits: knees in front of the coat
    g.save(); g.translate(6, -o.long + 8 + q.chin); g.rotate(q.head + Math.sin((JIT + seedOf(o.name) % 50) * .37) * .018)
    if (this.behindHead) this.behindHead(g, q)
    const on = q.hatOn && P.hat; stick(g, on ? P.headH : P.head, 0, 0)
    this.eyes.forEach((e, i) => {
      if (o.ink && i) return
      const L = clamp(Math.round(q.lids + (i ? q.wink || 0 : 0)), 0, LIDS - 1); stick(g, e.ball, e.x, e.y, 0, 1, 1, .3)
      const lim = e.r * .52, px = e.x + clamp(q.look[0], -1, 1) * lim, py = e.y + clamp(q.look[1], -1, 1) * lim; g.fillStyle = css(DARK); g.beginPath(); g.ellipse(px, py, e.r * .23, e.r * .24, 0, 0, 7); g.fill()
      stick(g, e.lids[L], e.x, e.y, 0, 1, 1, .5); if (!o.ink) stick(g, e.brow, e.x + (i ? 4 : -4), e.y - e.r - 6 - q.brow * 11, (i ? -1 : 1) * (.10 - q.brow * .16) + (o.browTilt || 0) * (i ? -1 : 1), 1, 1, .4)
    })
    if (this.mouths) stick(g, this.mouths[clamp(Math.round(q.mouth), 0, 3)], k.lip[0], k.lip[1] + 20, 0, 1, 1, 0)
    if (P.tash) stick(g, P.tash, k.lip[0] - 6, k.lip[1] - 12, q.tash, 1, 1, .7)
    stick(g, P.nose, k.nose[0], k.nose[1], q.tash * .35)
    if (P.hat && q.hatOn) { const [hx, hy, hr] = q.hat, z = k.hat[2]; g.save(); g.translate(k.hat[0] + hx, k.hat[1] + hy); g.rotate(hr); g.scale(z, z); if (P.tag) { g.save(); g.translate(136, -28); g.rotate(q.swing - hr - q.head - q.lean); g.scale(q.face, 1); stick(g, P.tag, 0, 0); g.restore() } stick(g, P.hat, 0, 0); g.restore() }
    g.restore()
    stick(g, P.collar, 0, -o.long + 32); this.arm(g, 'A', q); if (q.frontB) this.arm(g, 'B', q)
    extra?.(g, q); g.restore()
  }
}
function mouth(o, res, k) {                                                                          // four mouths to swap: shut to roaring with laughter
  const S = new Sheet(-60, -40, 60, 80, res, o.name + 'mouth' + k), w = 26 + k * 7, h = [0, 20, 36, 52][k]
  if (!k) { nib(S.g, curve([[-28, -4], [-8, 4], [12, 3], [30, -8]]), { w: 4, gap: 0 }); return S }
  S.cut([[-w, -8, 8], [-w * .3, -4, 20], [w * .4, -5, 20], [w, -12, 8], [w * .8, h * .62, 20], [w * .1, h, 24], [-w * .75, h * .7, 20]], '#4a1518', P => { P.plane([[-w * .6, h * .55], [0, h * .36], [w * .7, h * .5], [w * .5, h + 6], [-w * .5, h + 6]], '#b4564e').plane([[-w * .55, -12], [-w * .12, -12], [-w * .14, 7], [-w * .5, 6]], '#e6d8b4').plane([[w * .2, -14], [w * .48, -14], [w * .46, 4], [w * .22, 5]], '#dccb9e') }, { line: 3.4, wear: .1 })
  return S
}
class Crow {
  constructor(o, res) { this.o = o; this.p = crow(o, res) }
  draw(g, pose) {                                                                                    // flap: 0 folded, else angle of the wings
    const q = { x: 0, y: 0, size: 1, face: 1, rot: 0, head: 0, bob: 0, lids: 0, look: [.3, 0], open: 0, flap: null, ...pose }, p = this.p
    PIECE = seedOf(this.o.name) % 5000; g.save(); g.translate(q.x, q.y); g.rotate(q.rot); g.scale(q.size * q.face, q.size)
    if (q.flap !== null) { g.save(); g.translate(14, -104); g.rotate(1.2 - q.flap * .8); stick(g, p.wing, 0, 0, 0, 1.3, 1.3); g.restore() }
    stick(g, p.body, 0, 0); g.save(); g.translate(26, -138 + q.bob); g.rotate(q.head); stick(g, p.jaw, 26, 12, q.open * .42, 1, 1, .4); stick(g, p.hd, 0, 0); stick(g, p.ball, 8, -10, 0, 1, 1, .2); g.fillStyle = css(DARK); g.beginPath(); g.arc(8 + q.look[0] * 6, -10 + q.look[1] * 6, 4.2, 0, 7); g.fill(); stick(g, p.lid[clamp(Math.round(q.lids), 0, 2)], 8, -10, 0, 1, 1, .2); g.restore()
    if (q.flap === null) stick(g, p.wing, 12, -96, -.12); else { g.save(); g.translate(4, -100); g.rotate(1.5 + q.flap); stick(g, p.wing, 0, 0, 0, 1.45, 1.45); g.restore() }
    g.restore()
  }
}
