// The darkroom. One picture is the sum of several samples, each a little later and a little to the side: smooth edges and movement blur.
// Then the light spills over (three sizes of glow), and the picture is developed like film. A trace of grain keeps the dark from breaking into bands.
import * as T from 'three';
export const V = (x = 0, y = 0, z = 0) => new T.Vector3(x, y, z);
export const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x)), lerp = (a, b, k) => a + (b - a) * k;
export const ease = x => { x = clamp(x); return x * x * (3 - 2 * x); };
export const random = s => () => (s = (s * 16807) % 2147483647) / 2147483647;
export const NOISE = `
float h31(vec3 p){p=fract(p*.1031);p+=dot(p,p.zyx+31.32);return fract((p.x+p.y)*p.z);}
vec3 h33(vec3 p){p=fract(p*vec3(.1031,.1030,.0973));p+=dot(p,p.yxz+33.33);return fract((p.xxy+p.yxx)*p.zyx);}
float noise(vec3 p){vec3 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(mix(h31(i),h31(i+vec3(1,0,0)),f.x),mix(h31(i+vec3(0,1,0)),h31(i+vec3(1,1,0)),f.x),f.y),mix(mix(h31(i+vec3(0,0,1)),h31(i+vec3(1,0,1)),f.x),mix(h31(i+vec3(0,1,1)),h31(i+vec3(1,1,1)),f.x),f.y),f.z);}
float fbm(vec3 p){float a=.5,s=0.;for(int i=0;i<6;i++){s+=a*noise(p);p=p.yzx*2.03+7.1;a*=.52;}return s/1.02;}
vec3 bump(vec3 at,vec3 n,float hi,float k){vec3 x=dFdx(at),y=dFdy(at),r1=cross(y,n),r2=cross(n,x);float d=dot(x,r1);vec3 g=sign(d)*(dFdx(hi)*r1+dFdy(hi)*r2);return normalize(abs(d)*n-k*g);}`;
/** A value from rows of [seconds, value]; a value may be a number or a list. Smooth between the rows, still before the first and after the last. */
export function along(rows, t, curve = ease) {
  if (!Array.isArray(rows) || !Array.isArray(rows[0])) return rows;
  if (t <= rows[0][0]) return rows[0][1];
  for (let i = 1; i < rows.length; i++) if (t < rows[i][0]) { const [a, x] = rows[i - 1], [b, y] = rows[i], k = curve((t - a) / (b - a)); return Array.isArray(x) ? x.map((q, j) => lerp(q, y[j], k)) : lerp(x, y, k); }
  return rows.at(-1)[1];
}
/** Several numbers along one smooth curve through all rows, without stopping at each. */
export function glide(rows, t) {
  let i = 0; while (i < rows.length - 2 && t >= rows[i + 1][0]) i++;
  if (rows.length < 2) return rows[0][1];
  const [a, p] = rows[i], [b, q] = rows[i + 1], u = clamp((t - a) / (b - a)), d = b - a, h = u * u * (3 - 2 * u);
  const slope = (j, n) => { const l = rows[j - 1], r = rows[j + 1]; if (!l || !r) return 0; const s = (rows[j][1][n] - l[1][n]) / (rows[j][0] - l[0]), e = (r[1][n] - rows[j][1][n]) / (r[0] - rows[j][0]); return s * e <= 0 ? 0 : 2 * s * e / (s + e); };
  return p.map((x, n) => x * (1 - h) + q[n] * h + d * (u * (1 - u) * (1 - u) * slope(i, n) - u * u * (1 - u) * slope(i + 1, n)));
}

/** Runs a piece of drawing code over a whole picture. */
export function screenPass(R) {
  const flat = new T.Scene(), eye = new T.OrthographicCamera(-1, 1, 1, -1, 0, 1), quad = new T.Mesh(new T.PlaneGeometry(2, 2)); quad.frustumCulled = false; flat.add(quad);
  const run = (material, to, face = 0) => { quad.material = material; const auto = R.autoClear; R.autoClear = false; R.setRenderTarget(to, face); R.render(flat, eye); R.autoClear = auto; };
  run.paint = (code, uniforms, o = {}) => new T.ShaderMaterial({ vertexShader: 'varying vec2 u;void main(){u=uv;gl_Position=vec4(position.xy,0.,1.);}', fragmentShader: (code.includes('varying vec2 u') ? '' : 'varying vec2 u;') + code, uniforms: Object.fromEntries(Object.entries(uniforms).map(([k, value]) => [k, { value }])), depthTest: false, depthWrite: false, ...o });
  return run;
}

