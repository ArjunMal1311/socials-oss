// The film: 12 pictures a second, every one a new arrangement of the same cut pieces. Then the picture goes through an old printer and an old camera.
'use strict'
const FPS = 12
let F, W, H, K, page, lens, now = null, lastPic = -1, lastOut = ''
const ease = k => 1 - (1 - k) ** 2.3
const track = (rows, T) => { let v = rows[0][1]; for (const [at, to, long = .34] of rows) { const k = clamp((T - at) / Math.max(.001, long)); if (k <= 0) continue; const e = ease(k); v = Array.isArray(to) ? to.map((q, i) => lerp(v[i], q, e)) : typeof to === 'number' ? lerp(v, to, e) : to } return v }
const tracks = (o, T) => Object.fromEntries(Object.entries(o || {}).map(([k, v]) => [k, Array.isArray(v) && Array.isArray(v[0]) ? track(v, T) : v]))

// what a puppet can do on top of its poses. u: seconds since it began, long: how long, n: number of the picture
const DO = {
  laugh(q, u, o, n) { const k = Math.sin(u * 15), f = clamp(u / .25) * clamp((o.long - u) / .25); q.up -= Math.abs(k) * 13 * f; q.head += (-.17 + .05 * k) * f; q.lids = lerp(q.lids, 5.4, f); q.mouth = f > .5 ? (n >> 1) % 2 ? 3 : 2 : 1; q.brow += .8 * f; q.lean += .02 * k * f; q.squash *= 1 + .018 * k * f; q.armA = [q.armA[0] + .1 * k * f, q.armA[1], q.armA[2]] },
  walk(q, u, o) { const k = clamp(u / o.long), s = o.step || 95, d = (o.to - q.x) * k, a = d / (s * q.size) * Math.PI, w = Math.sin(a), on = k < 1 ? 1 : 0; q.x += d; q.legA = [.62 * w * on, on * Math.max(0, -Math.cos(a)) * .7]; q.legB = [-.62 * w * on, on * Math.max(0, Math.cos(a)) * .7]; q.up -= Math.abs(Math.cos(a)) * 9 * on; q.lean += (.05 + .035 * w) * on; q.head -= .04 * w * on; if (!o.arms) { q.armA = [.5 * w * on + .1, -.25 * on, 0]; q.armB = [-.5 * w * on - .1, -.25 * on, 0] } },
  bow(q, u, o) { const k = Math.sin(Math.PI * clamp(u / o.long)) ** .55; q.lean += .72 * k; q.head += .22 * k; q.armA = [lerp(q.armA[0], -1.0, k), lerp(q.armA[1], -1.5, k), 0]; q.lids = lerp(q.lids, 5, k) },
  nod(q, u, o) { q.head += .12 * Math.sin(Math.PI * clamp(u / o.long) * (o.times || 1) * 2) },
  shiver(q, u, o, n) { if (u < o.long) { q.x += n % 2 ? 2.4 : -2.4; q.tash += n % 2 ? .03 : -.03 } },
  puff(q, u, o) { const k = Math.sin(Math.PI * clamp(u / o.long)); q.squash *= 1 + .05 * k; q.chin -= 10 * k },
  talk(q, u, o, n) { if (u < o.long) { q.head += .05 * Math.sin(u * 7); q.tash += .07 * Math.sin(u * 19); q.armA = [q.armA[0] + .14 * Math.sin(u * 5), q.armA[1] + .2 * Math.sin(u * 8), q.armA[2]]; q.mouth = Math.max(q.mouth, [0, 1, 2, 1][(n >> 1) % 4]) } },
  wag(q, u, o) { q.legA = [q.legA[0] + .07 * Math.sin(u * 6), q.legA[1] + .24 * Math.sin(u * 6 + .6)] },
  pat(q, u, o) { const k = Math.max(0, Math.sin(u * 13)); q.armB = [q.armB[0] + .16 * k, q.armB[1], q.armB[2]] },
  wave(q, u, o) { q.armB = [q.armB[0], q.armB[1] + .4 * Math.sin(u * 11), q.armB[2]] },
  type(q, u, o, n) { if (u < o.long) { const k = n % 4 < 2 ? 1 : 0; q.armA = [q.armA[0], q.armA[1] + .13 * k, 0]; q.armB = [q.armB[0], q.armB[1] - .13 * (1 - k), 0]; q.up += k * 2 } },
}
const FX = {
  snow(g, o, T, n) {                                                                                  // small cut flakes that fall round and round
    const r = rng(o.seed || 7), c = hex(o.col || '#e2dac4'), z = o.size || 1, h = 2150, w = 1300; g.shadowColor = 'rgba(10,8,10,.35)'; g.shadowBlur = 3; g.shadowOffsetY = 3
    for (let i = 0; i < (o.count || 46); i++) { const a = r(), b = r(), s = (3 + r() ** 2 * 9) * z, v = (90 + r() * 120) * z ** .5, k = r() * 6, y = (b * h + v * T) % h - 115 + (o.y || 0), x = (a * w + Math.sin(T * 1.3 + k) * 22 + (o.wind ?? -26) * T + w * 40) % w - 110 + (o.x || 0); g.fillStyle = css(i % 4 ? c : down(c, .16), o.a ?? .92); g.beginPath(); for (let j = 0; j < 6; j++) { const q = j / 6 * 6.28 + k + Math.floor(T * 3 + k) * .5, m = s * (.7 + .4 * ((i * 7 + j * 3) % 5) / 5); g.lineTo(x + Math.cos(q) * m, y + Math.sin(q) * m) } g.closePath(); g.fill() }
    g.shadowColor = 'transparent'
  },
  smoke(g, o, T) {                                                                                    // a pale ribbon that wanders up, with a line that curls inside
    const c = hex(o.col || '#d6d2bf'), hh = o.h || 520, w = o.w || 60, L = [], R = [], m = [], s = o.seed || 0, on = o.grow ?? 1
    for (let i = 0; i <= 40; i++) { const k = i / 40 * on, y = -k * hh, x = Math.sin(k * 7 - T * 1.9 + s) * 46 * k + Math.sin(k * 15 - T * 2.7 + s) * 15 * k + (o.drift || 70) * k * k, q = w * (.10 + k * .9) * (.75 + .35 * Math.sin(k * 22 - T * 3 + s)) * (on < 1 ? Math.sqrt(1 - i / 40 * .9) : 1); L.push([x - q / 2, y]); R.push([x + q / 2, y]); m.push([x + Math.sin(k * 26 - T * 3.1 + s) * q * .36, y]) }
    const q = g.createLinearGradient(0, 0, 0, -hh * on); q.addColorStop(0, css(c, .85 * (o.a ?? .8))); q.addColorStop(.6, css(c, .6 * (o.a ?? .8))); q.addColorStop(1, css(c, 0)); g.fillStyle = q; trace(g, L.concat(R.reverse())); g.fill()
    g.globalAlpha *= .8; nib(g, m.slice(2, 34), { w: 2.6, col: up(c, .7), gap: .14, seed: s + 3 }); nib(g, m.slice(4, 30).map(([x, y], i) => [x + 9 + Math.sin(i * .9) * 6, y]), { w: 1.5, col: down(c, .5), gap: .3, a: .6, seed: s + 5 })
  },
  heat(g, o, T) { for (let i = 0; i < 3; i++) { g.save(); g.translate((i - 1) * (o.wide || 80), i === 1 ? -14 : 0); const u = (T * .55 + i * .37) % 1; g.globalAlpha *= Math.sin(u * Math.PI); g.translate(0, -u * 74); nib(g, curve([[0, 0], [16, -22], [-10, -46], [14, -72], [2, -98]]), { w: 9, col: hex(o.col || '#efe3c2'), gap: 0, taper: true }); g.restore() } },
  lines(g, o, T, n) { const c = hex(o.col || '#1a1716'); for (let i = 0; i < (o.count || 9); i++) { const a = (o.from ?? -2.8) + (o.to ?? 2.5) * i / ((o.count || 9) - 1) + ((n >> 1) % 2 ? .05 : -.05), r0 = (o.r || 120) + (i % 2) * 14, l = o.l || 40; hair(g, Math.cos(a) * r0, Math.sin(a) * r0, a, l, 6, 0, c, .9) } },
  notes(g, o, T) { for (let i = 0; i < 3; i++) { const u = (T * .5 + i / 3) % 1; g.save(); g.globalAlpha *= Math.sin(u * Math.PI); g.translate((i - 1) * 60 + Math.sin(u * 6 + i) * 18, -u * 180); g.rotate(Math.sin(u * 5 + i) * .3); g.font = '700 58px "EB Garamond"'; g.fillStyle = css(hex(o.col || '#1d1a1a')); g.fillText(o.text || 'ha', 0, 0); g.restore() } },
}

