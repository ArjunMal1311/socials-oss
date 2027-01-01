// What things are made of, and the tools to shape them: noise, skins, fur, sculpted bodies, hulls and wings. Nothing here is a picture file.
import * as T from 'three';
import { V, random } from './lens.js';

export const NOISE = `
float h31(vec3 p){p=fract(p*.1031);p+=dot(p,p.zyx+31.32);return fract((p.x+p.y)*p.z);}
vec3 h33(vec3 p){p=fract(p*vec3(.1031,.1030,.0973));p+=dot(p,p.yxz+33.33);return fract((p.xxy+p.yxx)*p.zyx);}
float noise(vec3 p){vec3 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(mix(h31(i),h31(i+vec3(1,0,0)),f.x),mix(h31(i+vec3(0,1,0)),h31(i+vec3(1,1,0)),f.x),f.y),mix(mix(h31(i+vec3(0,0,1)),h31(i+vec3(1,0,1)),f.x),mix(h31(i+vec3(0,1,1)),h31(i+vec3(1,1,1)),f.x),f.y),f.z);}
float fbm(vec3 p){float a=.5,s=0.;for(int i=0;i<4;i++){s+=a*noise(p);p=p.yzx*2.03+7.1;a*=.5;}return s/.9375;}
vec2 cell(vec3 p){vec3 i=floor(p),f=fract(p);float a=9.,b=9.;for(int x=-1;x<2;x++)for(int y=-1;y<2;y++)for(int z=-1;z<2;z++){vec3 g=vec3(x,y,z),r=g+h33(i+g)-f;float d=dot(r,r);if(d<a){b=a;a=d;}else if(d<b)b=d;}return sqrt(vec2(a,b));}
vec3 bump(vec3 at,vec3 n,float hi,float k){vec3 x=dFdx(at),y=dFdy(at),r1=cross(y,n),r2=cross(n,x);float d=dot(x,r1);vec3 g=sign(d)*(dFdx(hi)*r1+dFdy(hi)*r2);return normalize(abs(d)*n-k*g);}`;

// the same kind of noise for shapes
const hash = (x, y, z) => { let h = Math.imul(x, 374761393) ^ Math.imul(y, 668265263) ^ Math.imul(z, 1440662683); h = Math.imul(h ^ (h >>> 13), 1274126177); return ((h ^ (h >>> 16)) >>> 0) / 4294967296; };
export function noise3(x, y, z) { const i = Math.floor(x), j = Math.floor(y), k = Math.floor(z), s = q => q * q * (3 - 2 * q), a = s(x - i), b = s(y - j), c = s(z - k), m = (p, q, w) => p + (q - p) * w, e = (n, o) => m(hash(i, n, o), hash(i + 1, n, o), a); return m(m(e(j, k), e(j + 1, k), b), m(e(j, k + 1), e(j + 1, k + 1), b), c); }
export const fbm3 = (x, y, z) => .53 * noise3(x, y, z) + .27 * noise3(x * 2.03 + 7, y * 2.03, z * 2.03) + .13 * noise3(x * 4.1, y * 4.1 + 3, z * 4.1) + .07 * noise3(x * 8.3, y * 8.3, z * 8.3 + 9);

export const put = (parent, geometry, material, x = 0, y = 0, z = 0) => { const m = new T.Mesh(geometry, material); m.castShadow = m.receiveShadow = true; if (material.userData.shade) m.customDepthMaterial = material.userData.shade; m.position.set(x, y, z); parent.add(m); return m; };
export const mat = (color, roughness = .6, o = {}) => new T.MeshPhysicalMaterial({ color, roughness, ...o });
export const rod = (a, b, h, n = 20) => new T.CylinderGeometry(a, b, h, n), ball = (r, n = 28) => new T.SphereGeometry(r, n, n * .7 | 0);
/** A closed or open shape turned on a lathe. pts: [[radius, height], ...] */
export const turned = (pts, n = 40, soft = 60) => new T.LatheGeometry(soft ? new T.SplineCurve(pts.map(p => new T.Vector2(...p))).getPoints(soft).map(p => (p.x = Math.max(p.x, 1e-4), p)) : pts.map(p => new T.Vector2(...p)), n);
/** A box with softened edges. */
export function soft(w, h, d, e = .012) { const s = new T.Shape(), x = w / 2 - e, y = h / 2 - e; s.absarc(x, y, e, 0, Math.PI / 2); s.absarc(-x, y, e, Math.PI / 2, Math.PI); s.absarc(-x, -y, e, Math.PI, 1.5 * Math.PI); s.absarc(x, -y, e, 1.5 * Math.PI, 2 * Math.PI); const g = new T.ExtrudeGeometry(s, { depth: Math.max(d - 2 * e, .001), bevelSize: e * .7, bevelThickness: e, bevelSegments: 2, curveSegments: 3 }); g.translate(0, 0, -d / 2 + e); return g; }

