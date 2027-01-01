// What things are made of: noise, wet tissue, wool, rubber, fur. Nothing here is a picture file, and nothing has one flat colour.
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
export function cell3(x, y, z) { const i = Math.floor(x), j = Math.floor(y), k = Math.floor(z); let a = 9, b = 9; for (let p = -1; p < 2; p++) for (let q = -1; q < 2; q++) for (let r = -1; r < 2; r++) { const u = i + p, v = j + q, w = k + r, d = (u + hash(u, v, w) - x) ** 2 + (v + hash(v, w, u + 71) - y) ** 2 + (w + hash(w, u, v + 13) - z) ** 2; if (d < a) { b = a; a = d; } else if (d < b) b = d; } return [Math.sqrt(a), Math.sqrt(b)]; }

export const put = (parent, geometry, material, x = 0, y = 0, z = 0) => { const m = new T.Mesh(geometry, material); m.castShadow = m.receiveShadow = true; m.position.set(x, y, z); parent.add(m); return m; };
export const mat = (color, roughness = .6, o = {}) => new T.MeshPhysicalMaterial({ color, roughness, ...o });
export const rod = (a, b, h, n = 20) => new T.CylinderGeometry(a, b, h, n), ball = (r, n = 28) => new T.SphereGeometry(r, n, n * .7 | 0);
/** A closed or open shape turned on a lathe. pts: [[radius, height], ...] */
export const turned = (pts, n = 40, soft = 60) => new T.LatheGeometry(soft ? new T.SplineCurve(pts.map(p => new T.Vector2(...p))).getPoints(soft).map(p => (p.x = Math.max(p.x, 1e-4), p)) : pts.map(p => new T.Vector2(...p)), n);
/** A box with softened edges. */
export function soft(w, h, d, e = .012) { const s = new T.Shape(), x = w / 2 - e, y = h / 2 - e; s.absarc(x, y, e, 0, Math.PI / 2); s.absarc(-x, y, e, Math.PI / 2, Math.PI); s.absarc(-x, -y, e, Math.PI, 1.5 * Math.PI); s.absarc(x, -y, e, 1.5 * Math.PI, 2 * Math.PI); const g = new T.ExtrudeGeometry(s, { depth: Math.max(d - 2 * e, .001), bevelSize: e * .7, bevelThickness: e, bevelSegments: 2, curveSegments: 3 }); g.translate(0, 0, -d / 2 + e); return g; }

