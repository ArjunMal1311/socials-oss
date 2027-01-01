// Maps: red that spreads over a country, a night-blue map with a distance, an old chart on which routes draw themselves.
import { T, V, NOISE, clamp, lerp, ease, out, span, random } from '../lens.js';
import { clad, page, inked, sheet, curl, put, solid, spot, gobo, room, typed, vn, fbm, ridge } from '../stuff.js';
import { compass, pencil, brass } from '../things.js';
import { tabletop, lead } from './table.js';
const RAD = Math.PI / 180; let COAST;
const coasts = async () => COAST ||= await (await fetch('map/coasts.json')).json();
const wobble = (t, k = 1) => V(Math.sin(t * 1.1) * .006 + Math.sin(t * 2.3 + 1) * .003, Math.sin(t * .9 + 2) * .004, Math.cos(t * 1.3) * .006).multiplyScalar(k);
/** a flat map around [lat, lon], wide degrees of latitude-true scale across a w x h picture; polar: seen from above the pole, `turn` says which longitude points down */
function view([la, lo], wide, w, h, polar, turn = 180) {
  const k = w / wide, c = Math.cos(la * RAD); if (!polar) return { xy: ([a, o]) => { let d = o - lo; if (d > 180) d -= 360; if (d < -180) d += 360; return [w / 2 + d * c * k, h / 2 - (a - la) * k]; }, raw: (a, d) => [w / 2 + d * c * k, h / 2 - (a - la) * k], lo, w, h, k, back: (x, y) => [la - (y - h / 2) / k, lo + (x - w / 2) / k / c] };
  const s = la < 0 ? -1 : 1, P = ([a, o]) => { const r = 90 - s * a, b = (o - turn) * RAD * -s; return [-r * Math.sin(b) * -1, r * Math.cos(b)]; }, m = P([la, lo]); return { xy: q => { const p = P(q); return [w / 2 + (p[0] - m[0]) * k, h / 2 + (p[1] - m[1]) * k]; }, k };
}
const ringOf = r => { const l = []; for (let i = 0; i < r.length; i += 2) l.push([r[i + 1] / 100, r[i] / 100]); return l; };
const inside = (l, a, o) => { let n = false; for (let i = 0, j = l.length - 1; i < l.length; j = i++) if ((l[i][0] > a) !== (l[j][0] > a) && o < (l[j][1] - l[i][1]) * (a - l[i][0]) / (l[j][0] - l[i][0]) + l[i][1]) n = !n; return n; };
/** the coasts as one path */
function trace(g, P, rings, seam = false) { g.beginPath(); if (P.raw) { for (const l of rings) { let was = l[0][1], turn = 0, lo = 1e9, hi = -1e9; const u = l.map(q => { if (q[1] - was > 180) turn -= 360; if (q[1] - was < -180) turn += 360; was = q[1]; const d = q[1] + turn - P.lo; lo = Math.min(lo, d); hi = Math.max(hi, d); return [q[0], d]; }); for (const s of [-360, 0, 360]) { if (P.raw(0, hi + s)[0] < -200 || P.raw(0, lo + s)[0] > P.w + 200) continue; u.forEach((q, i) => g[i ? 'lineTo' : 'moveTo'](...P.raw(q[0], q[1] + s))); g.closePath(); } } return; } for (const l of rings) { let last = null; l.forEach((q, i) => { const p = P.xy(q), edge = seam && last && (q[0] < -89 || Math.min(Math.abs(q[1]), Math.abs(last[1])) > 179.7); g[i && !edge ? 'lineTo' : 'moveTo'](...p); last = q; }); if (!seam) g.closePath(); } }
const smooth = (pts, n = 24) => { const o = []; for (let i = 0; i < pts.length - 1; i++) for (let j = 0; j < n; j++) { const u = j / n, a = pts[Math.max(0, i - 1)], b = pts[i], c = pts[i + 1], d = pts[Math.min(pts.length - 1, i + 2)]; o.push([0, 1].map(k => .5 * (2 * b[k] + (c[k] - a[k]) * u + (2 * a[k] - 5 * b[k] + 4 * c[k] - d[k]) * u * u + (3 * b[k] - a[k] - 3 * c[k] + d[k]) * u ** 3))); } o.push(pts.at(-1)); return o; };
const part = (pts, k) => { const far = [0]; for (let i = 1; i < pts.length; i++) far.push(far[i - 1] + Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1])); const end = far.at(-1) * clamp(k); let n = 0; while (n < pts.length - 1 && far[n + 1] <= end) n++; const p = pts.slice(0, n + 1); if (n < pts.length - 1) p.push([0, 1].map(i => lerp(pts[n][i], pts[n + 1][i], (end - far[n]) / (far[n + 1] - far[n] || 1)))); return p; };
const draw = (g, p) => { g.beginPath(); p.forEach((q, i) => g[i ? 'lineTo' : 'moveTo'](...q)); g.stroke(); };

