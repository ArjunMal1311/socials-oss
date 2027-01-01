// The globe. Every pixel follows its ray: onto raised land, sea with a shine, thin air around the edge, the desk with its ring of 24 hours, the globe's mirror image in it.
import * as T from 'three';
import { NOISE, screenPass, V, ease, clamp } from './lens.js';
import { island } from './islands.js';
import { unit, RAD, LINE, EARTH, unrolled, apart } from './true.js';

const line = () => { const u = LINE.map(([a, x]) => [a, x < 0 ? x + 360 : x]); return `float dl(float a){float v=180.;${u.slice(1).map(([b, y], i) => { const [a, x] = u[i]; return `if(a<=${a.toFixed(3)}&&a>=${b.toFixed(3)})v=mix(${x.toFixed(3)},${y.toFixed(3)},(${a.toFixed(3)}-a)/${(a - b).toFixed(3)});`; }).join('')}return v>180.?v-360.:v;}`; };
const CODE = `precision highp float;varying vec2 u;
uniform sampler2D land,form,late,area,is0,is1;uniform vec3 ro,sun,moon,G;uniform mat3 B;uniform vec2 lens,j;uniform float alt,edge,lift,t,hour,amp,foot,desk,newday,veil,clouds,top,bright,lamps;
uniform vec3 iC[2],iE[2],iN[2],aC[3];uniform vec4 iS[2];uniform float aOn[3];uniform vec4 fire[4];uniform vec3 fireC[4];
const float PI=3.14159265;const float KM=${(1 / EARTH).toExponential(6)};
${NOISE}
${line()}
vec2 place(vec3 n){return vec2(atan(-n.z,n.x),asin(clamp(n.y,-1.,1.)));}
vec2 uv(vec2 l){return vec2(l.x/(2.*PI)+.5,l.y/PI+.5);}
// an island of its own: r height km, g distance to the coast km, b lagoon, a lights
vec4 isle(vec3 p,out float w,out float rise,out float kind){w=0.;rise=1.;kind=0.;vec4 q=vec4(0.);
  for(int i=0;i<2;i++){if(iS[i].x<=0.)continue;vec3 d=p-iC[i];vec2 c=vec2(dot(d,iE[i]),dot(d,iN[i]))/iS[i].x;float m=max(abs(c.x),abs(c.y));if(m>1.||dot(p,iC[i])<0.)continue;w=smoothstep(1.,.6,m);rise=iS[i].y;kind=iS[i].z;q=i==0?textureLod(is0,c*.5+.5,0.):textureLod(is1,c*.5+.5,0.);}return q;}
float H(vec3 p){vec3 n=normalize(p);float w,r,k;vec4 q=isle(n,w,r,k);float own=max(0.,q.r)*r*KM;if(w>.999)return own;vec2 c=uv(place(n));vec3 f=textureLod(form,c,0.).rgb;float s=(f.r*255.-128.)/6.;return mix(smoothstep(-.25,1.5,s)*(.42+.30*smoothstep(1.,14.,s)+(f.g-.5)*1.5)*amp,own,w);}
/** Hours since midnight came to this place; below 0: it is still coming. */
float since(vec2 l){vec2 d=l*180./PI;float a=dl(d.y),L=a<0.?(d.x<a?d.x+360.:d.x):(d.x>a?d.x-360.:d.x);return hour-textureLod(late,vec2((L+200.)/420.,(d.y+90.)/180.),0.).r-(24.-L/15.);}
float inland(vec2 l){vec2 d=l*180./PI;float k=0.;for(int i=0;i<5;i++){float a=dl(clamp(d.y+(float(i)-2.+j.x)*4.,-89.,89.)),L=a<0.?(d.x<a?d.x+360.:d.x):(d.x>a?d.x-360.:d.x),e=a<0.?a+360.:a;k+=L>0.?smoothstep(-2.,16.,e-L):1.;}k/=5.;return k*k*k;}
vec3 studio(vec3 d){vec2 q=vec2(d.x*-.75+d.y*.62-.60,d.x*.62+d.y*.75-.08);float a=exp(-pow(dot(q/vec2(.17,.34),q/vec2(.17,.34)),1.6))*.55;float b=smoothstep(.80,.93,d.x)*smoothstep(.55,.15,abs(d.y-.1));return vec3(.62,.78,1.)*a*1.5*(.55+.45*smoothstep(-.4,.4,d.x*.62+d.y*.75))+vec3(1.,.66,.36)*b*.8;}
vec3 air(float mu){float day=smoothstep(-.22,.18,mu);return mix(vec3(.030,.075,.20),vec3(.30,.66,1.45),day)+vec3(1.1,.42,.12)*exp(-pow((mu+.03)/.10,2.))*.55;}
vec3 ground(vec3 p,vec3 rd,float d,float hi,bool soft){
  vec3 n=normalize(p),N=n;vec2 l=place(n),c=uv(l);vec3 f=textureLod(form,c,0.).rgb;float s=(f.r*255.-128.)/6.,w,rise,kind;vec4 q=isle(n,w,rise,kind);if(w>.5)s=q.g>0.?9.:-9.;bool dry=s>0.;
  float px=foot*d,mu=dot(n,sun),day=smoothstep(-.13,.13,mu),y=newday>.5?since(l):1.,got=newday>.5?smoothstep(-.004,.004,y):0.,rel=f.g-.5,shade=1.;
  vec3 up=abs(n.y)>.99?vec3(1,0,0):vec3(0,1,0),e=normalize(cross(up,n)),o=cross(n,e);
  if(!soft){float a=max(px*1.2,w>.5?iS[0].x*.0011:.0007);float hx=H(n+e*a)-H(n-e*a),hy=H(n+o*a)-H(n-o*a);N=normalize(n-(e*hx+o*hy)/(2.*a)*(w>.5?1.:.85));if(w<.5&&dry)N=normalize(N+(e*-.7+o*.7)*rel*1.5);
    vec3 L=mu>-.02?sun:moon;float far=w>.5?rise*1.4*KM:amp*3.2;for(int i=1;i<=9;i++){float k=(float(i)-.5+fract(j.x*7.+h31(p*9000.+j.xyx)))/9.;vec3 z=p+N*far*.03+L*far*k;float gap=H(z)-(length(z)-1.);shade=min(shade,1.-smoothstep(0.,far*.05,gap));}shade=mix(.25,1.,shade);}
  vec3 tone=pow(textureLod(land,c,0.).rgb,vec3(2.2)),col;float moonlit=mix(1.,.18,day),lampL=max(0.,dot(N,moon)),sunL=max(0.,dot(N,sun)*.8+.30*day)*day;vec3 V_=-rd;float fr=pow(1.-max(0.,dot(n,V_)),5.);
  vec3 light=vec3(1.,.90,.76)*1.5*sunL*shade+vec3(.50,.68,1.05)*.92*lampL*shade*moonlit+mix(vec3(.050,.066,.11),vec3(.12,.17,.27),day)+vec3(1.,.42,.14)*exp(-pow((mu-.02)/.10,2.))*.35;
  for(int i=0;i<4;i++){if(fire[i].w<=0.)continue;vec3 g=fire[i].xyz-p;float r=length(g);light+=fireC[i]*max(0.,dot(N,g/r)*.8+.2)/(1.+pow(r/fire[i].w,2.)*3.)*(dry?1.:.55);}
  if(dry){
    if(w>.5){float v=fbm(n*vec3(2.2,2.,2.1)*(kind>.5?700.:2600.)+3.);if(kind<.5){float beach=smoothstep(.42,.10,q.g);vec3 palm=mix(vec3(.020,.075,.026),vec3(.075,.17,.045),v);tone=mix(mix(palm,vec3(.42,.36,.24),smoothstep(.53,.66,v)*.55),vec3(.86,.74,.54),beach);}
      else{float steep=1.-dot(N,n);tone=mix(mix(vec3(.030,.125,.040),vec3(.14,.29,.070),v),vec3(.24,.17,.10),smoothstep(.22,.50,steep)*.65);tone=mix(tone,vec3(.6,.52,.36),smoothstep(.35,.05,q.g)*.8);}}
    else{tone=tone*1.75+.012;tone*=1.+rel*1.5;tone=mix(vec3(dot(tone,vec3(.3,.59,.11))),tone,1.18);tone=mix(tone*vec3(.80,.62,.46),tone,smoothstep(.0,1.3,s));}
    tone=mix(tone,tone*vec3(1.32,1.02,.66)+vec3(.012,.006,0.),got*.62*(1.-day*.6));
    col=tone*light;col+=vec3(.6,.75,1.)*pow(max(0.,dot(N,normalize(moon+V_))),24.)*.05*shade;
    vec3 a=textureLod(area,c,0.).rgb;for(int i=0;i<3;i++){float m=(i==0?a.r:i==1?a.g:a.b)*aOn[i];if(m>.003)col=mix(col,aC[i]*(.32+.9*dot(tone,vec3(.4))+.55*lampL)+aC[i]*exp(-(w>.5?q.g*.8:s*.55))*1.3,m*.62);}
  }else{
    float depth=dot(textureLod(land,c,0.).rgb,vec3(.2,.4,.9)),shelf=exp(s*.42);depth=mix(depth,.13,w);shelf*=1.-w;
    tone=mix(vec3(.0035,.013,.036),vec3(.010,.085,.150),smoothstep(.10,.62,depth))+vec3(.012,.115,.125)*shelf*.75;float foam=0.;
    if(w>.5){float z=-q.g,v=fbm(n*3100.+1.),reef=kind<.5?exp(-z/.42):exp(-z/.75);tone=mix(tone,vec3(.035,.34,.36),clamp(reef*1.1*(.6+.7*v),0.,1.)*(1.-q.b));
      if(q.b>.02){vec3 lag=mix(vec3(.030,.30,.33),vec3(.16,.56,.50),smoothstep(.36,.66,v));lag=mix(lag,vec3(.55,.62,.46),smoothstep(.62,.72,fbm(n*7000.))*.5);tone=mix(tone,lag,q.b);}
      float lip=kind<.5?.55:1.1;foam=(1.-q.b)*exp(-pow((z-lip-.10*sin(t*1.7+v*17.))/.11,2.))*smoothstep(.42,.62,noise(n*9000.+t*.25));}
    vec3 W=n;float rough=clamp(px*900.,0.,1.);if(!soft&&alt<.6){float a=max(px,2e-6);vec3 z=n*mix(16000.,2400.,rough)+t*vec3(.5,.2,.35);float g0=noise(z)+.5*noise(z*2.7);W=normalize(n+(e*(noise(z+e*.6)+.5*noise(z*2.7+e*.6)-g0)+o*(noise(z+o*.6)+.5*noise(z*2.7+o*.6)-g0))*.22);}
    col=tone*light*1.35+foam*vec3(.75,.88,1.)*(.25+.9*lampL+day);vec3 r=reflect(rd,W);float spec=.028+.972*pow(1.-max(0.,dot(W,V_)),5.);
    col+=studio(transpose(B)*r)*(.10+.9*spec)*desk*.75*shade;col+=vec3(1.,.86,.66)*(pow(max(0.,dot(r,sun)),90.)*1.6+pow(max(0.,dot(r,sun)),12.)*.10)*day;col+=vec3(.60,.76,1.)*pow(max(0.,dot(r,moon)),mix(120.,40.,rough))*mix(.55,.05,desk)*moonlit;
    for(int i=0;i<4;i++)if(fire[i].w>0.)col+=fireC[i]*pow(max(0.,dot(r,normalize(fire[i].xyz-p))),26.)*.16/(1.+pow(length(fire[i].xyz-p)/fire[i].w,2.)*.35);
    if(alt>.12){vec2 g=l*180./PI/15.,k=abs(fract(g+.5)-.5)*15.*PI/180.*vec2(cos(l.y),1.);float a=max(px*1.1,.0011);col+=vec3(.16,.34,.48)*(max(smoothstep(a,a*.35,k.x)*step(abs(l.y),1.40),smoothstep(a,a*.35,k.y)*.7))*.30*smoothstep(.12,.6,alt)*(.4+lampL);}
  }
  // lights: white where the old year still runs, gold where midnight has passed, brightest while it passes
  float li=w>.5?q.a:f.b*f.b*1.5,flash=newday>.5?got*exp(-max(0.,y)*2.6):0.;vec3 glow=newday>.5?mix(vec3(.72,.84,1.)*.75,vec3(1.,.60,.20)*(1.5+4.2*flash),got):vec3(1.,.70,.34)*1.3;col+=glow*li*(1.-day)*lamps*(w>.5?.40:1.)*(.82+.18*sin(t*9.+h31(floor(n*900.))*60.));
  if(newday>.5){float a=max(px*57.3/15./max(.15,cos(l.y)),1e-5),k=y/veil;float core=exp(-pow(y/(a*2.2),2.)),b=y>0.?exp(-k)*.75+exp(-k*5.)*.7:exp(k*9.)*.55;float close=1.-smoothstep(.1,.8,alt);b*=mix(inland(l),1.-smoothstep(.022,.05,d),close);col+=vec3(1.,.63,.22)*edge*(core*mix(2.4,2.0,close)+exp(-abs(y)/(a*16.))*.42*close+b*(dry?.40:.105)*mix(1.,.6,close)*(.9+.2*noise(n*160.+t*.4)))*(1.-day*.8);}
  if(clouds>0.&&w>.0&&alt<.25){float m=fbm(n*410.+vec3(t*.012,0.,0.)),k=smoothstep(.56,.76,m)*clouds*smoothstep(.25,.10,alt)*smoothstep(0.,.3,w)*smoothstep(1.5,9.,-q.g);col=mix(col,vec3(.42,.50,.66)*(.22+.55*max(0.,dot(n,moon)))+light*.10,k);}
  float haze=pow(1.-max(0.,dot(n,V_)),mix(2.6,3.6,desk));col=mix(col,air(mu),haze*.55)+air(mu)*haze*.45;return col;
}
vec3 globe(vec3 o,float al,vec3 rd,bool soft,out bool hit){
  float b=dot(o,rd),T0=top,c1=(al-T0)*(2.+al+T0),c0=al*(2.+al),q1=b*b-c1,q0=b*b-c0;hit=false;if(q1<0.||(b>0.&&c1>0.))return vec3(0.);
  float s0=c1>0.?c1/(-b+sqrt(q1)):0.,s1=q0>0.&&b<0.?c0/(-b+sqrt(q0)):-b+sqrt(q1);
  if(soft){if(q0<=0.)return vec3(0.);hit=true;return ground(o+rd*s1,rd,s1,0.,true);}
  float step_=(s1-s0)/30.,s=s0+step_*h31(vec3(gl_FragCoord.xy,j.x*91.)),was=s0;bool got=false;for(int i=0;i<30;i++){vec3 p=o+rd*s;if(length(p)-1.<H(p)){got=true;break;}was=s;s+=step_;if(s>s1)break;}
  if(got){float a=was,z=s;for(int i=0;i<6;i++){float m=(a+z)*.5;vec3 p=o+rd*m;if(length(p)-1.<H(p))z=m;else a=m;}s=z;}else if(q0>0.&&b<0.)s=s1;else return vec3(0.);
  hit=true;vec3 p=o+rd*s;return ground(p,rd,s,0.,false);
}
void main(){
  vec2 k=((u*2.-1.)+j*2.4/vec2(${'${W}'}.,${'${H}'}.)-vec2(0.,lift*2.))*lens;vec3 dc=normalize(vec3(k,-1.)),rd=B*dc;bool hit;vec3 col=globe(ro,alt,rd,false,hit);
  float b=dot(ro,rd),low=sqrt(max(0.,dot(ro+rd*max(0.,-b),ro+rd*max(0.,-b))))-1.;
  if(!hit){
    vec3 room=mix(vec3(.010,.013,.026),vec3(.030,.040,.075),exp(-pow((dc.y-.16)/.16,2.)))+vec3(.10,.055,.022)*exp(-dot((dc.xy-vec2(.17,.20))/vec2(.16,.10),(dc.xy-vec2(.17,.20))/vec2(.16,.10)));
    vec3 sky=vec3(.004,.007,.018);vec3 g=rd*260.,id=floor(g);float r=h31(id);if(r>.985){vec3 z=fract(g)-.5-(h33(id)-.5)*.6;sky+=mix(vec3(.7,.82,1.),vec3(1.,.82,.6),h31(id+7.))*exp(-dot(z,z)*90.)*(.3+1.6*pow(h31(id+3.),4.))*(.8+.2*sin(t*6.+r*4000.));}
    col=mix(sky,room,desk);
    if(desk>.01){const float A=.2094;vec3 nD=vec3(0.,cos(A),sin(A)),zD=vec3(0.,-sin(A),cos(A));float q=dot(dc,nD),th=(dot(G,nD)-1.12)/q;if(q<0.&&th>0.){vec3 P=dc*th-G;vec2 x=vec2(P.x,dot(P,zD));float R=length(x),an=atan(x.x,x.y);
      float vein=fbm(vec3(x*1.7,2.)+fbm(vec3(x*2.6,7.))*1.6),fine=noise(vec3(x*90.,1.));vec3 stone=mix(vec3(.010,.013,.022),vec3(.034,.040,.060),smoothstep(.42,.72,vein))+vec3(.30,.20,.10)*pow(1.-abs(vein*2.-1.),26.)*.30;stone*=.85+.3*fine;
      vec3 c=stone*(.35+2.2*exp(-R*.55))*vec3(.8,.95,1.25);vec3 m=normalize(nD+vec3(j.x,0.,j.y)*.035+(h33(vec3(gl_FragCoord.xy,j.x*77.))-.5)*.030),rr=reflect(dc,m);bool h2;vec3 pc=dc*th,g2=globe(B*(pc-G),length(pc-G)-1.,B*rr,true,h2);float fz=.10+.75*pow(1.-max(0.,-q),4.);if(h2)c+=g2*fz*exp(-max(0.,R-1.)*.35);else c+=vec3(.02,.03,.055)*fz;
      float ring=smoothstep(.012,.0,abs(R-1.52))+smoothstep(.008,.0,abs(R-1.86)),h=an/(2.*PI)*24.,e=abs(fract(h+.5)-.5)/24.*2.*PI*R,e6=abs(fract(h/3.+.5)-.5)*3./24.*2.*PI*R;float tick=smoothstep(.012,.003,e)*step(1.60,R)*step(R,1.78)+smoothstep(.024,.010,e6)*step(1.56,R)*step(R,1.82);
      c+=vec3(1.,.66,.30)*(ring+tick)*.85+vec3(1.,.55,.20)*exp(-pow((R-1.69)/.16,2.))*.055;c*=1.-.75*exp(-pow(max(0.,R-.2)/.75,2.));c=mix(room,c,exp(-max(0.,R-2.4)*.30));col=mix(col,c,desk);}}
    float Ha=mix(.0045,.020,desk),day=dot(normalize(ro+rd*max(0.,-b)),sun);if(b<0.){float a=exp(-max(0.,low)/Ha);col=col*(1.-a*.5)+air(day)*a*1.05+air(day)*exp(-max(0.,low)/(Ha*4.))*.10;}
  }
  // midnight stands over the ground like a curtain of light
  if(newday>.5){float tall=min(1.,alt*.45);for(int i=1;i<=7;i++){float r=float(i)*.0075*tall,c=(alt-r)*(2.+alt+r),q=b*b-c;if(q<0.||b>0.)continue;float s=c/(-b+sqrt(q));vec3 p=ro+rd*s;vec2 l=place(normalize(p));float y=since(l),a=max(foot*s*57.3/15./max(.15,cos(l.y))*2.6,.010*tall),mu=dot(normalize(p),sun);col+=edge*vec3(1.,.58,.18)*exp(-pow(y/a,2.))*exp(-float(i)*.42)*.62*(.55+.9*noise(vec3(l.y*70.,t*1.3,3.)))*(1.-smoothstep(-.15,.1,mu)*.8);}}
  gl_FragColor=vec4(col*bright,1.);
}`;

