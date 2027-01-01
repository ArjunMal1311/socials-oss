// People without faces, in plain clothes: one sculpted body with bones, so cloth bends at the knees and elbows, and hands with fingers that close
// round what they hold. A hand is never "about there": it goes to a point with a direction, and the film counts how far off it is.
import * as T from 'three';
import { V, clamp, lerp, ease, along, random } from './lens.js';
import { put, mat, dressed, used, sculpt, melt, egg, limb, noise3, fbm3, flip } from './stuff.js';

const UP = .285, FORE = .255, THIGH = .43, SHIN = .416, Y = V(0, 1, 0), RAD = Math.PI / 180;
const side = s => { const S = [s * .185, 1.425, -.01], d = [s * .819, -.574, 0], E = S.map((x, i) => x + UP * d[i]), W = E.map((x, i) => x + FORE * d[i]); return { S, E, W, H: [s * .092, .93, 0], K: [s * .112, .50, .012], A: [s * .122, .085, -.015] }; };
const R0 = side(-1), L0 = side(1);                                   // the right hand is at -x, because they look towards +z
const BONES = [[[0, .93, 0], [0, 1.0, 0], .15], [[0, 1.10, 0], [0, 1.42, 0], .15], [[0, 1.52, 0], [0, 1.72, 0], .08], [R0.S, R0.E, .055], [R0.E, R0.W, .045], [L0.S, L0.E, .055], [L0.E, L0.W, .045], [R0.H, R0.K, .075], [R0.K, R0.A, .055], [L0.H, L0.K, .075], [L0.K, L0.A, .055], [R0.A, [-.14, .04, .12], .045], [L0.A, [.14, .04, .12], .045]];
const JOINT = [[0, .95, 0], [0, 1.04, 0], [0, 1.50, -.01], R0.S, R0.E, L0.S, L0.E, R0.H, R0.K, L0.H, L0.K, R0.A, L0.A];

/** Which bones carry a point, the nearest ones most. */
function boned(g, only) {
  const p = g.attributes.position, I = new Uint16Array(p.count * 4), W = new Float32Array(p.count * 4);
  for (let i = 0; i < p.count; i++) {
    const x = p.getX(i), y = p.getY(i), z = p.getZ(i), d = only.map(b => [b, limb(x, y, z, BONES[b][0], BONES[b][1], BONES[b][2], BONES[b][2])]).filter(([b]) => (b === 7 || b === 8 || b === 11 || b === 3 || b === 4 ? x < .03 : b === 9 || b === 10 || b === 12 || b === 5 || b === 6 ? x > -.03 : true)).sort((a, b) => a[1] - b[1]).slice(0, 4), w = d.map(q => Math.exp(-(q[1] - d[0][1]) / .022)), s = w.reduce((a, b) => a + b, 0);
    d.forEach((q, k) => { I[i * 4 + k] = q[0]; W[i * 4 + k] = w[k] / s; });
  }
  g.setAttribute('skinIndex', new T.BufferAttribute(I, 4)); g.setAttribute('skinWeight', new T.BufferAttribute(W, 4)); return g;
}
const kept = new Map(), once = (k, make) => { if (!kept.has(k)) kept.set(k, make()); return kept.get(k); };

