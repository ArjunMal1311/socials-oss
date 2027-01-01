// The things of the museum case: a gilded frame with a painting that can be rolled down out of it, and a bench.
import * as T from 'three';
import { V, clamp } from 'kit/lens.js';
import { put, soft, used, dressed, mat } from 'kit/stuff.js';
import { wood } from 'kit/rooms.js';

/** A carved frame around a hole of wide x high, its back at z 0. cut from one strip that runs around the four sides, so the corners meet at 45 degrees */
function strip(W, H, broad) {
  const cut = [[0, .004], [.02, .026], [.10, .030], [.16, .022], [.24, .030], [.42, .060], [.60, .082], [.74, .080], [.82, .062], [.88, .066], [.95, .058], [1, .030], [1, 0]], shape = new T.CatmullRomCurve3(cut.map(([d, h]) => V(d, h, 0)), false, 'centripetal').getPoints(54), P = [], I = [], m = shape.length;
  for (const [ax, ay, half, far] of [[1, 0, W / 2, H / 2], [0, 1, H / 2, W / 2], [-1, 0, W / 2, H / 2], [0, -1, H / 2, W / 2]]) {
    const first = P.length / 3, n = Math.round(half * 2 / .0035);
    for (let i = 0; i <= n; i++) for (const q of shape) {
      const d = q.x * broad, s = (i / n * 2 - 1) * (half + d), k = Math.abs(s) / (half + d), leaf = Math.exp(-(((q.x - .58) / .17) ** 2)), bead = Math.exp(-(((q.x - .16) / .035) ** 2)), end = clamp((k - .80) / .2);
      const carve = leaf * (.011 * Math.abs(Math.sin(s * 34 + 5 * (q.x - .58) * Math.sign(s))) - .004 + .016 * end * Math.abs(Math.sin(s * 21 + q.x * 9))) + bead * .006 * Math.abs(Math.sin(s * 150)), out = far + d;
      P.push(ax * s - ay * -out, ay * s - ax * out, q.y + carve);
    }
    for (let i = 0; i < n; i++) for (let j = 0; j < m - 1; j++) { const a = first + i * m + j, b = a + m; I.push(a, a + 1, b, b, a + 1, b + 1); }
  }
  const g = new T.BufferGeometry(); g.setAttribute('position', new T.Float32BufferAttribute(P, 3)); g.setIndex(I); g.computeVertexNormals(); return g;
}

