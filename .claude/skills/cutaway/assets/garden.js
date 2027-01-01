// Everything above the ground: sky, house, tree, hedge, fence, path. Built from shapes and drawn textures, no pictures and no model files.
import * as T from 'three';
import { V, clamp, lerp, random } from './lens.js';

export function drawn(w, h, f, srgb = true, rx = 1, ry = 1) { const c = document.createElement('canvas'); c.width = w; c.height = h; f(c.getContext('2d'), w, h); const t = new T.CanvasTexture(c); t.anisotropy = 8; if (srgb) t.colorSpace = T.SRGBColorSpace; t.wrapS = t.wrapT = T.RepeatWrapping; t.repeat.set(rx, ry); return t; }
export const mat = (color, roughness = .6, o = {}) => new T.MeshPhysicalMaterial({ color, roughness, envMapIntensity: .6, ...o });
export const put = (parent, geometry, material, x = 0, y = 0, z = 0) => { const m = new T.Mesh(geometry, material); m.castShadow = m.receiveShadow = true; m.position.set(x, y, z); parent.add(m); return m; };
export const box = (w, h, d) => new T.BoxGeometry(w, h, d), rod = (a, b, h, n = 24) => new T.CylinderGeometry(a, b, h, n);
/** A box with softened edges, so it catches the light like a made thing. */
export function soft(w, h, d, e = .012) { const s = new T.Shape(), x = w / 2 - e, y = h / 2 - e; s.absarc(x, y, e, 0, Math.PI / 2); s.absarc(-x, y, e, Math.PI / 2, Math.PI); s.absarc(-x, -y, e, Math.PI, 1.5 * Math.PI); s.absarc(x, -y, e, 1.5 * Math.PI, 2 * Math.PI); const g = new T.ExtrudeGeometry(s, { depth: Math.max(d - 2 * e, .001), bevelSize: e * .7, bevelThickness: e, bevelSegments: 2, curveSegments: 3 }); g.translate(0, 0, -d / 2 + e); return g; }
const speckle = (g, w, h, n, r, f) => { for (let i = 0; i < n; i++) { g.fillStyle = f(r()); g.fillRect(r() * w, r() * h, 1 + r() * 2.2, 1 + r() * 2.2); } };

/** Weathered paint, plaster or wood: a little lighter and darker everywhere, dirt near the ground. Nothing in a street has one flat colour. */
export function worn(color, { rough = .85, grain = .5, dirt = .5, lift = .004, stripe = 0, o = {} } = {}) {
  const m = mat(color, rough, o);
  m.onBeforeCompile = s => {
    s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 wat;').replace('#include <project_vertex>', '#include <project_vertex>\nwat=(modelMatrix*vec4(transformed,1.)).xyz;');
    s.fragmentShader = s.fragmentShader.replace('#include <common>', `#include <common>\nvarying vec3 wat;
float wh(vec3 p){p=fract(p*.1031);p+=dot(p,p.zyx+31.32);return fract((p.x+p.y)*p.z);}float wn(vec3 p){vec3 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(mix(wh(i),wh(i+vec3(1,0,0)),f.x),mix(wh(i+vec3(0,1,0)),wh(i+vec3(1,1,0)),f.x),f.y),mix(mix(wh(i+vec3(0,0,1)),wh(i+vec3(1,0,1)),f.x),mix(wh(i+vec3(0,1,1)),wh(i+vec3(1,1,1)),f.x),f.y),f.z);}`)
      .replace('#include <color_fragment>', `#include <color_fragment>\nfloat w1=wn(wat*1.4)*.6+wn(wat*4.3)*.4,w2=wn(wat*38.),w3=wn(vec3(wat.x*30.,wat.y*1.6,wat.z*30.));
        diffuseColor.rgb*=1.+${grain.toFixed(3)}*((w1-.5)*.5+(w2-.5)*.22+(w3-.5)*${stripe.toFixed(3)});diffuseColor.rgb=mix(diffuseColor.rgb,diffuseColor.rgb*vec3(.55,.48,.38),${dirt.toFixed(3)}*smoothstep(.9,.0,wat.y+.5*(w1-.5)));`)
      .replace('#include <normal_fragment_maps>', `#include <normal_fragment_maps>\nvec3 wx=dFdx(-vViewPosition),wy=dFdy(-vViewPosition);float wHi=(w2*.6+w1*2.+w3*${stripe.toFixed(3)})*${lift.toFixed(5)};vec3 r1=cross(wy,normal),r2=cross(normal,wx);float wd=dot(wx,r1);normal=normalize(abs(wd)*normal-sign(wd)*(dFdx(wHi)*r1+dFdy(wHi)*r2));`);
  };
  m.customProgramCacheKey = () => `worn${rough}${grain}${dirt}${lift}${stripe}${m.sheen > 0}${m.transmission}${!!m.map}`; return m;
}