export function studio(canvas, W, H) {
  const R = new T.WebGLRenderer({ canvas, antialias: false, preserveDrawingBuffer: true, powerPreference: 'high-performance' });
  R.setSize(W, H, false); R.toneMapping = T.NoToneMapping; R.autoClear = false;
  const cam = new T.PerspectiveCamera(50, W / H, .05, 4000), half = { type: T.HalfFloatType, depthBuffer: false }, run = screenPass(R);
  const one = new T.WebGLRenderTarget(W, H, { type: T.HalfFloatType, samples: 4 }), sum = new T.WebGLRenderTarget(W, H, { type: T.FloatType, depthBuffer: false });
  const glow = [4, 8, 16, 32].map(k => [0, 1].map(() => new T.WebGLRenderTarget(W / k | 0, H / k | 0, half)));
  const add = run.paint('uniform sampler2D a;uniform float k;void main(){gl_FragColor=vec4(min(texture2D(a,u).rgb,vec3(14.))*k,1.);}', { a: one.texture, k: 1 }, { blending: T.CustomBlending, blendSrc: T.OneFactor, blendDst: T.OneFactor });
  const hot = run.paint('uniform sampler2D a;void main(){vec3 c=texture2D(a,u).rgb;float l=max(c.r,max(c.g,c.b));gl_FragColor=vec4(c*smoothstep(1.05,2.6,l),1.);}', { a: sum.texture });
  const blur = run.paint('uniform sampler2D a;uniform vec2 d;void main(){vec3 c=vec3(0.);float s=0.;for(int i=-7;i<=7;i++){float w=exp(-float(i*i)/18.);c+=texture2D(a,u+d*float(i)).rgb*w;s+=w;}gl_FragColor=vec4(c/s,1.);}', { a: null, d: new T.Vector2() });
  const soft = [6, 12].map(k => [0, 1].map(() => new T.WebGLRenderTarget(W / k | 0, H / k | 0, half))), copy = run.paint('uniform sampler2D a;void main(){gl_FragColor=vec4(min(texture2D(a,u).rgb,vec3(2.)),1.);}', { a: null });
  const develop = run.paint(`uniform sampler2D a,b0,b1,b2,b3,s0,s1;uniform float t,ex,sat,veil,mist,flash;uniform vec2 px;
    vec3 top(vec3 x){return mix(x,.82+.18*(1.-exp(-(x-.82)/.18)),step(.82,x));}
    float h(vec2 p){vec3 q=fract(vec3(p.xyx)*.1031);q+=dot(q,q.yzx+33.33);return fract((q.x+q.y)*q.z);}
    void main(){vec3 c=texture2D(a,u).rgb;vec3 n=(texture2D(a,u+vec2(px.x,0.)).rgb+texture2D(a,u-vec2(px.x,0.)).rgb+texture2D(a,u+vec2(0.,px.y)).rgb+texture2D(a,u-vec2(0.,px.y)).rgb)*.25;
      c=max(c+(c-n)*.42,c*.6);c+=veil*(.10*texture2D(b0,u).rgb+.13*texture2D(b1,u).rgb+.14*texture2D(b2,u).rgb+.12*texture2D(b3,u).rgb);
      vec3 q=mix(texture2D(s0,u).rgb,texture2D(s1,u).rgb,.5);c=mix(c,q*.62,smoothstep(0.,.6,mist));
      vec2 v=(u-.5)*vec2(1.,1.12);c*=ex*(1.06-1.25*pow(dot(v,v),1.25)*1.6);c+=flash*vec3(1.,.96,.9);c=top(max(c,0.));c=pow(c,vec3(1./2.2));
      float l=dot(c,vec3(.3,.59,.11));c=mix(vec3(l),c,sat);c=mix(c,c*c*(3.-2.*c),.20);vec2 g=floor(u/px)+vec2(t*617.,t*331.);c+=(h(g)+h(g+71.3)-1.)*(.010+.012*(1.-l));gl_FragColor=vec4(c,1.);}`,
  { a: sum.texture, b0: glow[0][0].texture, b1: glow[1][0].texture, b2: glow[2][0].texture, b3: glow[3][0].texture, s0: soft[0][0].texture, s1: soft[1][0].texture, t: 0, ex: 1, sat: 1.08, veil: 1, mist: 0, flash: 0, px: new T.Vector2(1 / W, 1 / H) });
  /** set: { scene, first(t), pose(t) }. o: { ex, veil, mist (blurs the whole map), flash } */
  function shoot(set, t, samples, o, shutter = 1 / 50) {
    R.setRenderTarget(sum); R.setClearColor(0, 1); R.clear(); add.uniforms.k.value = 1 / samples; set.first(t);
    for (let i = 0; i < samples; i++) {
      const now = t + ((i + .5) / samples - .5) * shutter, j = [(i * .75487766 + .5) % 1 - .5, (i * .56984029 + .5) % 1 - .5]; set.pose(now);
      R.setRenderTarget(one); R.clear(); 
      cam.setViewOffset(W, H, j[0] * 1.2, -j[1] * 1.2, W, H); R.setRenderTarget(one); R.render(set.scene, cam); run(add, sum);
    }
    if (o.mist > .001) { let from = sum.texture; for (const [p, q] of soft) { copy.uniforms.a.value = from; run(copy, p); for (let k = 0; k < 3; k++) { blur.uniforms.a.value = p.texture; blur.uniforms.d.value.set((.5 + o.mist) / p.width, 0); run(blur, q); blur.uniforms.a.value = q.texture; blur.uniforms.d.value.set(0, (.5 + o.mist) / p.height); run(blur, p); } from = p.texture; } }
    let src = sum.texture;
    glow.forEach(([p, q], i) => { if (i) { blur.uniforms.a.value = src; blur.uniforms.d.value.set(0, 0); run(blur, p); } else run(hot, p); for (let k = 0; k < 2; k++) { blur.uniforms.a.value = p.texture; blur.uniforms.d.value.set(1.3 / p.width, 0); run(blur, q); blur.uniforms.a.value = q.texture; blur.uniforms.d.value.set(0, 1.3 / p.height); run(blur, p); } src = p.texture; });
    develop.uniforms.t.value = t % 1; develop.uniforms.ex.value = o.ex ?? 1; develop.uniforms.veil.value = o.veil ?? 1; develop.uniforms.mist.value = o.mist ?? 0; develop.uniforms.flash.value = o.flash ?? 0; run(develop, null);
  }
  return { R, cam, shoot };
}
