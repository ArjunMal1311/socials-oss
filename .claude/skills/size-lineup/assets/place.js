// The place: a salt flat with a film of water on it, far mountains, an evening sky with thin clouds, and air that turns far things pale.
import * as T from 'three';
import { NOISE, dressed } from './stuff.js';

const rgb = c => { const q = new T.Color(c); return `vec3(${q.r.toFixed(4)},${q.g.toFixed(4)},${q.b.toFixed(4)})`; };
export const LOOKS = {
  evening: { sun: [-100, 13], light: '#ffc48c', power: 6.2, shine: .44, air: '#9fb4ec', shade: .95, low: '#b492a4', near: '#ffa862', mid: '#6480bd', high: '#23428a', cloud: '#ffc79e', under: '#7a74a2', salt: '#d9d2ca', dirt: '#a98f7c', hills: '#5b5a80', haze: 4200 },
  morning: { sun: [64, 26], light: '#ffe6c4', power: 5.0, air: '#bcd2f4', shade: 1.35, low: '#c5d3dd', near: '#ffe9c8', mid: '#7fa9d6', high: '#2563ae', cloud: '#ffffff', under: '#a8b6cc', salt: '#e2deda', dirt: '#b8a898', hills: '#6a7f9c', haze: 5200 },
};
/** Which way the sun stands, from [degrees round, degrees up]: 0 is behind the camera, -90 left. */
export const toSun = ([round, up]) => { const a = round * Math.PI / 180, b = up * Math.PI / 180; return new T.Vector3(Math.sin(a) * Math.cos(b), Math.sin(b), Math.cos(a) * Math.cos(b)); };

const airCode = (l, s) => `
const vec3 SUN=vec3(${s.x.toFixed(5)},${s.y.toFixed(5)},${s.z.toFixed(5)});
vec3 air(vec3 d){float e=max(d.y,0.),w=.5+.5*dot(normalize(d.xz+1e-5),normalize(SUN.xz)),q=max(dot(d,SUN),0.);
  vec3 c=mix(${rgb(l.low)},${rgb(l.near)},w*w*.95);c=mix(c,mix(${rgb(l.mid)},${rgb(l.near)},w*w*w*.45),smoothstep(0.,.30,e));c=mix(c,${rgb(l.high)},smoothstep(.12,.95,e)*(1.-.35*w*w));
  return c+${rgb(l.near)}*(pow(q,7.)*.42+pow(q,60.)*.9);}`;

/** Haze belongs to every material, so it goes in before the first one is made. */
export function setAir(look, sun) {
  const C = T.ShaderChunk, code = airCode(look, sun);
  C.fog_pars_vertex = '#ifdef USE_FOG\nvarying vec3 way;\n#endif'; C.fog_vertex = '#ifdef USE_FOG\nway=(vec4(mvPosition.xyz,0.)*viewMatrix).xyz;\n#endif';
  C.fog_pars_fragment = `#ifdef USE_FOG\nvarying vec3 way;${code}\n#endif`;
  C.fog_fragment = `#ifdef USE_FOG\n{float far=length(way);gl_FragColor.rgb=mix(gl_FragColor.rgb,air(normalize(vec3(way.x,abs(way.y)*.6,way.z)+1e-6)),1.-exp(-far/${look.haze.toFixed(1)}));}\n#endif`;
  return code;
}

