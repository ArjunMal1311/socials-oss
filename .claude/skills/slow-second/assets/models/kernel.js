// A corn kernel that becomes a flake, as one body without a cut: a glassy shell in three pieces that tears along a ragged line, a leg of starch that comes
// out first and pushes off the pan, and foam that grows out of it bulb by bulb. ms is the clock of the film: it tears at 6.9, the leg is squeezed at 13.8,
// it jumps at 20.7, a second tear at 100, steam from 106. The flight is a real throw: a start speed and the pull of the earth, nothing else.
import * as T from 'three';
import { V, clamp, lerp, ease, along, random } from '../lens.js';
import { NOISE, sculpt } from '../stuff.js';
import { DEEP, G } from '../stage.js';

const B = 1.55, N = 144, TEAR = 6.9, SQUEEZE = 13.8, JUMP = 20.7, AGAIN = 100, STEAM = 106, UP = .0626, REST = .27, TURN = 490;

/** The shape of a whole kernel: a round crown, a narrow foot, flat, with the dent every kernel has. The same in the drawing code and here. */
const KERN = `
float egg(vec3 p,vec3 r){float a=length(p/r),b=length(p/(r*r));return a*(a-1.)/max(b,1e-4);}
float smin(float a,float b,float k){float h=max(k-abs(a-b),0.)/k;return min(a,b)-h*h*k*.25;}
float kern(vec3 p){float a=egg(p-vec3(0.,.10,0.),vec3(.385,.335,.265));vec3 q=p*vec3(1.,1.,1.22);float h=clamp((q.y+.02)/-.40,0.,1.),b=(length(q-vec3(0.,-.02-.40*h,0.))-mix(.265,.085,h))/1.12;
  float d=smin(a,b,.17);d=-smin(-d,length(p-vec3(.02,.70,.05))-.285,.10);d=-smin(-d,egg(p-vec3(0.,-.06,.335),vec3(.13,.30,.13)),.09);return d;}`;
const egg = (x, y, z, a, b, c) => { const p = Math.hypot(x / a, y / b, z / c), q = Math.hypot(x / a / a, y / b / b, z / c / c); return p * (p - 1) / Math.max(q, 1e-4); }, smin = (a, b, k) => { const h = Math.max(k - Math.abs(a - b), 0) / k; return Math.min(a, b) - h * h * k * .25; };
export const kern = (x, y, z) => { const h = clamp((y + .02) / -.40), d = smin(egg(x, y - .10, z, .385, .335, .265), (Math.hypot(x, y + .02 + .40 * h, z * 1.22) - lerp(.265, .085, h)) / 1.12, .17), e = -smin(-d, Math.hypot(x - .02, y - .70, z - .05) - .285, .10); return -smin(-e, egg(x, y + .06, z - .335, .13, .30, .13), .09); };

const CODE = `uniform mat4 hi;uniform sampler3D foam;uniform vec4 open;uniform float see,swell;${KERN}
vec3 lean(vec3 p,float c,float a){vec3 h=vec3(sin(c)*.13,-.27,cos(c)*.10),x=vec3(cos(c),0.,-sin(c));vec3 q=p-h;float k=cos(a),s=sin(a);return h+q*k+cross(x,q)*s+x*dot(x,q)*(1.-k);}
float leaf(vec3 p,float c,float a){vec3 q=lean(p,c,-a);float body=abs(kern(q)+.016)-.013,jag=.030*(noise(q*9.+c)-.5)+.012*(noise(q*31.+c)-.5);
  vec2 l=vec2(cos(c+1.047),-sin(c+1.047)),r=vec2(-cos(c-1.047),sin(c-1.047));float side=max(dot(q.xz,l),dot(q.xz,r))+jag+min(a,.10)*.16-.004;return max(max(body,side),-.36-q.y-.2);}
float shell(vec3 p){if(open.w<.5)return kern(p)-swell;return min(leaf(p,.55,open.x),min(leaf(p,2.644,open.y),leaf(p,4.739,open.z)));}
vec4 bulb(vec3 p){vec3 q=abs(p)-${B.toFixed(2)};float o=length(max(q,0.));vec4 b=texture(foam,clamp(p/${(2 * B).toFixed(2)}+.5,.004,.996));if(o>0.)b.r=max(b.r,o+.05);return b;}
float map(vec3 w){vec3 p=(hi*vec4(w,1.)).xyz;float f=length(p)-2.7;if(f>0.)return f+1.1;if(open.w<.5)return shell(p);return min(bulb(p).r,shell(p));}`;