const jacket = long => once('jacket' + long, () => {
  const hem = long ? .74 : .885;
  return boned(sculpt((x, y, z) => {
    const q = Math.abs(x), Z = z / .74, a = Math.atan2(x, z), S = L0.S, E = L0.E, W = L0.W;
    let d = limb(x, y, Z, [0, 1.03, 0], [0, 1.33, -.012], .152, .172); d = melt(d, limb(q, y, Z, [0, 1.405, -.012], [.155, 1.425, -.012], .108, .074), .08); d = melt(d, limb(x, y, Z, [0, 1.04, .004], [0, hem + .02, .004], .158, long ? .205 : .170), .05) * .84;
    d += .006 * clamp((1.0 - y) * 9) * Math.sin(a * 9 + 3 * noise3(x * 6, 1, z * 6)); d = Math.max(d, hem + .006 * Math.sin(a * 4) - y);
    if (!long) d -= .010 * Math.exp(-(((y - .915) / .020) ** 2));                                                              // the ribbed band
    let arm = melt(limb(q, y, z, S, E, .071, .058), limb(q, y, z, E, W, .057, .043), .04); const along_ = (q - .185) * .819 - (y - 1.425) * .574, u = noise3(q * 12 + (x > 0 ? 5 : 0), y * 24, z * 12 + 2);
    arm -= .017 * (u - .42) * clamp(1.25 - Math.abs(along_ - UP) * 7, .22, 1) + .006 * Math.sin(along_ * 95 + 4 * u) * clamp(1.1 - Math.abs(along_ - UP) * 9); d = melt(d, arm, .045);
    d -= .012 * (fbm3(x * 6 + y * 4, y * 12, z * 6) - .5) * 2 * clamp(1.4 - Math.abs(y - 1.10) * 3, .35, 1);
    const ring = Math.hypot(Math.hypot(x, (z + .006) / 1.05) - .070, y - 1.505 + .16 * z); d = melt(d, ring - .021, .03); d = melt(d, egg(x, y, z, [0, 1.465, -.098], [.098, .052, .042]), .04);     // collar and the hood that hangs behind
    d = Math.max(d, -limb(x, y, z, [0, 1.49, -.006], [0, 1.62, -.012], .053, .060)); d = Math.max(d, -(Math.hypot(q - W[0], y - W[1], z - W[2]) - .036)); return d;
  }, [-.70, hem - .03, -.24], [.70, 1.56, .22], .0095), [0, 1, 3, 4, 5, 6]);
});
const trousers = () => once('trousers', () => boned(sculpt((x, y, z) => {
  const q = Math.abs(x), s = x > 0 ? 3 : 9; let d = melt(limb(q, y, z, L0.H, L0.K, .086, .068), limb(q, y, z, L0.K, [.122, .075, -.014], .068, .062), .05); d = melt(d, egg(x, y, z, [0, .955, -.006], [.155, .085, .108]), .07);
  const u = noise3(q * 10 + s, y * 22 + z * 9, z * 10); d -= .014 * (u - .42) * clamp(1.2 - Math.abs(y - .50) * 5, .25, 1) + .012 * clamp((.24 - y) * 7) * Math.sin(y * 78 + 5 * u); return Math.max(d, .035 - y);
}, [-.24, .02, -.16], [.24, 1.06, .16], .0095), [0, 7, 8, 9, 10]));
const shoes = () => once('shoes', () => boned(sculpt((x, y, z) => { const q = Math.abs(x); let d = melt(limb(q, y, z, [.120, .050, -.050], [.142, .036, .135], .046, .036), limb(q, y, z, [.122, .06, -.022], [.122, .13, -.022], .046, .046), .04); d = melt(d, limb(q, y, z, [.122, .018, -.060], [.146, .018, .140], .044, .043), .02); return Math.max(d, .002 - y, y - .135); }, [-.21, -.01, -.13], [.21, .15, .20], .006), [11, 12]));