function build(i) {                                                                                  // all sheets of one scene, made when it starts
  const s = F.scenes[i], res = s.res || Math.min(2.6, Math.max(...(s.camera || [[0, [0, -500, 1]]]).map(c => c[1][2])) * W / 1080 * 1.08), air = hex(s.air || '#83a4a2'), made = {}
  const items = s.stage.map((o, j) => {
    const z = o.size || 1, up = Math.min(2.8, res * (Array.isArray(z) ? Math.max(...z.map(r => r[1])) : z) * (o.depth ?? 1) ** .4)
    if (o.part) return { o, S: part({ seed: j, name: `${i}-${j}-${o.part}`, ...o }, up, air) }
    if (o.who) { const p = F.people[o.who]; return { o, P: made[o.who + z] ||= p.is === 'crow' ? new Crow({ ...p, name: o.who }, up) : new Puppet({ ...p, name: o.who }, up) } }
    if (o.arm) { const p = { arm: 1, ...F.people[o.arm], name: o.arm }, h = o.hat && { ...F.people[o.hat], name: o.hat }; return { o, A: { up: sleeve(p, up, 0, 0), low: sleeve(p, up, 1, 0), hands: Object.fromEntries(Object.keys(HANDS).map(k => [k, hand(p, up, k, 0)])), hat: h && hat(h, up), tag: h?.tag && tag(h, up), z: p.arm } } }
    return { o }
  })
  return { s, items, i }
}
function drawItem(g, it, T, n) {
  const { o } = it, q = { ...tracks(o.keys, T) }, z = q.size ?? o.size ?? 1; if ((o.from !== undefined && T < o.from) || (o.until !== undefined && T >= o.until)) return
  const x = q.x ?? o.x ?? 0, y = q.y ?? o.y ?? 0
  if (o.clip) { g.beginPath(); g.rect(...o.clip); g.clip() }                                         // [left, top, width, height] in the scene: behind a window, above a floor
  if (it.P) {
    const rest = { ...(o.pose || {}), ...q, x, y, size: z, face: q.face ?? o.face ?? 1 }, p = it.P instanceof Crow ? { head: 0, bob: 0, lids: 0, ...rest } : { ...REST, ...rest }
    p.armA = [...(p.armA || [])]; p.armB = [...(p.armB || [])]
    const id = seedOf(o.who + (o.id || '')), bl = (T * .9 + id % 7 * .31) % (2.1 + id % 5 * .3); if (!o.stare && bl < .17) p.lids = 6                                   // blinks
    if (it.P instanceof Crow) { p.bob += Math.sin(T * 3 + id) * 1.5; if (p.flap !== undefined && p.flap !== null && o.flap) p.flap += Math.sin(T * 26) * .9 } else { p.squash *= 1 + Math.sin(T * 2.6 + id) * .005; p.swing += Math.sin(T * 4.1 + id) * .06 }
    for (const [at, name, a] of o.acts || []) { const u = T - at; if (u >= 0 && (u < (a?.long ?? 1) || name === 'walk')) DO[name](p, u, { long: 1, ...a }, n) }
    if (p.flat) { g.save(); g.translate(p.x, p.y); const low = 1 - .44 * p.flat; g.scale(1, low); LIFT = 1 - p.flat; if (p.flat > .5 && !it.P.o.ink) g.filter = 'brightness(.88) saturate(.9)'; it.P.draw(g, { ...p, x: 0, y: 0, hatOn: p.proud ? 0 : p.hatOn }); LIFT = 1; g.restore()
      if (p.proud && p.hatOn) { const k = it.P.k.hat, h = -(it.P.o.long + 104 - 8) + k[1] - p.proud, a = p.rot, hx = -Math.sin(a) * h * z, hy = Math.cos(a) * h * z * low; g.save(); g.translate(p.x + hx * p.face, p.y + hy); g.scale(z * k[2] * p.face, z * k[2]); g.rotate(p.hat[2]); if (it.P.p.tag) { g.save(); g.translate(-134, -28); g.rotate(p.swing); g.scale(p.face, 1); stick(g, it.P.p.tag, 0, 0); g.restore() } stick(g, it.P.p.hat, p.hat[0], p.hat[1], 0, 1, 1, 1.5); g.restore() } } else it.P.draw(g, p)
    return
  }
  g.save(); g.translate(x, y); g.rotate((q.rot ?? o.rot ?? 0) + (o.sway ? Math.sin(T * (o.pace || 1.6) + (o.seed || 0)) * o.sway : 0)); g.scale(z * (o.flip ? -1 : 1), z); g.globalAlpha *= q.alpha ?? o.alpha ?? 1; PIECE = seedOf(o.part || o.fx || o.arm) % 9999 + (o.seed || 0) * 17
  if (it.S) { if (o.lift === 0 || ['sky', 'wall', 'wire'].includes(o.part)) g.drawImage(it.S.c, it.S.x0, it.S.y0, it.S.w, it.S.h); else stick(g, it.S, 0, 0, 0, 1, 1, o.lift ?? (o.depth < 1 ? .8 : 1.3)) }
  else if (it.A) { const A = it.A, a = q.bend ?? o.bend ?? 0, l = 142 * A.z, m = 124 * A.z; stick(g, A.up, 0, 0); g.translate(0, l); g.rotate(a); g.save(); g.translate(0, m + 6); g.rotate(q.wrist ?? o.wrist ?? 0); if (A.hat && (q.has ?? 1) > .5) { const v = q.hatRot ?? 0; g.save(); g.translate(0, 256); g.rotate(v); if (A.tag) { g.save(); g.translate(136, -28); g.rotate((q.swing || 0) + Math.sin(T * 4) * .1); stick(g, A.tag, 0, 0); g.restore() } stick(g, A.hat, 0, 0); g.restore() } stick(g, A.hands[q.hand ?? o.hand ?? 'open'] , 0, 0); g.restore(); stick(g, A.low, 0, 0) }
  else FX[o.fx](g, { ...o, ...q }, T, n)
  g.restore()
}