const picture = (name, o = {}) => new Promise((ok, no) => new T.TextureLoader().load(new URL(`./map/${name}`, import.meta.url).href, x => { x.wrapS = T.RepeatWrapping; x.minFilter = x.magFilter = T.LinearFilter; x.generateMipmaps = false; Object.assign(x, o); ok(x); }, undefined, () => no(new Error(`the map ${name} is missing`))));

/** For every place: how many hours the clocks are off from what the sun says, taken from real cities and smoothed, so the line of midnight bends gently.
 *  A front can also spread out from a place with a speed: then it is simply the distance.
 *  Near the places a film names (`exact`) it is corrected, so that it crosses them in the very minute their clocks say. */
export function lateness(front, w = 840, h = 360) {
  const d = new Float32Array(w * h), node = ([a, o, off]) => { const L = unrolled(a, o); return [a, L, off - L / 15]; }, C = (front.cities || []).map(node), E = (front.exact || []).map(node);
  const spread = front.from && ((a, L) => front.at + apart(front.from, [a, L]) / front.kmh - 24 + L / 15), at = (a, L) => { const k = Math.cos(a * RAD) ** 2 + .02; let s = 0, m = 0; for (const c of C) { const p = a - c[0], q = L - c[1], r = p * p + q * q * k + 45, z = 1 / (r * r); s += z; m += z * c[2]; } return m / s; };
  for (const e of E) e.push(e[2] - at(e[0], e[1]));
  for (let y = 0; y < h; y++) { const a = (y + .5) / h * 180 - 90, k = Math.cos(a * RAD) ** 2 + .02; for (let x = 0; x < w; x++) { const L = (x + .5) / w * 420 - 200; if (spread) { d[y * w + x] = spread(a, L); continue; } let v = at(a, L), s = 0, m = 0; for (const e of E) { const r = ((a - e[0]) ** 2 + (L - e[1]) ** 2 * k) / 90, z = Math.exp(-r); s += z; m += z * e[3]; } d[y * w + x] = -(v + (s > 1 ? m / s : m)); } }
  return d;
}
function areas(list) { const c = document.createElement('canvas'); c.width = 4096; c.height = 2048; const g = c.getContext('2d'); g.fillStyle = '#000'; g.fillRect(0, 0, 4096, 2048); g.globalCompositeOperation = 'lighter'; list.slice(0, 3).forEach((a, i) => { g.fillStyle = ['#f00', '#0f0', '#00f'][i]; for (const p of a.shapes) for (const turn of [-360, 0, 360]) { g.beginPath(); p.forEach(([la, lo], n) => g[n ? 'lineTo' : 'moveTo']((lo + turn + 180) / 360 * 4096, (90 - la) / 180 * 2048)); g.fill(); } }); const x = new T.CanvasTexture(c); x.wrapS = T.RepeatWrapping; x.generateMipmaps = false; x.minFilter = T.LinearFilter; return x; }