/** Adds code to a standard material. The noise sits on the thing itself, so it moves with it. */
export function dressed(m, key, { coat = .75, vertex = '', begin = '', head = '', color = '', rough = '', normal = '', glow = '', end = '', uniforms = {}, flex = null }) {
  for (const v of vertex.match(/varying [^;]+;/g) || []) if (!head.includes(v)) head = v + head;
  if (flex) { uniforms = { ...uniforms, beat: flex.beat }; vertex += FLEX(flex); begin += 'vec3 fn=objectNormal;flex(transformed,fn);'; m.userData.shade = shade(m, key, flex); }
  m.onBeforeCompile = s => {
    Object.assign(s.uniforms, uniforms);
    s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 own;' + vertex).replace('#include <beginnormal_vertex>', '#include <beginnormal_vertex>\n' + (flex ? '{vec3 fp=position;flex(fp,objectNormal);}' : '')).replace('#include <begin_vertex>', '#include <begin_vertex>\nown=position;' + begin);
    s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nvarying vec3 own;' + NOISE + head).replace('#include <color_fragment>', '#include <color_fragment>\n' + color)
      .replace('#include <roughnessmap_fragment>', '#include <roughnessmap_fragment>\n' + rough).replace('#include <normal_fragment_maps>', '#include <normal_fragment_maps>\n' + normal)
      .replace('#include <clearcoat_normal_fragment_maps>', '#include <clearcoat_normal_fragment_maps>\n' + (normal ? '#ifdef USE_CLEARCOAT\nclearcoatNormal=normalize(mix(clearcoatNormal,normal,' + coat.toFixed(2) + '));\n#endif\n' : ''))
      .replace('#include <emissivemap_fragment>', '#include <emissivemap_fragment>\n' + glow).replace('#include <dithering_fragment>', '#include <dithering_fragment>\n' + end);
  };
  m.customProgramCacheKey = () => key; return m;
}
/** Rubber, leather, painted wood or metal that has been used: lighter and darker, scuffed, never clean. size: how big the marks are */
export function used(color, { rough = .5, grain = .5, size = 1, stripe = 0, lift = .002, o = {} } = {}) {
  return dressed(mat(color, rough, o), `used${grain}${size}${stripe}${lift}${JSON.stringify(Object.keys(o))}`, {
    color: `float w1=fbm(own*${(9 * size).toFixed(2)}),w2=noise(own*${(70 * size).toFixed(2)}),w3=noise(own*vec3(${(4 * size).toFixed(2)},${(60 * size).toFixed(2)},${(60 * size).toFixed(2)})),sc=smoothstep(.70,.86,noise(own*${(24 * size).toFixed(2)}+3.)*.6+w1*.55);
      diffuseColor.rgb*=1.+${grain.toFixed(3)}*((w1-.5)*1.1+(w2-.5)*.35+(w3-.5)*${stripe.toFixed(3)});diffuseColor.rgb=mix(diffuseColor.rgb,diffuseColor.rgb*.45+.10,sc*${(grain * .55).toFixed(3)});`,
    rough: `roughnessFactor=clamp(roughnessFactor+(w1-.5)*.45+sc*.25,.05,1.);`, normal: `normal=bump(-vViewPosition,normal,(w1*1.4+w2*.35+w3*${stripe.toFixed(3)})*${(lift / size).toFixed(5)},1.);` });
}