/** Leaves as thousands of small bent blades around points. at: [[x, y, z, radius], ...] */
export function leaves(parent, at, n, size, colors, seed = 1, flat = 1) {
  const r = random(seed), g = new T.BufferGeometry(), P = [], I = []; [[0, 0, 0], [-.28, .35, .06], [.28, .35, .06], [0, .38, -.03], [-.2, .72, .02], [.2, .72, .02], [0, 1, -.10]].forEach(p => P.push(...p)); I.push(0, 3, 1, 0, 2, 3, 1, 3, 4, 3, 2, 5, 3, 6, 4, 3, 5, 6);
  g.setAttribute('position', new T.Float32BufferAttribute(P, 3)); g.setIndex(I); g.computeVertexNormals();
  const m = new T.MeshStandardMaterial({ color: '#fff', roughness: .55, side: T.DoubleSide, envMapIntensity: .7 }), q = new T.InstancedMesh(g, m, n), M = new T.Matrix4(), Q = new T.Quaternion(), c = colors.map(x => new T.Color(x)), total = at.reduce((s, a) => s + a[3] ** 2, 0);
  let i = 0; for (const [x, y, z, R] of at) for (let k = 0, m = Math.floor(n * R * R / total); k < m && i < n; k++, i++) { const v = V(r() - .5, r() - .5, r() - .5).normalize(), d = R * (.55 + .5 * r() ** .6), s = size * (.65 + .7 * r()); Q.setFromUnitVectors(V(0, 1, 0), V(v.x + r() - .5, v.y * .6 + r() - .75, v.z + r() - .5).normalize()).multiply(new T.Quaternion().setFromAxisAngle(V(0, 1, 0), r() * 6.28)); q.setMatrixAt(i, M.compose(V(x + v.x * d, y + v.y * d * flat, z + v.z * d), Q, V(s, s, s))); q.setColorAt(i, c[0].clone().lerp(c[1], clamp(.5 + .45 * v.y + .5 * (r() - .5))).multiplyScalar(.75 + .5 * r())); }
  q.count = i; q.castShadow = q.receiveShadow = true; q.frustumCulled = false; parent.add(q); return q;
}

