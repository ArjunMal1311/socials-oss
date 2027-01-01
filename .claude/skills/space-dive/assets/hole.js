// A black hole that doesn't turn, with its disk of hot gas. Every pixel sends one ray of light backwards through bent space.
//
// The camera falls. Its frame is that of somebody who started at rest far away: space itself flows inwards with speed s = sqrt(1/r), and light that comes from
// direction d has, for that person, energy 1/(1 + s dr) and the sideways reach b = r dt/(1 + s dr). The same lines hold outside and behind the line, so there is
// no jump when we cross it. From there on the path of light in its own plane is u'' = 1.5 u^2 - u, with u = 1/r. Lengths are in radii of the hole.
import * as T from 'three';
import { NOISE, faces, screenPass } from './lens.js';

// ---- what is behind everything: the crowded sky in the middle of the galaxy, drawn once into a box of six pictures
const SKY = NOISE + `
uniform vec3 fx,fy,fz;uniform float px;varying vec2 u;
vec3 stars(vec3 d,float S,float few,float big){vec3 q=d*S,i=floor(q),c=vec3(0.);
  for(int x=-1;x<2;x++)for(int y=-1;y<2;y++)for(int z=-1;z<2;z++){vec3 g=i+vec3(x,y,z),h=h33(g+S);if(h31(g*1.7+S)>few)continue;vec3 s=normalize(g+h);float k=dot(s,d);if(k<.9)continue;
    float a=length(cross(s,d))/px,m=pow(h31(g+9.1),18.)*20.+.10,w=big*(1.+.35*log(1.+m)),t=h31(g+4.4);
    vec3 tone=t<.5?mix(vec3(1.,.55,.28),vec3(1.,.86,.66),t*2.):mix(vec3(1.,.95,.9),vec3(.55,.74,1.),t*2.-1.);c+=tone*m*(exp(-a*a/(w*w))+.004*m*exp(-a/(w*2.2)));}return c;}
void main(){vec3 d=normalize(fz+(u.x*2.-1.)*fx+(u.y*2.-1.)*fy),n=normalize(vec3(.42,.80,-.34));
  float h=dot(d,n),w=fbm(d*3.1+2.),w2=fbm(d*7.3+w*2.2),w3=fbm(d*19.+w2*2.6),band=exp(-pow((h+.10*(w-.5))/.20,2.)),core=exp(-pow(length(d-normalize(cross(n,vec3(.3,.2,1.))))/.75,2.));
  float dust=smoothstep(.44,.70,w2*.62+w3*.42)*exp(-pow((h+.05*(w2-.5))/.13,2.));
  vec3 c=mix(vec3(.10,.16,.30),vec3(.62,.40,.30),clamp(band*.55+core*.8,0.,1.))*(band*(.30+.9*w2*w2)+.55*core*band+.028)*(.45+1.1*w3);
  c=mix(c,vec3(.050,.016,.012)*(.5+w3),dust*.88);
  float neb=smoothstep(.55,.85,fbm(d*2.3+11.))*smoothstep(.42,.78,fbm(d*6.1+w*1.7+5.));c+=vec3(.05,.17,.26)*neb*(.4+w3)*.55+vec3(.24,.035,.07)*smoothstep(.55,.8,fbm(d*4.4+31.))*neb*.9;
  c*=.10;float see=1.-.8*dust;
  c+=(stars(d,30.,.22,1.0)+stars(d,85.,.16+.10*band,.85)*.55+stars(d,170.,.07+.40*band,.72)*.30)*see;gl_FragColor=vec4(c,1.);}`;

// ---- the gas, flat and unrolled: across is once around, up is from the inner to the outer edge. Red: threads, green: lanes, blue: hot knots, alpha: holes
const GAS = NOISE + `varying vec2 u;
float ring(float f,float g,float s){float a=u.x*6.2831853;return noise(vec3(cos(a)*f+s,sin(a)*f+s*1.7,u.y*g+s));}
void main(){float w=ring(1.6,5.,3.)-.5,v=u.y+w*.030;float thin=0.,am=.5,su=0.;for(int i=0;i<6;i++){float f=pow(1.9,float(i));float a=u.x*6.2831853;thin+=am*noise(vec3(cos(a)*1.5*f+f,sin(a)*1.5*f,v*22.*f+3.*f));su+=am;am*=.72;}thin/=su;
  float lane=.5*ring(1.1,16.,5.)+.3*ring(2.6,38.,8.)+.2*ring(5.,80.,12.),knot=pow(ring(9.,60.,21.)*.6+ring(22.,130.,25.)*.4,5.)*3.,gap=.55*ring(3.2,9.,31.)+.45*ring(8.,26.,37.);
  gl_FragColor=vec4(smoothstep(.24,.76,thin),smoothstep(.25,.75,lane),knot,smoothstep(.22,.62,gap));}`;