/** Thousands of hairs that grow where grow(random) says: { p, n, long } or nothing. Lit like the body below them, dark at the root. */
export function hairs(n, grow, { colors = ['#fff'], wide = .006, droop = .55, wild = .35, seed = 5, flex = null, key = '', lie = null, rough = .62, root = .34 }) {
  const r = random(seed), g = new T.BufferGeometry(); g.setAttribute('position', new T.Float32BufferAttribute([-1, 0, 0, 1, 0, 0, -.72, .5, 0, .72, .5, 0, 0, 1, 0], 3)); g.setIndex([0, 1, 2, 2, 1, 3, 2, 3, 4]);
  const P = [], D = [], N = [], C = [], c = new T.Color(), pick = colors.map(x => new T.Color(x)); let left = n * 4;
  while (P.length < n * 3 && left--) { const at = grow(r); if (!at) continue; const d = at.n.clone().add(V(r() - .5, r() - .5, r() - .5).multiplyScalar(2 * wild)); if (lie) d.addScaledVector(lie, droop); d.normalize().multiplyScalar(at.long * (.65 + .7 * r())); P.push(at.p.x, at.p.y, at.p.z); D.push(d.x, d.y, d.z); N.push(at.n.x, at.n.y, at.n.z); c.copy(at.tone || pick[r() * pick.length | 0]).multiplyScalar(.78 + .44 * r()); C.push(c.r, c.g, c.b); }
  const q = new T.InstancedBufferGeometry(); q.index = g.index; q.attributes.position = g.attributes.position; q.instanceCount = P.length / 3; for (const [k, a] of [['hp', P], ['hd', D], ['hn', N], ['hc', C]]) q.setAttribute(k, new T.InstancedBufferAttribute(new Float32Array(a), 3));
  q.setAttribute('normal', new T.Float32BufferAttribute(Array(15).fill(0).map((_, i) => i % 3 === 1 ? 1 : 0), 3));
  const u = { lean: { value: V() }, ...(flex ? { beat: flex.beat } : {}) }, vert = 'attribute vec3 hp,hd,hn,hc;uniform vec3 lean;varying float up;varying vec3 tone;' + (flex ? FLEX(flex) + 'void curl(inout vec3 a,inout vec3 b,inout vec3 c){vec3 p=a+b,m=c;flex(p,m);flex(a,c);b=p-a;}' : '');
  const move = `up=position.y;tone=hc;vec3 hb=hp,hv=hd,hm=hn;${flex ? 'curl(hb,hv,hm);' : ''}vec3 hs=normalize(cross(hv,vec3(.31,.2,.93)));vec3 tip=hv+(lean+vec3(0.,-.35*length(hv),0.))*position.y;`;
  const m = new T.MeshStandardMaterial({ roughness: rough, side: T.DoubleSide, envMapIntensity: .55 });
  m.onBeforeCompile = s => { Object.assign(s.uniforms, u); s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\n' + vert).replace('#include <beginnormal_vertex>', move + `vec3 objectNormal=normalize(hm+.35*normalize(hv));`).replace('#include <begin_vertex>', `vec3 transformed=hb+tip*position.y+hs*position.x*${wide.toFixed(5)};`);
    s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nvarying float up;varying vec3 tone;').replace('#include <color_fragment>', 'diffuseColor.rgb=tone*mix(' + root.toFixed(2) + ',1.12,up);').replace('float faceDirection = gl_FrontFacing ? 1.0 : - 1.0;', 'float faceDirection=1.;').replace('#include <normal_fragment_begin>', 'vec3 normal=normalize(vNormal);vec3 nonPerturbedNormal=normal;')
      .replace('#include <emissivemap_fragment>', '#include <emissivemap_fragment>\nfloat edge=pow(1.-abs(dot(normal,normalize(vViewPosition))),3.);totalEmissiveRadiance+=tone*edge*up*.10;'); };
  m.customProgramCacheKey = () => 'hair' + key + wide + root; const dark = new T.MeshDepthMaterial({ side: T.DoubleSide }); dark.onBeforeCompile = s => { Object.assign(s.uniforms, u); s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\n' + vert).replace('#include <begin_vertex>', move + `vec3 transformed=hb+tip*position.y+hs*position.x*${wide.toFixed(5)};`); }; dark.customProgramCacheKey = () => 'hair-shadow' + key + wide;
  const mesh = new T.Mesh(q, m); mesh.customDepthMaterial = dark; mesh.castShadow = mesh.receiveShadow = true; mesh.frustumCulled = false; mesh.lean = u.lean.value; mesh.userData.size = false; return mesh;
}

// ---- wings that beat: everything past x0 bends up and down as one smooth arc, skin and feathers and shadow alike. beat: { value: Vector2(at the shoulder, on the way to the tip) }
const FLEX = ({ x0, long }) => `uniform vec2 beat;void flex(inout vec3 p,inout vec3 n){float s=abs(p.x)-${x0.toFixed(5)};if(s>0.){float g=sign(p.x),a=beat.x*smoothstep(0.,${(long * .16).toFixed(5)},s),q=a+beat.y*s/${long.toFixed(5)},m=a+.5*beat.y*s/${long.toFixed(5)},y=p.y;p.x=g*(${x0.toFixed(5)}+s*cos(m)-y*sin(q));p.y=s*sin(m)+y*cos(q);n.x*=g;n.xy=vec2(n.x*cos(q)-n.y*sin(q),n.x*sin(q)+n.y*cos(q));n.x*=g;}}`;
function shade(m, key, flex) { const d = new T.MeshDepthMaterial({ side: m.side }); d.onBeforeCompile = s => { s.uniforms.beat = flex.beat; s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\n' + FLEX(flex)).replace('#include <begin_vertex>', '#include <begin_vertex>\n{vec3 fn=vec3(0.,1.,0.);flex(transformed,fn);}'); }; d.customProgramCacheKey = () => key + '-shade'; return d; }

// ---- sculpting: distances to simple bodies, melted together
export const melt = (a, b, k) => { const h = Math.max(k - Math.abs(a - b), 0) / k; return Math.min(a, b) - h * h * k * .25; };
export const egg = (x, y, z, c, r) => { const a = (x - c[0]) / r[0], b = (y - c[1]) / r[1], d = (z - c[2]) / r[2], p = Math.hypot(a, b, d), q = Math.hypot(a / r[0], b / r[1], d / r[2]); return q < 1e-9 ? -Math.min(...r) : p * (p - 1) / q; };
export const limb = (x, y, z, a, b, ra, rb) => { const u = b[0] - a[0], v = b[1] - a[1], w = b[2] - a[2], k = Math.min(1, Math.max(0, ((x - a[0]) * u + (y - a[1]) * v + (z - a[2]) * w) / (u * u + v * v + w * w))); return Math.hypot(x - a[0] - k * u, y - a[1] - k * v, z - a[2] - k * w) - ra - (rb - ra) * k; };
/** The surface where f(x, y, z) is 0, for everything that grew. f: the distance in metres, below 0 inside; lo and hi: the corners of a box around it; step: how fine. */
export function sculpt(f, lo, hi, step) {
  const [X, Y, Z] = hi.map((h, i) => Math.ceil((h - lo[i]) / step) + 2), v = new Float32Array(X * Y * Z), at = (i, j, k) => i + X * (j + Y * k), px = i => lo[0] + i * step, py = j => lo[1] + j * step, pz = k => lo[2] + k * step, B = 8;
  for (let c = 0; c < Z; c += B) for (let b = 0; b < Y; b += B) for (let a = 0; a < X; a += B) {
    const d = f(px(a + 3.5), py(b + 3.5), pz(c + 3.5)), far = Math.abs(d) > step * 9;
    for (let k = c; k < Math.min(c + B, Z); k++) for (let j = b; j < Math.min(b + B, Y); j++) for (let i = a; i < Math.min(a + B, X); i++) v[at(i, j, k)] = far ? d : f(px(i), py(j), pz(k));
  }
  const id = new Int32Array(X * Y * Z).fill(-1), P = [], I = [], C = [[0, 0, 0], [1, 0, 0], [0, 1, 0], [1, 1, 0], [0, 0, 1], [1, 0, 1], [0, 1, 1], [1, 1, 1]], E = [[0, 1], [2, 3], [4, 5], [6, 7], [0, 2], [1, 3], [4, 6], [5, 7], [0, 4], [1, 5], [2, 6], [3, 7]], q = new Float32Array(8);
  for (let k = 0; k < Z - 1; k++) for (let j = 0; j < Y - 1; j++) for (let i = 0; i < X - 1; i++) {
    let m = 0; for (let c = 0; c < 8; c++) { q[c] = v[at(i + C[c][0], j + C[c][1], k + C[c][2])]; if (q[c] < 0) m |= 1 << c; } if (!m || m === 255) continue;
    let x = 0, y = 0, z = 0, n = 0; for (const [a, b] of E) if ((q[a] < 0) !== (q[b] < 0)) { const t = q[a] / (q[a] - q[b]); x += C[a][0] + t * (C[b][0] - C[a][0]); y += C[a][1] + t * (C[b][1] - C[a][1]); z += C[a][2] + t * (C[b][2] - C[a][2]); n++; }
    id[at(i, j, k)] = P.length / 3; P.push(px(i + x / n), py(j + y / n), pz(k + z / n));
    const here = q[0] < 0, quad = (a, b, c, d) => here ? I.push(a, b, c, a, c, d) : I.push(a, c, b, a, d, c), o = id[at(i, j, k)];
    if (j && k && here !== (q[1] < 0)) quad(o, id[at(i, j - 1, k)], id[at(i, j - 1, k - 1)], id[at(i, j, k - 1)]);
    if (i && k && here !== (q[2] < 0)) quad(o, id[at(i, j, k - 1)], id[at(i - 1, j, k - 1)], id[at(i - 1, j, k)]);
    if (i && j && here !== (q[4] < 0)) quad(o, id[at(i - 1, j, k)], id[at(i - 1, j - 1, k)], id[at(i, j - 1, k)]);
  }
  const N = new Float32Array(P.length), e = step * .4;
  for (let i = 0; i < P.length; i += 3) for (let turn = 0; turn < 2; turn++) { const x = P[i], y = P[i + 1], z = P[i + 2], a = f(x + e, y, z) - f(x - e, y, z), b = f(x, y + e, z) - f(x, y - e, z), c = f(x, y, z + e) - f(x, y, z - e), l = Math.hypot(a, b, c) || 1; if (turn) { N[i] = a / l; N[i + 1] = b / l; N[i + 2] = c / l; } else { const d = Math.max(-step * .6, Math.min(step * .6, f(x, y, z) * 2 * e / l)); P[i] -= d * a / l; P[i + 1] -= d * b / l; P[i + 2] -= d * c / l; } }
  const g = new T.BufferGeometry(); g.setAttribute('position', new T.Float32BufferAttribute(P, 3)); g.setAttribute('normal', new T.BufferAttribute(N, 3)); g.setIndex(I); return g;
}
/** r => a random place on a surface: { p, n }, evenly spread. For fur. */
export function spread(g) { const p = g.attributes.position, n = g.attributes.normal, I = g.index.array, sum = [], a = V(), b = V(), c = V(); let s = 0; for (let i = 0; i < I.length; i += 3) { a.fromBufferAttribute(p, I[i]); b.fromBufferAttribute(p, I[i + 1]).sub(a); c.fromBufferAttribute(p, I[i + 2]).sub(a); s += b.cross(c).length(); sum.push(s); }
  return r => { const q = r() * s; let lo = 0, hi = sum.length - 1; while (lo < hi) { const m = lo + hi >> 1; sum[m] < q ? lo = m + 1 : hi = m; } let u = r(), w = r(); if (u + w > 1) { u = 1 - u; w = 1 - w; } const k = [1 - u - w, u, w], P = V(), N = V(); for (let j = 0; j < 3; j++) { const i = I[lo * 3 + j]; P.addScaledVector(a.fromBufferAttribute(p, i), k[j]); N.addScaledVector(a.fromBufferAttribute(n, i), k[j]); } return { p: P, n: N.normalize() }; }; }

// ---- hulls and wings
/** A skin over closed rings of points [[x, y, z], ...], all with the same number of points. */
export function loft(rings, cap = true) {
  const M = rings[0].length, P = rings.flat(2), I = []; let vol = 0;
  for (let i = 0; i < rings.length - 1; i++) for (let j = 0; j < M; j++) { const a = i * M + j, b = i * M + (j + 1) % M, c = a + M, d = b + M; I.push(a, b, d, a, d, c); }
  if (cap) for (const i of [0, rings.length - 1]) { const o = P.length / 3; P.push(...rings[i].flat()); const c = rings[i].reduce((s, p) => s.map((q, k) => q + p[k] / M), [0, 0, 0]); P.push(...c); for (let j = 0; j < M; j++) i ? I.push(o + j, o + (j + 1) % M, o + M) : I.push(o + (j + 1) % M, o + j, o + M); }
  for (let i = 0; i < I.length; i += 3) { const [a, b, c] = [I[i] * 3, I[i + 1] * 3, I[i + 2] * 3]; vol += P[a] * (P[b + 1] * P[c + 2] - P[b + 2] * P[c + 1]) - P[a + 1] * (P[b] * P[c + 2] - P[b + 2] * P[c]) + P[a + 2] * (P[b] * P[c + 1] - P[b + 1] * P[c]); }
  if (vol < 0) for (let i = 0; i < I.length; i += 3) [I[i + 1], I[i + 2]] = [I[i + 2], I[i + 1]];
  const g = new T.BufferGeometry(); g.setAttribute('position', new T.Float32BufferAttribute(P, 3)); g.setIndex(I); g.computeVertexNormals(); return g;
}
/** Numbers between rows [[s, a, b, ...], ...], along a smooth curve. */
export function between(rows, s) { let i = 0; while (i < rows.length - 2 && s >= rows[i + 1][0]) i++; const [p, a, b, q] = [rows[Math.max(0, i - 1)], rows[i], rows[i + 1], rows[Math.min(rows.length - 1, i + 2)]], u = Math.min(1, Math.max(0, (s - a[0]) / (b[0] - a[0]))), d = b[0] - a[0], h = u * u * (3 - 2 * u);
  return a.slice(1).map((x, j) => { const k = j + 1, m = (b[k] - a[k]) / d, l = p === a ? m : (a[k] - p[k]) / (a[0] - p[0]), r = q === b ? m : (q[k] - b[k]) / (q[0] - b[0]), s0 = l * m <= 0 ? 0 : 2 * l * m / (l + m), s1 = m * r <= 0 ? 0 : 2 * m * r / (m + r); return x * (1 - h) + b[k] * h + d * (u * (1 - u) * (1 - u) * s0 - u * u * (1 - u) * s1); }); }
/** A wing over stations { x, y, lead (z of the front edge), chord, thick, camber, twist, lean }, from the root out. lean: 1 stands upright like a fin. */
export function wing(stations, n = 26) {
  const g = loft(stations.map(s => { const { x, y = 0, lead, chord, thick = .11, camber = .02, twist = 0, lean = 0 } = s, up = V(-Math.sin(lean * Math.PI / 2), Math.cos(lean * Math.PI / 2), 0), ring = [];
    for (let i = 0; i < n * 2; i++) { const top = i < n, k = top ? 1 - i / n : i / n - 1, c = .5 - .5 * Math.cos(Math.PI * k), half = 5 * thick * (.2969 * Math.sqrt(c) - .126 * c - .3516 * c * c + .2843 * c ** 3 - .1015 * c ** 4) + .0012, mid = 4 * camber * c * (1 - c), h = (mid + (top ? half : -half)) * chord - Math.sin(twist) * (c - .3) * chord; ring.push([x + up.x * h, y + up.y * h, lead - c * chord]); } return ring; }));
  const M = n * 2, deep = j => .5 - .5 * Math.cos(Math.PI * (j < n ? 1 - j / n : j / n - 1)), uv = new Float32Array(g.attributes.position.count * 2); for (let i = 0; i < stations.length; i++) for (let j = 0; j < M; j++) { uv[(i * M + j) * 2] = i / (stations.length - 1); uv[(i * M + j) * 2 + 1] = deep(j); } const o = stations.length * M; for (let i = 0; i < 2; i++) for (let j = 0; j <= M; j++) { uv[(o + i * (M + 1) + j) * 2] = i; uv[(o + i * (M + 1) + j) * 2 + 1] = j < M ? deep(j) : .5; }
  g.setAttribute('uv', new T.BufferAttribute(uv, 2)); return g;
}
export const flip = g => { const q = g.clone().scale(-1, 1, 1), i = q.index.array; for (let k = 0; k < i.length; k += 3) [i[k + 1], i[k + 2]] = [i[k + 2], i[k + 1]]; return q; };
/** Several shapes as one; keeps position, normal and any other numbers they all have. */
export function merge(list) { const g = new T.BufferGeometry(), I = []; let n = 0; for (const q of list) { const c = q.attributes.position.count; if (q.index) for (const i of q.index.array) I.push(i + n); else for (let i = 0; i < c; i++) I.push(i + n); n += c; }
  for (const k of Object.keys(list[0].attributes).filter(k => list.every(q => q.attributes[k]))) { const w = list[0].attributes[k].itemSize, a = new Float32Array(n * w); let o = 0; for (const q of list) { a.set(q.attributes[k].array, o); o += q.attributes[k].array.length; } g.setAttribute(k, new T.BufferAttribute(a, w)); } g.setIndex(I); return g; }
/** A round tube along points, with a radius for each. */
export function tube(points, radius, n = 10, fine = 4) { const c = new T.CatmullRomCurve3(points.map(p => V(...p)), false, 'centripetal'), N = (points.length - 1) * fine, f = c.computeFrenetFrames(N), R = Array.isArray(radius) ? radius : points.map(() => radius); return loft(Array.from({ length: N + 1 }, (_, i) => { const p = c.getPointAt(i / N), q = c.getUtoTmapping(i / N) * (R.length - 1), k = Math.min(R.length - 2, q | 0), r = R[k] + (R[k + 1] - R[k]) * (q - k); return Array.from({ length: n }, (_, j) => { const a = j / n * 2 * Math.PI, v = p.clone().addScaledVector(f.normals[i], Math.cos(a) * r).addScaledVector(f.binormals[i], Math.sin(a) * r); return [v.x, v.y, v.z]; }); })); }

// ---- the promise: how big is it, as built? Wings flat, without fur, antennae and whatever says size = false. [wide, high, long]
export function measure(group) { group.updateMatrixWorld(true); const back = group.matrixWorld.clone().invert(), box = new T.Box3(), m = new T.Matrix4(), i = new T.Matrix4(), v = V(); group.traverse(o => { if (!o.isMesh) return; for (let q = o; q && q !== group; q = q.parent) if (q.userData.size === false) return; const p = o.geometry.attributes.position; for (let c = 0; c < (o.isInstancedMesh ? o.count : 1); c++) { m.multiplyMatrices(back, o.matrixWorld); if (o.isInstancedMesh) { o.getMatrixAt(c, i); m.multiply(i); } for (let k = 0; k < p.count; k++) box.expandByPoint(v.fromBufferAttribute(p, k).applyMatrix4(m)); } }); return { size: box.getSize(V()).toArray(), min: box.min.toArray(), max: box.max.toArray() }; }
/** Lines for the drawing code: seams, rivets, windows, all fading out before they flicker. */
export const LINES = `
float seam(float v,float every,float wide){float d=abs(fract(v/every+.5)-.5)*every,p=fwidth(v)+1e-6;return (1.-smoothstep(wide,wide+p,d))*clamp(wide*2.4/p,0.,1.);}
float box(vec2 p,vec2 h,float r){vec2 q=abs(p)-h+r;float d=length(max(q,0.))+min(max(q.x,q.y),0.)-r,w=fwidth(p.x)+fwidth(p.y)+1e-6;return 1.-smoothstep(-w*.5,w*.5,d);}`;