export function sky(code, look) {
  const u = { t: { value: 0 } };
  const m = new T.ShaderMaterial({ side: T.BackSide, depthWrite: false, depthTest: false, fog: false, uniforms: u,
    vertexShader: 'varying vec3 d;void main(){d=position;vec4 p=projectionMatrix*vec4(mat3(viewMatrix)*position,1.);gl_Position=p.xyww;}',
    fragmentShader: `varying vec3 d;uniform float t;${NOISE}${code}
    float veil(vec2 p){vec2 q=p+.55*vec2(fbm(vec3(p*.9,3.)),fbm(vec3(p*.9,9.)));float a=fbm(vec3(q.x*.55+q.y*.42,q.y*1.9-q.x*.6,t*.006));return smoothstep(.50,.80,a);}
    float puff(vec2 p){vec2 q=p+.4*vec2(noise(vec3(p*1.7,5.)),noise(vec3(p*1.7,8.)));float m=smoothstep(.44,.66,fbm(vec3(p*.32,t*.004+2.)));return m*smoothstep(.40,.74,fbm(vec3(q*1.55,t*.01)));}
    void main(){vec3 v=normalize(d);vec3 c=air(v);float w=.5+.5*dot(normalize(v.xz),normalize(SUN.xz));
      if(v.y>.012){vec2 p=v.xz/(v.y+.09),s=normalize(SUN.xz);float up=smoothstep(.012,.10,v.y);
        float a=veil(p*1.15+3.),b=puff(p*1.05+vec2(t*.004,0.)),b2=puff(p*1.05+vec2(t*.004,0.)+s*.10);
        c=mix(c,mix(${rgb(look.cloud)},${rgb(look.near)}*1.15,w*w*.5),a*.42*up);
        float lit=clamp(.55+(b-b2)*2.6,0.,1.);c=mix(c,mix(${rgb(look.under)},${rgb(look.cloud)}*1.12,lit),b*.72*up);
        float bar=smoothstep(.52,.74,fbm(vec3(atan(v.z,v.x)*2.2,v.y*34.,4.)))*smoothstep(.02,.05,v.y)*smoothstep(.17,.07,v.y);c=mix(c,${rgb(look.cloud)}*.98,bar*.36);}
      c+=${rgb(look.near)}*smoothstep(.99985,.99994,dot(v,SUN))*30.;
      float az=atan(v.z,v.x);for(int i=0;i<2;i++){float k=float(i),h=.004+.0125*(1.-.35*k)*pow(fbm(vec3(az*(4.+k*3.),k*7.,1.)),1.5)*2.+.0016*noise(vec3(az*70.,k,0.));float on=1.-smoothstep(h-.0007,h+.0007,v.y);c=mix(c,mix(air(vec3(v.x,.01,v.z)),${rgb(look.hills)},.34+.24*k),on*step(-.2,v.y));}
      gl_FragColor=vec4(c,1.);}` });
  const mesh = new T.Mesh(new T.SphereGeometry(1, 48, 32), m); mesh.frustumCulled = false; mesh.renderOrder = -10; mesh.userData.size = false; return { mesh, u };
}

/** What shines back in glass, metal and wet things: the same sky, and pale ground below. */
export function mirrorSky(R, code, look) {
  const s = new T.Scene(), a = sky(code, look), m = a.mesh.material; m.vertexShader = 'varying vec3 d;void main(){d=position;gl_Position=projectionMatrix*modelViewMatrix*vec4(position*50.,1.);}';
  m.fragmentShader = m.fragmentShader.replace('gl_FragColor=vec4(c,1.)', `gl_FragColor=vec4(min(v.y<0.?mix(air(vec3(v.x,.02,v.z)),${rgb(look.salt)}*.42,smoothstep(0.,-.35,v.y)):c,vec3(6.)),1.)`); s.add(a.mesh);
  const g = new T.PMREMGenerator(R), t = g.fromScene(s, .01, .1, 200).texture; g.dispose(); return t;
}

