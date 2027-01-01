// The stage for every blink: a dark kitchen far behind, one strong lamp from the back, a pan with hot oil (or a wet table), drops that hang in the air and
// steam that the lamp shines through. A subject brings `code` with float map(vec3 p), the distance to its surface, and the stage lets it cast shadows,
// sink into the oil and shine back in it. Lengths are centimetres, the oil lies at height 0, the pan below it at -DEEP.
import * as T from 'three';
import { V, U, clamp, random } from './lens.js';
import { NOISE, turned } from './stuff.js';

export const DEEP = .15, G = 9.81e-4;                    // cm for every millisecond, twice: the real pull of the earth
const vec = a => `vec3(${a.map(x => (+x).toFixed(4)).join(',')})`, rgb = c => { const q = new T.Color(c); return [q.r, q.g, q.b]; };
export const LOOKS = {
  oil: { lamp: [172, 34], key: '#ffd9a8', power: 4.6, soft: '#d3cdc6', fill: .62, tint: [.5, 2.6, 9.5], body: [.62, .25, .022], floor: [.050, .036, .026], lights: ['#ffb060', '#ff8a3c', '#ffd9a0', '#ff6a3a', '#8fd0ff'], wall: '#3a2518' },
  ice: { lamp: [168, 30], key: '#e6efff', power: 6.4, soft: '#a9bce0', fill: 1.05, tint: [2.2, 1.0, .5], body: [.03, .07, .12], floor: [.020, .028, .042], lights: ['#7fb4ff', '#ffc27a', '#b9d8ff', '#ff8f5a', '#6fe0d8'], wall: '#141d30' },
};
export const toLamp = ([round, up]) => { const a = round * Math.PI / 180, b = up * Math.PI / 180; return V(Math.sin(a) * Math.cos(b), Math.sin(b), Math.cos(a) * Math.cos(b)); };

/** The room in every direction: used for the background, for all that shines and for what is seen through a drop. Its lamps are far out of focus on purpose. */
function room(look, sun, seed = 11) {
  const r = random(seed), spots = Array.from({ length: 30 }, (_, i) => { const a = (i + .2 + .6 * r()) / 30 * 2 * Math.PI, e = .03 + .34 * r() ** 1.4, s = .026 + .040 * r(), c = rgb(look.lights[r() * look.lights.length | 0]), k = .5 + 1.7 * r() ** 2; return `c+=${vec(c.map(x => x * k))}*spot(d,${vec([Math.sin(a) * Math.cos(e), Math.sin(e), Math.cos(a) * Math.cos(e)])},${s.toFixed(4)});`; }).join('');
  const wall = rgb(look.wall), key = rgb(look.key);
  return `const vec3 SUN=${vec(sun.toArray())},KEY=${vec(key.map(x => x * look.power))},SOFT=${vec(rgb(look.soft).map(x => x * look.fill))},TINT=${vec(look.tint)},BODY=${vec(look.body)};
  float spot(vec3 d,vec3 c,float r){float a=distance(d,c);return smoothstep(r,r*.80,a)*(.66+.34*smoothstep(.3*r,.9*r,a));}
  vec3 room(vec3 d){float e=d.y,az=atan(d.x,d.z),q=max(dot(d,SUN),0.);
    vec3 c=${vec(wall)}*(.16+.75*exp(-abs(e-.16)*4.5)*(.6+.4*sin(az*3.+1.)));
    c+=${vec(wall)}*1.3*smoothstep(.105,.135,e)*smoothstep(.215,.185,e)*(.45+.55*smoothstep(-.2,.5,sin(az*11.+.6*sin(az*5.))));
    c*=1.-.65*smoothstep(.085,.10,e)*smoothstep(.125,.11,e);c*=.35+.65*smoothstep(-.06,.03,e);
    ${spots}
    c+=KEY*(1.5*smoothstep(.962,.988,q)+.10*pow(q,9.)+.030*pow(q,3.));
    float w=abs(az-1.15);c+=SOFT*1.5*smoothstep(.42,.30,w)*smoothstep(.16,.26,e)*smoothstep(.86,.70,e);
    w=abs(az+.75);c+=vec3(1.,.72,.46)*.85*smoothstep(.40,.24,w)*smoothstep(.34,.46,e)*smoothstep(.92,.80,e);
    return c;}`;
}