/** land with real hills on which one country fills with red. center, wide, area: [[lat, lon]...] or land: [lat, lon] (a whole island), from, label */
async function spread(S, f) {
  const L = f.seconds, C = await coasts(), scene = new T.Scene(), w = 2048, h = 1280, W = 8, H = 5; room(S, scene, { by: .12 });
  const P = view(f.center, f.wide, w, h), rings = C.land.map(ringOf), lakes = C.lakes.map(ringOf);
  const flat = (bg, code) => { const c = document.createElement('canvas'); c.width = w; c.height = h; const g = c.getContext('2d', { willReadFrequently: true }); g.fillStyle = bg; g.fillRect(0, 0, w, h); code(g); return c; };
  const areas = f.land ? rings.filter(l => [].concat(typeof f.land[0] === 'number' ? [f.land] : f.land).some(q => inside(l, ...q))) : [f.area];
  const land = flat('#000', g => { g.fillStyle = '#fff'; trace(g, P, rings); g.fill('evenodd'); g.fillStyle = '#000'; trace(g, P, lakes); g.fill(); });
  const area = flat('#000', g => { g.save(); trace(g, P, rings); g.clip('evenodd'); g.fillStyle = '#fff'; trace(g, P, areas); g.fill(); g.restore(); });
  const soft = (c, r) => flat('#000', g => { g.filter = `blur(${r}px)`; g.drawImage(c, 0, 0); }), L1 = soft(land, 7).getContext('2d').getImageData(0, 0, w, h).data, L2 = soft(land, 46).getContext('2d').getImageData(0, 0, w, h).data, A1 = soft(area, 5).getContext('2d').getImageData(0, 0, w, h).data;
  const relief = await S.picture('map/form.webp'), rc = document.createElement('canvas'); rc.width = relief.width; rc.height = relief.height; const rg = rc.getContext('2d', { willReadFrequently: true }); rg.drawImage(relief, 0, 0); const RD = rg.getImageData(0, 0, rc.width, rc.height).data;
  const rough = (a, o) => { const x = clamp((o + 180) / 360) * (rc.width - 2) | 0, y = clamp((90 - a) / 180) * (rc.height - 2) | 0; let s = 0; for (const [i, j] of [[0, 0], [3, 0], [-3, 0], [0, 3], [0, -3], [2, 2], [-2, 2], [2, -2], [-2, -2]]) s += Math.abs(RD[4 * (clamp(y + j, 0, rc.height - 1) * rc.width + clamp(x + i, 0, rc.width - 1)) + 1] - 128); return clamp(s / 9 / 34); };
  const nx = 760, nz = 475, g = new T.PlaneGeometry(W, H, nx, nz).rotateX(-Math.PI / 2), p = g.attributes.position, up = new Float32Array(p.count), red = new Float32Array(p.count);
  for (let i = 0; i < p.count; i++) { const x = (p.getX(i) / W + .5) * (w - 1) | 0, y = (p.getZ(i) / H + .5) * (h - 1) | 0, q = 4 * (y * w + x), l = L1[q] / 255, big = L2[q] / 255, [a, o] = P.back(x, y), m = rough(a, o); const X = p.getX(i), Z = p.getZ(i); up[i] = l * (.045 + big * (.03 + m * (.03 + .15 * ridge(X * 2.6 + 9, Z * 2.6 + 4, 6)) + .022 * fbm(X * 7, Z * 7)) + A1[q] / 255 * .05); red[i] = A1[q] / 255; p.setY(i, up[i]); }
  g.computeVertexNormals(); g.setAttribute('red', new T.BufferAttribute(red, 1));
  const tex = c => { const t = new T.CanvasTexture(c); t.anisotropy = 8; return t; }, from = P.xy(f.from || f.center), spreadU = { value: 0 };
  const edge = flat('#000', g => { g.save(); trace(g, P, rings); g.clip('evenodd'); lead(g, 7, '#fff'); trace(g, P, areas); g.stroke(); g.restore(); lead(g, 2.5, '#777'); trace(g, P, rings); g.stroke(); });
  const words = flat('#000', g => { g.textAlign = 'center'; g.textBaseline = 'middle'; for (const q of f.labels || []) { const [x, y] = P.xy(q.at); g.save(); g.translate(x, y); g.rotate((q.turn || 0) * RAD); g.font = `700 ${q.size || 90}px Book`; g.letterSpacing = `${(q.size || 90) * .28}px`; g.fillStyle = '#fff'; g.fillText(q.text, 0, 0); g.restore(); } });
  const m = clad(S, 'paper', W, H, { tone: [.42, .43, .40], age: .55, seed: 9, crumple: .5, px: 3072, relief: .09 }); m.color.set('#ffffff');
  m.onBeforeCompile = s => { Object.assign(s.uniforms, { landT: { value: tex(land) }, areaT: { value: tex(area) }, edgeT: { value: tex(edge) }, wordT: { value: tex(words) }, at: { value: new T.Vector2(from[0] / w, 1 - from[1] / h) }, go: spreadU }); s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nuniform sampler2D landT,areaT,edgeT,wordT;uniform vec2 at;uniform float go;' + NOISE).replace('#include <map_fragment>', `#include <map_fragment>
      {vec2 q=vMapUv;float la=smoothstep(.3,.7,texture2D(landT,q).r),ar=texture2D(areaT,q).r,ed=texture2D(edgeT,q).r;vec2 a=vec2(${(w / h).toFixed(4)},1.);float n=fbm(q*a*9.),n2=fbm(q*a*34.);
       vec3 c=diffuseColor.rgb;c=mix(c*vec3(.26,.36,.44),c*vec3(.70,.72,.68)*(.55+.6*n),la);
       float d=length((q-at)*a)+(n-.5)*.30+(n2-.5)*.07,on=ar*smoothstep(0.,.012,go-d),rim=ar*smoothstep(.05,.0,abs(go-d))*step(.01,go);
       vec3 r=mix(vec3(.27,.012,.013),vec3(.13,.004,.006),n)*(.55+.75*n2);c=mix(c,r*1.25,on*.94);c+=vec3(.9,.16,.05)*rim*.55;
       c=mix(c,c*.22,ed*mix(.75,.9,ar));float t=texture2D(wordT,q).r;c=mix(c,mix(vec3(.10,.09,.08),vec3(.92,.86,.74),on),t*.94*smoothstep(.20,.42,n2+.25));diffuseColor.rgb=c;}`); };
  scene.add(solid(g, m));
  const key = { light: spot(scene, '#ffe2bd', 520, .55, { soft: .9 }), at: V(-6.2, 3.7, -4.2), to: V(.3, 0, 0), size: .34 }, rim = { light: spot(scene, '#8fb4e8', 120, .6, { soft: 1 }), at: V(6, 3.2, -4), to: V(0, 0, 0), size: .5 };
  return { scene, lamps: [key, rim], dome: { by: .34, top: [.75, .85, 1], side: [.6, .65, .8], reach: 5 }, pose: t => { spreadU.value = 1.5 * ease(span(t, .15, L * .80)) ** 1.15; },
    view: t => { const k = t / L; return { pos: V(lerp(-.7, .15, k), lerp(4.15, 3.55, k), lerp(3.6, 2.9, k)).add(wobble(t)), look: V(lerp(-.05, .05, k), 0, lerp(.10, .0, k)), fov: 38, lens: .06, focus: V(0, 0, .1), roll: lerp(.03, -.01, k) }; }, film: { ex: 1.35, sat: .98, contrast: .4, lo: [0, .005, .012] } };
}

/** a night-blue map: one land lights up, rings run out from a place, a line finds the other place, the distance counts, a date is typed. from, to: {at, name}, light: [[lat, lon]...], km, date */
async function distance(S, f) {
  const L = f.seconds, C = await coasts(), scene = new T.Scene(), w = 2400, h = 1500, W = 8, H = 5; room(S, scene, { by: .2 });
  const P = view(f.center, f.wide, w, h), rings = C.land.map(ringOf), lit = rings.filter(l => (f.light || []).some(q => inside(l, ...q))), A = P.xy(f.from.at), B = P.xy(f.to.at);
  const mid = [(A[0] + B[0]) / 2, (A[1] + B[1]) / 2 - Math.hypot(A[0] - B[0], A[1] - B[1]) * .20], arc = Array.from({ length: 90 }, (_, i) => { const u = i / 89; return [0, 1].map(k => (1 - u) ** 2 * A[k] + 2 * u * (1 - u) * mid[k] + u * u * B[k]); });
  const base = page(w, h, g => { g.fillStyle = '#1a2650'; g.fillRect(0, 0, w, h); g.strokeStyle = 'rgba(140,170,255,.10)'; g.lineWidth = 2; for (let o = -180; o <= 180; o += 10) { g.beginPath(); g.moveTo(...P.xy([-85, o])); g.lineTo(...P.xy([85, o])); g.stroke(); } for (let a = -80; a <= 80; a += 10) { g.beginPath(); g.moveTo(...P.xy([a, f.center[1] - 170])); g.lineTo(...P.xy([a, f.center[1] + 170])); g.stroke(); }
    g.save(); g.shadowColor = 'rgba(0,4,22,.85)'; g.shadowBlur = 34; g.shadowOffsetY = 14; g.fillStyle = '#4a5c8c'; trace(g, P, rings); g.fill('evenodd'); g.restore(); lead(g, 3, 'rgba(150,180,255,.55)'); trace(g, P, rings); g.stroke(); });
  const light = page(w, h, (g, _w, _h, t = 0) => {
    const on = ease(span(t, .25, .9)) * (t < .9 ? .75 + .25 * Math.sin(t * 40) : 1); if (on > 0) { g.save(); g.globalAlpha = on; g.fillStyle = '#1f55ff'; g.shadowColor = '#2a62ff'; g.shadowBlur = 60; trace(g, P, lit); g.fill(); g.shadowBlur = 0; lead(g, 5, '#a9c4ff'); g.stroke(); g.restore(); }
    for (let i = 0; i < 5; i++) { const k = ((t - .7 - i * .42) / 2.1); if (k > 0 && k < 1) { g.globalAlpha = (1 - k) ** 1.4 * .75; lead(g, 9 * (1 - k) + 2, '#bcd2ff'); g.beginPath(); g.arc(...A, 30 + k * 620, 0, 7); g.stroke(); } } g.globalAlpha = 1;
    const go = ease(span(t, 1.0, L * .56)), p = part(arc, go), tip = p.at(-1); if (go > 0) { lead(g, 10, '#fff'); g.setLineDash([26, 22]); draw(g, p); g.setLineDash([]); }
    const dot = (q, k) => { if (k <= 0) return; g.fillStyle = '#fff'; g.beginPath(); g.arc(...q, 19 * out(k), 0, 7); g.fill(); lead(g, 6, '#fff'); g.beginPath(); g.arc(...q, 40 * out(k), 0, 7); g.stroke(); }; dot(A, span(t, .5, .8)); dot(B, span(t, L * .55, L * .62));
    g.textAlign = 'center'; const name = (q, s, k, dy) => { if (k <= 0) return; g.globalAlpha = k; g.font = '600 92px Book'; g.fillStyle = '#fff'; g.fillText(s, q[0], q[1] + dy); g.globalAlpha = 1; }; name(A, f.from.name, span(t, .7, 1.1), f.from.dy ?? 150); name(B, f.to.name, span(t, L * .58, L * .66), f.to.dy ?? 150);
    if (go > .05 && f.km) { const n = Math.round(f.km * go / 10) * 10, m = arc[44], s = `${(go >= 1 ? f.km : n).toLocaleString('en-US')} ${f.unit || 'km'}`; g.font = '400 168px Poster'; g.letterSpacing = '5px'; g.fillStyle = '#fff'; g.fillText(s, m[0], m[1] - 62); g.letterSpacing = '0px'; }
    if (f.date) { const n = Math.floor(span(t, L * .60, L * .84) * (f.date.length + .99)), size = 116, x = w / 2 - f.date.length * size * .31, y = h * (f.dateAt ?? .80); typed(g, f.date, x, y, size, n, '#fff'); if (n < f.date.length ? n > 0 : t % .5 < .28) { g.fillStyle = '#fff'; g.fillRect(x + n * size * .62 + 6, y - size * .72, size * .10, size * .86); } }
  }, '#000');
  const m = clad(S, 'paper', W, H, { tone: [.95, .95, .95], age: .10, seed: 4, crumple: .30, px: 2048, relief: .06, folds: 3 }), q = inked(m, base.tex, { worn: 0 }); q.emissive = new T.Color('#fff'); q.emissiveMap = light.tex; q.emissiveIntensity = 1.35;
  scene.add(sheet(W, H, (x, z) => .03 * Math.sin(x * 1.1) * Math.cos(z), q, 60, 40));
  const key = { light: spot(scene, '#dbe3f6', 330, .55, { soft: 1 }), at: V(-3.6, 5.4, -3), to: V(0, 0, 0), size: .5 };
  return { scene, lamps: [key], dome: { by: .5, top: [.7, .8, 1], reach: 4 }, draw: t => light.redraw(t),
    view: t => { const k = t / L; return { pos: V(lerp(-.35, .2, k), lerp(5.7, 5.2, k), lerp(1.7, 1.3, k)).add(wobble(t)), look: V(lerp(-.08, .04, k), 0, .04), fov: 40, lens: .06, roll: lerp(-.02, .012, k) }; }, film: { ex: 1.08, sat: .86, haze: .8, lo: [0, .003, .014] } };
}

/** an old chart on which routes draw themselves. title, center, wide, polar, routes: [{ points, color, name }], places: [{ at, name }] */
async function routes(S, f) {
  const L = f.seconds, C = f.coast ? { land: f.coast.map(l => l.flatMap(([a, o]) => [o * 100, a * 100])), lakes: [] } : await coasts(), scene = new T.Scene(), w = 3000, h = 1900, W = 6.6, H = 4.18; room(S, scene, { by: .3 }); scene.add(tabletop(S, 'wood', { tone: [.24, .12, .055], plank: 1.4, seed: 13, relief: .12 }));
  const P = view(f.center, f.wide, w, h, f.polar, f.turn ?? 180), rings = C.land.map(ringOf).filter(l => !f.polar || l.some(q => q[0] * Math.sign(f.center[0]) > 55)), ways = f.routes.map(r => smooth(r.points.map(P.xy)));
  const map = page(w, h, (g, _w, _h, t = 0) => {
    // lines along the coast, as an engraver would draw water
    g.save(); g.beginPath(); g.rect(110, 110, w - 220, h - 220); g.clip();
    g.fillStyle = f.sea || '#5c93bd'; g.fillRect(0, 0, w, h); for (let i = 9; i > 0; i--) { lead(g, i * 26, i % 2 ? 'rgba(214,226,206,.34)' : 'rgba(38,70,80,.30)'); trace(g, P, rings, f.polar); g.stroke(); }
    for (const l of f.shelf || []) { g.save(); trace(g, P, [l]); g.fillStyle = '#e4e6d6'; g.fill(); g.clip(); lead(g, 3, 'rgba(59,36,16,.38)'); for (let y = 0; y < h; y += 26) { g.setLineDash([70, 34]); g.lineDashOffset = y * 3; g.beginPath(); g.moveTo(0, y); g.lineTo(w, y); g.stroke(); } g.setLineDash([]); g.restore(); lead(g, 5, '#3b2410'); trace(g, P, [l]); g.stroke(); }
    g.fillStyle = f.landColor || '#f0cf92'; trace(g, P, rings); g.fill('evenodd'); lead(g, 6, '#3b2410'); trace(g, P, rings, f.polar); g.stroke();
    // a net of degrees
    lead(g, 2.2, 'rgba(70,42,18,.42)'); if (f.polar) { const o = P.xy([Math.sign(f.center[0]) * 90, 0]); for (let r = 5; r < 60; r += 5) { g.beginPath(); g.arc(...o, r * P.k, 0, 7); g.stroke(); } for (let a = 0; a < 360; a += 15) { const e = P.xy([Math.sign(f.center[0]) * 30, a]); g.beginPath(); g.moveTo(...o); g.lineTo(...e); g.stroke(); } } else for (let a = -180; a <= 180; a += 10) { draw(g, [P.xy([-85, a]), P.xy([85, a])]); if (Math.abs(a) < 85) draw(g, [P.xy([a, f.center[1] - 170]), P.xy([a, f.center[1] + 170])]); }
    for (const q of f.hills || []) { const line = smooth(q.map(P.xy), 9); line.forEach(([x, y], i) => { const s = 30 + 16 * vn(i * 3.1, 7), X = x + (vn(i, 3) - .5) * 50, Y = y + (vn(i, 9) - .5) * 50; lead(g, 5, '#3b2410'); g.beginPath(); g.moveTo(X - s, Y + s * .7); g.lineTo(X, Y - s * .7); g.lineTo(X + s, Y + s * .7); g.stroke(); lead(g, 3, '#3b2410'); for (let j = 1; j < 5; j++) { g.beginPath(); g.moveTo(X + s * .2 * j, Y - s * .7 + s * .28 * j); g.lineTo(X + s * .16 * j, Y + s * .6); g.stroke(); } }); }
    g.fillStyle = '#3b2410'; g.textAlign = 'center'; for (const q of f.names || []) { const p = P.xy(q.at); g.save(); g.translate(...p); g.rotate((q.turn || 0) * RAD); g.font = `italic 500 ${q.size || 84}px Book`; g.letterSpacing = `${(q.size || 84) * .18}px`; g.fillText(q.text, 0, 0); g.restore(); }
    ways.forEach((r, i) => { const R = f.routes[i], a = R.at ?? (.35 + i * .35), k = ease(span(t, a, R.until ?? L * .74)), p = part(r, k); if (k <= 0) return; lead(g, 30, 'rgba(255,240,200,.35)'); draw(g, p); lead(g, 17, R.color); if (R.dash) g.setLineDash([44, 30]); draw(g, p); g.setLineDash([]); const e = p.at(-1); g.fillStyle = R.color; g.beginPath(); g.arc(...e, 24, 0, 7); g.fill(); });
    (f.places || []).forEach((q, i) => { const p = P.xy(q.at), k = span(t, q.when ?? .1, (q.when ?? .1) + .35); if (k <= 0) return; g.globalAlpha = k; g.fillStyle = q.color || '#3b2410'; g.beginPath(); g.arc(...p, 20, 0, 7); g.fill(); lead(g, 6, q.color || '#3b2410'); g.beginPath(); g.arc(...p, 38, 0, 7); g.stroke(); g.textAlign = q.side === 'left' ? 'right' : 'left'; g.font = `700 ${q.size || 104}px Book`; g.fillText(q.name, p[0] + (q.side === 'left' ? -62 : 62), p[1] + (q.dy ?? 34)); if (q.note) { g.font = `italic 500 ${(q.size || 104) * .78}px Book`; g.fillText(q.note, p[0] + (q.side === 'left' ? -62 : 62), p[1] + (q.dy ?? 34) + 88); } g.globalAlpha = 1; }); g.restore();
    lead(g, 16, '#3b2410'); g.strokeRect(100, 100, w - 200, h - 200); lead(g, 4, '#3b2410'); g.strokeRect(74, 74, w - 148, h - 148); g.strokeRect(126, 126, w - 252, h - 252);
    if (f.title) { const [tx, ty] = f.titleAt || [.23, .17]; g.textAlign = 'center'; g.font = '700 128px Book'; g.letterSpacing = '14px'; const n = Math.max(...f.title.map(s => g.measureText(s).width)); g.fillStyle = '#f3d9a0'; g.fillRect(w * tx - n / 2 - 60, h * ty - 130, n + 120, f.title.length * 140 + 60); lead(g, 6, '#3b2410'); g.strokeRect(w * tx - n / 2 - 60, h * ty - 130, n + 120, f.title.length * 140 + 60); g.fillStyle = '#3b2410'; f.title.forEach((s, i) => g.fillText(s, w * tx + 7, h * ty + i * 140)); g.letterSpacing = '0px'; }
  });
  const m = inked(clad(S, 'paper', W, H, { tone: f.tone || [.80, .60, .36], age: .9, torn: 1, folds: 3, crumple: .6, seed: 17, px: 3072, relief: .11 }, { side: T.DoubleSide, alphaTest: .5 }), map.tex, { worn: .07 }), chart = sheet(W, H, curl(W, H, .16, 11), m, 100, 64); scene.add(chart); chart.rotation.y = -.03;
  const c = compass(S), hold = new T.Group(); hold.add(c); c.scale.setScalar(.86); put(hold, ...(f.compassAt || [2.55, .06, -1.0]), 0, -.7, 0); if (f.compass !== false) scene.add(hold);
  const key = { light: spot(scene, '#ffdfb4', 400, .62, { soft: .8 }), at: V(-4.6, 5.4, -3.6), to: V(.2, 0, .1), size: .36 }; key.light.map = gobo('window', 14, .30);
  return { scene, lamps: [key], dome: { by: .34, top: [.7, .8, 1], side: [1, .72, .45], reach: 5 }, draw: t => map.redraw(t), pose: t => { c.needle.rotation.y = -.4 + .22 * Math.sin(t * 3.1) * Math.exp(-t * .25) + .04 * Math.sin(t * 7); },
    view: t => { const k = t / L; return { pos: V(lerp(.75, -.10, k), lerp(4.55, 3.95, k), lerp(3.1, 2.45, k)).add(wobble(t)), look: V(lerp(.15, .0, k), 0, lerp(.12, .04, k)), fov: 40, lens: .05, focus: V(0, 0, 0), roll: lerp(-.045, -.01, k) }; }, film: { ex: 1.0, sat: .95 } };
}
export const SHOTS = { spread, distance, routes };