export function sky(scene, R, { sun = [-9, 13, 13], tint = 1 } = {}) {
  const s = V(...sun).normalize(), m = new T.ShaderMaterial({ side: T.BackSide, depthWrite: false, uniforms: { s: { value: s }, t: { value: 0 } }, vertexShader: 'varying vec3 d;void main(){d=position;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}', fragmentShader: `varying vec3 d;uniform vec3 s;uniform float t;
    float h(vec2 p){vec3 q=fract(vec3(p.xyx)*.1031);q+=dot(q,q.yzx+33.33);return fract((q.x+q.y)*q.z);}float n(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(h(i),h(i+vec2(1,0)),f.x),mix(h(i+vec2(0,1)),h(i+vec2(1,1)),f.x),f.y);}
    float fb(vec2 p){float a=.5,v=0.;for(int i=0;i<6;i++){v+=a*n(p);p=mat2(1.6,1.2,-1.2,1.6)*p+3.1;a*=.5;}return v;}
    void main(){vec3 r=normalize(d);float y=max(r.y,0.);vec3 c=mix(vec3(.50,.72,.98),vec3(.085,.26,.72),pow(clamp(y*2.1,0.,1.),.62));c=mix(c,vec3(.80,.88,.96),exp(-y*13.)*.8);
      vec2 p=r.xz/(y+.16)*.85+vec2(t*.012,0.);float q=fb(p*1.15+2.6),e=fb(p*3.1+q*1.6);float k=smoothstep(.47,.74,q*.78+e*.30)*smoothstep(.0,.10,y);vec3 w=mix(vec3(.62,.70,.82),vec3(1.35,1.32,1.26),smoothstep(.35,.85,e+.25*(1.-k)));c=mix(c,w,k*.94);
      c+=vec3(1.,.86,.62)*(pow(max(dot(r,s),0.),60.)*.7+smoothstep(.9994,.9998,dot(r,s))*30.);c=mix(c,vec3(.10,.13,.06),smoothstep(.0,-.05,r.y));gl_FragColor=vec4(c*1.12,1.);}` });
  const dome = new T.Mesh(new T.SphereGeometry(120, 48, 32), m); dome.frustumCulled = false; const e = new T.Scene(); e.add(dome); const env = new T.PMREMGenerator(R).fromScene(e, .02, .1, 200).texture; scene.add(dome); scene.environment = env; scene.environmentIntensity = .42 * tint; return m;
}

// ---- the house
function tiles(parent, w, h, x, y, z, tilt, turn, color, r, cut) {   // rows of curved clay tiles on a slope of w x h; x, y, z is the middle of its lower edge
  const tw = .215, th = .30, g = new T.PlaneGeometry(tw * 1.08, th * 1.35, 10, 3), p = g.attributes.position;
  for (let i = 0; i < p.count; i++) { const u = p.getX(i) / tw + .5, v = p.getY(i) / th; p.setZ(i, .050 * Math.sin(clamp(u, 0, 1) * Math.PI) ** .8 - .032 * v + (v < -.6 ? -.030 : 0)); } g.computeVertexNormals();
  const nx = Math.round(w / tw), ny = Math.round(h / th), m = worn('#ffffff', { rough: .72, grain: .7, dirt: 0, lift: .003 }), q = new T.InstancedMesh(g, m, nx * ny), M = new T.Matrix4(), c = new T.Color(), base = new T.Color(color); m.side = T.DoubleSide;
  const s = new T.Group(); s.position.set(x, y, z); s.rotation.set(0, turn, 0); parent.add(s); const t = new T.Group(); t.rotation.x = -tilt; s.add(t); let k = 0;
  for (let j = 0; j < ny; j++) for (let i = 0; i < nx; i++) { const px = (i + .5) * tw - w / 2, py = (j + .55) * th; if (cut && !cut(px, py)) continue; q.setMatrixAt(k, M.compose(V(px + (r() - .5) * .008, py + (r() - .5) * .014, .045 + r() * .006), new T.Quaternion().setFromEuler(new T.Euler((r() - .5) * .03, 0, (r() - .5) * .03)), V(1, 1, 1))); c.copy(base).offsetHSL((r() - .5) * .016, (r() - .5) * .14, (r() - .5) * .085); if (r() < .06) c.multiplyScalar(.62); q.setColorAt(k++, c); }
  q.count = k; q.castShadow = q.receiveShadow = true; q.frustumCulled = false; t.add(q);
  return t;
}
const bricks = (a, b, mortar) => drawn(512, 512, (g, w, h) => { const r = random(9); g.fillStyle = mortar; g.fillRect(0, 0, w, h); const bw = 64, bh = 25.6; for (let j = 0; j < 20; j++) for (let i = -1; i < 9; i++) { const c = new T.Color(a).lerp(new T.Color(b), r()).multiplyScalar(.75 + .45 * r()); g.fillStyle = '#' + c.getHexString(); g.fillRect(i * bw + (j % 2) * 32 + 2, j * bh + 2, bw - 4, bh - 4); } speckle(g, w, h, 9000, r, k => `rgba(${k < .5 ? '0,0,0' : '255,240,220'},.10)`); });