const PAINT = `
float skinA(vec3 p){return .0060*noise(p*24.+3.*noise(p*9.))+.0030*noise(p*vec3(60.,22.,60.)+4.*noise(p*6.));}
float skinB(vec3 p){return .016*fbm(p*6.)+.0016*noise(p*vec3(52.,9.,52.));}
vec3 uneven(vec3 n,vec3 g,float k){g=g*mat3(hi);return normalize(n-k*(g-n*dot(g,n)));}
vec3 paint(vec3 w,vec3 n,vec3 v){vec3 p=(hi*vec4(w,1.)).xyz;vec4 b=open.w<.5?vec4(1.,1.,0.,0.):bulb(p);float h=shell(p);bool hull=h<b.r;vec3 c=vec3(0.),V=-v;
  if(!hull){float a=skinA(p),k=.004;n=uneven(n,vec3(skinA(p+vec3(k,0.,0.))-a,skinA(p+vec3(0.,k,0.))-a,skinA(p+vec3(0.,0.,k))-a)/k,.8);}else{float a=skinB(p),k=.004;n=uneven(n,vec3(skinB(p+vec3(k,0.,0.))-a,skinB(p+vec3(0.,k,0.))-a,skinB(p+vec3(0.,0.,k))-a)/k,.9);n=normalize(n+.04*(vec3(noise(p*vec3(38.,7.,38.)),noise(p*vec3(38.,7.,38.)+5.),noise(p*vec3(38.,7.,38.)+9.))-.5));}
  float nl=dot(n,sunL),sh=nl>0.?lit(w+n*.014,sunL,3.):0.,sk=max(dot(n,skyL),0.);if(sk>0.)sk*=lit(w+n*.014,skyL,1.6);
  float T=0.,s=.02+.05*jit,q=.045;for(int i=0;i<8;i++){T+=q*smoothstep(.01,-.03,map(w-n*.012+sunL*s));s+=q;q*=1.36;}
  float ao=clamp(map(w+n*.16)/.16,.12,1.);vec3 R=reflect(v,n);float F=pow(1.-max(dot(n,V),0.),5.);vec3 shine=R.y<0.?BODY*KEY*(.10+.22*exp(R.y*4.)):room(R),low=BODY*KEY*(.5-.5*n.y)*exp(-max(w.y,0.)*.7);
  if(hull){float skin=kern(p),up=smoothstep(-.44,-.26,p.y),st=noise(p*vec3(30.,4.,30.)),bl=fbm(p*5.);
    vec3 al=mix(vec3(.93,.72,.40),mix(vec3(.62,.17,.006),vec3(.95,.42,.030),.30+.55*st+.9*(bl-.45)),up);vec3 glass=mix(vec3(1.,.60,.24),vec3(1.,.30,.014),up);
    c=al*(KEY*max(nl,0.)*sh*.55+SOFT*sk*2.1+low*.8)+al*vec3(.62,.50,.40)*max(dot(n,normalize(vec3(.35,.45,.9))),0.)*.42*ao;
    c+=glass*KEY*exp(-T*(2.9-1.3*see))*(.21+.05*see)*(.6+.8*bl)*mix(1.,.45,sh*max(nl,0.));
    if(see>.01){mat3 m=mat3(hi);vec3 r=normalize(m*refract(v,n,.80)),g=vec3(0.);for(int i=0;i<9;i++){vec3 z=p+r*(.02+.055*(float(i)+jit));if(kern(z)>-.03)continue;vec2 k=cell(z*13.+vec3(0.,t*.10,0.));float live=.5+.5*sin(t*3.+40.*noise(floor(z*13.)));float drop=smoothstep(.36,.22,k.x),rim=drop*smoothstep(.14,.33,k.x);g+=(vec3(1.,.90,.66)*rim*(1.1+live)+vec3(1.,.55,.13)*drop*.25)*exp(-float(i)*.22);}c+=g*see*.44;}
    float scar=smoothstep(.085,.03,length(p-vec3(0.,-.50,0.)));c*=1.-.72*scar;vec3 hv=normalize(sunL-v);c+=KEY*.30*pow(max(dot(n,hv),0.),90.)*sh;c=mix(c,min(shine,vec3(3.)),.070+.50*F*ao);}
  else{float fold=b.g,old=smoothstep(.20,.02,abs(kern(p)+.02))*.6;vec3 al=mix(vec3(.86,.60,.26),vec3(.965,.915,.80),smoothstep(-.02,.30,fold));al=mix(al,vec3(.93,.70,.33),old*.55);al=mix(al,vec3(.60,.27,.045),smoothstep(.56,.74,noise(p*4.3+2.))*smoothstep(.55,.05,fold)*.75);al*=.95+.08*noise(p*11.);
    float wrap=clamp((nl+.25)/1.25,0.,1.);c=al*(KEY*(max(nl,0.)*.62+.10*wrap)*sh+SOFT*sk*2.0*mix(.6,1.,ao)+low*.55)+al*vec3(.70,.62,.52)*(max(dot(n,normalize(vec3(.35,.45,.9))),0.)*.72+.10)*ao;
    c+=mix(vec3(1.,.50,.16),vec3(1.,.74,.44),fold)*KEY*exp(-T*4.2)*.25*(1.-.6*sh*max(nl,0.));c+=min(shine,vec3(1.5))*(.012+.05*F)*ao;}
  return c;}`;

