// The kit for animals: a crow and a cat, both with loose heads, wings and tails.
'use strict'
function crow(o, res) {                                                                              // stands on 0, 0 and looks to the right
  const c = hex(o.col || '#26262b'), body = new Sheet(-120, -170, 110, 60, res, o.name + 'cbody'), hd = new Sheet(-60, -80, 130, 60, res, o.name + 'chead'), jaw = new Sheet(-10, -20, 100, 40, res, o.name + 'cjaw'), wing = new Sheet(-130, -30, 40, 100, res, o.name + 'cwing')
  const plume = (S, x, y, a, l, w, col) => tuft(S.g, x, y, a, l, w, (S.r() - .5) * 6, col, 1)
  for (const s of [-10, 16]) { nib(body.g, [[s - 4, -34], [s, -12], [s + 2, 0]], { w: 5, gap: 0, col: [92, 78, 66] }); for (const q of [[20, 2], [14, 7], [-12, 5]]) nib(body.g, [[s + 2, 0], [s + 2 + q[0] * .6, q[1] * .2 - 2], [s + 2 + q[0], q[1]]], { w: 4, gap: 0, col: [92, 78, 66], taper: false }) }
  for (let i = 0; i < 9; i++) plume(body, -56, -58 + i * 3, 2.62 + i * .06, 62 + body.r() * 14, 13, [c, down(c, .3), up(c, .08)][i % 3])
  body.cut([[-70, -58, 30], [-44, -104, 50], [6, -146, 40], [40, -140, 30], [52, -96, 40], [34, -48, 40], [0, -26, 40], [-40, -30, 40]], c, P => { P.shade([[-90, -20], [-60, -70], [0, -40], [60, -70], [60, 0], [-90, 0]], .5).light([[4, -140], [36, -132], [40, -100], [14, -96]], .16) ; for (let i = 0; i < 70; i++) { const x = -50 + P.r() * 92, y = -130 + P.r() * 90; tuft(P.g, x, y, 1.9 + P.r() * .6, 16 + P.r() * 10, 7, 0, [c, up(c, .14), down(c, .35), up(c, .05)][P.r() * 4 | 0], .9) } }, { strays: 22, line: 2.4 })
  wing.cut([[8, -18, 20], [22, 10, 20], [-10, 44, 30], [-66, 62, 20], [-116, 66, 6], [-70, 24, 30], [-30, -16, 30]], up(c, .06), P => { for (let i = 0; i < 8; i++) P.line([[10 - i * 5, 2 + i * 5], [-30 - i * 8, 26 + i * 4], [-64 - i * 7, 50 + i * 2]], 2.4, i % 2 ? DARK : up(c, .4), .7); P.shade([[-120, 40], [-20, 30], [30, 20], [30, 80], [-120, 90]], .4) }, { strays: 6, drop: 4 })
  for (let i = 0; i < 5; i++) plume(hd, -20 + i * 5, -38 - (i % 3) * 3, -2.2 + i * .22, 24 + hd.r() * 14, 5, down(c, .1))
  hd.cut([[-36, 30, 20], [-40, -18, 40], [-6, -44, 40], [32, -28, 30], [40, 0, 20], [24, 34, 30]], c, P => P.shade([[-60, 60], [-60, -50], [-24, -50], [-14, 60]], .4).light([[0, -42], [26, -34], [28, -18], [4, -20]], .16).hairs(40, { col: [up(c, .25), DARK], len: [5, 10], ang: 2.6 }), { strays: 12, line: 2.4 })
  hd.cut([[20, -18, 6], [52, -18, 20], [94, 2, 20], [112, 22, 3], [84, 14, 20], [24, 14, 6]], '#6f6a66', P => P.light([[24, -16], [54, -14], [90, 4], [60, 0], [26, -4]], .25).shade([[20, 6], [70, 8], [112, 24], [20, 30]], .4).line([[30, 0], [44, -2], [52, 1]], 2.4, DARK, .8), { line: 2.4 })
  jaw.cut([[0, -6, 4], [40, -4, 10], [74, 4, 4], [38, 10, 14], [0, 8, 4]], '#57524f', P => P.shade([[0, 4], [80, 6], [80, 20], [0, 20]], .4), { line: 2.2 })
  return { body, hd, jaw, wing, ball: ball({ name: o.name, }, 13, res, 'c'), lid: [0, 3, 6].map(k => lid({ name: o.name, skin: css2hex(up(c, .1)), lidCol: css2hex(up(c, .16)) }, 13, res, k, 'c' + k)) }
}
const css2hex = c => '#' + c.map(v => Math.round(v).toString(16).padStart(2, '0')).join('')