const headShape = () => once('head', () => sculpt((x, y, z) => {
  const q = Math.abs(x); let d = egg(x, y, z, [0, 1.668, -.006], [.075, .100, .096]); d = melt(d, egg(x, y, z, [0, 1.605, .026], [.054, .060, .058]), .05); d = melt(d, limb(x, y, z, [0, 1.44, -.022], [0, 1.60, -.012], .058, .051), .03); d = melt(d, egg(x, y, z, [0, 1.566, .056], [.024, .018, .020]), .03);
  d = melt(d, limb(q, y, z, [0, 1.697, .083], [.042, 1.694, .066], .010, .008), .025); d = melt(d, limb(x, y, z, [0, 1.686, .087], [0, 1.640, .108], .007, .011), .014); d = melt(d, egg(q, y, z, [.011, 1.634, .099], [.008, .007, .010]), .008); d = melt(d, limb(q, y, z, [0, 1.607, .083], [.018, 1.604, .076], .008, .005), .012);
  d = melt(d, egg(q, y, z, [.047, 1.643, .055], [.020, .015, .020]), .03); { const e = -egg(q, y, z, [.032, 1.675, .096], [.019, .012, .018]); const h = Math.max(.02 - Math.abs(d - e), 0) / .02; d = Math.max(d, e) + h * h * .005; } return melt(d, egg(q, y, z, [.079, 1.655, -.010], [.009, .030, .018]), .010);
}, [-.10, 1.42, -.12], [.10, 1.785, .13], .0042));
const HATS = {
  beanie: () => sculpt((x, y, z) => { const a = Math.atan2(x, z); let d = egg(x, y, z, [0, 1.690, -.012], [.090, .125, .112]); d -= .0022 * Math.sin(a * 34); const cut = 1.700 + .20 * -z * .12 - y; d = Math.max(d, cut); d = melt(d, Math.max(egg(x, y, z, [0, 1.690, -.012], [.097, .130, .119]) - .0022 * Math.sin(a * 34), cut, y - 1.742 - .02 * z), .006); return d; }, [-.12, 1.67, -.15], [.12, 1.84, .13], .0042),
  cap: () => sculpt((x, y, z) => { let d = Math.max(egg(x, y, z, [0, 1.695, -.012], [.088, .108, .106]), 1.705 - y); const v = Math.hypot(x / 1.02, z - .045) - .088, b = Math.max(v, Math.abs(y - 1.712 + .22 * (z - .06) + 2.2 * x * x) - .0035, .03 - z); return Math.min(d, b); }, [-.12, 1.66, -.14], [.12, 1.82, .16], .0042),
  hair: () => sculpt((x, y, z) => { const n = fbm3(x * 60, y * 18, z * 40); let d = egg(x, y, z, [0, 1.685, -.018], [.086, .108, .104]) - .006 * n; return Math.max(d, -(egg(x, y, z, [0, 1.640, .085], [.074, .072, .075]))); }, [-.11, 1.56, -.14], [.11, 1.82, .11], .0042),
};