// ---- words on small strips of paper
const strips = {}
function strip(text) {
  if (strips[text]) return strips[text]
  const m = canvas(9, 9).g; m.font = '66px "DM Serif Display"'; const w = m.measureText(text).width / 2 + 34, S = new Sheet(-w - 20, -70, w + 20, 60, 1.5 * K, text)
  S.cut([[-w, -50, 3], [-w * .3, -53, 3], [w * .4, -49, 3], [w, -52, 3], [w - 5, -10, 2], [w + 3, 28, 3], [w * .2, 31, 3], [-w * .5, 28, 3], [-w - 2, 31, 3], [-w + 5, -8, 2]], '#dccfa9', P => { P.g.font = '66px "DM Serif Display"'; P.g.textAlign = 'center'; P.g.fillStyle = css([168, 40, 32], .45); P.g.fillText(text, 1.6, 11.4); P.g.fillStyle = css(DARK, .96); P.g.fillText(text, 0, 10) }, { line: 1.8, tex: .7, wear: .25, wob: 1.8 })
  return strips[text] = S
}
function captions(g, T) { const c = F.captions.find(c => T >= c[0] - 1e-3 && T < c[1]); if (!c) return; const u = (T - c[0]) * FPS, S = strip(c[2]), i = seedOf(c[2]), fit = Math.min(1, 940 / S.w), z = K * fit * (u < 1 ? 1.05 : 1), a = ((i % 5) - 2) * .006; PIECE = i; g.setTransform(1, 0, 0, 1, 0, 0); stick(g, S, W / 2 + ((i % 7) - 3) * 2 * K, (F.captionAt ?? .735) * H, a, z, z, 1.4) }