export function house(scene, o = {}) {
  const { wall = '#e9dfc8', roof = '#a8502c', door = '#27545c', shutter = '#3f6b70', at = [0, -5.6], wide = 8.0, high = 2.75, seed = 4 } = o, r = random(seed), G = new T.Group(); G.position.set(at[0], 0, at[1]); scene.add(G);
  const plaster = worn(wall, { grain: .34, dirt: .55, lift: .005 }), white = worn('#f1efe8', { rough: .55, grain: .18, dirt: .25, lift: .001 }), dark = mat('#0c1216', .5), brick = new T.MeshStandardMaterial({ map: bricks('#a3512f', '#7d3a24', '#b9ad9a'), roughness: .9, envMapIntensity: .5 });
  const deep = 5.4, pitch = .66, over = .42, run = deep / 2 + over, slope = run / Math.cos(pitch), rise = run * Math.tan(pitch);
  const brickBox = (w, h, d, x, y, z) => { const g = box(w, h, d), u = g.attributes.uv, n = g.attributes.normal; for (let i = 0; i < u.count; i++) u.setXY(i, u.getX(i) * (Math.abs(n.getX(i)) > .5 ? d : w) / 1.6, u.getY(i) * h / 1.6); return put(G, g, brick, x, y, z); };
  put(G, box(wide, high, deep), plaster, 0, high / 2, -deep / 2); brickBox(wide + .05, .44, deep + .05, 0, .22, -deep / 2);
  const gable = (w, z0, z1, y, mtl) => { const s = new T.Shape(), hgt = (w / 2) * Math.tan(pitch); s.moveTo(-w / 2, 0); s.lineTo(w / 2, 0); s.lineTo(0, hgt); return [new T.ExtrudeGeometry(s, { depth: z1 - z0, bevelEnabled: false }), hgt, mtl]; };
  for (const x of [-wide / 2, wide / 2 - .02]) { const [g] = gable(deep, 0, .02, 0); const m = put(G, g, plaster, x, high, -deep / 2); m.rotation.y = Math.PI / 2; }
  // the main roof, tiled at the front, with a ridge of half-round tiles
  const lowY = high - over * Math.tan(pitch), board = worn('#5a3a26', { grain: .5, dirt: 0, stripe: .5 }), W = wide + .7;
  for (const s of [1, -1]) { const b = put(G, box(W, .07, slope), board, 0, lowY + rise / 2, -deep / 2 + s * run / 2); b.rotation.x = s * pitch; }
  tiles(G, W, slope, 0, lowY + .03, over, Math.PI / 2 - pitch, 0, roof, r);
  const cap = (x0, x1, y, z) => { const n = Math.round(Math.abs(x1 - x0) / .33), g = new T.CylinderGeometry(.105, .115, .37, 14, 1, true, 0, Math.PI); for (let i = 0; i < n; i++) { const m = put(G, g, worn(new T.Color(roof).offsetHSL((r() - .5) * .02, 0, (r() - .5) * .07), { rough: .7, grain: .6, dirt: 0 }), lerp(x0, x1, (i + .5) / n), y, z); m.material.side = T.DoubleSide; m.rotation.set(0, 0, Math.PI / 2); m.rotateY(-Math.PI / 2); } };
  cap(-W / 2, W / 2, lowY + rise + .05, -deep / 2);
  for (const x of [-W / 2, W / 2]) for (const s of [1, -1]) { const b = put(G, box(.05, .17, slope + .05), white, x, lowY + rise / 2 - .02, -deep / 2 + s * run / 2); b.rotation.x = s * pitch; }
  // gutter and drainpipe
  const zinc = mat('#8d9699', .38, { metalness: .75 }), gutter = put(G, new T.CylinderGeometry(.065, .065, W, 14, 1, true, Math.PI / 2, Math.PI), zinc, 0, lowY - .01, over + .06); gutter.rotation.z = Math.PI / 2; gutter.rotation.x = Math.PI; gutter.material.side = T.DoubleSide;
  put(G, rod(.038, .038, lowY - .1), zinc, wide / 2 - .18, (lowY - .1) / 2, .07); for (const y of [.6, 1.7]) put(G, rod(.05, .05, .04), zinc, wide / 2 - .18, y, .07); const knee = put(G, rod(.038, .038, .5), zinc, wide / 2 - .18, lowY - .1, .24); knee.rotation.x = 1.0;
  // the wing at the front left, with its own gable
  const ww = 3.0, wx = -wide / 2 + ww / 2 + .55, wz = .85, wh = high + .15, [gg, gh] = gable(ww, 0, wz + 2.4, 0), wrun = ww / 2 + .30, wsl = wrun / Math.cos(pitch), wlow = wh - .30 * Math.tan(pitch), wrise = wrun * Math.tan(pitch);
  put(G, box(ww, wh, wz + .5), plaster, wx, wh / 2, wz / 2 - .25); brickBox(ww + .05, .44, wz + .3, wx, .22, wz / 2 - .11);
  { const m = put(G, gg, plaster, wx, wh, -2.4); m.position.z = wz - (wz + 2.4); }
  const wd = wz + 3.0; for (const s of [1, -1]) { const b = put(G, box(wsl, .07, wd), board, wx + s * wrun / 2, wlow + wrise / 2, wz + .32 - wd / 2); b.rotation.z = -s * pitch; tiles(G, wd, wsl, wx + s * wrun, wlow + .03, wz + .32 - wd / 2, Math.PI / 2 - pitch, s * Math.PI / 2, roof, r); const f = put(G, box(wsl + .06, .19, .05), white, wx + s * wrun / 2, wlow + wrise / 2 - .03, wz + .34); f.rotation.z = -s * pitch; }
  { const n = Math.round(wd / .33), g = new T.CylinderGeometry(.105, .115, .37, 14, 1, true, 0, Math.PI), c = worn(roof, { rough: .7, grain: .8, dirt: 0 }); c.side = T.DoubleSide; for (let i = 0; i < n; i++) { const m = put(G, g, c, wx, wlow + wrise + .05, wz + .30 - (i + .5) * .33); m.rotation.set(Math.PI / 2, 0, 0); m.rotateY(Math.PI / 2); } }
  // chimney
  brickBox(.62, 1.75, .62, 2.35, lowY + rise + .15, -deep / 2 - .25); put(G, soft(.78, .09, .78), worn('#b8ab95'), 2.35, lowY + rise + 1.05, -deep / 2 - .25); for (const x of [-.14, .14]) put(G, rod(.085, .10, .3), worn('#a8522d'), 2.35 + x, lowY + rise + 1.2, -deep / 2 - .25);

  const glass = mat('#0a1318', .04, { envMapIntensity: 1.5, clearcoat: 1, clearcoatRoughness: .02 }), cloth = worn('#efe6d4', { grain: .3, dirt: 0 }), warm = mat('#241a12', .9);
  const folds = (w, h) => { const g = new T.PlaneGeometry(w, h, 40, 1), p = g.attributes.position; for (let i = 0; i < p.count; i++) p.setZ(i, .022 * Math.sin(p.getX(i) / w * 38)); g.computeVertexNormals(); return g; };
  const pane = mat('#dfeef5', .03, { transparent: true, opacity: .16, envMapIntensity: 2.4 });
  function window(x, y, z, w, h, { shutters = true, box: planter = false, bars = [2, 2] } = {}) {
    const q = new T.Group(); q.position.set(x, y, z); G.add(q); const f = .065;
    put(q, box(w, h, .02), warm, 0, 0, .004); cloth.side = T.DoubleSide; for (const s of [-1, 1]) put(q, folds(w * .30, h), cloth, s * w * .34, 0, .035); const m = put(q, box(w, h, .008), pane, 0, 0, .062); m.castShadow = false;
    for (const s of [-1, 1]) { put(q, soft(f, h + f * 2, .11), white, s * (w / 2 + f / 2), 0, .055); put(q, soft(w + f * 2, f, .11), white, 0, s * (h / 2 + f / 2), .055); }
    for (let i = 1; i < bars[0]; i++) put(q, box(.032, h, .05), white, w * (i / bars[0] - .5), 0, .062); for (let i = 1; i < bars[1]; i++) put(q, box(w, .026, .045), white, 0, h * (i / bars[1] - .5), .062);
    put(q, soft(w + .34, .06, .20), worn('#d9d0be'), 0, -h / 2 - f - .03, .10);
    if (shutters) { const c = worn(shutter, { rough: .6, grain: .4, dirt: .1 }); for (const s of [-1, 1]) { const sw = Math.min(.42, w * .42), k = new T.Group(); k.position.set(s * (w / 2 + f + sw / 2 + .02), 0, .045); q.add(k); for (const e of [-1, 1]) { put(k, soft(.05, h + .1, .045, .006), c, e * (sw / 2 - .025), 0, 0); put(k, soft(sw, .06, .045, .006), c, 0, e * (h / 2 + .02), 0); } put(k, soft(sw, .05, .045, .006), c, 0, 0, 0); const n = Math.round(h / .058); for (let i = 0; i < n; i++) { const b = put(k, box(sw - .09, .05, .009), c, 0, (i + .5) / n * h - h / 2, .002); b.rotation.x = .6; } } }
    if (planter) { put(q, soft(w + .1, .17, .19), worn('#8a5a38', { stripe: .6 }), 0, -h / 2 - .22, .20); leaves(q, [...Array(7)].map((_, i) => [(i / 6 - .5) * w, -h / 2 - .06, .22, .12]), 420, .075, ['#2d5a1e', '#5f9638'], 11 + seed); leaves(q, [...Array(9)].map((_, i) => [(i / 8 - .5) * w, -h / 2 + .01 + .03 * Math.sin(i * 2), .25, .10]), 230, .055, ['#c42f3c', '#f08a94'], 17 + seed); }
  }
  window(wx, 1.52, wz, 1.35, 1.22, { planter: true, box: true, bars: [3, 2] }); window(wx, wh + .62, wz, .62, .66, { shutters: false });
  window(2.55, 1.55, 0, 1.25, 1.2, { box: true, bars: [2, 2] });
  // front door, step and little roof
  const dx = .42, c = worn(door, { rough: .42, grain: .22, dirt: .15, lift: .001 }), D = new T.Group(); D.position.set(dx, 0, 0); G.add(D);
  put(D, soft(.98, 2.06, .06), c, 0, 1.25, .03); for (const [x, y, w, h] of [[-.22, .72, .34, .62], [.22, .72, .34, .62], [-.22, 1.42, .34, .5], [.22, 1.42, .34, .5]]) { put(D, soft(w, h, .03, .02), c, x, y, .065); put(D, soft(w - .1, h - .1, .03, .02), c, x, y, .082); }
  const lite = put(D, box(.78, .26, .02), glass, 0, 2.02, .062); lite.castShadow = false; put(D, box(.03, .26, .03), c, 0, 2.02, .07); for (const s of [-1, 1]) put(D, soft(.10, 2.24, .13), white, s * .54, 1.32, .06); put(D, soft(1.2, .12, .15), white, 0, 2.38, .06);
  const brass = mat('#c99a45', .25, { metalness: 1, envMapIntensity: 1.2 }); put(D, rod(.012, .012, .14), brass, .39, 1.2, .12); put(D, new T.SphereGeometry(.026, 16, 12), brass, .39, 1.12, .12); put(D, soft(.26, .035, .02, .004), brass, 0, 1.08, .085);
  put(D, soft(1.55, .15, .75, .02), worn('#b6ab98', { grain: .6 }), 0, .075, .38); put(D, soft(1.25, .14, .42, .02), worn('#bfb4a1', { grain: .6 }), 0, .215, .22); put(D, soft(.72, .015, .36, .004), worn('#5a4636', { grain: .9 }), 0, .30, .24);
  { const p = .42, w = 1.7, s = .95; const b = put(D, box(w, .05, s), board, 0, 2.68, .42); b.rotation.x = p; tiles(D, w, s, 0, 2.52, .87, Math.PI / 2 - p, 0, roof, r); for (const x of [-.74, .74]) { const k = put(D, soft(.07, .62, .07), white, x, 2.38, .30); k.rotation.x = .85; put(D, soft(.07, .6, .07), white, x, 2.24, .05); } }
  // lamp beside the door
  put(D, soft(.10, .20, .10, .01), mat('#17191a', .4, { metalness: .5 }), .82, 1.86, .10); put(D, soft(.075, .12, .105, .01), mat('#ffe2a8', .4, { emissive: '#ffcf7d', emissiveIntensity: .5 }), .82, 1.85, .10);
  return G;
}

