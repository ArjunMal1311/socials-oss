// Things that lie on the table, built from simple shapes at their own size.
import { T, V, lerp, clamp, random } from './lens.js';
import { clad, surface, solid, put, page } from './stuff.js';

export const turn = (pts, n = 64) => new T.LatheGeometry(pts.map(([r, y]) => new T.Vector2(r, y)), n);
export const brass = (S, o = {}) => clad(S, 'metal', 1, 1, { tone: [.83, .58, .24], rust: [.10, .055, .025], age: .55, px: 512, relief: .02, ...o });
export const steel = (S, o = {}) => clad(S, 'metal', 1, 1, { tone: [.55, .54, .52], rust: [.10, .05, .03], age: .6, px: 512, relief: .02, ...o });

export function pencil(S) {
  const g = new T.Group(), paint = new T.MeshStandardMaterial({ color: '#7d1710', roughness: .34 }), wood = new T.MeshStandardMaterial({ color: '#c9975a', roughness: .8 }), lead = new T.MeshStandardMaterial({ color: '#1b1b1d', roughness: .4 });
  const add = (geo, m, y) => { const q = solid(geo, m); q.position.y = y; g.add(q); };
  add(new T.CylinderGeometry(.038, .038, 1.7, 6), paint, .85); add(new T.CylinderGeometry(.036, .012, .15, 18), wood, -.075); add(new T.CylinderGeometry(.012, .001, .05, 10), lead, -.175); add(new T.CylinderGeometry(.040, .040, .13, 24), brass(S), 1.76); g.rotation.order = 'YXZ'; return g;
}
export function pen(S) {
  const g = new T.Group(), black = new T.MeshPhysicalMaterial({ color: '#0b0a0b', roughness: .16, clearcoat: 1, clearcoatRoughness: .08 }), gold = new T.MeshStandardMaterial({ color: '#d8a13f', roughness: .2, metalness: 1 });
  g.add(solid(turn([[0, 0], [.036, .10], [.044, .22], [.056, .5], [.06, .9], [.058, 1.3], [.045, 1.68], [.02, 1.76], [0, 1.765]]), black), solid(turn([[.0605, .72], [.063, .725], [.063, .76], [.0605, .765]]), gold), solid(turn([[.0605, .79], [.063, .795], [.063, .80], [.0605, .805]]), gold));
  const nib = new T.Shape(); nib.moveTo(0, -.20); nib.quadraticCurveTo(.045, -.07, .03, .04); nib.lineTo(-.03, .04); nib.quadraticCurveTo(-.045, -.07, 0, -.20); const n = solid(new T.ExtrudeGeometry(nib, { depth: .006, bevelEnabled: false }), gold); n.position.set(0, .03, .012); g.add(n); return g;
}
/** a ship's bell with its yoke; swing it around x = 0, y = 1.42 */
export function bell(S, name) {
  const g = new T.Group(), m = brass(S, { tone: [.80, .60, .30], age: .75, px: 1024 }); m.envMapIntensity = 1.2;
  g.add(solid(turn([[0, 1.16], [.16, 1.17], [.30, 1.13], [.395, 1.02], [.43, .86], [.445, .66], [.475, .44], [.54, .24], [.64, .10], [.705, .02], [.715, -.03], [.69, -.055], [.65, -.03], [.60, .04], [.50, .20], [.42, .44], [.39, .7], [.36, .95], [0, 1.06]], 128), m));
  for (const [y, r] of [[.21, .562], [.255, .54], [.92, .425], [.955, .418]]) { const q = solid(new T.TorusGeometry(r, .011, 10, 128), m); q.rotation.x = Math.PI / 2; q.position.y = y; g.add(q); }
  const top = solid(new T.TorusGeometry(.11, .036, 14, 40), m); top.position.y = 1.27; g.add(top);
  const tongue = solid(new T.SphereGeometry(.085, 32, 20), m); tongue.position.set(0, -.10, 0); g.add(tongue, put(solid(new T.CylinderGeometry(.018, .018, 1, 10), m), 0, .38, 0));
  if (name) { // the name is cut into the bronze
    const p = page(2048, 256, (c, w, h) => { c.font = '600 150px Book'; c.textAlign = 'center'; c.textBaseline = 'middle'; c.fillStyle = '#120a04'; c.letterSpacing = '26px'; c.fillText(name, w / 2, h * .52); c.globalAlpha = .5; c.fillStyle = '#ffe9b8'; c.fillText(name, w / 2 + 2, h * .52 + 4); c.globalAlpha = 1; c.fillStyle = '#120a04'; c.fillText(name, w / 2, h * .52); }, null);
    const r = [.446, .462], q = new T.Mesh(new T.CylinderGeometry(r[0], r[1], .19, 96, 1, true, -1.35, 2.7), new T.MeshStandardMaterial({ map: p.tex, transparent: true, roughness: .5, metalness: .6, depthWrite: false })); q.position.y = .58; g.add(q);
  } return g;
}
/** a pocket compass with its lid open; needle.rotation.y turns it */
export function compass(S) {
  const g = new T.Group(), m = brass(S, { age: .45 }), face = page(1024, 1024, (c, w) => {
    c.fillStyle = '#d9c79c'; c.fillRect(0, 0, w, w); c.translate(w / 2, w / 2); c.strokeStyle = c.fillStyle = '#1b130b';
    for (let i = 0; i < 72; i++) { c.save(); c.rotate(i * Math.PI / 36); c.lineWidth = i % 9 ? 3 : 8; c.beginPath(); c.moveTo(0, -470); c.lineTo(0, i % 9 ? -440 : -410); c.stroke(); c.restore(); }
    for (let i = 0; i < 8; i++) { c.save(); c.rotate(i * Math.PI / 4); const L = i % 2 ? 210 : 330; c.beginPath(); c.moveTo(0, -L); c.lineTo(34, -34); c.lineTo(0, 0); c.fill(); c.beginPath(); c.moveTo(0, -L); c.lineTo(-34, -34); c.lineTo(0, 0); c.closePath(); c.lineWidth = 4; c.stroke(); c.restore(); }
    c.font = '700 92px Book'; c.textAlign = 'center'; c.textBaseline = 'middle'; ['N', 'E', 'S', 'W'].forEach((s, i) => { c.save(); c.rotate(i * Math.PI / 2); c.fillText(s, 0, -372); c.restore(); });
  });
  g.add(solid(turn([[0, 0], [.50, 0], [.56, .03], [.575, .09], [.56, .16], [.52, .175], [.50, .165], [.495, .10], [0, .10]], 96), m));
  const disc = solid(new T.CircleGeometry(.495, 72), new T.MeshStandardMaterial({ map: face.tex, roughness: .8 })); disc.rotation.x = -Math.PI / 2; disc.position.y = .104; g.add(disc);
  const needle = new T.Group(), half = (c, s) => { const h = new T.Shape(); h.moveTo(0, .40 * s); h.lineTo(.036, 0); h.lineTo(-.036, 0); const q = solid(new T.ExtrudeGeometry(h, { depth: .008, bevelEnabled: false }), new T.MeshStandardMaterial({ color: c, roughness: .3, metalness: .6, side: T.DoubleSide })); q.rotation.x = -Math.PI / 2; needle.add(q); };
  half('#8c1a12', 1); half('#22303c', -1); needle.position.y = .128; needle.add(solid(new T.SphereGeometry(.03, 20, 12), m)); g.add(needle);
  const lid = new T.Group(); lid.add(solid(turn([[0, .05], [.42, .045], [.55, .02], [.575, -.03], [.56, -.035], [.53, 0], [.40, .02], [0, .025]], 96), m)); const q = lid.children[0]; q.position.z = -.575; lid.position.set(0, .17, -.56); lid.rotation.x = 1.92; g.add(lid);
  const ring = solid(new T.TorusGeometry(.10, .018, 12, 40), m); ring.position.set(0, .06, .67); ring.rotation.x = Math.PI / 2 - .2; g.add(ring, put(solid(new T.CylinderGeometry(.045, .045, .09, 20), m), 0, .08, .575, Math.PI / 2));
  const glass = new T.Mesh(new T.CircleGeometry(.50, 64), new T.MeshPhysicalMaterial({ color: '#fff', transparent: true, opacity: .10, roughness: .03, clearcoat: 1 })); glass.rotation.x = -Math.PI / 2; glass.position.y = .166; g.add(glass); g.needle = needle; return g;
}
/** a telegraph key: .press(0..1) */
export function telegraph(S) {
  const g = new T.Group(), m = brass(S, { age: .35 }), black = new T.MeshPhysicalMaterial({ color: '#0d0b0a', roughness: .25, clearcoat: .8 }), base = clad(S, 'wood', 2.5, 1.3, { tone: [.30, .13, .055], planks: 0, plank: 1.3, seed: 8, px: 1024, relief: .05 });
  const board = solid(new T.BoxGeometry(2.5, .16, 1.3), base); board.position.y = .08; g.add(board, put(solid(new T.BoxGeometry(2.62, .06, 1.42), base), 0, .03, 0));
  const plate = solid(new T.BoxGeometry(1.95, .035, .62), m); plate.position.set(-.05, .178, 0); g.add(plate);
  for (const z of [-.24, .24]) { g.add(put(solid(new T.BoxGeometry(.16, .34, .07), m), .05, .34, z)); g.add(put(solid(new T.CylinderGeometry(.055, .055, .12, 24), m), .05, .44, z + Math.sign(z) * .07, Math.PI / 2)); }
  const arm = new T.Group(); arm.position.set(.05, .44, 0);
  const c = new T.CatmullRomCurve3([V(.95, .04, 0), V(.5, .05, 0), V(0, 0, 0), V(-.45, .03, 0), V(-.86, .0, 0)]); arm.add(solid(new T.TubeGeometry(c, 40, .046, 14), m));
  arm.add(put(solid(turn([[0, 0], [.05, 0], [.05, .06], [.21, .075], [.225, .10], [.20, .135], [.08, .15], [0, .15]], 48), black), -.86, .02, 0), put(solid(new T.CylinderGeometry(.03, .03, .24, 20), m), .88, -.03, 0), put(solid(new T.CylinderGeometry(.075, .075, .05, 28), m), .88, .12, 0), put(solid(new T.CylinderGeometry(.035, .035, .46, 16), m), 0, 0, 0, Math.PI / 2), put(solid(new T.CylinderGeometry(.022, .022, .20, 16), m), -.45, -.08, 0)); g.add(arm);
  const spring = []; for (let i = 0; i <= 90; i++) { const a = i / 90 * Math.PI * 12; spring.push(V(-.22 + .045 * Math.cos(a), .20 + .24 * i / 90, .045 * Math.sin(a))); } g.add(solid(new T.TubeGeometry(new T.CatmullRomCurve3(spring), 260, .008, 8), m));
  for (const [x, z] of [[-1.05, .48], [-1.05, -.48], [1.05, .48], [1.05, -.48]]) g.add(put(solid(turn([[0, .13], [.05, .13], [.085, .10], [.085, .05], [.05, .04], [.05, 0], [0, 0]], 28), m), x, .16, z));
  g.add(put(solid(new T.CylinderGeometry(.05, .06, .05, 24), m), -.40, .21, 0));
  // two coils, wound with copper
  const wire = page(64, 512, (c, w, h) => { for (let y = 0; y < h; y += 8) { const q = c.createLinearGradient(0, y, 0, y + 8); q.addColorStop(0, '#2a0f05'); q.addColorStop(.5, '#c56a31'); q.addColorStop(1, '#2a0f05'); c.fillStyle = q; c.fillRect(0, y, w, 8); } });
  g.press = k => { arm.rotation.z = lerp(-.035, .032, k); }; g.press(0); g.wire = wire; return g;
}
export function nugget(seed = 1, r = .1) {
  const g = new T.IcosahedronGeometry(1, 4), p = g.attributes.position, q = random(seed), o = Array.from({ length: 14 }, () => [V(q() - .5, q() - .5, q() - .5).normalize(), .3 + q() * .5]);
  for (let i = 0; i < p.count; i++) { const v = V().fromBufferAttribute(p, i).normalize(); let k = 1; for (const [d, s] of o) k -= .32 * Math.max(0, v.dot(d) - s); p.setXYZ(i, v.x * k * r * 1.3, v.y * k * r * .8, v.z * k * r); }
  g.computeVertexNormals(); return solid(g, new T.MeshStandardMaterial({ color: '#e0a12e', metalness: 1, roughness: .36 }));
}
/** a lamp with a metal shade that hangs from above */
export function hanging(S) {
  const g = new T.Group(), m = new T.MeshStandardMaterial({ color: '#16211b', roughness: .35, metalness: .5, side: T.DoubleSide });
  g.add(solid(turn([[.10, .52], [.13, .40], [.30, .26], [.62, .06], [.72, 0], [.735, -.03]], 72), m, false), put(solid(new T.CylinderGeometry(.075, .10, .22, 24), brass(S), false), 0, .60, 0), put(solid(new T.CylinderGeometry(.014, .014, 12, 8), new T.MeshStandardMaterial({ color: '#0c0b0a' }), false), 0, 6.7, 0));
  const bulb = new T.Mesh(new T.SphereGeometry(.13, 24, 16), new T.MeshBasicMaterial({ color: new T.Color(26, 17, 8) })); bulb.position.y = .16; g.add(bulb); return g;
}