function paint(n) {
  const T = n / FPS + 1e-4, g = page.g; let i = 0; F.scenes.forEach((s, j) => { if (s.at <= T) i = j })
  if (!now || now.i !== i) { if (now) now.items.length = 0; now = build(i) }
  JIT = n >> 1; const s = now.s, cam = track(s.camera, T), home = s.home || s.camera[0][1], sh = track(s.shake || [[0, 0]], T)
  g.setTransform(1, 0, 0, 1, 0, 0); g.globalAlpha = 1; g.fillStyle = s.air || '#83a4a2'; g.fillRect(0, 0, W, H); const wob = [jit(9001, 1.1) + (n % 2 ? sh : -sh), jit(9002, 1.1) + (n % 2 ? -sh : sh) * .6]
  for (const it of now.items) { g.save(); const d = it.o.depth ?? 1, z = home[2] * (1 + (cam[2] / home[2] - 1) * d) * K, ox = home[0] + (cam[0] - home[0]) * d, oy = home[1] + (cam[1] - home[1]) * d; SHADE = z * .95; if (it.o.fx === 'snow') g.setTransform(K, 0, 0, K, 0, 0); else { const r = (cam[3] || 0); g.setTransform(1, 0, 0, 1, W / 2 + wob[0], H / 2 + wob[1]); g.rotate(r); g.scale(z, z); g.translate(-ox, -oy) } g.globalAlpha = 1; drawItem(g, it, T, n); g.restore() }
  SHADE = K; captions(g, T); g.shadowColor = 'transparent'
  const r = rng(n * 17 + 3); g.setTransform(K, 0, 0, K, 0, 0)                                            // dust on the glass, new on every picture
  for (let k = 0; k < 5; k++) if (r() < .55) { g.fillStyle = css(r() < .6 ? BONE : DARK, .35 + r() * .4); g.beginPath(); g.ellipse(r() * 1080, r() * 1920, .8 + r() * 2.6, .8 + r() * 1.8, r() * 3, 0, 7); g.fill() }
  if (r() < .16) hair(g, r() * 1080, r() * 1920, r() * 6, 30 + r() * 70, 1.5, 24 * (r() - .5), r() < .6 ? BONE : DARK, .5)
  if (n % 31 < 7) { g.strokeStyle = css(BONE, .16); g.lineWidth = 1.2; const x = 120 + (n / 31 | 0) * 271 % 860 + r() * 3; g.beginPath(); g.moveTo(x, 0); g.lineTo(x + 4, 1920); g.stroke() }
  return i
}