/** The ground: plates of salt with raised edges, and water in the low parts that shows the sky and everything above it. */
export function flat(look, o = {}) {
  const u = { mirror: { value: null }, mirrorAt: { value: new T.Matrix4() }, stir: { value: new T.Vector2() }, t: { value: 0 }, wet: { value: o.wet ?? .5 } };
  const m = dressed(new T.MeshStandardMaterial({ color: look.salt, roughness: .86, envMapIntensity: .35 }), 'flat', {
    uniforms: u, vertex: 'uniform mat4 mirrorAt;varying vec4 inMirror;', begin: 'inMirror=mirrorAt*vec4(position,1.);',
    head: `uniform sampler2D mirror;uniform vec2 stir;uniform float t,wet;varying vec4 inMirror;
      vec2 h22(vec2 p){vec3 a=fract(vec3(p.xyx)*vec3(.1031,.1030,.0973));a+=dot(a,a.yzx+33.33);return fract((a.xx+a.yz)*a.zy);}
      vec3 plate(vec2 p){vec2 i=floor(p),f=fract(p);float a=9.,b=9.,k=0.;for(int x=-1;x<2;x++)for(int y=-1;y<2;y++){vec2 g=vec2(x,y),h=h22(i+g),r=g+.12+.76*h-f;float d=dot(r,r);if(d<a){b=a;a=d;k=h.x;}else if(d<b)b=d;}return vec3(sqrt(a),sqrt(b),k);}
      float pool,rim,lay;`,
    color: `vec2 g=own.xz;float px=length(fwidth(g))+1e-5;float big=fbm(vec3(g*.0105+3.,1.)),mid=fbm(vec3(g*.065,4.));
      vec2 q=g*.62+.30*vec2(noise(vec3(g*1.1,2.)),noise(vec3(g*1.1,7.)))+.07*vec2(noise(vec3(g*5.,2.)),noise(vec3(g*5.,7.)));vec3 c=plate(q);
      float near=clamp(.34/px-.4,0.,1.),wide=.045+.05*noise(vec3(g*2.,3.));rim=(1.-smoothstep(wide*.3,wide+px*.7,c.y-c.x))*near;
      float g1=noise(vec3(g*22.,1.))*clamp(.05/px,0.,1.),g2=noise(vec3(g*95.,1.))*clamp(.011/px,0.,1.);
      pool=smoothstep(1.-wet-.045,1.-wet+.045,big*.62+mid*.38+.045*(c.z-.5));
      lay=rim*(.75+.5*g1)+.10*g1+.05*g2;float land=1.-pool*(1.-.55*smoothstep(.35,.8,rim));
      vec3 dry=mix(diffuseColor.rgb,${rgb(look.dirt)},clamp(.10+.34*(1.-smoothstep(.0,.6,c.x))*c.z*near+.38*(mid-.45)+.2*(big-.5),0.,.6))*(.86+.20*g1+.10*g2+.08*c.z);dry=mix(dry,vec3(.93,.91,.89),rim*.62);
      diffuseColor.rgb=mix(dry*vec3(.40,.42,.46),dry,land);pool=1.-land;`,
    rough: 'roughnessFactor=mix(.88,.25,pool);', normal: 'normal=bump(-vViewPosition,normal,lay*.030*(1.-pool),1.);',
  });
  const was = m.onBeforeCompile; m.onBeforeCompile = s => { was(s); s.fragmentShader = s.fragmentShader.replace('#include <opaque_fragment>', `
      {vec3 see=normalize(way);float c0=clamp(-see.y,0.,1.),shine=mix(.09,.97,pow(1.-c0,3.2));vec2 r=vec2(noise(vec3(own.xz*.9+t*.25,t*.5)),noise(vec3(own.xz*.9+9.,t*.5)))-.5;
      vec2 at=inMirror.xy/inMirror.w+(stir*mix(.030,.0035,pool)+r*.010*pool)*vec2(.6,1.);vec3 seen=min(texture2D(mirror,clamp(at,.001,.999)).rgb,vec3(1.05));
      outgoingLight=mix(outgoingLight,seen*vec3(.93,.95,.98),shine*mix(.22,1.,pool));}
      #include <opaque_fragment>`); };
  const rings = [0], P = [], I = [], N = 72; for (let r = .6; r < 42000; r *= 1.5) rings.push(r);
  rings.forEach(r => { for (let j = 0; j < N; j++) { const a = j / N * 2 * Math.PI; P.push(r * Math.cos(a), 0, r * Math.sin(a)); } }); for (let i = 0; i < rings.length - 1; i++) for (let j = 0; j < N; j++) { const a = i * N + j, b = i * N + (j + 1) % N; I.push(a, b, b + N, a, b + N, a + N); }
  const g = new T.BufferGeometry(); g.setAttribute('position', new T.Float32BufferAttribute(P, 3)); g.setIndex(I); g.setAttribute('normal', new T.Float32BufferAttribute(P.map((_, i) => i % 3 === 1 ? 1 : 0), 3));
  const mesh = new T.Mesh(g, m); mesh.receiveShadow = true; mesh.frustumCulled = false; return { mesh, u };
}
