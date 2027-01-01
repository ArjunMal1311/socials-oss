// Surfaces and helpers: paper, wood, leather, cloth and slate, each made by a small program that writes colour, height and roughness; ink on paper; sheets that bend.
import { T, V, NOISE, clamp, lerp, random } from './lens.js';

// p is a place on the surface in units of the scene, so nothing is stretched. look() is the colour (and what is cut away), form() is height and roughness.
const KINDS = {
  paper: `
    float fibre(vec2 p){float s=0.;for(int i=0;i<4;i++){float a=float(i)*.83+.3;mat2 m=mat2(cos(a),-sin(a),sin(a),cos(a));s+=vn((m*p+float(i)*9.)*vec2(70.,9.));}return s/4.;}
    float rim(vec2 p){vec2 q=min(p,S-p);float d=min(q.x,q.y);return d-torn*(.055*fb3(p*4.+seed)+.05*fbm(p*17.+seed)-.030);}
    float fold(vec2 p){float w=.012+.01*fb3(p*3.);float f=0.;if(folds>0.)f+=exp(-pow((p.x-S.x*.5+.02*(vn(p.yy*2.)-.5))/w,2.));if(folds>1.)f+=exp(-pow((p.y-S.y*.5+.02*(vn(p.xx*2.)-.5))/w,2.));if(folds>2.)f+=exp(-pow((p.x-S.x*.25)/w,2.))+exp(-pow((p.x-S.x*.75)/w,2.));return clamp(f,0.,1.);}
    vec4 look(vec2 p){float r=rim(p),n=fbm(p*1.1+seed),m=fbm(p*2.7+seed*2.),f=fibre(p);
      vec3 c=mix(tone,tone*vec3(.80,.66,.46),smoothstep(.42,.80,n)*age);c=mix(c,tone*vec3(.66,.47,.27),smoothstep(.55,.85,m)*.55*age);
      float tide=abs(fbm(p*.75+seed*5.)-.52);c*=1.-.22*age*smoothstep(.030,.0,tide)*smoothstep(.35,.6,m);
      vec3 k=cell(p*5.+seed);c*=1.-.45*age*smoothstep(.17,.03,k.x)*step(.80,k.z);k=cell(p*17.+seed);c*=1.-.35*age*smoothstep(.12,.02,k.x)*step(.86,k.z);
      c*=.90+.20*f;c*=.95+.10*vn(p*60.);float e=smoothstep(.55,.0,r+(n-.5)*.5);c*=mix(vec3(1.),vec3(.62,.44,.26),e*e*age*.95);c=mix(c,c*vec3(.45,.30,.18),smoothstep(.05,.0,r)*torn*.8);
      c*=1.-.16*fold(p)*smoothstep(.3,.7,fbm(p*9.));c=mix(c,c*1.25+.03,fold(p)*smoothstep(.45,.75,vn(p*22.))*.6);return vec4(c,step(0.,r));}
    vec2 form(vec2 p){return vec2(.5*fibre(p)*.10+.9*fb3(p*1.7+seed)*crumple+.10*ridge(p*1.3+seed)*crumple-.11*fold(p)*(.6+.4*vn(p*8.))+.018*vn(p*90.),.86+.1*vn(p*8.));}`,
  wood: `
    vec4 grain(vec2 p){float id=floor(p.y/plank),y=fract(p.y/plank);vec2 o=h2(vec2(id,seed))*40.;vec2 q=vec2(p.x*.22,p.y*1.6)+o;float w=fbm(q*vec2(.8,1.7));
      float knot=0.;vec2 kc=vec2((floor(p.x/3.7+o.x)+.5+(h1(vec2(floor(p.x/3.7+o.x),id))-.5)*.6-o.x)*3.7,(id+.5)*plank);vec2 kd=(p-kc)*vec2(.55,1.6);knot=exp(-dot(kd,kd)*9.)*step(.62,h1(vec2(id*3.1,floor(p.x/3.7+o.x))));
      float g=sin((q.y*9.+w*13.+knot*16.)*2.2)*.5+.5;float pores=smoothstep(.62,.9,vn(vec2(p.x*2.6,p.y*95.)+o))*(.4+.6*vn(p*3.));float streak=vn(vec2(p.x*.8,p.y*34.)+o);float gap=planks*(1.-smoothstep(.0,.018/plank,min(y,1.-y)));return vec4(g*.55+streak*.45,pores,gap,knot);}
    vec4 look(vec2 p){vec4 g=grain(p);float id=floor(p.y/plank);vec3 c=mix(tone*.42,tone*1.12,smoothstep(.1,.95,g.x));c*=.78+.44*h1(vec2(id,seed+4.));c*=1.-.55*g.y;c*=.72+.56*fbm(p*.9+seed);c*=1.-.93*g.z;c*=1.-.6*g.w;
      float s=smoothstep(.985,1.,vn(vec2(p.x*1.3+p.y*2.,p.y*70.-p.x*22.)))*.5;c+=tone*s*.8;return vec4(c,1.);}
    vec2 form(vec2 p){vec4 g=grain(p);return vec2(.10*g.x-.16*g.y-.9*g.z+.10*fbm(p*2.),mix(.62,.34,smoothstep(.35,.7,fbm(p*1.6+seed)))+.28*g.y+.3*g.z);}`,
  leather: `
    float hide(vec2 p){vec2 w=p+.05*vec2(fb3(p*5.),fb3(p*5.+9.));vec3 a=cell(w*17.),b=cell(w*39.);return smoothstep(.0,.22,a.y-a.x)*.7+smoothstep(.0,.3,b.y-b.x)*.3;}
    vec4 look(vec2 p){float h=hide(p),n=fbm(p*1.3+seed),m=fbm(p*4.+seed);vec3 c=tone*(.55+.75*n);c*=.62+.42*h;c=mix(c,tone*vec3(1.9,1.65,1.35)+.02,smoothstep(.56,.78,m)*.42*age);vec2 q=min(p,S-p);float e=min(q.x,q.y);c=mix(c,tone*2.1+.03,smoothstep(.09,.0,e+(m-.5)*.12)*.65*age);
      c=mix(c,c*.35,smoothstep(.62,.8,fbm(p*.8+seed*3.))*.7);return vec4(c,1.);}
    vec2 form(vec2 p){float cr=ridge(p*1.1+seed);return vec2(.18*hide(p)+.35*fbm(p*1.6+seed)-.3*smoothstep(.72,.95,cr),.42+.22*fbm(p*5.)+.12*(1.-hide(p)));}`,
  cloth: `
    vec4 look(vec2 p){float f=fbm(p*30.),g=vn(vec2(p.x*160.,p.y*40.))*.5+vn(vec2(p.x*40.,p.y*160.))*.5;vec3 c=tone*(.72+.5*f)*(.80+.40*g);c*=.74+.52*fbm(p*.8+seed);vec3 k=cell(p*6.+seed);c=mix(c,vec3(.6,.6,.52)*.5,smoothstep(.055,.01,k.x)*step(.80,k.z)*.7);float lint=smoothstep(.93,.99,vn(vec2(p.x*9.+p.y*31.,p.y*8.-p.x*27.)+fb3(p*3.)*6.));c+=lint*.05;return vec4(c,1.);}
    vec2 form(vec2 p){return vec2(.25*fbm(p*26.)+.10*vn(vec2(p.x*150.,p.y*50.))+.10*vn(vec2(p.x*50.,p.y*150.)),.97);}`,
  slate: `
    vec4 look(vec2 p){float n=fbm(p*.9+seed),m=fbm(p*4.+seed);vec3 c=tone*(.45+1.1*n);c*=.75+.5*m;c+=tone*.9*smoothstep(.62,.9,fbm(vec2(p.x*.5+p.y*.3,p.y*7.-p.x*4.)))*.35;float s=smoothstep(.975,1.,vn(vec2(p.x*1.1+p.y*.4,p.y*80.-p.x*35.)));c+=tone*s*1.6;return vec4(c,1.);}
    vec2 form(vec2 p){return vec2(.5*fbm(p*2.2+seed)+.12*fbm(p*14.),.62+.3*fbm(p*3.));}`,
  metal: `
    vec4 look(vec2 p){float n=fbm(p*2.+seed),m=fbm(p*7.+seed);vec3 c=tone*(.7+.5*n);c=mix(c,rust,smoothstep(.50,.72,m*.6+n*.45)*age);return vec4(c,1.);}
    vec2 form(vec2 p){float n=fbm(p*2.+seed),m=fbm(p*7.+seed),r=smoothstep(.50,.72,m*.6+n*.45)*age;return vec2(.10*vn(vec2(p.x*4.,p.y*90.))+.25*r*m,mix(.24+.22*m,.85,r));}`,
};
const DEF = { seed: 1, age: 1, torn: 0, folds: 0, crumple: .25, plank: 1, planks: 1, tone: [.8, .7, .5], rust: [.12, .06, .03] };