export async function globe(R, W, H, film) {
  const run = screenPass(R), land = await picture('land.webp'), form = await picture('form.webp'), f = film.front, blank = new T.DataTexture(new Float32Array(4), 1, 1, T.RGBAFormat, T.FloatType); blank.needsUpdate = true;
  let late = blank; if (f) { late = new T.DataTexture(lateness(f), 840, 360, T.RedFormat, T.FloatType); late.minFilter = late.magFilter = T.LinearFilter; late.needsUpdate = true; }
  const isles = (film.islands || []).map(s => ({ s, tex: island(s) })), frame = s => { const c = V(...unit(...s.at)), e = V(0, 1, 0).cross(c).normalize(); return [c, e, c.clone().cross(e)]; }, F = [0, 1].map(i => isles[i] ? frame(isles[i].s) : [V(), V(), V()]);
  const m = run.paint(CODE.replace('${W}', W).replace('${H}', H), { land, form, late, area: areas(film.areas || []), is0: isles[0]?.tex || blank, is1: isles[1]?.tex || blank, ro: V(), sun: V(), moon: V(), G: V(), B: new T.Matrix3(), lens: new T.Vector2(), j: new T.Vector2(), alt: 1, edge: 1, lift: 0, t: 0, hour: 0, amp: .01, foot: 0, desk: 1, newday: f ? 1 : 0, veil: 1, clouds: film.clouds ?? .8, top: .01, bright: 1, lamps: 1,
    iC: F.map(q => q[0]), iE: F.map(q => q[1]), iN: F.map(q => q[2]), iS: [0, 1].map(i => isles[i] ? new T.Vector4(isles[i].s.km / 2 / EARTH, isles[i].s.rise ?? 1, isles[i].s.is === 'atoll' ? 0 : 1, 0) : new T.Vector4()), aC: [0, 1, 2].map(i => { const c = new T.Color(film.areas?.[i]?.color || '#ffb347'); return V(c.r, c.g, c.b); }), aOn: [0, 0, 0], fire: [0, 1, 2, 3].map(() => new T.Vector4()), fireC: [0, 1, 2, 3].map(() => V()) }), U = m.uniforms;
  const tall = isles.map(({ s }) => ((s.is === 'atoll' ? .05 : Math.max(...s.parts.flatMap(p => (p.peaks || [[0, 0, 100]]).map(q => q[2]))) / 1000 * 1.1 + .2)) * (s.rise ?? 1) / EARTH);
  return (to, s, t, j, fires) => {
    U.ro.value.copy(s.ro); U.alt.value = s.alt; U.B.value.setFromMatrix4(s.axes); U.G.value.copy(s.ro).negate().applyMatrix4(s.axes.clone().invert()); U.lens.value.set(s.tan * W / H, s.tan); U.lift.value = s.lift; U.edge.value = s.edge; U.j.value.set(...j); U.t.value = t; U.hour.value = s.hour; U.sun.value.copy(s.sun); U.moon.value.copy(s.moon);
    U.amp.value = .0135 * clamp(s.alt / .7, .06, 1); U.top.value = Math.max(U.amp.value * 1.5, ...tall); U.foot.value = s.tan * 2 / H; U.desk.value = ease((s.alt - .9) / 1.2); U.veil.value = clamp(s.alt * .42, .012, 1.1); U.bright.value = s.bright; U.lamps.value = s.lamps; (film.areas || []).slice(0, 3).forEach((a, i) => { U.aOn.value[i] = s.span(a, t, .3); });
    for (let i = 0; i < 4; i++) { const f = fires[i]; if (f) { U.fire.value[i].set(f.p.x, f.p.y, f.p.z, f.r); U.fireC.value[i].copy(f.c); } else U.fire.value[i].w = 0; }
    run(m, to);
  };
}
