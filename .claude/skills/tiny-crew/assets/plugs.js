// What goes into the seats: a jelly drop, a roasted bean, a pill or a spiky ball. All of one kind are drawn at once, so hundreds may lie in a pile.
import * as T from 'three';
import { V, clamp, lerp, ease, random } from './lens.js';
import { dressed } from './stuff.js';

const R0 = .335;   // half the width of a plug. It points down: the tip goes into the seat, the body stays outside
function shape(kind) {
  const neck = [[.001, -.34], [.07, -.335], [.115, -.29], [.10, -.24], [.082, -.19]], pts = { jelly: [...neck, [.12, -.12], [.26, -.03], [R0, .12], [.30, .29], [.17, .405], [.001, .44]], bean: [...neck, [.13, -.12], [.25, -.05], [.31, .08], [.295, .22], [.18, .315], [.001, .345]], pill: [...neck, [.17, -.13], [.24, -.05], [.245, .10], [.245, .28], [.17, .42], [.001, .47]], spiky: [...neck, [.12, -.12], [.22, -.03], [.27, .12], [.235, .27], [.13, .36], [.001, .39]] }[kind];
  const c = new T.CatmullRomCurve3(pts.map(p => V(p[0], p[1], 0)), false, 'centripetal').getPoints(44).map(p => new T.Vector2(Math.max(p.x, 1e-4), p.y)), g = new T.LatheGeometry(c, 40), a = g.attributes.position, deep = [];
  for (let i = 0; i < a.count; i++) { let x = a.getX(i), y = a.getY(i), z = a.getZ(i), d = 0; const body = clamp((y + .12) / .1);
    if (kind === 'bean') { x *= 1 + .20 * body; z *= 1 - .10 * body; const w = .045 * Math.sin(z * 9), k = Math.exp(-(((x - w) / .030) ** 2)) * clamp((y - .10) / .12); y -= .085 * k; d = k; const s = Math.exp(-(((x - w) / .085) ** 2)) * (1 - k) * clamp((y - .15) / .1); y += .012 * s; }
    if (kind === 'spiky' && body > .5) { const t = Math.atan2(x, z), q = Math.max(0, Math.sin(t * 7) * Math.sin(y * 28 + (Math.floor(t * 7 / Math.PI) % 2) * 3)) ** 3; x *= 1 + .5 * q; z *= 1 + .5 * q; d = q; }
    if (kind === 'jelly') { const t = Math.atan2(x, z), k = 1 + .035 * body * Math.sin(t * 5 + y * 7); x *= k; z *= k; }
    if (kind === 'pill') d = Math.exp(-(((y - .17) / .010) ** 2)); a.setXYZ(i, x, y, z); deep.push(d); }
  g.setAttribute('deep', new T.Float32BufferAttribute(deep, 1)); g.computeVertexNormals();
  const n = g.attributes.normal, m = 41; for (let j = 0; j < c.length; j++) { const p = j, q = 40 * c.length + j; if (q < n.count) { const x = n.getX(p) + n.getX(q), y = n.getY(p) + n.getY(q), z = n.getZ(p) + n.getZ(q), l = Math.hypot(x, y, z) || 1; for (const k of [p, q]) n.setXYZ(k, x / l, y / l, z / l); } } void m; return g;
}
const DRESS = {
  jelly: { o: { roughness: .22, clearcoat: 1, clearcoatRoughness: .05, envMapIntensity: 1.0 }, color: 'float b1=fbm(own*7.+sd*9.),bub=smoothstep(.30,.22,cell(own*8.5+sd*5.).x);diffuseColor.rgb=tone*(.10+.24*b1);', normal: 'normal=bump(-vViewPosition,normal,b1*.018,1.);',
    glow: 'float nv=clamp(dot(normal,normalize(vViewPosition)),0.,1.);float thick=pow(nv,1.4),sink=smoothstep(-.1,.42,own.y);totalEmissiveRadiance+=life*(mix(tone*1.15+vec3(.02,.16,.20),tone*vec3(.35,.42,.62),thick)*(.30+.55*b1)*(.55+.6*sink)+vec3(.30,.72,1.)*(bub*.34*thick+pow(1.-nv,3.)*.55));' },
  bean: { o: { roughness: .42, clearcoat: .9, clearcoatRoughness: .22, envMapIntensity: .8 }, color: 'float b1=fbm(own*8.+sd*9.),b2=noise(own*62.),b3=noise(vec3(own.x*46.,own.y*12.,own.z*9.)+sd*7.);diffuseColor.rgb=tone*(.55+.8*b1)*(.82+.34*b2)*(.86+.28*b3);diffuseColor.rgb=mix(diffuseColor.rgb,vec3(.50,.32,.17)*(.6+.6*b2),dp*.72);', rough: 'roughnessFactor=clamp(.34+.34*b1,.05,1.);', normal: 'normal=bump(-vViewPosition,normal,b1*.030+b2*.0030+b3*.006,1.);', glow: 'float nv=clamp(dot(normal,normalize(vViewPosition)),0.,1.);totalEmissiveRadiance+=tone*vec3(1.2,.6,.3)*pow(1.-nv,3.)*.35;' },
  pill: { o: { roughness: .28, clearcoat: 1, clearcoatRoughness: .08 }, color: 'float b1=fbm(own*9.),b2=noise(own*70.);diffuseColor.rgb=mix(tone,vec3(.93,.90,.84),step(.17,own.y))*(.86+.16*b1+.08*b2)*(1.-.5*dp);', normal: 'normal=bump(-vViewPosition,normal,b1*.006,1.);' },
  spiky: { o: { roughness: .5, clearcoat: .7, clearcoatRoughness: .2 }, color: 'float b1=fbm(own*9.+sd*9.),b2=noise(own*60.);diffuseColor.rgb=mix(tone*.55,tone*1.35,dp)*(.6+.7*b1)*(.85+.3*b2);', normal: 'normal=bump(-vViewPosition,normal,b1*.03,1.);', glow: 'float nv=clamp(dot(normal,normalize(vViewPosition)),0.,1.);totalEmissiveRadiance+=tone*(pow(1.-nv,2.5)*.6+.12*life);' },
};