// ---- hands. Local: the wrist at 0, fingers +y, the palm looks to +z, the thumb of the right hand is at +x
const FINGERS = [[.031, .090, .072], [.011, .095, .080], [-.010, .092, .074], [-.030, .083, .058]];
/** Where the thing lies that a hand of this shape holds. shape: 'rest', 'flat', 'pinch' or the thickness of a rod in metres */
export const holds = shape => shape === 'flat' ? V(0, .080, .013) : shape === 'pinch' ? V(.020, .112, .044) : shape === 'rest' ? V(0, .075, .030) : V(0, .074, .012 + shape);
const handShape = shape => once('hand' + shape, () => {
  const lines = [], rod = typeof shape === 'number', c = rod ? holds(shape) : null, R = rod ? shape + .0092 : 0, round = (x, f) => [x, c.y + R * Math.sin(f), c.z - R * Math.cos(f)];
  FINGERS.forEach(([x, y, l], n) => { const p = [[x, y, .001]], cut = [.45, .30, .25].map(k => k * l); if (rod) { let f = Math.max(.15, Math.atan2(y - c.y, c.z)) + .10; p.push(...cut.map(k => round(x, f += k / R))); } else { const b = shape === 'flat' ? [4, 8, 8] : shape === 'pinch' ? (n ? [30 + n * 6, 48, 40] : [28, 52, 40]) : [18 + n * 4, 28, 24]; let a = 0, q = p[0]; cut.forEach((k, i) => { a += b[i] * RAD; q = [q[0] + (shape === 'flat' ? x * .10 : 0), q[1] + k * Math.cos(a), q[2] + k * Math.sin(a)]; p.push(q); }); } p.forEach((a, i) => i && lines.push([p[i - 1], a, .0098 - i * .0006, .0092 - i * .0007])); });
  const th = rod ? [[.030, .032, .008], round(.044, -.72), round(.034, -1.5), round(.024, -2.1)] : shape === 'flat' ? [[.026, .030, .006], [.050, .052, .008], [.064, .074, .008], [.068, .090, .008]] : shape === 'pinch' ? [[.026, .032, .008], [.044, .056, .026], [.036, .084, .040], [.024, .104, .044]] : [[.026, .030, .008], [.046, .054, .020], [.050, .076, .030], [.046, .092, .036]]; th.forEach((a, i) => i && lines.push([th[i - 1], a, .0125 - i * .0008, .0118 - i * .0011]));
  const P = lines.flatMap(l => [l[0], l[1]]), lo = [0, 1, 2].map(i => Math.min(-.02, ...P.map(p => p[i])) - .02), hi = [0, 1, 2].map(i => Math.max(.02, ...P.map(p => p[i])) + .02); lo[1] = -.055; lo[0] = Math.min(lo[0], -.055); hi[0] = Math.max(hi[0], .055);
  return sculpt((x, y, z) => { let d = 1; for (const [a, b, r, s] of lines) d = melt(d, limb(x, y, z, a, b, r, s), .006); for (const [fx, fy] of FINGERS) d = melt(d, limb(x, y, z, [fx * .55, .006, -.001], [fx, fy, .001], .0165, .0125), .012); d = melt(d, limb(x, y, z, [.010, .02, .006], [.030, .042, .010], .017, .014), .014); d = melt(d, limb(x, y, z, [0, -.045, -.002], [0, .010, -.001], .030, .026), .02); return d - .0010 * noise3(x * 160, y * 90, z * 160); }, lo, hi, .0030);
});

const cloth = (color, key, o = {}) => dressed(mat(color, .88, { sheen: .35, sheenRoughness: .6, sheenColor: new T.Color(color).lerp(new T.Color('#9fb4d8'), .45), ...o.o }), 'cloth' + key, { color: `float w=fbm(own*18.),w2=noise(own*90.),tw=sin((own.x+own.y)*760.)*sin((own.z-own.y)*760.);diffuseColor.rgb*=.66+.62*w+.10*tw+.10*w2;${o.color || ''}`, normal: `float hi=w*.0065+tw*.00025+w2*.0006;${o.normal || ''}normal=bump(-vViewPosition,normal,hi,1.);` });
const ZIP = 'float mid=1.-smoothstep(.0016,.0034,abs(own.x-.004)),fr=step(0.,own.z)*step(own.y,1.50);float seam=max(1.-smoothstep(.001,.003,abs(abs(own.x)-.115)),0.)*fr*step(own.y,1.12)*step(.98,own.y);float yoke=(1.-smoothstep(.001,.003,abs(own.y-1.36+.1*abs(own.x))))*step(abs(own.x),.2);diffuseColor.rgb=mix(diffuseColor.rgb,vec3(.42,.43,.46)*(.4+.6*step(.5,fract(own.y*240.))),mid*fr);diffuseColor.rgb*=1.-.55*max(seam,yoke);';