const LOOK = `
varying vec2 u;uniform samplerCube sky;uniform sampler2D gas;uniform vec3 cp,fx,fy,fz,hue;uniform mat3 eye;uniform float r,wide,asp,t,lit,starry,outer,fine;uniform vec2 jit;uniform int face;
const float PI=3.14159265;
vec3 heat(float k){k=max(k,0.);vec3 c=mix(vec3(.30,.006,.010),vec3(.95,.085,.018),smoothstep(.04,.40,k));c=mix(c,vec3(1.,.33,.045),smoothstep(.34,.66,k));c=mix(c,vec3(1.,.66,.30),smoothstep(.62,.98,k));c=mix(c,vec3(.95,.90,.88),smoothstep(.95,1.35,k));c=mix(c,vec3(.52,.74,1.25),smoothstep(1.25,2.1,k));return c;}
vec4 threads(float a,float q,float re,float far){                    // two copies that take turns, so the gas never winds up into a flat grey
  float om=.95*pow(3./re,1.5),P=9.,p1=fract(t/P),p2=fract(t/P+.5),w=abs(p1*2.-1.);vec2 s=vec2(1./6.2831853,1.);float l=clamp(log2(max(far*fine,1e-3)),0.,6.);
  vec4 A=textureLod(gas,vec2(a-om*p1*P,q)*s+vec2(.13*floor(t/P),0.),l),B=textureLod(gas,vec2(a-om*p2*P,q)*s+vec2(.37+.13*floor(t/P+.5),0.),l);return mix(A,B,w);}
void main(){
  vec3 c;if(face<0){vec2 p=(u*2.-1.+jit)*vec2(asp,1.)*wide;float q=dot(p,p);c=vec3(2.*p,q-1.)/(1.+q);}else c=normalize(fz+(u.x*2.-1.)*fx+(u.y*2.-1.)*fy);
  vec3 d=normalize(eye*c);float dr=dot(d,cp),s=sqrt(1./r);vec3 e=d-dr*cp;float dt=max(length(e),1e-5);e/=dt;
  float en=1.+s*dr,x=1./r,v=-x*(dr+s)/dt,a=0.,h=.045,x0,v0,top=max(1.,x)*1.02;float ac=mod(atan(-cp.y,e.y),PI);if(ac<1e-4)ac+=PI;
  float Ly=-r*cross(cp,d).y/en;vec3 sum=vec3(0.);float clear=1.;bool gone=false;vec3 D=d;float low=x;
  if(en>0.&&(v<=0.||x<1.))for(int i=0;i<230;i++){           // behind the line, light that would need less than no energy never came from outside: dark
   
    x0=x;v0=v;
    float k1=1.5*x*x-x,x2=x+.5*h*v,v2=v+.5*h*k1,k2=1.5*x2*x2-x2,x3=x+.5*h*v2,v3=v+.5*h*k2,k3=1.5*x3*x3-x3,x4=x+h*v3,v4=v+h*k3,k4=1.5*x4*x4-x4;
    x+=h/6.*(v+2.*v2+2.*v3+v4);v+=h/6.*(k1+2.*k2+2.*k3+k4);a+=h;
    if(ac<=a){float k=(ac-a+h)/h,k_=1.-k,xc=(1.+2.*k)*k_*k_*x0+k*k_*k_*h*v0+k*k*(3.-2.*k)*x-k*k*k_*h*v;
      if(xc>1./outer&&xc<.42){float re=1./xc;vec3 p=cp*cos(ac)+e*sin(ac);float q=log(re/2.4)/log(outer/2.4),far=length(p*re-cp*r);
        float slope=abs(dot(normalize(p*re-cp*r),vec3(0.,1.,0.)));vec4 g=threads(atan(p.z,p.x),q,re,far/re/max(.12,slope));
        float om=sqrt(.5*xc*xc*xc),z=sqrt(max(.02,1.-1.5*xc))/max(.05,en*(1.-om*Ly));z=clamp(z,.05,3.2);
        float edge=smoothstep(.0,.20,q+(g.a-.6)*.12)*(1.-smoothstep(.45,1.,q+(g.g-.5)*.34)),hot=pow(3./max(re,2.6),.75);
        float thick=clamp(edge*(.30+1.05*g.g*g.a+.35*g.r),0.,1.);thick=1.-pow(1.-thick*.93,1./max(.30,slope*1.4));
        float k=hot*z*(.60+.62*g.r+.25*g.b);vec3 col=heat(k*.92)*pow(z,2.1)*pow(hot,1.3)*(.03+1.75*g.r*g.r*g.r*(.35+.95*g.g)+1.5*g.b)*.78*hue;
        sum+=clear*thick*col*lit;clear*=1.-thick;}
      ac+=PI;}
    low=min(low,x);
    if(x<=0.){float k=x0/(x0-x);a+=h*(k-1.);D=cp*cos(a)+e*sin(a);gone=true;break;}
    if((x>top&&v>0.)||clear<.01)break;
  }
  vec3 gx=dFdx(D),gy=dFdy(D);float m=max(length(gx),length(gy));
  if(gone){float z=clamp(1./max(en,.05),.12,5.);vec3 f=textureGrad(sky,D,gx*min(1.,.10/max(m,1e-6)),gy*min(1.,.10/max(m,1e-6))).rgb;f*=mix(vec3(1.3,.75,.45),vec3(1.),smoothstep(.3,.95,z));f*=mix(vec3(1.),vec3(.8,.95,1.3),smoothstep(1.05,2.2,z));sum+=clear*min(f*pow(z,1.35)*smoothstep(.10,.60,z),vec3(9.))*starry;}
  gl_FragColor=vec4(sum,1.);}`;