/** The bulbs of the finished flake, where the shell leaves room for them, and when each one swells. */
function bulbs(seed) {
  const r = random(seed), big = [[.10, .98, .12, .37], [.86, .56, .16, .36], [-.86, .52, .22, .39], [.22, .50, .86, .37], [-.14, .52, -.86, .38], [.72, -.06, .66, .31], [-.66, -.04, .70, .33], [-.62, -.02, -.72, .33], [.70, -.08, -.66, .31]], list = [];
  big.forEach(([x, y, z, q], i) => {
    const d = V(x, y, z).normalize(), far = .60 + .12 * r(), c = d.clone().multiplyScalar(far).add(V(0, .08, 0)), from = d.clone().multiplyScalar(.12).add(V(0, .10, 0)), at = [31, 25, 20, 23, 28, 36, 30, 34, 39][i];
    list.push({ from, c, r: q, at, long: 34 }); const kids = 5;
    for (let k = 0; k < kids; k++) { const a = (k + .5 * r()) / kids * 6.283, u = V(d.y, d.z, -d.x).cross(d).normalize(), w = d.clone().cross(u), tilt = .75 + .55 * r(), e = d.clone().multiplyScalar(Math.cos(tilt)).addScaledVector(u, Math.sin(tilt) * Math.cos(a)).addScaledVector(w, Math.sin(tilt) * Math.sin(a)); const size = .10 + .22 * r() ** 1.5; list.push({ from: c.clone().multiplyScalar(.5), c: c.clone().addScaledVector(e, q * (.92 + .26 * r())), r: size, at: at + 8 + 14 * r(), long: 26, up: i }); }
  });
  return list;
}