/** colour, bumps and roughness of a surface w x h units large */
export function surface(S, kind, w, h, o = {}) {
  const q = { ...DEF, ...o }, size = o.px || 2048, W = w >= h ? size : Math.max(256, Math.round(size * w / h)), H = w >= h ? Math.max(256, Math.round(size * h / w)) : size;
  const uni = Object.fromEntries(Object.entries(q).filter(([k]) => k in DEF).map(([k, v]) => [k, Array.isArray(v) ? V(...v) : v]));
  const head = NOISE + `uniform float seed,age,torn,folds,crumple,plank,planks;uniform vec3 tone,rust;const vec2 S=vec2(${w.toFixed(4)},${h.toFixed(4)});` + KINDS[kind];
  const make = (type, code, more = {}) => { const rt = new T.WebGLRenderTarget(W, H, { type, depthBuffer: false, generateMipmaps: true, minFilter: T.LinearMipmapLinearFilter, magFilter: T.LinearFilter, anisotropy: 8 }), m = S.paint(code, { ...uni, ...more }); S.pass(m, rt); m.dispose(); rt.texture.wrapS = rt.texture.wrapT = o.wrap || T.ClampToEdgeWrapping; return rt; };
  const map = make(T.HalfFloatType, head + 'void main(){gl_FragColor=look(u*S);}');
  const raw = make(T.HalfFloatType, head + 'void main(){vec2 f=form(u*S);gl_FragColor=vec4(f.x,f.y,0.,1.);}');
  const bumps = make(T.HalfFloatType, `uniform sampler2D a;uniform float k;void main(){vec2 e=vec2(${(1 / W).toFixed(8)},${(1 / H).toFixed(8)}),d=e*vec2(${w.toFixed(4)},${h.toFixed(4)});float x=texture2D(a,u+vec2(e.x,0.)).r-texture2D(a,u-vec2(e.x,0.)).r,y=texture2D(a,u+vec2(0.,e.y)).r-texture2D(a,u-vec2(0.,e.y)).r;gl_FragColor=vec4(normalize(vec3(-k*x/(2.*d.x),-k*y/(2.*d.y),1.))*.5+.5,1.);}`, { a: raw.texture, k: o.relief ?? .12 });
  const rough = make(T.UnsignedByteType, 'uniform sampler2D a;void main(){float r=texture2D(a,u).g;gl_FragColor=vec4(0.,r,0.,1.);}', { a: raw.texture }); raw.dispose();
  return { map: map.texture, normalMap: bumps.texture, roughnessMap: rough.texture };
}
/** the material of a surface; more = other fields of a three material */
export const clad = (S, kind, w, h, o = {}, more = {}) => new T.MeshStandardMaterial({ ...surface(S, kind, w, h, o), roughness: 1, metalness: kind === 'metal' ? .92 : 0, ...more });