/** All plugs of one kind. set(i, position, quaternion, scale xz, scale y, life) */
export function plugKind(scene, spec, count) {
  const kind = spec.shape || 'jelly', g = shape(kind), d = DRESS[kind], m = new T.MeshPhysicalMaterial({ color: '#ffffff', ...d.o }), life = new T.InstancedBufferAttribute(new Float32Array(count * 2), 2); g.setAttribute('life2', life);
  dressed(m, 'plug' + kind, { uniforms: { tone: { value: new T.Color(spec.color || '#2f7dff') } }, vertex: 'attribute float deep;attribute vec2 life2;varying float dp,life,sd;', begin: 'dp=deep;life=life2.x;sd=life2.y;', head: 'uniform vec3 tone;varying float dp,life,sd;', color: d.color, rough: d.rough, normal: d.normal, glow: d.glow });
  const mesh = new T.InstancedMesh(g, m, count), M = new T.Matrix4(), off = new T.Matrix4().makeScale(0, 0, 0), r = random(spec.seed ?? 3); mesh.castShadow = mesh.receiveShadow = true; mesh.frustumCulled = false; scene.add(mesh); for (let i = 0; i < count; i++) { mesh.setMatrixAt(i, off); life.setY(i, r()); }
  return { mesh, color: new T.Color(spec.color || '#2f7dff'), set(i, p, q, w = 1, h = 1, on = 1) { if (w <= 0) mesh.setMatrixAt(i, off); else mesh.setMatrixAt(i, M.compose(p, q, V(w, h, w))); life.setX(i, on); }, done() { mesh.instanceMatrix.needsUpdate = life.needsUpdate = true; } };
}