export function kernel(o = {}) {
  const list = bulbs(o.seed ?? 5), COUNT = list.length + 10, lobes = Array.from({ length: COUNT }, () => new T.Vector4(0, 0, 0, -9));
  const uniforms = { hi: { value: new T.Matrix4() }, foam: { value: null }, open: { value: new T.Vector4() }, see: { value: 0 }, swell: { value: 0 } };
  // the foam is worked out once for each moment, as a block of N x N x N distances on the graphics card
  const block = new T.WebGL3DRenderTarget(N, N, N, { type: T.HalfFloatType, format: T.RGBAFormat, minFilter: T.LinearFilter, magFilter: T.LinearFilter, depthBuffer: false }); uniforms.foam.value = block.texture;
  const slice = new T.ShaderMaterial({ depthTest: false, depthWrite: false, uniforms: { z: { value: 0 }, lobes: { value: lobes }, puffed: { value: 0 } }, vertexShader: 'varying vec2 u;void main(){u=uv;gl_Position=vec4(position.xy,0.,1.);}',
    fragmentShader: `varying vec2 u;uniform float z,puffed;uniform vec4 lobes[${COUNT}];${NOISE}${KERN}
      void main(){vec3 p=(vec3(u,z)-.5)*${(2 * B).toFixed(2)};vec3 q=p+puffed*(.085*(vec3(noise(p*3.1),noise(p*3.1+7.),noise(p*3.1+13.))-.5)+.030*(vec3(noise(p*8.),noise(p*8.+7.),noise(p*8.+13.))-.5))*2.;float d=kern(q)+.034,a=d,b=9.;
        for(int i=0;i<${COUNT};i++){vec4 l=lobes[i];if(l.w<.01)continue;float e=length(q-l.xyz)-l.w;if(e<a){b=a;a=e;}else b=min(b,e);d=smin(d,e,.030+.13*l.w);}
        vec2 c=cell(p*6.2+.7*noise(p*3.)),f=cell(p*13.+4.);float room=smoothstep(.0,.10,puffed)*smoothstep(-.02,.10,kern(p));d-=room*(.026*(.62-c.x)+.007*(.6-f.x));
        gl_FragColor=vec4(d,clamp((b-a)/.13,0.,1.)*(1.-.45*room*smoothstep(.50,.90,c.x)),0.,1.);}` });
  const flat = new T.Scene(), eye = new T.OrthographicCamera(-1, 1, 1, -1, 0, 1), quad = new T.Mesh(new T.PlaneGeometry(2, 2), slice); quad.frustumCulled = false; flat.add(quad);

  // how it lies, how it is thrown
  const crown = V(-.90, -.26, .16).normalize(), side = V(.10, .30, 1).addScaledVector(crown, -V(.10, .30, 1).dot(crown)).normalize(), LIE = new T.Quaternion().setFromRotationMatrix(new T.Matrix4().makeBasis(crown.clone().cross(side), crown, side)), axis = V(.20, .12, -1).normalize();
  const foot = V(-.30, -DEEP + .11, .07), low = [[TEAR, REST], [8.6, REST + .05], [12.4, .82], [SQUEEZE + 1.2, .68]], from = SQUEEZE + 1.2, pull = UP / (JUMP - from), at20 = .68 + .5 * pull * (JUMP - from) ** 2, floor = o.floor ?? .80;
  const height = ms => { if (ms <= from) return along(low, ms); if (ms <= JUMP) return .68 + .5 * pull * (ms - from) ** 2; const a = ms - JUMP, y = at20 + UP * a - .5 * G * a * a, land = JUMP + (UP + Math.sqrt(UP * UP + 2 * G * (at20 - floor))) / G; if (ms < land) return y; const b = ms - land, v = .005, one = 2 * v / G; return floor + (b < one ? v * b - .5 * G * b * b : 0); };
  const spin = ms => { const a = ms - JUMP, end = 1 - Math.exp(-(121 - JUMP) / 60); return ms < TEAR ? 0 : ms < JUMP ? 14 * ease((ms - 9) / (JUMP - 9)) : 14 + (TURN - 14) * (1 - Math.exp(-Math.min(a, 118) / 60)) / end; };
  const M = new T.Matrix4(), q = new T.Quaternion(), S = V(1, 1, 1), place = (ms, to = M) => to.compose(V(0, height(ms), 0).add(V(.0016 * Math.max(0, ms - JUMP), 0, 0)), q.setFromAxisAngle(axis, spin(ms) * Math.PI / 180).multiply(LIE), S);
  const root = V(-.02, .20, .05), tipAt = ms => foot.clone().applyMatrix4(place(Math.min(ms, JUMP), new T.Matrix4()).invert());
  let last = null;
  function grow(ms) {
    let most = 0; list.forEach((l, i) => { const a = clamp((ms - l.at) / l.long), g = a <= 0 ? 0 : 1 - (1 - a) ** 2.4, more = 1 + (i % 7 === 2 ? .16 * ease((ms - AGAIN) / 9) : 0); const c = l.from.clone().lerp(l.c, g); lobes[i].set(c.x, c.y, c.z, g < .01 ? -9 : l.r * (.25 + .75 * g) * more); most = Math.max(most, g); });
    const g = ease((ms - TEAR) / (SQUEEZE - 1.6 - TEAR)), press = Math.exp(-(((ms - SQUEEZE - .8) / 2.6) ** 2)), tip = tipAt(ms), end = root.clone().lerp(tip, g * (ms > JUMP ? 1 + .16 * ease((ms - JUMP) / 20) : 1)), bend = V(.05, 0, .06).multiplyScalar(press);
    for (let k = 0; k < 10; k++) { const u = k / 9, c = root.clone().lerp(end, u).addScaledVector(bend, Math.sin(u * 3.14)), R = (.115 + .085 * (1 - u) ** 3 + .040 * u ** 5 + .012 * Math.sin(k * 2.4)) * (.45 + .55 * g) * (1 + .26 * press * ease(u * 2)) * (1 + .20 * ease((ms - 30) / 40)); lobes[list.length + k].set(c.x, c.y, c.z, ms < TEAR ? -9 : R); }
    slice.uniforms.puffed.value = clamp((ms - TEAR) / 30);
  }
  return {
    code: CODE, paint: PAINT, uniforms, kick: { ms: JUMP, x: foot.x, z: foot.z },
    build(stage) {
      const hero = new T.Mesh(new T.BoxGeometry(2 * B, 2 * B, 2 * B), stage.shader('varying vec3 w;void main(){w=(modelMatrix*vec4(position,1.)).xyz;gl_Position=projectionMatrix*viewMatrix*vec4(w,1.);}', `varying vec3 w;uniform mat4 projectionMatrix;${CODE}${stage.SHADE}${PAINT}
        float hull(vec3 p){float d=map(p);return under>.5?max(d,.001-p.y):d;}
        void main(){vec3 o=cameraPosition,d=normalize(w-o),lo=(hi*vec4(o,1.)).xyz,ld=mat3(hi)*d,a=(-vec3(${B.toFixed(2)})-lo)/ld,b=(vec3(${B.toFixed(2)})-lo)/ld,n0=min(a,b),n1=max(a,b);float s=max(max(n0.x,max(n0.y,n0.z)),.05),end=min(n1.x,min(n1.y,n1.z)),e=1.;bool hit=false;
          for(int i=0;i<130;i++){e=hull(o+d*s);if(e<.0011){hit=true;break;}s+=max(e*.86,.0045);if(s>end)break;}if(!hit)discard;vec3 p=o+d*s;if(under<.5&&p.y<-.002)discard;
          vec3 l=(hi*vec4(p,1.)).xyz;float g=(open.w>.5&&bulb(l).r<shell(l))?.016:.005;vec2 k=vec2(1.,-1.)*g;vec3 n=normalize(k.xyy*map(p+k.xyy)+k.yyx*map(p+k.yyx)+k.yxy*map(p+k.yxy)+k.xxx*map(p+k.xxx));
          gl_FragColor=vec4(paint(p,n,d),1.);vec4 c=projectionMatrix*viewMatrix*vec4(p,1.);gl_FragDepth=clamp(c.z/c.w*.5+.5,0.,1.);}`, uniforms, { side: T.BackSide }));
      hero.frustumCulled = false; hero.matrixAutoUpdate = false; stage.scene.add(hero); this.hero = hero;
      // the ones that wait: whole kernels round about, in the same oil
      const g = sculpt(kern, [-.45, -.55, -.35], [.45, .5, .35], .026), r = random(23), more = new T.InstancedMesh(g, stage.shader('varying vec3 w,n,own;void main(){vec4 p=modelMatrix*instanceMatrix*vec4(position,1.);w=p.xyz;own=position;n=normalize(mat3(instanceMatrix)*normal);gl_Position=projectionMatrix*viewMatrix*p;}',
        `varying vec3 w,n,own;void main(){if(w.y<0.)discard;vec3 v=normalize(w-cameraPosition),m=normalize(n),R=reflect(v,m);float up=smoothstep(-.44,-.26,own.y),st=noise(own*vec3(30.,4.,30.)),F=pow(1.-max(dot(m,-v),0.),5.),nl=dot(m,sunL);vec3 al=mix(vec3(.93,.72,.40),mix(vec3(.80,.27,.012),vec3(.98,.50,.045),.35+.6*st),up);
          vec3 c=al*(KEY*max(nl,0.)*.55+SOFT*max(dot(m,skyL),0.)*1.7+BODY*KEY*.3)+al*vec3(.62,.50,.40)*max(dot(m,normalize(vec3(.35,.45,.9))),0.)*.35+vec3(1.,.40,.035)*KEY*.30*pow(max(dot(v,SUN)*.5+.5,0.),2.)*exp(-1.6*max(-nl,0.));c=mix(c,R.y<0.?BODY*KEY*.2:room(R),.05+.8*F);gl_FragColor=vec4(c,1.);}`), (o.others || []).length || 1);
      const X = new T.Matrix4(), e = new T.Euler(), z = new T.Quaternion(); (o.others || []).forEach(([x, k, turn], i) => { e.set(-1.25 + .5 * r(), turn ?? r() * 6.3, .4 * (r() - .5), 'YXZ'); X.compose(V(x, .06 + .05 * r(), k), z.setFromEuler(e), V(1, 1, 1).multiplyScalar(.92 + .16 * r())); more.setMatrixAt(i, X); }); more.frustumCulled = false; if ((o.others || []).length) stage.scene.add(more);
    },
    pose(ms, t, R) {
      if (R && (last === null || Math.abs(ms - last) > .004)) { last = ms; grow(ms); if (ms >= TEAR) for (let i = 0; i < N; i++) { slice.uniforms.z.value = (i + .5) / N; R.setRenderTarget(block, i); R.render(flat, eye); } }
      const shake = ms < TEAR ? .0035 * (1 + ms * .35) : 0; place(ms); M.elements[12] += shake * Math.sin(t * 31); M.elements[13] += shake * Math.sin(t * 37 + 1); this.hero.matrix.copy(M); this.hero.matrixWorld.copy(M); uniforms.hi.value.copy(M).invert();
      const p = k => ease((ms - k[0]) / k[1]) * k[2]; uniforms.open.value.set(p([TEAR, 5.5, .30]) + p([24, 34, 1.35]), p([TEAR + .5, 7, .20]) + p([30, 34, 1.55]), p([TEAR, 4, .55]) + p([18, 30, 1.25]), ms >= TEAR ? 1 : 0); uniforms.swell.value = .010 * ease(ms / TEAR);
    },
    set see(x) { uniforms.see.value = x; },
    foot(ms) { return { x: -.02, z: .02, r: .30, on: 1 - ease((ms - 9) / 6) }; },
    at: ms => V(0, height(ms), 0).add(V(.0016 * Math.max(0, ms - JUMP), 0, 0)),
    /** Steam: a breath when the shell tears, then the real thing, one pocket after the other. */
    jets(ms, t = 0) {
      place(ms); const out = [], add = (at, d, s, long, strong, wide = .30) => { const a = ms - at; if (a <= 0) return; const p = V(...d).normalize(), w = p.clone().transformDirection(M); out.push({ at: p.multiplyScalar(s).add(V(0, .08, 0)).applyMatrix4(M), way: w, age: a, long: long * (1 - Math.exp(-a / 5.5)), strong: strong * Math.min(1, a / 1.2) * Math.exp(-Math.max(0, a - 12) / 16), r: .05, wide }); };
      add(STEAM, [.55, .85, .5], .62, 3.1, 2.9); add(STEAM + .8, [-.5, .8, .55], .60, 2.7, 2.4); add(110, [.1, .55, -.9], .62, 3.0, 2.7); add(110.6, [.95, .15, .1], .60, 2.6, 2.1); add(115, [-.95, .20, -.15], .62, 2.9, 2.6); add(121, [.15, .95, .1], .75, 2.9, 2.4);
      if (ms > 138) for (const [x, z, k] of [[-.35, .1, 0], [.4, -.2, 3]]) out.push({ at: this.at(ms).add(V(x, .75, z)), way: V(.12, 1, 0).normalize(), age: t * 4 + k, long: 2.4, strong: .55 * ease((ms - 138) / 18), r: .24, wide: .20 });
      return out;
    },
  };
}
export const MODELS = { kernel };
