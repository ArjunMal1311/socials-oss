// The ground, sliced open. Seen from the front, a cut through soil is a height field: for every point of the slice, how far back does the first
// soil sit? So a pit, a hollow or a pocket is a few numbers (a "hole"), the graphics card does the rest, and any of it can change on every frame.
import * as T from 'three';
import { V, clamp, lerp, random } from './lens.js';
export const HOLES = 8, WET = 6, BARE = 4, WIDE = 8, DEEP = 11;

const NOISE = `
float h31(vec3 p){p=fract(p*.1031);p+=dot(p,p.zyx+31.32);return fract((p.x+p.y)*p.z);}
vec3 h33(vec3 p){p=fract(p*vec3(.1031,.1030,.0973));p+=dot(p,p.yxz+33.33);return fract((p.xxy+p.yxx)*p.zyx);}
float noise(vec3 p){vec3 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(mix(h31(i),h31(i+vec3(1,0,0)),f.x),mix(h31(i+vec3(0,1,0)),h31(i+vec3(1,1,0)),f.x),f.y),mix(mix(h31(i+vec3(0,0,1)),h31(i+vec3(1,0,1)),f.x),mix(h31(i+vec3(0,1,1)),h31(i+vec3(1,1,1)),f.x),f.y),f.z);}
float fbm(vec3 p){float a=.5,s=0.;for(int i=0;i<4;i++){s+=a*noise(p);p=p.yzx*2.03+7.1;a*=.5;}return s/.9375;}
vec4 cells(vec3 p){vec3 i=floor(p),f=fract(p);float a=9.,b=9.,id=0.;for(int x=-1;x<2;x++)for(int y=-1;y<2;y++)for(int z=-1;z<2;z++){vec3 g=vec3(x,y,z),o=h33(i+g),r=g+o-f;float d=dot(r,r);if(d<a){b=a;a=d;id=h31(i+g+3.7);}else if(d<b)b=d;}return vec4(sqrt(a),sqrt(b),id,0.);}
vec2 wob(vec2 p){return vec2(sin(p.y*1.7+p.x*.6)+.6*sin(p.y*4.1-p.x*2.3+1.)+.35*sin(p.y*9.3+p.x*5.1+2.),sin(p.x*1.9-p.y*.7+4.)+.6*sin(p.x*4.7+p.y*1.9+.5)+.35*sin(p.x*10.1-p.y*4.3+3.))*.5;}`;
const HOLE = `
uniform vec4 holeA[${HOLES}],holeB[${HOLES}];uniform vec4 sag;
float dug(vec2 p){float d=0.;for(int i=0;i<${HOLES};i++){vec4 a=holeA[i],b=holeB[i];if(a.z<=0.||b.x<=0.)continue;vec2 q=abs((p+b.z*wob(p+float(i)*7.)-a.xy)/a.zw);float s=pow(q.x,b.y)+pow(q.y,b.y);if(s<1.)d=max(d,b.x*pow(1.-s,1./b.y));}return d;}
float lawnY(vec2 q){float s=sag.w*exp(-(pow((q.x-sag.x)/sag.z,2.)+pow((q.y-sag.y)/sag.z,2.))*1.6);return .05*sin(q.x*.55+1.)*sin(q.y*.5)+.02*sin(q.x*1.9+q.y*1.3)-s;}`;
const wob = (x, y) => [(Math.sin(y * 1.7 + x * .6) + .6 * Math.sin(y * 4.1 - x * 2.3 + 1) + .35 * Math.sin(y * 9.3 + x * 5.1 + 2)) * .5, (Math.sin(x * 1.9 - y * .7 + 4) + .6 * Math.sin(x * 4.7 + y * 1.9 + .5) + .35 * Math.sin(x * 10.1 - y * 4.3 + 3)) * .5];

