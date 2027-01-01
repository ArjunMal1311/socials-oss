// The cloud tops of Jupiter, seen by somebody who falls into them. The clouds are a landscape of heights: white anvils over ochre valleys, drawn out by the wind.
// Lengths are kilometres. "fall" is the height above the level where the pressure is one bar, and the ground curves away with Jupiter's true radius.
import * as T from 'three';
import { NOISE, screenPass, faces } from 'kit/lens.js';
import { spaced } from 'kit/true.js';

const FIELD = NOISE + `varying vec2 u;
float tile(vec2 p,float n,float s){vec2 a=p*6.2831853;return fbm(vec3(cos(a.x)*n+s,sin(a.x)*n,cos(a.y)*n*2.2)+vec3(0.,sin(a.y)*n*2.2,s));}
void main(){vec2 p=u;float a=tile(p,.55,1.),b=tile(p,.9,5.);p+=vec2(.10,.028)*(vec2(a,b)-.5)*2.;float c=tile(p+vec2(.0,.03)*(b-.5),1.7,9.),d=tile(p,4.2,14.),e=tile(p*1.+.02*(c-.5),9.,21.);
  float hi=pow(smoothstep(.22,.80,c*.62+d*.26+e*.12),1.35),belt=.5+.5*sin(6.2831853*(u.y*3.+.22*(a-.5)+.10*(c-.5)));gl_FragColor=vec4(hi,belt,d,e);}`;

const LOOK = NOISE + `varying vec2 u;uniform sampler2D field;uniform vec3 fx,fy,fz,sun,io;uniform mat3 eye;uniform float h,wide,asp,t,lit,far;uniform vec2 jit;uniform int face;
const float R=71492.,SIZE=5200.;
vec4 map(vec2 p,float l){return textureLod(field,p/SIZE+.5,l);}
float top(vec2 p,float l){vec4 m=map(p,l);return -78.+96.*m.x+7.*(m.w-.5)-dot(p,p)/(2.*R);}
float cloud(vec3 p,float l){return p.y-top(p.xz,l)-(l<1.4?5.*(fbm(vec3(p.xz*.055,p.y*.09+t*.02))-.5)*(1.-smoothstep(.1,1.4,l)):0.);}
void main(){vec3 c;if(face<0){vec2 p=(u*2.-1.+jit)*vec2(asp,1.)*wide;float q=dot(p,p);c=vec3(2.*p,q-1.)/(1.+q);}else c=normalize(fz+(u.x*2.-1.)*fx+(u.y*2.-1.)*fy);
  vec3 d=normalize(eye*c),o=vec3(0.,h,0.);float mu=max(0.,dot(d,sun));
  vec3 up=mix(vec3(.80,.52,.34),vec3(.020,.030,.060),pow(clamp(d.y*2.6+.10,0.,1.),.42));up+=vec3(1.,.62,.32)*(.55*pow(mu,9.)+.22*pow(mu,60.))+vec3(26.,20.,14.)*smoothstep(.99990,.99996,mu);
  vec3 q=floor(d*260.),s=h33(q);if(d.y>.12&&h31(q+3.)>.985)up+=vec3(.9,.95,1.)*smoothstep(.10,.0,length(fract(d*260.)-.5-.3*(s-.5)))*smoothstep(.12,.5,d.y)*1.4;
  float mr=length(cross(d,io)),mi=.060;if(mr<mi&&dot(d,io)>0.){vec3 n=normalize(d*dot(d,io)-io);float z=sqrt(1.-mr*mr/mi/mi);vec3 nn=normalize((d-io*dot(d,io))/mi-io*z);float w=fbm(nn*5.+4.);vec3 m=mix(vec3(.86,.70,.30),vec3(.46,.24,.10),smoothstep(.45,.7,w));m=mix(m,vec3(.95,.9,.75),smoothstep(.62,.8,fbm(nn*9.)));up=mix(up,m*(max(0.,dot(nn,sun))*1.5+.01),smoothstep(mi,mi*.97,mr));}
  vec3 sum=up;float l=0.,a=0.,hit=-1.;l=max(0.,(h-34.)/max(.02,-d.y)*(d.y<0.?1.:0.));
  for(int i=0;i<200;i++){vec3 p=o+d*l;float g=cloud(p,clamp(log2(l*far/2.54),0.,6.));if(g<.02+.0006*l){hit=l;break;}l+=max(.35,g*.42);if(l>2600.||p.y>60.)break;}
  if(hit>0.){vec3 p=o+d*hit;float L=clamp(log2(hit*far/2.54),0.,6.),e=max(1.2,hit*.004);vec2 k=vec2(e,0.);
    vec3 n=normalize(vec3(cloud(p+k.xyy,L)-cloud(p-k.xyy,L),2.*e,cloud(p+k.yyx,L)-cloud(p-k.yyx,L)));vec4 m=map(p.xz,L);
    float sh=1.;for(int i=1;i<22;i++){float w=1.6*float(i)*(1.+.12*float(i));sh=min(sh,clamp(.5+cloud(p+sun*w,L)/(w*.16+1.),0.,1.));}
    vec3 col=mix(vec3(.36,.10,.045),vec3(.80,.38,.16),smoothstep(.10,.42,m.x));col=mix(col,vec3(.97,.90,.80),smoothstep(.34,.78,m.x+.20*(m.y-.5)));col=mix(col,vec3(.55,.19,.09),(1.-m.y)*.62*(1.-m.x));col*=.86+.34*(m.z-.3);
    float dif=max(0.,dot(n,sun)),thin=pow(max(0.,dot(-d,-sun))*.5+.5,3.)*(1.-smoothstep(.0,.6,dif))*.35;
    vec3 light=vec3(1.62,1.18,.80)*(dif*sh+thin*sh)+vec3(.20,.235,.33)*(.45+.55*n.y)*(.35+.65*smoothstep(-70.,6.,p.y+dot(p.xz,p.xz)/(2.*R)));
    vec3 air=mix(vec3(.62,.44,.34),vec3(1.10,.70,.40),pow(mu,5.));float deep=clamp((-p.y-dot(p.xz,p.xz)/(2.*R)-20.)/60.,0.,1.);sum=mix(col*light,air,1.-exp(-hit/1150.-deep*.30));}
  gl_FragColor=vec4(sum*lit,1.);}`;