/** A framed painting. wide, high: of the canvas; look: 0 a sea, 1 a room. set: { out: 0 to 1, how far it is rolled down }, "empty": true for a frame without one */
function frame(o) {
  const W = o.wide ?? 1.1, H = o.high ?? 1.35, g = new T.Group(), gold = used('#b98a3c', { rough: .34, grain: .7, size: 3, o: { metalness: .88, side: T.DoubleSide } });
  put(g, strip(W, H, o.broad ?? .16), gold);
  put(g, new T.PlaneGeometry(W + .02, H + .02), dressed(mat('#5a4630', .97, { sheen: .6, sheenColor: new T.Color('#8a7350') }), 'cloth wall', { color: 'float th=sin(own.x*2600.)*.5+sin(own.y*2600.)*.5,w=fbm(own*3.);diffuseColor.rgb*=(.62+.5*w)*(1.+.14*th);', normal: 'normal=bump(-vViewPosition,normal,(noise(own*vec3(700.,60.,1.))+noise(own*vec3(60.,700.,1.)))*.0004+w*.002,1.);' }), 0, 0, .006);
  if (o.empty) return { group: g, spots: {} };
  const p = new T.PlaneGeometry(W, H, 40, 160), a = p.attributes.position, flat = a.clone();
  p.setAttribute('paint', new T.Float32BufferAttribute(Array.from({ length: flat.count }, (_, i) => [flat.getX(i) / W + .5, flat.getY(i) / H + .5]).flat(), 2));
  const paint = dressed(mat('#ffffff', .42, { side: T.DoubleSide, clearcoat: .35, clearcoatRoughness: .3 }), 'painting' + (o.look ?? 0), { vertex: 'attribute vec2 paint;varying vec2 pt;', begin: 'pt=paint;', head: 'varying vec2 pt;', color: `vec3 q=vec3(pt*vec2(3.,3.6),${(o.look ?? 0) + .5});float n1=fbm(q*1.3),n2=fbm(q*3.+n1*2.),br=noise(vec3(pt.x*60.+n2*9.,pt.y*190.,2.));vec3 c;${(o.look ?? 0) ? 'float win=exp(-pow((pt.x-.16)/.10,2.)-pow((pt.y-.66)/.18,2.)),fl=1.-smoothstep(.26,.30,pt.y+.05*pt.x);c=mix(vec3(.10,.075,.05),vec3(.36,.29,.20),win*1.2+n1*.35);c+=vec3(.75,.62,.38)*win*.8;c=mix(c,vec3(.24,.16,.10)*(.6+.8*step(.5,fract(pt.x*7.+pt.y*5.))),fl*.8);float man=smoothstep(.10,.06,length((pt-vec2(.60,.40))*vec2(1.,.45)));c=mix(c,vec3(.30,.07,.05),man);float hd=smoothstep(.040,.030,length(pt-vec2(.60,.63)));c=mix(c,vec3(.55,.38,.24),hd);' : 'float hz=.40+.05*sin(pt.x*5.),sky=smoothstep(hz-.02,hz+.02,pt.y),sun=exp(-pow((pt.x-.30)/.22,2.)-pow((pt.y-.78)/.16,2.));c=mix(vec3(.05,.09,.09)+vec3(.20,.24,.20)*pow(n2,2.)*1.6,mix(vec3(.13,.12,.10),vec3(.40,.34,.22),n1),sky);c+=vec3(.85,.66,.34)*sun*sky*(.4+n2);float foam=smoothstep(.60,.72,n2+.25*(hz-pt.y))*(1.-sky);c=mix(c,vec3(.70,.66,.52),foam*.8);float hull=smoothstep(.02,.0,abs(pt.y-.40-.9*pow(pt.x-.62,2.))-.030)*step(abs(pt.x-.62),.17),sail=step(abs(pt.x-.62+.35*(pt.y-.45)),.012)*step(.42,pt.y)*step(pt.y,.80)+smoothstep(.0,.02,.13-abs(pt.x-.55)-(pt.y-.50)*.32)*step(.50,pt.y)*step(pt.y,.72);c=mix(c,vec3(.09,.05,.03),hull);c=mix(c,vec3(.52,.44,.30)*(.6+.6*n1),clamp(sail,0.,1.)*.9);'}c*=.78+.44*br;diffuseColor.rgb=gl_FrontFacing?c:vec3(.42,.35,.25)*(.7+.5*n1);`, normal: 'normal=bump(-vViewPosition,normal,br*.0009+n2*.0006,1.);' });
  const m = put(g, p, paint, 0, 0, .014), spots = { left: { p: V(-W * .32, H / 2, .05), n: V(0, .35, 1), f: V(.1, 1, -.2) }, right: { p: V(W * .32, H / 2, .05), n: V(0, .35, 1), f: V(-.1, 1, -.2) } };
  return { group: g, spots, pose(t, v) {
    const k = clamp(v.out ?? 0), line = H / 2 - k * (H + .02), R = .034 + .022 * k;
    for (let i = 0; i < a.count; i++) { const y = flat.getY(i), over = y - line; if (over <= 0) a.setXYZ(i, flat.getX(i), y, 0); else { const q = over / R, r = R - .0011 * q; a.setXYZ(i, flat.getX(i) * (1 - .012 * k), line + r * Math.sin(q), R - r * Math.cos(q) + .0002 * Math.sin(flat.getX(i) * 9)); } }
    a.needsUpdate = true; p.computeVertexNormals(); m.visible = k < .995; spots.left.p.set(-W * .30, line + R * .7, R * 2 + .02); spots.right.p.set(W * .30, line + R * .7, R * 2 + .02);
  } };
}

/** The rolled canvas under an arm */
function roll(o) { const g = new T.Group(), L = o.long ?? 1.1, P = [], I = [], n = 220; for (let i = 0; i <= n; i++) { const a = i / n * 6.283 * 4.6, r = .028 + .0045 * a / 6.283; for (const z of [-L / 2, L / 2]) P.push(r * Math.cos(a), r * Math.sin(a), z + .006 * Math.sin(a * .7)); if (i) I.push(2 * i - 2, 2 * i - 1, 2 * i, 2 * i, 2 * i - 1, 2 * i + 1); } const q = new T.BufferGeometry(); q.setAttribute('position', new T.Float32BufferAttribute(P, 3)); q.setIndex(I); q.computeVertexNormals(); put(g, q, used('#9a855f', { rough: .9, grain: .7, size: 3, o: { side: T.DoubleSide } })); return { group: g, spots: { middle: { p: V(0, .05, 0), n: V(0, 1, 0), f: V(1, 0, 0) } }, thick: .048 }; }

function bench(o) { const g = new T.Group(), w = o.wide ?? 1.5; put(g, soft(w, .10, .46, .03), used('#6b2f2a', { rough: .55, grain: .5, size: 2, o: { clearcoat: .25 } }), 0, .43, 0); put(g, soft(w - .06, .05, .42, .01), wood(), 0, .36, 0); for (const x of [-1, 1]) for (const z of [-1, 1]) put(g, soft(.055, .34, .055, .008), wood(), x * (w / 2 - .09), .17, z * .16); return { group: g, spots: {} }; }

export const MODELS = { frame, roll, bench };