/** The same sums as in the shader: how far back is the hole at this point of the slice. holes: [{x, y, rx, ry, rz, box, rough}] */
export function dug(holes, x, y) {
  let d = 0;
  holes.forEach((h, i) => { if (!h || h.rx <= 0 || h.rz <= 0) return; const w = wob(x + i * 7, y + i * 7), s = Math.abs((x + h.rough * w[0] - h.x) / h.rx) ** h.box + Math.abs((y + h.rough * w[1] - h.y) / h.ry) ** h.box; if (s < 1) d = Math.max(d, h.rz * (1 - s) ** (1 / h.box)); });
  return d;
}
/** About how far a point is from the nearest wall of a hole: minus is inside the hole, plus is in the soil. */
export function wall(holes, x, y, z) {
  let g = 9;
  for (const h of holes) if (h && h.rx > 0 && h.rz > 0) g = Math.min(g, ((Math.abs((x - h.x) / h.rx) ** h.box + Math.abs((y - h.y) / h.ry) ** h.box + Math.abs(z / h.rz) ** h.box) ** (1 / h.box) - 1) * Math.min(h.rx, h.ry, h.rz));
  return g;
}

// ---- what soil looks like, from the place it is in: colour and little height differences, the same for the slice and for a lump that breaks off
const SOIL = `
uniform float layY[6];uniform vec3 layC[6];uniform float layK[6];uniform vec4 wetA[${WET}];uniform float wetB[${WET}];
vec3 soil(vec3 p,out float hi,out float gloss){
  float w=.16*sin(p.x*.8+p.z*.5+1.)+.09*sin(p.x*2.1-p.z)+.22*(fbm(p*1.7)-.5),y=p.y+w*smoothstep(-.15,-.8,p.y)+.05*(noise(p*9.)-.5);
  vec3 c=layC[0];float k=layK[0];for(int i=1;i<6;i++){float e=smoothstep(.05,-.05,y-layY[i-1]);c=mix(c,layC[i],e);k=mix(k,layK[i],step(.5,e));}
  float a=fbm(p*1.9+3.),b=fbm(p*7.),g=noise(p*41.),g2=noise(p*95.);hi=0.;gloss=.97;
  if(k<2.5){
    vec4 v=cells(p*vec3(7.,8.5,7.)+b*.8);float lump=smoothstep(.0,.5,v.y-v.x);
    c*=(.5+1.*a)*(.66+.68*b)*(.78+.44*g)*(.86+.28*g2)*mix(.74,1.,lump)*(.86+.28*v.z);hi=lump*.014+b*.034+g*.010+g2*.005;
    if(k<.5){float s=step(.8,noise(p*23.+5.));c=mix(c,vec3(.30,.20,.11)*(.6+.8*g),s*.35);}
    if(k>.5&&k<1.5){c*=.93+.16*sin(p.y*46.+a*9.+p.x*.8);hi=hi*.45+g2*.006;}
    vec4 q=cells(p*vec3(9.,11.,9.)+20.);float stone=step(k<.5?.90:k<1.5?.94:.80,q.z)*smoothstep(.40,.33,q.x);
    vec3 grey=mix(vec3(.20,.175,.145),vec3(.33,.26,.19),fract(q.z*37.))*(.7+.5*b)*(.85+.3*g2);c=mix(c,grey,stone);hi+=stone*(.05-.16*q.x*q.x);gloss=mix(gloss,.72,stone);
  }else{
    vec4 v=cells(p*vec3(.95,1.9,.95)+a*.55);float e=v.y-v.x,crack=smoothstep(.0,.045,e);float s=sin(p.y*17.+a*7.+p.x*.6);
    c*=(.58+.84*a)*(.80+.4*b)*(.86+.28*g)*(.90+.10*s)*(.80+.4*v.z)*mix(.42,1.,crack);hi=crack*.04+b*.07+g*.012+.012*s;gloss=.86;
  }
  float m=0.;for(int i=0;i<${WET};i++){if(wetB[i]<=0.)continue;float d=length((p-wetA[i].xyz)*vec3(1.,.8,1.))/max(wetA[i].w,.01);m=max(m,wetB[i]*smoothstep(1.,.45,d+.45*(b-.5)));}
  c*=mix(1.,.40,m);gloss=mix(gloss,.42,m*.8);return c;}`;
const BUMP = `
vec3 bump(vec3 at,vec3 n,float hi,float k){vec3 x=dFdx(at),y=dFdy(at),r1=cross(y,n),r2=cross(n,x);float d=dot(x,r1);vec3 g=sign(d)*(dFdx(hi)*r1+dFdy(hi)*r2);return normalize(abs(d)*n-k*g);}`;
const RELIEF = `
float relief(vec3 q){return (fbm(q*2.6)-.5)*.17+(noise(q*8.3)-.5)*.062+(noise(q*21.)-.5)*.022;}
float faceZ(vec2 p){float d=dug(p);return -d+relief(vec3(p,-d))*smoothstep(.0,-.08,p.y);}`;