/** Adds code to a standard material. The noise sits on the thing itself, so it moves with it. */
export function dressed(m, key, { coat = .75, vertex = '', begin = '', head = '', color = '', rough = '', normal = '', glow = '', end = '', uniforms = {} }) {
  m.onBeforeCompile = s => {
    Object.assign(s.uniforms, uniforms);
    s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 own;' + vertex).replace('#include <begin_vertex>', '#include <begin_vertex>\nown=position;' + begin);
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

/** A room of soft lamps for the reflections in everything wet. */
export function mirrorRoom(R, warm = '#ffb070', cool = '#4a8cff') {
  const s = new T.Scene(), add = (w, h, c, k, at) => { const m = new T.Mesh(new T.PlaneGeometry(w, h), new T.MeshBasicMaterial({ color: new T.Color(c).multiplyScalar(k), side: T.DoubleSide })); m.position.set(...at); m.lookAt(0, 0, 0); s.add(m); };
  const dome = new T.Mesh(new T.SphereGeometry(20, 24, 16), new T.ShaderMaterial({ side: T.BackSide, vertexShader: 'varying vec3 p;void main(){p=position;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}', fragmentShader: 'varying vec3 p;void main(){float h=p.y/20.;gl_FragColor=vec4(mix(vec3(.10,.045,.07),vec3(.035,.06,.15),smoothstep(-.5,.7,h)),1.);}' })); s.add(dome);
  add(5, 3, warm, 9, [-8, 7, 7]); add(3, 7, cool, 5, [11, 3, 2]); add(8, 1.2, '#ffe2c4', 7, [2, 11, 3]); add(2, 2, warm, 6, [5, -1, 11]); add(1.4, 5, cool, 4, [-11, 1, -4]); add(1, 1, '#ffffff', 16, [-3, 6, 10]);
  const g = new T.PMREMGenerator(R), t = g.fromScene(s, .02).texture; g.dispose(); return t;
}

/** Thousands of hairs that grow where grow(random) says: { p, n, long } or nothing. Lit like the body below them, dark at the root. */
export function hairs(n, grow, { colors, wide = .006, droop = .55, wild = .35, seed = 5, bend = '', uniforms = {}, key = '', lie = null }) {
  const r = random(seed), g = new T.BufferGeometry(); g.setAttribute('position', new T.Float32BufferAttribute([-1, 0, 0, 1, 0, 0, -.72, .5, 0, .72, .5, 0, 0, 1, 0], 3)); g.setIndex([0, 1, 2, 2, 1, 3, 2, 3, 4]);
  const P = [], D = [], N = [], C = [], c = new T.Color(), pick = colors.map(x => new T.Color(x)); let left = n * 4;
  while (P.length < n * 3 && left--) { const at = grow(r); if (!at) continue; const d = at.n.clone().add(V(r() - .5, r() - .5, r() - .5).multiplyScalar(2 * wild)); if (lie) d.addScaledVector(lie, droop); d.normalize().multiplyScalar(at.long * (.65 + .7 * r())); P.push(at.p.x, at.p.y, at.p.z); D.push(d.x, d.y, d.z); N.push(at.n.x, at.n.y, at.n.z); c.copy(pick[r() * pick.length | 0]).multiplyScalar(.78 + .44 * r()); C.push(c.r, c.g, c.b); }
  const q = new T.InstancedBufferGeometry(); q.index = g.index; q.attributes.position = g.attributes.position; q.instanceCount = P.length / 3; for (const [k, a] of [['hp', P], ['hd', D], ['hn', N], ['hc', C]]) q.setAttribute(k, new T.InstancedBufferAttribute(new Float32Array(a), 3));
  q.setAttribute('normal', new T.Float32BufferAttribute(Array(15).fill(0).map((_, i) => i % 3 === 1 ? 1 : 0), 3));
  const u = { lean: { value: V() }, ...uniforms }, vert = 'attribute vec3 hp,hd,hn,hc;uniform vec3 lean;varying float up;varying vec3 tone;' + (bend || '');
  const move = `up=position.y;tone=hc;vec3 hb=hp,hv=hd,hm=hn;${bend ? 'curl(hb,hv,hm);' : ''}vec3 hs=normalize(cross(hv,vec3(.31,.2,.93)));vec3 tip=hv+(lean+vec3(0.,-.35*length(hv),0.))*position.y;`;
  const m = new T.MeshStandardMaterial({ roughness: .62, side: T.DoubleSide, envMapIntensity: .55 });
  m.onBeforeCompile = s => { Object.assign(s.uniforms, u); s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\n' + vert).replace('#include <beginnormal_vertex>', move + `vec3 objectNormal=normalize(hm+.35*normalize(hv));`).replace('#include <begin_vertex>', `vec3 transformed=hb+tip*position.y+hs*position.x*${wide.toFixed(5)};`);
    s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nvarying float up;varying vec3 tone;').replace('#include <color_fragment>', 'diffuseColor.rgb=tone*mix(.34,1.12,up);').replace('float faceDirection = gl_FrontFacing ? 1.0 : - 1.0;', 'float faceDirection=1.;').replace('#include <normal_fragment_begin>', 'vec3 normal=normalize(vNormal);vec3 nonPerturbedNormal=normal;')
      .replace('#include <emissivemap_fragment>', '#include <emissivemap_fragment>\nfloat edge=pow(1.-abs(dot(normal,normalize(vViewPosition))),3.);totalEmissiveRadiance+=tone*edge*up*.10;'); };
  m.customProgramCacheKey = () => 'hair' + key + wide; const dark = new T.MeshDepthMaterial({ side: T.DoubleSide }); dark.onBeforeCompile = s => { Object.assign(s.uniforms, u); s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\n' + vert).replace('#include <begin_vertex>', move + `vec3 transformed=hb+tip*position.y+hs*position.x*${wide.toFixed(5)};`); }; dark.customProgramCacheKey = () => 'hair-shadow' + key + wide;
  const mesh = new T.Mesh(q, m); mesh.customDepthMaterial = dark; mesh.castShadow = mesh.receiveShadow = true; mesh.frustumCulled = false; mesh.lean = u.lean.value; return mesh;
}