export function makePerson(parent, spec) {
  const root = new T.Group(), size = spec.size ?? 1, r = random(11 + spec.name.length * 7 + spec.name.charCodeAt(0)), ph = r() * 9, coat = spec.coat || '#23272f', legs = spec.trousers || '#2b2d33', hat = spec.hat ?? 'beanie'; parent.add(root); root.scale.setScalar(size); root.name = spec.name;
  const bones = JOINT.map(p => { const b = new T.Bone(); b.position.set(...p); root.add(b); return b; }), back = JOINT.map(p => new T.Matrix4().makeTranslation(-p[0], -p[1], -p[2])), skeleton = new T.Skeleton(bones, back);
  const skin = (g, m) => { const o = new T.SkinnedMesh(g, m); o.castShadow = o.receiveShadow = true; o.frustumCulled = false; root.add(o); o.bind(skeleton, new T.Matrix4()); return o; };
  const band = spec.band ? `float bd=step(abs(own.y-1.17),.025)+step(abs(own.y-1.04),.025)*step(abs(own.x),.25);diffuseColor.rgb=mix(diffuseColor.rgb,vec3(.75,.78,.80),clamp(bd,0.,1.)*.9);` : '';
  skin(jacket(!!spec.long), cloth(coat, 'jacket' + !!spec.band, { color: ZIP + band, normal: 'hi+=mid*fr*.0016-max(seam,yoke)*.0012;' })); skin(trousers(), cloth(legs, 'trousers', { color: 'diffuseColor.rgb*=1.-.45*(1.-smoothstep(.001,.0028,abs(own.z+.01)))*step(.1,abs(own.x));' }));
  skin(shoes(), dressed(mat(spec.shoes || '#1d1a19', .42, { clearcoat: .3, clearcoatRoughness: .4 }), 'shoe', { color: 'float w=fbm(own*30.);diffuseColor.rgb*=.6+.9*w;diffuseColor.rgb=mix(vec3(.030,.028,.028),diffuseColor.rgb,smoothstep(.020,.024,own.y));', normal: 'normal=bump(-vViewPosition,normal,w*.003,1.);' }));
  const head = new T.Group(); root.add(head); const inner = new T.Group(); inner.position.set(0, -1.50, .01); head.add(inner);
  put(inner, headShape(), dressed(mat(spec.skin || '#a88f80', .58, { sheen: .3, sheenRoughness: .5, sheenColor: new T.Color('#e0b8a4') }), 'headskin', { color: 'float w=fbm(own*34.),w2=noise(own*260.);diffuseColor.rgb*=.80+.28*w+.10*w2;', normal: 'normal=bump(-vViewPosition,normal,w*.0014+w2*.00025,1.);' }));
  if (HATS[hat]) put(inner, once('hat' + hat, HATS[hat]), hat === 'hair' ? dressed(mat(spec.hair || '#2a1d15', .55), 'hair', { color: 'float w=noise(own*vec3(420.,60.,420.));diffuseColor.rgb*=.5+.9*w;', normal: 'normal=bump(-vViewPosition,normal,w*.0016,1.);' }) : cloth(spec.hatColor || '#15181d', 'knit', { color: 'float kn=sin(own.y*900.)*.5+.5;diffuseColor.rgb*=.75+.4*kn;', normal: 'hi+=kn*.0006;' }));
  const glove = spec.gloves === false ? dressed(mat(spec.skin || '#a88f80', .55), 'barehand', { color: 'float w=fbm(own*60.);diffuseColor.rgb*=.8+.35*w;', normal: 'normal=bump(-vViewPosition,normal,w*.0012,1.);' }) : spec.gloves === 'thin' ? dressed(mat(spec.gloveColor || '#4a80c4', .52, { sheen: .3, sheenRoughness: .5 }), 'thinglove', { color: 'float w=fbm(own*vec3(70.,40.,70.));diffuseColor.rgb*=.86+.26*w;', normal: 'normal=bump(-vViewPosition,normal,w*.0009,1.);' })
    : dressed(mat(spec.gloveColor || '#2a2622', .5, { clearcoat: .25, clearcoatRoughness: .5 }), 'glove', { color: 'float w=fbm(own*70.),w2=noise(own*420.);diffuseColor.rgb*=.6+.7*w+.2*w2;', normal: 'normal=bump(-vViewPosition,normal,w*.0022+w2*.0004,1.);' });
  const hands = {}; for (const k of ['R', 'L']) { const g = new T.Group(); root.add(g); hands[k] = { g, shown: null, shapes: {} }; }
  const shapeOf = (k, shape) => { const h = hands[k]; if (h.shown === shape) return; if (h.shown !== null) h.shapes[h.shown].visible = false; if (!h.shapes[shape]) h.shapes[shape] = put(h.g, k === 'R' ? handShape(shape) : once('left' + shape, () => flip(handShape(shape))), glove); h.shapes[shape].visible = true; h.shown = shape; };

  const path = spec.path, faces = Array.isArray(spec.turn) ? spec.turn : [[0, spec.turn ?? 0]];
  const where = t => { let D = 0; if (t <= path[0][0]) return { p: path[0][1], v: 0, D, dir: null }; for (let k = 1; k < path.length; k++) { const [t0, a] = path[k - 1], [t1, b, jump] = path[k], l = jump ? 0 : Math.hypot(b[0] - a[0], b[1] - a[1]); if (t < t1) { if (jump || l < .02) return { p: a, v: 0, D, dir: null }; const T0 = t1 - t0, u = (t - t0) / T0, g = Math.min(.25, .25 / T0), s = u < g ? u * u / (2 * g) : u > 1 - g ? 1 - g - (1 - u) ** 2 / (2 * g) : u - g / 2, q = s / (1 - g); return { p: a.map((x, n) => lerp(x, b[n] ?? x, q)), v: l / T0 * Math.min(1, u / g, (1 - u) / g), D: D + l * q, dir: Math.atan2(b[0] - a[0], b[1] - a[1]) }; } D += l; } return { p: path.at(-1)[1], v: 0, D, dir: null }; };
  const turnAt = t => { let y = faces[0][1]; for (const [at, d, long = .5] of faces) y = lerp(y, d, ease((t - at) / long)); return y * RAD; };
  const num = (k, t, d = 0) => spec[k] === undefined ? d : along(spec[k], t);
  const basis = (dir, hint) => { const y = dir.clone().normalize(), z = hint.clone().addScaledVector(y, -hint.dot(y)).normalize(), x = V().crossVectors(y, z); return new T.Matrix4().makeBasis(x, y, z); }, Q = new T.Quaternion(), M = new T.Matrix4();
  const aim = (n, at, dir, hint, d0, h0) => { bones[n].position.copy(at); bones[n].quaternion.setFromRotationMatrix(basis(dir, hint).multiply(basis(d0, h0).transpose())); };
  const two = (A, C, a, b, pole) => { const d = C.clone().sub(A), l = clamp(d.length(), .05, (a + b) * .999), u = d.normalize(), k = (a * a - b * b + l * l) / (2 * l), h = Math.sqrt(Math.max(0, a * a - k * k)), p = pole.clone().addScaledVector(u, -pole.dot(u)).normalize(); return { mid: A.clone().addScaledVector(u, k).addScaledVector(p, h), end: A.clone().addScaledVector(u, l) }; };
  const v = a => V(...a), last = {};
  const o = { root, spec, hands, where, gap: { R: 0, L: 0 }, grips: { R: new T.Matrix4(), L: new T.Matrix4() },
    /** find(name, t) -> { p, n, f } in the place, for "thing.handle" */
    pose(t, find) {
      const at = where(t), k = clamp(at.v / .6), run = clamp((at.v - 1.6) / 1.4); let yaw = turnAt(t); if (at.dir !== null) { let d = at.dir - yaw; d = Math.atan2(Math.sin(d), Math.cos(d)); yaw += d * Math.min(1, at.v / .4) * (spec.backwards ? 0 : 1); }
      const crouch = num('crouch', t), kneel = num('kneel', t), lean = num('lean', t) * RAD + .05 * k + .16 * run, twist = num('twist', t) * RAD, bend = num('bend', t) * RAD, load = num('load', t), breath = Math.sin(t * 1.7 + ph);
      root.position.set(at.p[0], (at.p[2] ?? 0), at.p[1]); root.rotation.set(0, yaw, 0); root.updateMatrixWorld(true); M.copy(root.matrixWorld).invert();
      const S = lerp(1.25, 1.9, run), a = (at.D / S * Math.PI * 2) % (Math.PI * 2), foot = q => { q = ((q % 6.28318) + 6.28318) % 6.28318; return q < Math.PI ? [Math.sin(q) * lerp(.075, .16, run) * k, lerp(-1, 1, ease(q / Math.PI)) * S / 4 * k, q / Math.PI] : [0, lerp(1, -1, (q - Math.PI) / Math.PI) * S / 4 * k, -1]; }, fR = foot(a), fL = foot(a + Math.PI), bob = Math.abs(Math.cos(a)) * .030 * k;
      const hip = V(.012 * Math.sin(a) * k + .006 * Math.sin(t * .6 + ph), -.012 - .42 * crouch - .43 * kneel - bob - .05 * run, -.14 * Math.sin(lean) * (1 - k) - .12 * crouch), hipQ = new T.Quaternion().setFromEuler(new T.Euler(lean * .30 + crouch * .25, twist * .3 + .10 * Math.sin(a) * k, .02 * Math.sin(a) * k)), chestQ = new T.Quaternion().setFromEuler(new T.Euler(lean + crouch * .35 + .008 * breath, twist - .12 * Math.sin(a) * k, bend - .02 * Math.sin(a) * k + load * .06, 'YXZ'));
      const P = v(JOINT[0]).add(hip), from = (p, q, o0) => v(p).sub(v(o0)).applyQuaternion(q), waist = P.clone().add(from(JOINT[1], hipQ, JOINT[0])); bones[0].position.copy(P); bones[0].quaternion.copy(hipQ); bones[1].position.copy(waist); bones[1].quaternion.copy(chestQ);
      const chest = p => waist.clone().add(from(p, chestQ, JOINT[1])), neck = chest(JOINT[2]); let hq = chestQ.clone().slerp(new T.Quaternion(), .55); const look = aimAt(t, find);
      if (look) { const d = look.applyMatrix4(M).sub(neck).add(V(0, -.16, 0)), y = clamp(Math.atan2(d.x, d.z), -1.35, 1.35), p = clamp(-Math.atan2(d.y, Math.hypot(d.x, d.z)), -.85, .8); hq = new T.Quaternion().setFromEuler(new T.Euler(p * .85, y, 0, 'YXZ')); } last.look = last.look || hq.clone(); bones[2].position.copy(neck); bones[2].quaternion.copy(hq); head.position.copy(neck); head.quaternion.copy(hq);
      // legs
      [[7, R0, fR, -1], [9, L0, fL, 1]].forEach(([n, J, f, s]) => { const A = P.clone().add(from(J.H, hipQ, JOINT[0])), st = spec.stance ?? .02, down = s < 0 ? kneel : 0, front = s > 0 ? kneel : 0, F = V(s * (.105 + st + .05 * crouch), .085 + f[0] + .02 * down, -.015 + f[1] + .10 * crouch * s + .30 * front - .42 * down), g = two(A, F, THIGH, SHIN, V(s * (.12 + .5 * crouch), .02, 1)), d1 = g.mid.clone().sub(A), d2 = g.end.clone().sub(g.mid), fw = V(0, 0, 1); aim(n, A, d1, fw, v(J.K).sub(v(J.H)), fw); aim(n + 1, g.mid, d2, fw.clone().addScaledVector(V(0, 1, 0), .3), v(J.A).sub(v(J.K)), fw.clone().addScaledVector(V(0, 1, 0), .3)); const b = bones[n === 7 ? 11 : 12], tip = f[2] >= 0 ? lerp(.75, -.28, f[2]) * k : 0; b.position.copy(g.end); b.quaternion.setFromEuler(new T.Euler(tip + 1.15 * down + .25 * crouch * (s < 0), s * .13, 0)); });
      // arms and hands
      [['R', 3, R0, -1], ['L', 5, L0, 1]].forEach(([h, n, J, s]) => {
        const sw = Math.sin(a) * s * k, up0 = chest(J.S), hang = up0.clone().add(V(s * (.075 + .02 * run), -.505 + .09 * run + .012 * breath, .045 + .17 * sw + .16 * run)), rows = spec.hands?.[h] || [], frame = (name) => { const q = find(name, t); if (!q) return null; const p = q.p.clone().applyMatrix4(M), N = q.n.clone().transformDirection(M), f = q.f.clone().transformDirection(M); return { p, N, f }; };
        let i = -1; while (i + 1 < rows.length && t >= rows[i + 1][0] - (rows[i + 1][3] ?? .45)) i++; const cur = rows[i], old = rows[i - 1], u = cur ? ease((t - cur[0] + (cur[3] ?? .45)) / (cur[3] ?? .45)) : 1;
        const place = (row, shape) => { const q = row && row[1] && frame(row[1]); if (!q) { const f = hang.clone().sub(up0).setX(0).normalize().add(V(0, -.6, .1)).normalize(); return { w: hang, m: basis(f, V(-s, 0, .35)), shape: 'rest' }; } const m = basis(q.f, q.N), c = holds(shape); if (h === 'L') c.x *= -1; return { w: q.p.clone().sub(c.applyMatrix4(m)), m, shape }; };
        const B = place(cur, cur?.[2] ?? 'rest'), A = u < 1 ? place(old, old?.[2] ?? 'rest') : B, w = A.w.clone().lerp(B.w, u); if (u < 1) w.add(V(0, .04, .05).multiplyScalar(Math.sin(u * Math.PI))); Q.setFromRotationMatrix(A.m).slerp(new T.Quaternion().setFromRotationMatrix(B.m), u); shapeOf(h, u > .55 ? B.shape : A.shape);
        const rise = clamp((w.y - up0.y + .1) / .5), S0 = up0.clone().add(V(-s * .03 * rise, .045 * rise, .02 * rise)), far = w.distanceTo(S0); if (far > UP + FORE) S0.addScaledVector(w.clone().sub(S0).normalize(), Math.min(.06, far - UP - FORE)); const g = two(S0, w, UP, FORE, v(spec.elbow?.[h] || [s * .55, -.7, -.5])); o.gap[h] = cur?.[1] && u > .98 ? g.end.distanceTo(w) : 0;
        const bh = V(0, 0, -1), d0 = v(J.E).sub(v(J.S)), d1 = g.mid.clone().sub(S0), d2 = g.end.clone().sub(g.mid), hb = d2.clone().negate().addScaledVector(d1, .4).normalize(); aim(n, S0, d1, hb.lengthSq() > .01 ? pole(d1, s) : bh, d0, bh); aim(n + 1, g.mid, d2, pole(d2, s), d0, bh);
        const H = hands[h].g; H.position.copy(g.end); H.quaternion.copy(Q); H.updateMatrix(); const c = holds(hands[h].shown); if (h === 'L') c.x *= -1; o.grips[h].copy(root.matrixWorld).multiply(H.matrix).multiply(new T.Matrix4().makeTranslation(c.x, c.y, c.z));
      });
      root.updateMatrixWorld(true); skeleton.update();
    } };
  const pole = (d, s) => { const u = d.clone().normalize(), z = V(s * .25, -.15, -1); return Math.abs(z.dot(u)) > .97 * z.length() ? V(0, 1, 0) : z; };
  const aimAt = (t, find) => { const rows = spec.look; if (!rows) return null; let i = 0; while (i < rows.length - 1 && t >= rows[i + 1][0]) i++; const g = q => Array.isArray(q) ? V(...q) : find(q, t)?.p?.clone(), b = g(rows[i][1]); if (!i || !b) return b; const a = g(rows[i - 1][1]), u = ease((t - rows[i][0]) / .5); return a && u < 1 ? a.lerp(b, u) : b; };
  return o;
}