export function place(R, W, H, spec) {
  const run = screenPass(R), field = new T.WebGLRenderTarget(2048, 2048, { type: T.HalfFloatType, generateMipmaps: true, minFilter: T.LinearMipmapLinearFilter, wrapS: T.RepeatWrapping, wrapT: T.RepeatWrapping, depthBuffer: false }); run(run.paint(FIELD, {}), field);
  const v = (a, b) => { a *= Math.PI / 180; b *= Math.PI / 180; return new T.Vector3(Math.cos(b) * Math.sin(a), Math.sin(b), -Math.cos(b) * Math.cos(a)); }, m = run.paint(LOOK, { field: field.texture, fx: null, fy: null, fz: null, sun: v(...(spec.sun || [38, 11])), io: v(...(spec.moon || [-9, 21])), eye: new T.Matrix3(), h: 100, wide: .5, asp: W / H, t: 0, lit: 1, far: 0, jit: new T.Vector2(), face: -1 }), u = m.uniforms;
  // the camera looks along the horizon; "tilt" looks down, "round" turns, "over" is not used here
  const set = (s, t) => { const b = s.spot.round * Math.PI / 180, turn = new T.Matrix4().makeRotationFromEuler(new T.Euler(s.spot.tilt * Math.PI / 180, -b, s.spot.roll * Math.PI / 180, 'YXZ')); u.h.value = s.r; u.eye.value.setFromMatrix4(turn); u.wide.value = s.wide; u.t.value = t; u.lit.value = s.lit; };
  return {
    draw(to, s, t, jit) { set(s, t); u.face.value = -1; u.jit.value.set(jit[0] * 2 / W, jit[1] * 2 / H); u.far.value = 2 * s.wide * 2 / H; run(m, to); },
    around(cube, s, t) { set(s, t); u.jit.value.set(0, 0); u.far.value = .016; faces.forEach(([x, y, z], i) => { u.face.value = i; u.fx.value = x; u.fy.value = y; u.fz.value = z; run(m, cube, i); }); },
    show: { height: s => [spaced(s.r, 2), 'km'] },
  };
}