/** A pile that grows one by one, worked out before the first picture. list: [{at, from:[x,y,z]}], leave: when a plug is taken off the pile, rush: {at, long, to:[x,z], pull} a wave towards a place. */
export function heap(list, { floor, wall, avoid = () => [], never = [], seconds, rush, size = .8, seed = 7 }) {
  const n = list.length, r = random(seed), DT = 1 / 90, rad = R0 * size * .96, KEEP = 3, B = list.map(b => ({ ...b, p: V(...b.from), v: V((r() - .5) * .4, -1.2, (r() - .5) * .4), q: new T.Quaternion().setFromEuler(new T.Euler(r() * 6, r() * 6, r() * 6)), track: [] })), T0 = Math.min(0, ...list.map(b => b.at)) - .02, steps = Math.ceil((seconds - T0) / DT), d = V(), ax = V(), dq = new T.Quaternion(); let keep = [];
  for (let s = 0; s <= steps; s++) {
    const t = T0 + s * DT, live = B.filter(b => t >= b.at && !(t >= (b.leave ?? 1e9))), grid = new Map(), key = (x, y, z) => x * 73856093 ^ y * 19349663 ^ z * 83492791, C = rad * 2;
    const away = s % 3 ? null : avoid(t); if (away) keep = away;
    const go = rush && t > rush.at && t < rush.at + rush.long ? Math.sin((t - rush.at) / rush.long * Math.PI) ** .6 : 0;
    for (const b of live) { b.v.y -= 6.2 * DT; if (go) { d.set(rush.to[0] - b.p.x, 0, rush.to[1] - b.p.z); const l = d.length(); if (l > .3) b.v.addScaledVector(d, rush.pull * go * DT / l); b.v.y += rush.pull * .42 * go * DT * (l < 2.6 ? 1 : .3); } b.v.multiplyScalar(1 - .5 * DT); b.o = b.p.clone(); b.p.addScaledVector(b.v, DT); b.hit = 0; const k = key(Math.floor(b.p.x / C), Math.floor(b.p.y / C), Math.floor(b.p.z / C)); (grid.get(k) || grid.set(k, []).get(k)).push(b); b.g = [Math.floor(b.p.x / C), Math.floor(b.p.y / C), Math.floor(b.p.z / C)]; }
    for (let it = 0; it < 3; it++) for (const b of live) {
      for (let x = -1; x < 2; x++) for (let y = -1; y < 2; y++) for (let z = -1; z < 2; z++) { const c = grid.get(key(b.g[0] + x, b.g[1] + y, b.g[2] + z)); if (c) for (const o of c) if (o !== b) { d.subVectors(b.p, o.p); const l = d.length(); if (l < C && l > 1e-6) { d.multiplyScalar((C - l) / l * .5); b.p.add(d); o.p.sub(d); b.hit = o.hit = 1; } } }
      if (!go) for (const [x, y, z, r1] of keep) { const l = Math.hypot(b.p.x - x, b.p.z - z), m = r1 + rad; if (l < m && l > 1e-5 && b.p.y < y + 1.3) { b.p.x += (b.p.x - x) / l * (m - l); b.p.z += (b.p.z - z) / l * (m - l); } }
      for (const [x, z, r1] of never) { const l = Math.hypot(b.p.x - x, b.p.z - z), m = r1 + rad; if (l < m && l > 1e-5) { const k = Math.min(m - l, .02) / l; b.p.x += (b.p.x - x) * k; b.p.z += (b.p.z - z) * k; } }
      const f = floor(b.p.x, b.p.z) + rad * .92; if (b.p.y < f) { b.p.y = f; b.hit = 2; } const w = wall(b.p.x, b.p.y) + rad; if (b.p.z < w) { b.p.z = w; b.hit = 1; }
    }
    for (const b of live) { b.v.subVectors(b.p, b.o).divideScalar(DT); if (b.v.length() > 5) b.v.setLength(5); if (b.hit) { const k = go ? .995 : b.hit === 2 ? .86 : .93; b.v.x *= k; b.v.z *= k; if (!go && b.v.lengthSq() < .004) b.v.multiplyScalar(.5); } d.set(b.p.x - b.o.x, 0, b.p.z - b.o.z); const l = d.length(); if (l > 1e-5) { ax.set(d.z, 0, -d.x).normalize(); b.q.premultiply(dq.setFromAxisAngle(ax, l / rad * .8)); } if (s % KEEP === 0) b.track.push([b.p.x, b.p.y, b.p.z, b.q.x, b.q.y, b.q.z, b.q.w]); }
  }
  const at = (b, t) => { if (t < b.at || !b.track.length) return null; const s0 = T0 + Math.ceil(Math.ceil((b.at - T0) / DT) / KEEP) * KEEP * DT, u = clamp((t - s0) / (DT * KEEP), 0, b.track.length - 1), i = Math.floor(u), k = u - i, A = b.track[i], Z = b.track[Math.min(i + 1, b.track.length - 1)]; return { p: V(lerp(A[0], Z[0], k), lerp(A[1], Z[1], k), lerp(A[2], Z[2], k)), q: new T.Quaternion(A[3], A[4], A[5], A[6]).slerp(new T.Quaternion(Z[3], Z[4], Z[5], Z[6]), k) }; };
  void n; return { bodies: B, at, size };
}

/** The way of one plug from anywhere into a seat: an arc, a short stop in front of it, and in. Returns { p, q, w, h, in } at u seconds after it left. */
export function intoSeat(from, turn, seat, u, long, k = 1) {
  const n = seat.n, near = seat.p.clone().addScaledVector(n, .78 * k), sit = seat.p.clone().addScaledVector(n, .13 * k), a = clamp(u / (long * .74)), e = ease(a), mid = from.clone().add(near).multiplyScalar(.5).addScaledVector(n, .55).add(V(0, .35, 0)), p = from.clone().multiplyScalar((1 - e) ** 2).addScaledVector(mid, 2 * e * (1 - e)).addScaledVector(near, e * e), q = turn.clone().slerp(seat.turn, ease(clamp(a * 1.25)));
  const s = clamp((u - long * .80) / (long * .20)), inn = s ** 2.2; if (s > 0) p.lerpVectors(near, sit, inn); const after = u - long, wob = after > 0 ? Math.exp(-after * 9) * Math.cos(after * 34) : 0; if (after > 0) p.addScaledVector(n, -.05 * wob * k);
  return { p, q, w: 1 + .16 * wob - (s > 0 && s < 1 ? .08 : 0), h: 1 - .20 * wob + (s > 0 && s < 1 ? .12 : 0), in: after > 0, wob };
}