const LIGHT = 'uniform vec3 sunL,skyL;uniform float t,ms,jit,under;';
const SHADE = `
  float lit(vec3 p,vec3 l,float far){float s=.018;for(int i=0;i<22;i++){float d=map(p+l*s);if(d<.0016)return 0.;s+=max(d*.92,.012);if(s>far)break;}return 1.;}`;
const quiet = 'float map(vec3 p){return 1e3;}';

/** Builds everything around the subject. hero: { code, uniforms } or nothing; o: "place" of the scene file. */
export function stage(o, hero, seed = 7) {
  const look = { ...LOOKS[o.look || 'oil'], ...(o.colors || {}) }, sun = toLamp(o.lamp || look.lamp), ROOM = room(look, sun, o.room ?? 11), map = hero?.code || quiet, scene = new T.Scene(), r = random(seed);
  const shader = (vertex, fragment, uniforms = {}, more = {}) => new T.ShaderMaterial({ vertexShader: vertex, fragmentShader: LIGHT + NOISE + ROOM + fragment, uniforms: { ...U, ...uniforms }, ...more });

  const dome = new T.Mesh(new T.SphereGeometry(1, 48, 32), shader('varying vec3 d;void main(){d=position;vec4 p=projectionMatrix*vec4(mat3(viewMatrix)*position,1.);gl_Position=p.xyww;}', 'varying vec3 d;void main(){vec3 c=room(normalize(d));if(under>.5)c=min(c,vec3(2.4,1.45,.72)*dot(KEY,vec3(.08)));gl_FragColor=vec4(c,1.);}', {}, { side: T.BackSide, depthWrite: false })); dome.frustumCulled = false; dome.renderOrder = -10; scene.add(dome);

  // the pan: a low rim, used, with the lamps in it
  const wide = o.pan ?? 11.5;
  if (o.pan !== 0) scene.add(new T.Mesh(turned([[wide, -DEEP], [wide + .25, .25], [wide + .8, 1.15], [wide + 1.05, 1.5], [wide + 1.25, 1.52], [wide + 1.2, 1.3], [wide + .6, -.2]], 160), shader('varying vec3 w,n;void main(){w=(modelMatrix*vec4(position,1.)).xyz;n=normal;gl_Position=projectionMatrix*viewMatrix*vec4(w,1.);}',
    `varying vec3 w,n;void main(){if(under>.5&&w.y<0.)discard;vec3 v=normalize(w-cameraPosition),m=normalize(n);if(dot(m,v)>0.)m=-m;float g=fbm(vec3(atan(w.x,w.z)*40.,w.y*9.,1.));vec3 r=reflect(v,normalize(m+.25*(g-.5)));
      gl_FragColor=vec4(${vec(look.floor)}*(.4+g)*(.35+KEY*.22*max(dot(m,SUN),0.))+min(room(r),vec3(.9))*(.10+.14*g),1.);}`, {}, { side: T.DoubleSide })));

  // the oil: it mirrors the scene, bends the light to the pan below, climbs up whatever stands in it, and rings run over it after a kick
  const near = (o.others ?? []).map(q => new T.Vector4(q[0], q[1], .30, 0)); while (near.length < 14) near.push(new T.Vector4(99, 99, .1, 0));
  const u = { mirror: { value: null }, mirrorAt: { value: new T.Matrix4() }, ring: { value: new T.Vector4(0, 0, 0, 0) }, near: { value: near } };
  const oil = new T.Mesh(new T.CircleGeometry(wide + .22, 96).rotateX(-Math.PI / 2), shader('uniform mat4 mirrorAt;varying vec3 w;varying vec4 m;void main(){w=position;m=mirrorAt*vec4(w,1.);gl_Position=projectionMatrix*viewMatrix*vec4(w,1.);}', `
    varying vec3 w;varying vec4 m;uniform sampler2D mirror;uniform vec4 ring,near[14];${map}${SHADE}${hero?.paint || 'vec3 paint(vec3 p,vec3 n,vec3 v){return vec3(0.);}'}
    float high(vec2 p){float h=.024*noise(vec3(p*1.2,t*.35))+.0065*noise(vec3(p*3.7+4.,t*.6))+.0016*noise(vec3(p*13.,t*1.1));
      float r=length(p-ring.xy),q=r-ring.z*.030;h+=ring.w*.030*exp(-q*q*5.)*sin(q*15.)/(1.+r*.9);
      h+=.060*exp(-max(map(vec3(p.x,0.,p.y)),0.)*13.);for(int i=0;i<14;i++)h+=.050*exp(-max(length(p-near[i].xy)-near[i].z,0.)*12.);return h;}
    void main(){vec3 v=normalize(w-cameraPosition);float far=length(w-cameraPosition),e=.010+far*.0012,h=high(w.xz);vec3 n=normalize(vec3(h-high(w.xz+vec2(e,0.)),e,h-high(w.xz+vec2(0.,e))));
      vec2 at=m.xy/m.w+vec2(n.x,-n.z)*vec2(.30,.24)*clamp(7./far,.25,1.);vec3 seen=min(texture2D(mirror,clamp(at,.002,.998)).rgb,vec3(7.));
      float c0=max(-dot(v,n),0.),F=.040+.96*pow(1.-c0,5.);vec3 r=refract(v,n,.68),c=vec3(0.);float deep=${DEEP.toFixed(3)}/max(-r.y,.25),s=.004;bool hit=false;
      if(map(w)<.5)for(int i=0;i<20;i++){float d=map(w+r*s);if(d<.002){hit=true;break;}s+=max(d*.9,.004);if(s>deep)break;}
      vec3 q=w+r*(hit?s:deep);
      if(hit){vec2 g=vec2(.012,0.);vec3 k=normalize(vec3(map(q+g.xyy)-map(q-g.xyy),map(q+g.yxy)-map(q-g.yxy),map(q+g.yyx)-map(q-g.yyx)));c=paint(q,k,r);deep=s;}
      else{float a=fbm(vec3(q.xz*2.3,1.)),b=noise(vec3(q.xz*17.,2.)),k=length(q.xz);vec3 f=${vec(look.floor)}*(.35+1.5*a*a+.35*b)*(1.+.25*sin(k*70.+4.*a));f=mix(f,f*.35,smoothstep(.60,.72,fbm(vec3(q.xz*.9,7.))));
        float sh=lit(q,sunL,3.2);for(int i=0;i<14;i++)sh*=1.-.85*smoothstep(.34,.12,length(q.xz-near[i].xy+sunL.xz*.22));
        vec2 z=q.xz*2.1+.5*vec2(noise(vec3(q.xz*1.6,t*.3)),noise(vec3(q.xz*1.6+9.,t*.3)));float w1=1.-abs(2.*noise(vec3(z*1.6,t*.35))-1.),w2=1.-abs(2.*noise(vec3(z*2.7+5.,t*.45))-1.),web=pow(w1,9.)*.9+pow(w2,10.)*.7;
        float ao=clamp(map(q+vec3(0.,.12,0.))/.16,.15,1.);c=f*(KEY*sunL.y*sh*(.45+2.6*web)+SOFT*2.*skyL.y*ao);c+=BODY*(KEY*(.030+.17*web)*sh*sunL.y+SOFT*.045*ao);}
      c*=exp(-TINT*deep*1.6);c=mix(c,seen,F);gl_FragColor=vec4(c,1.);}`, { ...u, ...(hero?.uniforms || {}) }));
  oil.frustumCulled = false; if (o.pan !== 0) scene.add(oil);

  // bubbles: a froth around whatever stands in the oil, always a few that just burst
  const ball = new T.SphereGeometry(1, 22, 16), many = (n, m, order = 0) => { const q = new T.InstancedMesh(ball, m, Math.max(1, n)); q.count = n; q.frustumCulled = false; q.renderOrder = order; scene.add(q); return q; }, INST = 'varying vec3 w,n;void main(){vec4 p=modelMatrix*instanceMatrix*vec4(position,1.);w=p.xyz;n=normalize(mat3(instanceMatrix)*normal);gl_Position=projectionMatrix*viewMatrix*p;}';
  const foam = o.bubbles ?? 210, froth = many(foam, shader(INST, `varying vec3 w,n;void main(){if(w.y<.002)discard;vec3 v=normalize(w-cameraPosition),m=normalize(n);float c0=max(-dot(m,v),0.),F=.05+.95*pow(1.-c0,3.4);
      vec3 c=room(reflect(v,m))*F*.95+BODY*KEY*(.05+.40*pow(1.-c0,2.5)*(.35+.65*max(dot(v,SUN),0.)));gl_FragColor=vec4(c,.10+.55*F);}`, {}, { transparent: true, depthWrite: false, blending: T.CustomBlending, blendSrc: T.OneFactor, blendDst: T.OneMinusSrcAlphaFactor }), 3);
  const spots = [[0, 0], ...(o.others ?? [])], cells = Array.from({ length: foam }, (_, i) => { const own = i < foam * .55, s = own ? [0, 0] : spots[1 + (r() * (spots.length - 1) | 0)] || [0, 0], a = r() * 6.283, d = own ? .02 + .30 * r() ** 1.6 : .30 + .30 * r() ** 2; return { own, s, a, d, r: .016 + .050 * r() ** 2.4, p: r(), k: .10 + .22 * r() }; });

  // drops: thrown in bursts, then only the pull of the earth; far out of focus the fine mist takes over from them. What a drop shows is the room upside down, as in a real one
  const flying = []; for (const b of o.drops || []) for (let i = 0; i < (b.n ?? 30); i++) { const a = b.around ? (b.around[0] + (b.around[1] - b.around[0]) * r()) * Math.PI / 180 : r() * 6.283, w = (b.wide ?? .5) * Math.sqrt(r()), s = (b.speed ?? .06) * (.45 + .75 * r()), y = Math.sqrt(1 - Math.min(.96, w * w)), at = b.at ?? [0, 0, 0], sp = b.spread ?? .25;
    flying.push({ at: V(at[0] + (r() - .5) * 2 * sp, at[1], at[2] + (r() - .5) * 2 * sp), v: V(Math.sin(a) * w * s, y * s, Math.cos(a) * w * s), ms: b.ms + (b.long ?? 0) * r(), r: (b.big ?? .045) * (.22 + .78 * r() ** 2.2), wob: r() * 6.3 }); }
  const rain = many(flying.length, shader(INST, `varying vec3 w,n;void main(){if(under>.5&&w.y<0.)discard;vec3 v=normalize(w-cameraPosition),m=normalize(n),r=refract(v,m,.68);float len=-2.*dot(m,r);vec3 m2=normalize(m+r*len),o=refract(r,-m2,1.47);if(dot(o,o)<.01)o=reflect(r,-m2);
      float c0=max(-dot(m,v),0.),F=.04+.96*pow(1.-c0,5.);vec3 through=(o.y<0.?BODY*KEY*(.10+.30*exp(o.y*5.)):room(o))*exp(-TINT*len*.075),c=through*(1.-F)+room(reflect(v,m))*F;gl_FragColor=vec4(c,1.);}`));

  // the finest drops: mist that only shows because the lamp stands behind it
  const fine = o.mist ?? 260, quad = new T.InstancedBufferGeometry(); { const g = new T.PlaneGeometry(2, 2); quad.index = g.index; quad.attributes.position = g.attributes.position; const P = []; for (let i = 0; i < fine; i++) P.push((r() - .5) * 13, .1 + 6.5 * r() ** 1.3, (r() - .5) * 13, r()); quad.setAttribute('at', new T.InstancedBufferAttribute(new Float32Array(P), 4)); quad.instanceCount = fine; }
  const focus = { value: 6 }, open = { value: .1 }, mist = new T.Mesh(quad, shader(`attribute vec4 at;uniform float t,focus,open;varying vec2 q;varying float a;varying vec3 way;void main(){vec3 p=at.xyz+vec3(sin(t*.5+at.w*40.),.0,cos(t*.4+at.w*70.))*.10+vec3(0.,mod(t*.10*(at.w-.3),1.),0.);way=p-cameraPosition;vec4 c=viewMatrix*vec4(p,1.);float z=-c.z,coc=open*abs(z/focus-1.),r=.0060+.0075*at.w,s=max(r,coc*.34);a=min(1.,r*r/(s*s))*smoothstep(1.2,2.4,z);q=position.xy;c.xy+=position.xy*s;gl_Position=projectionMatrix*c;}`,
    'varying vec2 q;varying float a;varying vec3 way;void main(){float d=dot(q,q);if(d>1.||under>.5)discard;float s=max(dot(normalize(way),SUN),0.);gl_FragColor=vec4(KEY*(.10+.9*s*s*s)*a*(1.-d)*.85,0.);}', { focus, open }, { transparent: true, depthWrite: false, blending: T.CustomBlending, blendSrc: T.OneFactor, blendDst: T.OneFactor })); mist.frustumCulled = false; mist.renderOrder = 5; if (fine) scene.add(mist);

  // steam: a real cloud in the room. A jet: { at, way, age, long, strong, wide }
  const N = 48, data = new Uint8Array(N ** 3), q = random(91); for (let i = 0; i < data.length; i++) data[i] = q() * 256; const vol = new T.Data3DTexture(data, N, N, N); Object.assign(vol, { format: T.RedFormat, minFilter: T.LinearFilter, magFilter: T.LinearFilter, wrapS: T.RepeatWrapping, wrapT: T.RepeatWrapping, wrapR: T.RepeatWrapping, unpackAlignment: 1, needsUpdate: true });
  const jets = { value: Array.from({ length: 8 }, () => new T.Vector4()) }, ways = { value: Array.from({ length: 8 }, () => new T.Vector4()) }, ages = { value: Array.from({ length: 8 }, () => new T.Vector4()) }, count = { value: 0 }, haze = { value: o.steam ?? .014 };
  const air = { uniforms: { vol: { value: vol }, jets, ways, ages, count, haze }, code: `uniform float t,ms,jit;uniform sampler3D vol;uniform vec4 jets[8],ways[8],ages[8];uniform int count;uniform float haze;
    ${ROOM.split('float spot(')[0]}
    float puff(vec3 p){p/=${N}.;return texture(vol,p).r*.52+texture(vol,p*2.13+.31).r*.28+texture(vol,p*4.41+.77).r*.20;}
    vec4 air(vec3 o,vec3 d,float far,float j){float a=.6,b=min(far,15.),ds=(b-a)/9.,T=1.,q=max(dot(d,SUN),0.),ph=.09+.50*pow(q,2.5)+.16*(1.-abs(dot(d,SUN)));vec3 L=vec3(0.);
      for(int i=0;i<9;i++){vec3 p=o+d*(a+ds*(float(i)+j));if(p.y<0.)break;vec3 k=p*vec3(1.1,.62,1.1)+vec3(0.,-t*.55,0.);float den=haze*smoothstep(.47,.70,puff(k+1.6*puff(k*.6+7.)))*exp(-p.y*.17)*smoothstep(0.,.6,p.y);
        for(int n=0;n<count;n++){vec3 g=p-jets[n].xyz;float s=dot(g,ways[n].xyz),w=jets[n].w+max(s,0.)*ways[n].w;if(s<-.1||s>ages[n].y*1.3)continue;float r=length(g-ways[n].xyz*s)/w;if(r>2.2)continue;
          float e=puff(g*7./(1.+.35*s)-ways[n].xyz*ages[n].x*.9+float(n)*5.);den+=ages[n].z*exp(-r*r*1.5)*smoothstep(-.05,.08,s)*smoothstep(ages[n].y*1.25,ages[n].y*.45,s)/(1.+s*1.5)*smoothstep(.34,.66,e+.16*(1.-r));}
        float x=den*ds;L+=T*x*ph*KEY;T*=exp(-x*.55);}
      return vec4(L,T);}` };

  const M = new T.Matrix4(), Q = new T.Quaternion(), S = V(), P = V(), X = V(0, 1, 0), none = new T.Matrix4().makeScale(0, 0, 0);
  /** ms: the time of the blink; t: the time of the film. foot: where the subject stands in the oil: { x, z, r, on } */
  function pose(ms, t, v, foot = { x: 0, z: 0, r: .4, on: 1 }, kick = null) {
    focus.value = v.focus; open.value = v.lens;
    for (let i = 0; i < foam; i++) { const c = cells[i], p = (c.p + t * c.k + (c.own ? ms * .012 : 0)) % 1, on = c.own ? foot.on : 1, k = c.r * Math.sqrt(p) * (p > .97 ? 0 : 1) * on, R = c.own ? foot.r + c.d : c.d; if (k < .003) { froth.setMatrixAt(i, none); continue; } M.compose(P.set(c.s[0] + (c.own ? foot.x + Math.sin(c.a) * R * 1.22 : Math.sin(c.a) * R), k * .12, c.s[1] + (c.own ? foot.z : 0) + Math.cos(c.a) * R * .85), Q.identity(), S.set(k, k * .82, k)); froth.setMatrixAt(i, M); } froth.instanceMatrix.needsUpdate = true;
    flying.forEach((d, i) => { const a = ms - d.ms, y = d.at.y + d.v.y * a - .5 * G * a * a; if (a < 0 || y < -d.r) { rain.setMatrixAt(i, none); return; } const w = 1 + .16 * Math.sin(a * .5 + d.wob) * Math.exp(-a * .012); P.set(d.at.x + d.v.x * a, y, d.at.z + d.v.z * a); const far = P.distanceTo(v.pos) / v.focus, near = Math.min(clamp(far * 5 - 2.6), clamp(1 - (far - 1.32) * 5)); X.copy(d.v); X.y -= G * a; Q.setFromUnitVectors(S.set(0, 1, 0), X.normalize()); M.compose(P, Q, S.set(d.r / Math.sqrt(w), d.r * w, d.r / Math.sqrt(w)).multiplyScalar(Math.max(near, 1e-4))); rain.setMatrixAt(i, M); }); rain.instanceMatrix.needsUpdate = true;
    if (kick && ms > kick.ms) u.ring.value.set(kick.x, kick.z, ms - kick.ms, clamp((ms - kick.ms) / 4) * Math.exp(-(ms - kick.ms) / 70)); else u.ring.value.w = 0;
  }
  const blow = list => { count.value = Math.min(8, list.length); list.slice(0, 8).forEach((j, i) => { jets.value[i].set(j.at.x, j.at.y, j.at.z, j.r ?? .06); ways.value[i].set(j.way.x, j.way.y, j.way.z, j.wide ?? .32); ages.value[i].set(j.age, j.long, j.strong, 0); }); };
  return { scene, look, sun, air, shader, ROOM, SHADE, oil: o.pan !== 0 ? { mesh: oil, u } : null, pose, blow, haze };
}