// ---- plants, fence, path
export function tree(scene, { at = [4.35, -4.4], high = 5.6, seed = 21, leaf = 26000 } = {}) {
  const r = random(seed), G = new T.Group(); G.position.set(at[0], 0, at[1]); scene.add(G); const bark = worn('#6b523c', { rough: .95, grain: 1.1, dirt: .2, lift: .02, stripe: 1.6 }), tips = [];
  const limb = (p, d, len, w, depth) => { const pts = [p.clone()]; let q = p.clone(), e = d.clone(); for (let i = 0; i < 4; i++) { e.add(V((r() - .5) * .35, .08, (r() - .5) * .35)).normalize(); q = q.clone().addScaledVector(e, len / 4); pts.push(q); } const c = new T.CatmullRomCurve3(pts), n = 12, g = new T.TubeGeometry(c, n, 1, 10), a = g.attributes.position; for (let i = 0; i <= n; i++) { const o = c.getPointAt(i / n), k = lerp(w, w * .62, i / n) * (depth === 0 ? 1 + .8 * Math.exp(-i * .9) : 1); for (let j = 0; j <= 10; j++) { const b = i * 11 + j; a.setXYZ(b, o.x + (a.getX(b) - o.x) * k, o.y + (a.getY(b) - o.y) * k, o.z + (a.getZ(b) - o.z) * k); } } g.computeVertexNormals(); put(G, g, bark);
    if (depth >= 3) { tips.push([q.x, q.y, q.z, .42 + .22 * r()]); return; } if (depth === 2) tips.push([pts[2].x, pts[2].y, pts[2].z, .34]); const kids = depth ? 3 : 5; for (let i = 0; i < kids; i++) { const a = i / kids * 6.283 + r() * 1.2, s = .62 + .35 * r(); limb(c.getPointAt(.62 + .36 * (i + 1) / kids), e.clone().multiplyScalar(.75).add(V(Math.cos(a) * s, .22 * r(), Math.sin(a) * s)).normalize(), len * (.60 + .15 * r()), w * .52, depth + 1); } };
  limb(V(0, -.1, 0), V(.04, 1, .05).normalize(), high * .40, .17, 0); leaves(G, tips, leaf, .105, ['#2c5418', '#7ba53c'], seed + 1); return G;
}
export function hedge(scene, x0, x1, z, high = 1.05, seed = 31, n = 15000) { const r = random(seed), at = []; for (let x = Math.min(x0, x1); x <= Math.max(x0, x1); x += .26) for (let y = .28; y < high; y += .27) at.push([x + (r() - .5) * .12, y, z + (r() - .5) * .12, .27 + .05 * r()]); const G = new T.Group(); scene.add(G); put(G, box(Math.abs(x1 - x0), high * .85, .34), mat('#16240c', 1), (x0 + x1) / 2, high * .42, z); leaves(G, at, n, .068, ['#23481a', '#5c8c34'], seed); return G; }
export function bush(scene, x, z, R, seed, flower) { const r = random(seed), at = [...Array(9)].map(() => [x + (r() - .5) * R, .15 + r() * R * .7, z + (r() - .5) * R * .7, R * (.42 + .2 * r())]); const G = new T.Group(); scene.add(G); leaves(G, at, Math.round(3600 * R * R + 500), .07, ['#28501c', '#6b9a3a'], seed); if (flower) leaves(G, at.map(a => [a[0], a[1] + .03, a[2] + .02, a[3] * 1.06]), Math.round(330 * R + 60), .062, flower, seed + 3); return G; }
export function fence(scene, a, b, { color = '#e9e4d8', high = .95, seed = 41 } = {}) {
  const r = random(seed), [x0, z0] = a, [x1, z1] = b, L = Math.hypot(x1 - x0, z1 - z0), n = Math.round(L / .135), G = new T.Group(); G.position.set(x0, 0, z0); G.rotation.y = -Math.atan2(z1 - z0, x1 - x0); scene.add(G); const m = worn(color, { rough: .7, grain: .5, dirt: .7, stripe: .8 });
  const s = new T.Shape(); s.moveTo(-.043, 0); s.lineTo(.043, 0); s.lineTo(.043, high - .07); s.lineTo(0, high); s.lineTo(-.043, high - .07); const g = new T.ExtrudeGeometry(s, { depth: .014, bevelSize: .003, bevelThickness: .003, bevelSegments: 1 }), q = new T.InstancedMesh(g, m, n), M = new T.Matrix4();
  for (let i = 0; i < n; i++) q.setMatrixAt(i, M.compose(V((i + .5) * L / n, .04 + (r() - .5) * .02, .02), new T.Quaternion().setFromEuler(new T.Euler(0, 0, (r() - .5) * .035)), V(1, 1 + (r() - .5) * .03, 1))); q.castShadow = q.receiveShadow = true; q.frustumCulled = false; G.add(q);
  for (const y of [.28, .70]) put(G, soft(L, .07, .035, .005), m, L / 2, y, 0); for (let i = 0; i <= Math.ceil(L / 1.9); i++) { put(G, soft(.09, high + .12, .09, .008), m, Math.min(L, i * 1.9), (high + .12) / 2, -.03); put(G, new T.ConeGeometry(.075, .07, 4), m, Math.min(L, i * 1.9), high + .155, -.03).rotation.y = Math.PI / 4; } return G;
}
export function behind(scene, seed = 51) {   // trees and roofs of the street behind, soft in the distance
  const r = random(seed), G = new T.Group(); scene.add(G); const at = []; for (let i = 0; i < 46; i++) { const x = (i / 45 * 2 - 1) * 26 + (r() - .5) * 2, z = -20 - r() * 9, h = 1.6 + r() * 2.0; at.push([x, h * .8, z, h]); put(G, new T.SphereGeometry(h * .8, 12, 9), mat('#1b2f10', 1), x, h * .75, z); } leaves(G, at, 26000, .34, ['#274a1a', '#6f9a42'], seed);
  for (const [x, z, w, c] of [[-9.5, -17, 7, '#8f4a30'], [10.5, -18, 7.5, '#6f5a50']]) { put(G, box(w, 3, 5), worn('#d8cbb2'), x, 1.5, z); for (const s of [1, -1]) { const b = put(G, box(w + .6, .12, 3.6), worn(c, { stripe: 0 }), x, 3.95, z + s * 1.45); b.rotation.x = s * .62; } } return G;
}
/** Stepping stones from the door to the street. Returns the pieces, so a scene can drop some of them. */
export function path(scene, from, to, n, g, seed = 61) { const r = random(seed), out = [], m = worn('#a89c89', { rough: .9, grain: .8, dirt: .2, lift: .012 }); for (let i = 0; i < n; i++) { const k = i / (n - 1), w = .62 + .1 * r(), d = .42 + .06 * r(), x = lerp(from[0], to[0], k) + (r() - .5) * .08, z = lerp(from[1], to[1], k); const q = put(scene, soft(w, .07, d, .025), m, x, g.lawnY(x, z) + .018, z); q.rotation.y = (r() - .5) * .16; q.userData = { w, d }; out.push(q); } return out; }