export function place(R, W, H, spec) {
  const sky = new T.WebGLCubeRenderTarget(spec.sky ?? 2048, { type: T.HalfFloatType, generateMipmaps: true, minFilter: T.LinearMipmapLinearFilter, depthBuffer: false }), gas = new T.WebGLRenderTarget(4096, 1024, { type: T.HalfFloatType, generateMipmaps: true, minFilter: T.LinearMipmapLinearFilter, magFilter: T.LinearFilter, wrapS: T.RepeatWrapping, wrapT: T.MirroredRepeatWrapping, depthBuffer: false });
  sky.texture.anisotropy = 8; const run = screenPass(R), first = run.paint(SKY, { fx: null, fy: null, fz: null, px: 2 / sky.width });
  faces.forEach(([x, y, z], i) => { Object.assign(first.uniforms, { fx: { value: x }, fy: { value: y }, fz: { value: z } }); run(first, sky, i); }); run(run.paint(GAS, {}), gas);
  const m = run.paint(LOOK, { sky: sky.texture, gas: gas.texture, cp: new T.Vector3(), fx: null, fy: null, fz: null, eye: new T.Matrix3(), r: 9, wide: .5, asp: W / H, t: 0, lit: 1, starry: 1, outer: spec.outer ?? 13, fine: 0, hue: new T.Vector3(...(spec.hue || [1, 1, 1])), jit: new T.Vector2(), face: -1 }), u = m.uniforms;
  /** s: { r, at: unit vector from the hole to the camera, eye: camera axes, wide, lit, starry } */
  const set = (s, t) => { u.r.value = Math.max(.045, s.r); u.cp.value.copy(s.at); u.eye.value.setFromMatrix4(s.axes); u.wide.value = s.wide; u.t.value = t; u.lit.value = s.lit; u.starry.value = s.starry; };
  return {
    draw(to, s, t, jit) { set(s, t); u.face.value = -1; u.jit.value.set(jit[0] * 2 / W, jit[1] * 2 / H); u.fine.value = 1024 * .5 * 2.2 * s.wide / H; run(m, to); },
    around(cube, s, t) { set(s, t); u.jit.value.set(0, 0); u.fine.value = 24; faces.forEach(([x, y, z], i) => { u.face.value = i; u.fx.value = x; u.fy.value = y; u.fz.value = z; run(m, cube, i); }); },
  };
}