/** A canvas as a picture. draw(g, w, h) gets a clean page every time it is called through .redraw(). */
export function page(w, h, draw, bg = '#fff') {
  const c = document.createElement('canvas'); c.width = w; c.height = h; const g = c.getContext('2d'), tex = new T.CanvasTexture(c); tex.colorSpace = T.SRGBColorSpace; tex.anisotropy = 8;
  const redraw = (...a) => { g.setTransform(1, 0, 0, 1, 0, 0); g.globalAlpha = 1; if (bg) { g.fillStyle = bg; g.fillRect(0, 0, w, h); } else g.clearRect(0, 0, w, h); draw(g, w, h, ...a); tex.needsUpdate = true; };
  redraw(0); return { c, g, tex, redraw };
}
/** Prints a canvas onto a material: the ink soaks into the fibres, its edge runs a little, and it is worn off in places. */
export function inked(m, tex, { worn = .3, run = .0011, print = 1 } = {}) {
  m.onBeforeCompile = s => { s.uniforms.ink = { value: tex }; s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nuniform sampler2D ink;' + NOISE)
    .replace('#include <map_fragment>', `#include <map_fragment>
      {vec2 q=vMapUv;vec2 o=vec2(vn(q*900.)-.5,vn(q*900.+40.)-.5)*${run.toFixed(5)}*2.;vec3 k=texture2D(ink,q+o).rgb;float w=smoothstep(.52,.80,fbm(q*26.))*${worn.toFixed(3)}+(vn(q*700.)-.5)*${(worn * .35).toFixed(3)};k=mix(k,vec3(1.),clamp(w,0.,1.)*step(.001,1.-dot(k,vec3(.3333))));diffuseColor.rgb*=mix(vec3(1.),k,${print.toFixed(2)});}`); };
  m.customProgramCacheKey = () => `ink${worn}|${run}|${print}`; return m;
}
/** A sheet lying flat (y up), w x h, bent by bend(x, z) -> height. */
export function sheet(w, h, bend, material, nx = 70, ny = 50) {
  const g = new T.PlaneGeometry(w, h, nx, ny).rotateX(-Math.PI / 2), m = new T.Mesh(g, material); m.castShadow = m.receiveShadow = true;
  m.bend = f => { const p = g.attributes.position, o = m.base; for (let i = 0; i < p.count; i++) { const r = f(o[i * 3], o[i * 3 + 2]); if (typeof r === 'number') p.setXYZ(i, o[i * 3], r, o[i * 3 + 2]); else p.setXYZ(i, r[0], r[1], r[2]); } p.needsUpdate = true; g.computeVertexNormals(); };
  m.base = g.attributes.position.array.slice(); if (bend) m.bend(bend); return m;
}
export const curl = (w, h, k = .10, seed = 3) => { const r = random(seed), c = [r(), r(), r(), r()].map(x => k * (.35 + x)), a = r() * 6; return (x, z) => { const u = clamp(x / w + .5), v = clamp(z / h + .5), e = 2.6; return .012 + c[0] * ((1 - u) * (1 - v)) ** e * 2 + c[1] * (u * (1 - v)) ** e * 2 + c[2] * ((1 - u) * v) ** e * 2 + c[3] * (u * v) ** e * 2 + k * .10 * (1 + Math.sin(x * 2.1 + a) * Math.cos(z * 1.7 + a)); }; };
export function put(o, x = 0, y = 0, z = 0, rx = 0, ry = 0, rz = 0) { o.position.set(x, y, z); o.rotation.set(rx, ry, rz); return o; }
export function solid(geometry, material, cast = true) { const m = new T.Mesh(geometry, material); m.castShadow = cast; m.receiveShadow = true; return m; }
export function spot(scene, color, by, angle, o = {}) { const l = new T.SpotLight(color, by, 0, angle, o.soft ?? .6, 2); l.castShadow = o.shadow !== false; l.shadow.mapSize.set(o.map || 2048, o.map || 2048); l.shadow.bias = o.bias ?? -.0006; l.shadow.normalBias = .012; l.shadow.radius = 2.4; l.shadow.camera.near = o.near || .4; l.shadow.camera.far = o.far || 40; scene.add(l, l.target); return l; }
/** A blurred window for a lamp to shine through: bars and leaves on the table. */
export function gobo(kind = 'window', seed = 5, leaves = .72) {
  const r = random(seed), p = page(512, 512, (g, w, h) => {
    g.fillStyle = '#000'; g.fillRect(0, 0, w, h); g.filter = 'blur(7px)';
    if (kind === 'window') { g.fillStyle = '#fff'; for (let i = 0; i < 3; i++) for (let j = 0; j < 3; j++) g.fillRect(74 + i * 126, 60 + j * 138, 112, 124); }
    else { g.fillStyle = '#fff'; g.fillRect(0, 0, w, h); }
    g.filter = 'blur(9px)'; g.fillStyle = `rgba(0,0,0,${leaves})`; for (let i = 0; i < 26; i++) { g.save(); g.translate(r() * w * (kind === 'window' ? .5 : 1), r() * h); g.rotate(r() * 6); g.beginPath(); g.ellipse(0, 0, 46 + r() * 34, 9 + r() * 9, 0, 0, 7); g.fill(); g.restore(); }
  }, '#000'); p.tex.colorSpace = T.NoColorSpace; return p.tex;
}
/** What shiny things mirror: a dark room with a window, a lamp and a warm wall. */
export function room(S, scene, { by = 1, warm = [1, .72, .42], cool = [.55, .7, 1] } = {}) {
  const s = new T.Scene(), box = (w, h, c, k, x, y, z) => { const m = new T.Mesh(new T.PlaneGeometry(w, h), new T.MeshBasicMaterial({ color: new T.Color(c[0] * k, c[1] * k, c[2] * k), side: T.DoubleSide })); m.position.set(x, y, z); m.lookAt(0, 0, 0); s.add(m); };
  s.add(new T.Mesh(new T.SphereGeometry(20, 24, 16), new T.MeshBasicMaterial({ color: new T.Color(.018, .015, .013), side: T.BackSide })));
  box(5, 7, cool, 5, -9, 5, 3); box(3, 3, warm, 14, 5, 8, 4); box(12, 2, warm, .8, 6, 1, -10); box(1.2, 8, cool, 3, 10, 3, 6); box(16, 1, warm, .5, 0, -3, 12);
  const g = new T.PMREMGenerator(S.R); scene.environment = g.fromScene(s, .03).texture; scene.environmentIntensity = by; g.dispose();
}
/** Dust that floats in the light. */
export function dust(n, box, { size = .012, by = 1, near = 0, color = '#ffe2b0', seed = 7, drift = [.05, .03, .02], fall = 0 } = {}) {
  const r = random(seed), at = Array.from({ length: n }, () => [r(), r(), r(), r(), r()]), m = new T.InstancedMesh(new T.IcosahedronGeometry(1, 0), new T.MeshBasicMaterial({ color: new T.Color(color).multiplyScalar(by), transparent: true, opacity: .55, depthWrite: false }), n), d = new T.Object3D(); m.frustumCulled = false;
  m.pose = (t, eye) => { at.forEach((a, i) => { const w = (k, s) => { const x = (a[k] + t * s / box[k + 3] + Math.sin(t * .7 + a[3] * 40 + k) * .012) % 1; return box[k] + (x < 0 ? x + 1 : x) * box[k + 3]; }; d.position.set(w(0, drift[0] * (a[3] - .3)), w(1, fall ? -fall * (.6 + a[4]) : drift[1] * (a[4] - .5)), w(2, drift[2] * (a[3] - .5))); d.scale.setScalar(size * (.35 + a[4] ** 3 * 1.6) * (eye ? clamp((d.position.distanceTo(eye) - near) / near) : 1)); d.updateMatrix(); m.setMatrixAt(i, d.matrix); }); m.instanceMatrix.needsUpdate = true; };
  m.pose(0); return m;
}
/** typed letters: every key hits a little differently */
export function typed(g, text, x, y, size, n = 1e9, color = '#1c1713') {
  g.font = `500 ${size}px Mono`; g.textAlign = 'left'; g.textBaseline = 'alphabetic'; const r = random(text.length * 7 + 11), w = size * .62;
  [...text].forEach((c, i) => { const a = r(), b = r(), k = r(); if (i >= n) return; g.save(); g.globalAlpha = .74 + .26 * k; g.fillStyle = color; g.translate(x + i * w, y + (a - .5) * size * .045); g.rotate((b - .5) * .03); g.fillText(c, 0, 0); g.globalAlpha *= .4; g.fillText(c, size * .02, 0); g.restore(); }); return w * text.length;
}
export function lines(g, text, x, y, width, lead, { justify = false, max = 1e9 } = {}) {
  const words = text.split(/\s+/); let row = [], n = 0; const flush = last => { if (n >= max) return; if (justify && !last && row.length > 1) { const gap = (width - row.reduce((s, w) => s + g.measureText(w).width, 0)) / (row.length - 1); let q = x; row.forEach(w => { g.fillText(w, q, y + n * lead); q += g.measureText(w).width + gap; }); } else g.fillText(row.join(' '), x, y + n * lead); n++; row = []; };
  for (const w of words) { if (row.length && g.measureText([...row, w].join(' ')).width > width) flush(false); row.push(w); } if (row.length) flush(true); return n;
}
/** the same soft noise as on the surfaces, for shapes */
const hash = (x, y) => { let h = Math.imul(x | 0, 374761393) + Math.imul(y | 0, 668265263); h = Math.imul(h ^ (h >>> 13), 1274126177); return ((h ^ (h >>> 16)) >>> 0) / 4294967296; };
export const vn = (x, y) => { const i = Math.floor(x), j = Math.floor(y), f = x - i, g = y - j, u = f * f * (3 - 2 * f), v = g * g * (3 - 2 * g); return lerp(lerp(hash(i, j), hash(i + 1, j), u), lerp(hash(i, j + 1), hash(i + 1, j + 1), u), v); };
export const fbm = (x, y, n = 5) => { let s = 0, a = .5; for (let i = 0; i < n; i++) { s += a * vn(x, y); [x, y] = [1.6 * x + 1.2 * y + 7.3, -1.2 * x + 1.6 * y + 7.3]; a *= .5; } return s; };
export const ridge = (x, y, n = 5) => { let s = 0, a = .5, w = 1; for (let i = 0; i < n; i++) { let q = 1 - Math.abs(vn(x, y) * 2 - 1); q *= q * w; w = clamp(q * 1.8); s += a * q; [x, y] = [1.6 * x + 1.2 * y + 3.1, -1.2 * x + 1.6 * y + 3.1]; a *= .5; } return s; };
/** many thin things at once: rows of [from, to, radius] */
export function rods(list, material, sides = 6) {
  const m = new T.InstancedMesh(new T.CylinderGeometry(1, 1, 1, sides), material, list.length), d = new T.Object3D(), up = V(0, 1, 0);
  list.forEach(([a, b, r], i) => { d.position.copy(a).lerp(b, .5); const v = b.clone().sub(a), l = v.length(); d.quaternion.setFromUnitVectors(up, v.divideScalar(l)); d.scale.set(r, l, r); d.updateMatrix(); m.setMatrixAt(i, d.matrix); }); m.castShadow = m.receiveShadow = true; m.frustumCulled = false; return m;
}
/** many copies of one shape: rows of {p, s, r} */
export function many(geometry, material, list) { const m = new T.InstancedMesh(geometry, material, list.length), d = new T.Object3D(); list.forEach((q, i) => { d.position.set(...q.p); d.scale.set(...(Array.isArray(q.s) ? q.s : [q.s, q.s, q.s])); d.rotation.set(...(q.r || [0, 0, 0])); d.updateMatrix(); m.setMatrixAt(i, d.matrix); }); m.castShadow = m.receiveShadow = true; m.frustumCulled = false; return m; }
/** ground with hills: f(x, z) -> height */
export function ground(w, d, nx, nz, f, material) { const g = new T.PlaneGeometry(w, d, nx, nz).rotateX(-Math.PI / 2), p = g.attributes.position; for (let i = 0; i < p.count; i++) p.setY(i, f(p.getX(i), p.getZ(i))); g.computeVertexNormals(); return solid(g, material); }
/** a sky all around: code gives vec3 sky(vec3 d) with now */
export function sky(code, uniforms = {}) {
  const m = new T.Mesh(new T.SphereGeometry(180, 48, 32), new T.ShaderMaterial({ side: T.BackSide, depthWrite: false, fog: false, uniforms: { now: { value: 0 }, ...uniforms }, vertexShader: 'varying vec3 d;void main(){d=position;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}', fragmentShader: NOISE + 'uniform float now;varying vec3 d;' + code + 'void main(){gl_FragColor=vec4(sky(normalize(d)),1.);}' })); m.renderOrder = -10; m.frustumCulled = false; return m;
}