// ---- the printer and the camera: plates a little off, paper in the ink, grain, dark worn edges
const PRINT = `#version 300 es
precision highp float; uniform sampler2D pic, blot, fib; uniform vec2 res; uniform float n, k; in vec2 uv; out vec4 o;
float h(vec2 p) { p = fract(p * vec2(123.34, 456.21)); p += dot(p, p + 45.32); return fract(p.x * p.y); }
void main() {
  vec2 px = k / res, e = uv - .5; vec2 off = vec2(1.5, .7) + e * 2.2;
  vec3 c = vec3(texture(pic, uv + off * px).r, texture(pic, uv).g, texture(pic, uv - off * .8 * px).b);
  vec3 s = (texture(pic, uv + px * vec2(2.2, 0)).rgb + texture(pic, uv - px * vec2(2.2, 0)).rgb + texture(pic, uv + px * vec2(0, 2.2)).rgb + texture(pic, uv - px * vec2(0, 2.2)).rgb) / 4.;
  c = mix(c, s, .16); vec3 far = vec3(0); for (int i = 0; i < 8; i++) { float a = float(i) * .785; far += texture(pic, uv + px * 15. * vec2(cos(a), sin(a))).rgb; } c += max(far / 8. - .52, 0.) * .30;
  float l = dot(c, vec3(.3, .59, .11)); c = mix(vec3(l), c, 1.03); c = mix(c, c * c * (3. - 2. * c), .58); c *= 1.07;
  c = c * vec3(1.01, .99, .95) + vec3(.006, .003, .006); c = pow(max(c, 0.), vec3(1.16));
  vec2 q = uv * res / k / 1024.; float m = texture(blot, q * .9).r, f = texture(fib, q * 1.3 + .3).r; c *= 1. + (m - .5) * .11 + (f - .5) * .02;
  vec2 cell = floor(uv * res / k / 1.35); float g = h(cell + n * 7.13) + h(cell * 1.7 + n * 3.1) - 1.; c += g * .036 * (1.1 - abs(l - .45));
  float v = dot(e * vec2(.98, .9), e * vec2(.98, .9)); c *= 1. - smoothstep(.17, .56, v) * .50; c *= 1. + (h(vec2(n, 3.)) - .5) * .028;
  vec2 b = min(uv, 1. - uv) * res / k; float edge = min(b.x, b.y) + (m - .5) * 34. + (f - .5) * 16.; c = mix(c, vec3(.74, .67, .52) * (.7 + .5 * f), smoothstep(5., 0., edge) * .55);
  o = vec4(clamp(c, 0., 1.), 1.);
}`
function printer() {
  const c = document.createElement('canvas'); c.width = W; c.height = H; const g = c.getContext('webgl2', { preserveDrawingBuffer: true, antialias: false }), sh = (t, s) => { const x = g.createShader(t); g.shaderSource(x, s); g.compileShader(x); if (!g.getShaderParameter(x, g.COMPILE_STATUS)) throw Error('ERROR: ' + g.getShaderInfoLog(x)); return x }, p = g.createProgram()
  g.attachShader(p, sh(g.VERTEX_SHADER, `#version 300 es\nout vec2 uv; void main() { vec2 q = vec2(gl_VertexID & 1, gl_VertexID >> 1) * 2.; uv = vec2(q.x, 1. - q.y); gl_Position = vec4(q * 2. - 1., 0, 1); }`)); g.attachShader(p, sh(g.FRAGMENT_SHADER, PRINT)); g.linkProgram(p); g.useProgram(p)
  const tex = (i, name, src, rep) => { g.activeTexture(g.TEXTURE0 + i); g.bindTexture(g.TEXTURE_2D, g.createTexture()); for (const [a, b] of [[g.TEXTURE_MIN_FILTER, g.LINEAR], [g.TEXTURE_MAG_FILTER, g.LINEAR], [g.TEXTURE_WRAP_S, rep ? g.REPEAT : g.CLAMP_TO_EDGE], [g.TEXTURE_WRAP_T, rep ? g.REPEAT : g.CLAMP_TO_EDGE]]) g.texParameteri(g.TEXTURE_2D, a, b); g.uniform1i(g.getUniformLocation(p, name), i); if (src) g.texImage2D(g.TEXTURE_2D, 0, g.RGBA, g.RGBA, g.UNSIGNED_BYTE, src) }
  tex(1, 'blot', TEX.mottle, 1); tex(2, 'fib', TEX.streak, 1); tex(0, 'pic')
  g.viewport(0, 0, W, H); g.uniform2f(g.getUniformLocation(p, 'res'), W, H); g.uniform1f(g.getUniformLocation(p, 'k'), K); const un = g.getUniformLocation(p, 'n')
  return n => { g.activeTexture(g.TEXTURE0); g.texImage2D(g.TEXTURE_2D, 0, g.RGBA, g.RGBA, g.UNSIGNED_BYTE, page); g.uniform1f(un, n % 97); g.drawArrays(g.TRIANGLES, 0, 3); return c.toDataURL('image/jpeg', .95).slice(23) }
}
function start(f) { F = f; W = f.w; H = f.h; K = W / 1080; page = canvas(W, H); lens = printer(); now = null; lastPic = -1 }
function frame(t) { const n = Math.floor(t * FPS + 1e-3); if (n !== lastPic) { paint(n); lastOut = lens(n); lastPic = n } return lastOut }