export function makeGround(scene, spec) {
  const u = {
    holeA: { value: [...Array(HOLES)].map(() => new T.Vector4()) }, holeB: { value: [...Array(HOLES)].map(() => new T.Vector4()) }, sag: { value: new T.Vector4(0, 0, 1, 0) },
    wetA: { value: [...Array(WET)].map(() => new T.Vector4()) }, wetB: { value: Array(WET).fill(0) }, bareA: { value: [...Array(BARE)].map(() => new T.Vector4(0, 0, 1, 1)) }, bareB: { value: Array(BARE).fill(0) },
    layY: { value: Array(6).fill(-99) }, layC: { value: Array(6).fill(0).map(() => new T.Color('#777')) }, layK: { value: Array(6).fill(3) }, time: { value: 0 }, wind: { value: 1 }, lumps: { value: null }, lumpN: { value: 1 },
  };
  const KIND = { earth: 0, sand: 1, clay: 2, rock: 3 };
  for (let i = 0; i < 6; i++) { const l = spec.layers[Math.min(i, spec.layers.length - 1)]; u.layY.value[i] = i < spec.layers.length - 1 ? l.to : -99; u.layC.value[i].set(l.color); u.layK.value[i] = KIND[l.is]; }
  const share = s => { for (const k in u) s.uniforms[k] = u[k]; };

  // the slice: a fine sheet that the graphics card pushes back wherever something was dug
  const N = Math.round(WIDE * 2 / .02), M = Math.round(DEEP / .02), sheet = new T.PlaneGeometry(WIDE * 2, DEEP, N, M); sheet.translate(0, -DEEP / 2, 0);
  const push = s => { share(s); s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 rest;' + NOISE + HOLE + RELIEF)
    .replace('#include <beginnormal_vertex>', 'vec2 fp=position.xy;float fz=faceZ(fp),fe=.022;vec3 objectNormal=normalize(vec3(-(faceZ(fp+vec2(fe,0.))-faceZ(fp-vec2(fe,0.))),-(faceZ(fp+vec2(0.,fe))-faceZ(fp-vec2(0.,fe))),2.*fe));')
    .replace('#include <begin_vertex>', '#ifndef STANDARD\nvec2 fp=position.xy;float fz=faceZ(fp);\n#endif\nvec3 transformed=vec3(fp,fz);transformed.y+=lawnY(vec2(fp.x,fz))*smoothstep(-1.6,0.,fp.y);rest=vec3(fp,fz);'); };
  const dirt = (s, inside) => { s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nvarying vec3 rest;' + NOISE + SOIL + BUMP)
    .replace('#include <color_fragment>', 'float sHi,sGl;diffuseColor.rgb=soil(rest,sHi,sGl);' + (inside ? 'float dep=smoothstep(.12,1.5,-rest.z);diffuseColor.rgb*=mix(1.,.64,dep);' : '')).replace('#include <roughnessmap_fragment>', 'float roughnessFactor=sGl;')
    .replace('#include <normal_fragment_maps>', 'normal=bump(-vViewPosition,normal,sHi,1.);'); };
  const skin = new T.MeshStandardMaterial({ side: T.DoubleSide, envMapIntensity: .55 }); skin.onBeforeCompile = s => { push(s); dirt(s, true); }; skin.customProgramCacheKey = () => 'slice'; skin.userData = { share, glsl: NOISE + HOLE };
  const dark = new T.MeshDepthMaterial({ side: T.DoubleSide }); dark.onBeforeCompile = push; dark.customProgramCacheKey = () => 'slice-shadow';
  const slice = new T.Mesh(sheet, skin); slice.customDepthMaterial = dark; slice.castShadow = slice.receiveShadow = true; slice.frustumCulled = false; scene.add(slice);

  // lumps of the same soil that break off: their texture comes from the place they were cut from, so nothing jumps when they appear
  const lumpSkin = new T.MeshStandardMaterial({ side: T.DoubleSide, envMapIntensity: .55 }); lumpSkin.onBeforeCompile = s => { share(s); s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nattribute vec3 home;varying vec3 rest;').replace('#include <begin_vertex>', 'vec3 transformed=position;rest=home;'); dirt(s); }; lumpSkin.customProgramCacheKey = () => 'lump';

  // the lawn: earth-green underneath, open wherever a hole reaches the surface
  const top = new T.PlaneGeometry(WIDE * 2 + 34, 34, 400, 300); top.rotateX(-Math.PI / 2); top.translate(0, 0, -17);
  const lay = s => { share(s); s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 rest;' + HOLE.replace(/float dug[^\n]*\n/, '')).replace('#include <begin_vertex>', 'vec3 transformed=position;transformed.y=lawnY(position.xz)-.006;rest=transformed;'); };
  const open = 'float lip=.03+.09*noise(rest*7.)*noise(rest*19.+4.);bool gone=-rest.z<min(dug(vec2(rest.x-lip,-.012)),dug(vec2(rest.x+lip,-.012)))-lip;', off = 'if(gone)discard;';   // thrown away at the very end: the slopes of the pixels beside it still need this one
  const turf = new T.MeshStandardMaterial({ roughness: 1, side: T.DoubleSide, envMapIntensity: .5 });
  turf.onBeforeCompile = s => { lay(s); s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nvarying vec3 rest;uniform vec4 bareA[' + BARE + '];uniform float bareB[' + BARE + '];' + NOISE + HOLE + BUMP)
    .replace('#include <color_fragment>', open + 'float tn=fbm(rest*2.4),tf=noise(rest*60.);diffuseColor.rgb=mix(vec3(.055,.105,.022),vec3(.10,.15,.035),tn)*(.6+.7*tf);float bm=0.;for(int i=0;i<' + BARE + ';i++)bm=max(bm,bareB[i]*smoothstep(1.06,.94,length((rest.xz-bareA[i].xy)/bareA[i].zw)+.1*(tn-.5)));diffuseColor.rgb=mix(diffuseColor.rgb,vec3(.17,.10,.055)*(.5+tn)*(.6+.8*tf),bm);')
    .replace('#include <normal_fragment_maps>', 'normal=bump(-vViewPosition,normal,tn*.05+tf*.02,1.);').replace('#include <dithering_fragment>', off); }; turf.customProgramCacheKey = () => 'turf';
  const turfDark = new T.MeshDepthMaterial({ side: T.DoubleSide }); turfDark.onBeforeCompile = s => { lay(s); s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nvarying vec3 rest;' + NOISE + HOLE).replace('#include <clipping_planes_fragment>', open + off + '\n#include <clipping_planes_fragment>'); }; turfDark.customProgramCacheKey = () => 'turf-shadow';
  const lawn = new T.Mesh(top, turf); lawn.customDepthMaterial = turfDark; lawn.castShadow = lawn.receiveShadow = true; lawn.frustumCulled = false; scene.add(lawn);

  const g = {
    u, slice, lawn, lumpSkin, holes: [],
    /** Write this frame's numbers. holes: list as in dug(). */
    set(holes, sag, wet, bare, t) {
      g.holes = holes;
      for (let i = 0; i < HOLES; i++) { const h = holes[i], a = u.holeA.value[i], b = u.holeB.value[i]; h && h.rx > 0 ? (a.set(h.x, h.y, h.rx, h.ry), b.set(h.rz, h.box, h.rough, 0)) : a.set(0, 0, 0, 0); }
      u.sag.value.set(sag.x, sag.z, sag.r, sag.by);
      for (let i = 0; i < WET; i++) { const w = wet[i]; u.wetB.value[i] = w ? w.by : 0; if (w) u.wetA.value[i].set(w.x, w.y, w.z, w.r); }
      for (let i = 0; i < BARE; i++) { const w = bare[i]; u.bareB.value[i] = w ? w.by : 0; if (w) u.bareA.value[i].set(w.x, w.z, w.rx, w.rz); }
      u.time.value = t;
    },
    lawnY(x, z) { const s = u.sag.value; return .05 * Math.sin(x * .55 + 1) * Math.sin(z * .5) + .02 * Math.sin(x * 1.9 + z * 1.3) - s.w * Math.exp(-(((x - s.x) / s.z) ** 2 + ((z - s.y) / s.z) ** 2) * 1.6); },
  };
  return g;
}

/** Blades of grass, thick near the slice and thinner behind. free(x, z) says no where a path or a house stands; lump(x, z) gives the number of the piece they stand on, or -1. */
export function makeGrass(scene, g, { seed = 3, free = () => true, lump = () => -1, thick = 1 }) {
  const r = random(seed), P = [], Q = [], H = [], bands = [[0, -.16, 7000], [-.16, -2.6, 3300], [-2.6, -5.5, 1700], [-5.5, -9, 700]];
  for (const [a, b, n] of bands) { const w = 5.2 - a * .35; for (let i = 0, m = n * thick * (a - b) * w * 2; i < m; i++) { const x = (r() * 2 - 1) * w, z = lerp(a, b, r()) + (a === 0 ? .025 : 0); if (!free(x, z)) continue; P.push(x, z, r() * 6.283, r()); const c = .5 + .5 * Math.sin(x * 1.3 + 2 * Math.sin(z * .9)) * Math.sin(z * 1.7 + x * .4); H.push(lerp(.75, 1.25, c) * (z > -.05 ? 1.25 : 1)); Q.push(lump(x, z)); } }
  const blade = new T.InstancedBufferGeometry(), B = [], I = []; [[-1, 0], [1, 0], [-.8, .4], [.8, .4], [-.5, .75], [.5, .75], [0, 1]].forEach(p => B.push(p[0], p[1], 0)); I.push(0, 1, 2, 1, 3, 2, 2, 3, 4, 3, 5, 4, 4, 5, 6);
  blade.setAttribute('position', new T.Float32BufferAttribute(B, 3)); blade.setAttribute('normal', new T.Float32BufferAttribute(B.map((_, i) => i % 3 === 1 ? 1 : 0), 3)); blade.setIndex(I);
  blade.setAttribute('spot', new T.InstancedBufferAttribute(new Float32Array(P), 4)); blade.setAttribute('high', new T.InstancedBufferAttribute(new Float32Array(H), 1)); blade.setAttribute('piece', new T.InstancedBufferAttribute(new Float32Array(Q), 1)); blade.instanceCount = H.length;
  const grow = s => { for (const k in g.u) s.uniforms[k] = g.u[k]; s.vertexShader = s.vertexShader.replace('#include <common>', `#include <common>
attribute vec4 spot;attribute float high,piece;varying vec3 bl;varying float bh;uniform float time,wind,lumpN;uniform sampler2D lumps;uniform vec4 bareA[${BARE}];uniform float bareB[${BARE}];` + NOISE + HOLE + `
vec3 stand(out vec3 nn){float a=spot.z,s=spot.w,hh=(.040+.045*s)*high;vec2 d=vec2(cos(a),sin(a));float k=position.y,lean=(.25+.9*fract(s*17.))*hh+wind*.012*sin(time*2.1+spot.x*1.3+spot.y*.9+s*2.);
  float bm=0.;for(int i=0;i<${BARE};i++)bm=max(bm,bareB[i]*smoothstep(1.02,.95,length((spot.xy-bareA[i].xy)/bareA[i].zw)+.09*(fract(s*7.)-.5)));
  vec3 p=vec3(spot.x,0.,spot.y);float gone=step(.5,bm);float rim=min(dug(vec2(spot.x-.05,-.012)),dug(vec2(spot.x+.05,-.012)))-.05;if(piece<-.5&&-spot.y<rim)gone=1.;float edge=step(.5,1.-gone)*step(-spot.y,rim+.10)*step(.2,rim);lean+=edge*.05*fract(s*31.);hh*=1.+edge*.5;
  p+=vec3(-d.y,0.,d.x)*position.x*.0062+vec3(d.x,0.,d.y)*lean*k*k+vec3(0.,lawnY(spot.xy)+hh*k*(1.-.25*k),0.);nn=normalize(vec3(d.x*.5,1.1,d.y*.5+.35));
  if(piece>-.5){float v=(piece+.5)/lumpN;vec4 A=texture2D(lumps,vec2(.125,v)),B=texture2D(lumps,vec2(.375,v)),C=texture2D(lumps,vec2(.625,v));p=vec3(dot(A,vec4(p,1.)),dot(B,vec4(p,1.)),dot(C,vec4(p,1.)));nn=vec3(dot(A.xyz,nn),dot(B.xyz,nn),dot(C.xyz,nn));}
  if(gone>.5)p=vec3(0.,-60.,0.);bl=vec3(spot.xy,s);bh=k;return p;}`)
    .replace('#include <beginnormal_vertex>', 'vec3 objectNormal;vec3 bladeAt=stand(objectNormal);').replace('#include <begin_vertex>', '#ifndef STANDARD\nvec3 zz;vec3 bladeAt=stand(zz);\n#endif\nvec3 transformed=bladeAt;'); };
  const m = new T.MeshStandardMaterial({ roughness: .62, side: T.DoubleSide, envMapIntensity: .5 });
  m.onBeforeCompile = s => { grow(s); s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nvarying vec3 bl;varying float bh;' + NOISE)
    .replace('#include <color_fragment>', 'float gn=fbm(vec3(bl.xy*.7,1.)),mow=smoothstep(-.35,.35,sin(bl.x*3.1));vec3 gc=mix(vec3(.062,.155,.018),vec3(.17,.27,.035),clamp(gn*1.1-.1+.35*(bl.z-.5),0.,1.));gc=mix(gc,vec3(.32,.29,.11),step(.93,fract(bl.z*13.))*.7);gc*=mix(.86,1.10,mow);diffuseColor.rgb=gc*mix(.30,1.15,bh);')
    .replace('#include <normal_fragment_begin>', 'float faceDirection=1.;vec3 normal=normalize(vNormal);vec3 nonPerturbedNormal=normal;'); }; m.customProgramCacheKey = () => 'grass';
  const d = new T.MeshDepthMaterial({ side: T.DoubleSide }); d.onBeforeCompile = grow; d.customProgramCacheKey = () => 'grass-shadow';
  const q = new T.Mesh(blade, m); q.customDepthMaterial = d; q.castShadow = q.receiveShadow = true; q.frustumCulled = false; scene.add(q); return q;
}

/** Stones and roots that sit inside the soil. They show up when a hole reaches them and drop out when it has gone past them. */
export function makeBits(scene, g, { seed = 5, stones = 520, roots = 260 }) {
  const r = random(seed), shape = k => { const s = new T.IcosahedronGeometry(1, 3), p = s.attributes.position; for (let i = 0; i < p.count; i++) { const v = V().fromBufferAttribute(p, i), n = 1 + .20 * Math.sin(v.x * 2.3 + k) * Math.sin(v.y * 2.9 + k * 2) + .10 * Math.sin(v.z * 5.1 + k * 3 + v.x * 3); v.multiplyScalar(n); p.setXYZ(i, v.x, v.y * .72, v.z * .85); } s.computeVertexNormals(); return s; };
  const rough = new T.MeshStandardMaterial({ roughness: .85, envMapIntensity: .6 }); rough.onBeforeCompile = s => { s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 at;').replace('#include <begin_vertex>', '#include <begin_vertex>\nat=position*2.+vec3(instanceMatrix[3].xyz)*3.;'); s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nvarying vec3 at;' + NOISE + BUMP).replace('#include <color_fragment>', '#include <color_fragment>\nfloat sn=fbm(at*2.),sg=noise(at*17.);diffuseColor.rgb*=(.55+.75*sn)*(.8+.35*sg);').replace('#include <normal_fragment_maps>', 'normal=bump(-vViewPosition,normal,sn*.03+sg*.006,1.);'); };
  const all = [], kinds = 3, meshes = [...Array(kinds)].map((_, k) => { const m = new T.InstancedMesh(shape(k + seed), rough, Math.ceil(stones / kinds)); m.castShadow = m.receiveShadow = true; m.frustumCulled = false; for (let i = 0; i < m.count; i++) m.setMatrixAt(i, new T.Matrix4().makeScale(0, 0, 0)); scene.add(m); return m; });
  const tint = ['#80756a', '#6d655b', '#8c7d66', '#665d55', '#978a76', '#735f4e'].map(c => new T.Color(c));
  for (let i = 0; i < stones; i++) { const size = .022 + .15 * r() ** 4.2, front = r() < .62, m = meshes[i % kinds]; const b = { m, i: Math.floor(i / kinds), x: (r() * 2 - 1) * 5.6, y: -.35 - r() ** .85 * 6.6, z: front ? .012 - r() * size * .5 : -.1 - r() * 3.2, s: size, q: new T.Quaternion().setFromEuler(new T.Euler(r() * 6, r() * 6, r() * 6)), spin: V(r() - .5, r() - .5, r() - .5).multiplyScalar(9), drop: 1e9 }; m.setColorAt(b.i, tint[Math.floor(r() * tint.length)]); all.push(b); }
  const M = new T.Matrix4(), hid = new T.Matrix4().makeScale(0, 0, 0), q2 = new T.Quaternion();

  // roots: pale threads hanging from the turf and a few thick ones from the tree
  const strand = (pts, a, b) => { const c = new T.CatmullRomCurve3(pts), n = Math.max(5, pts.length * 4), t = new T.TubeGeometry(c, n, 1, 6), p = t.attributes.position; for (let i = 0; i <= n; i++) { const o = c.getPointAt(i / n), k = lerp(a, b, i / n) * (1 + .25 * Math.sin(i * 1.9 + a * 900)); for (let j = 0; j <= 6; j++) { const w = i * 7 + j; p.setXYZ(w, o.x + (p.getX(w) - o.x) * k, o.y + (p.getY(w) - o.y) * k, o.z + (p.getZ(w) - o.z) * k); } } t.computeVertexNormals(); return t; };
  const bark = new T.MeshStandardMaterial({ color: '#a58a63', roughness: .9, envMapIntensity: .5 }), wood = new T.MeshStandardMaterial({ color: '#6d5238', roughness: .95, envMapIntensity: .5 }), threads = [];
  for (let i = 0; i < roots; i++) { const x = (r() * 2 - 1) * 5.4, big = i < roots * .1, l = big ? .5 + r() * .7 : .10 + r() ** 2 * .5, z = r() < .6 ? .012 : -r() * 2.4, pts = [V(x, .0, z)]; let a = (r() - .5) * .9; for (let k = 1; k < 6; k++) { a += (r() - .5) * .8; pts.push(V(pts[k - 1].x + Math.sin(a) * l / 5, pts[k - 1].y - Math.cos(a) * l / 5, z + (r() - .3) * .02)); } const m = new T.Mesh(strand(pts, big ? .008 : .0034, .0011), bark); m.castShadow = m.receiveShadow = true; m.userData = { x, z, y: pts[2].y, end: pts[5] }; scene.add(m); threads.push(m); }
  for (const [x0, dir, n, w] of [[4.9, -1, 9, .075], [5.2, -1, 7, .05], [4.6, 1, 5, .06]]) { let p = V(x0, -.12, -.02), a = 1.0; const pts = [p.clone()]; for (let k = 0; k < n; k++) { a = clamp(a + (r() - .5) * .8, .5, 1.45); p = p.clone().add(V(dir * Math.sin(a) * .24, -Math.cos(a) * .24, (r() - .5) * .03)); pts.push(p); } const m = new T.Mesh(strand(pts, w, .012), wood); m.castShadow = m.receiveShadow = true; scene.add(m); }

  return {
    /** When does each stone lose its hold? Looks once through the whole film. holesAt(t) as in dug(). */
    plan(holesAt, seconds) { for (const b of all) b.drop = 1e9; for (let t = 0; t <= seconds; t += 1 / 12) { const h = holesAt(t); for (const b of all) if (b.drop > 1e8 && dug(h, b.x, b.y) > -b.z + b.s * .75) { b.drop = t; b.first = t === 0; } } },
    pose(t, holes, floor) {
      for (const b of all) {
        let m = hid;
        if (t < b.drop) m = M.compose(V(b.x, b.y, b.z), b.q, V(b.s, b.s, b.s));
        else if (!b.first) { const d = t - b.drop, low = floor(b.x, Math.min(b.z, -.05)) + b.s * .6, y = b.y - 4.9 * d * d; if (y > low || low > -90) m = M.compose(V(b.x, Math.max(y, low), Math.min(b.z, -.05)), q2.setFromEuler(new T.Euler(b.spin.x * Math.min(d, .7), b.spin.y * Math.min(d, .7), b.spin.z * Math.min(d, .7))).multiply(b.q), V(b.s, b.s, b.s)); }
        b.m.setMatrixAt(b.i, m);
      }
      for (const m of meshes) m.instanceMatrix.needsUpdate = true;
      for (const m of threads) { const w = m.userData; m.visible = dug(holes, w.x, -.03) < -w.z + .02 && (w.z > -.02 || dug(holes, w.end.x, w.end.y) > -w.z); }
    },
  };
}
