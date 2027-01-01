// The camera, the lamps, the air and the film. One picture is the sum of many samples: in each one every lamp stands somewhere else on its own disc, a
// second light somewhere on the dome above, and the eye somewhere else in the lens. The sum has soft shadows, dark corners, shallow focus and movement blur.
import * as T from 'three';
export { T };
export const V = (x = 0, y = 0, z = 0) => new T.Vector3(x, y, z);
export const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x)), lerp = (a, b, k) => a + (b - a) * k;
export const ease = x => { x = clamp(x); return x * x * (3 - 2 * x); }, out = x => 1 - (1 - clamp(x)) ** 3, span = (t, a, b) => clamp((t - a) / (b - a));
export const random = s => () => (s = (s * 16807) % 2147483647) / 2147483647;
export const NOISE = `
float h1(vec2 p){p=fract(p*vec2(.1031,.1030));p+=dot(p,p.yx+33.33);return fract((p.x+p.y)*p.x);}
vec2 h2(vec2 p){vec3 q=fract(vec3(p.xyx)*vec3(.1031,.1030,.0973));q+=dot(q,q.yzx+33.33);return fract((q.xx+q.yz)*q.zy);}
float vn(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*f*(f*(f*6.-15.)+10.);return mix(mix(h1(i),h1(i+vec2(1,0)),f.x),mix(h1(i+vec2(0,1)),h1(i+vec2(1,1)),f.x),f.y);}
float fbm(vec2 p){float s=0.,a=.5;for(int i=0;i<6;i++){s+=a*vn(p);p=mat2(1.6,1.2,-1.2,1.6)*p+7.3;a*=.5;}return s;}
float fb3(vec2 p){float s=0.,a=.55;for(int i=0;i<3;i++){s+=a*vn(p);p=mat2(1.6,1.2,-1.2,1.6)*p+7.3;a*=.5;}return s;}
float ridge(vec2 p){float s=0.,a=.5,w=1.;for(int i=0;i<6;i++){float n=1.-abs(vn(p)*2.-1.);n*=n*w;w=clamp(n*1.8,0.,1.);s+=a*n;p=mat2(1.6,1.2,-1.2,1.6)*p+3.1;a*=.5;}return s;}
vec3 cell(vec2 p){vec2 i=floor(p),f=fract(p);float a=9.,b=9.,id=0.;for(int y=-1;y<=1;y++)for(int x=-1;x<=1;x++){vec2 g=vec2(x,y),o=h2(i+g),r=g+o-f;float d=dot(r,r);if(d<a){b=a;a=d;id=h1(i+g+3.7);}else if(d<b)b=d;}return vec3(sqrt(a),sqrt(b),id);}
`;

export function studio(canvas, W, H) {
  const R = new T.WebGLRenderer({ canvas, antialias: false, preserveDrawingBuffer: true, powerPreference: 'high-performance' });
  R.setSize(W, H, false); R.shadowMap.enabled = true; R.shadowMap.type = T.PCFShadowMap; R.shadowMap.autoUpdate = false; R.toneMapping = T.NoToneMapping;
  const cam = new T.PerspectiveCamera(40, W / H, .05, 400), half = { type: T.HalfFloatType, depthBuffer: false };
  const one = new T.WebGLRenderTarget(W, H, { type: T.HalfFloatType, depthTexture: new T.DepthTexture(W, H, T.UnsignedIntType) }), sum = new T.WebGLRenderTarget(W, H, { type: T.FloatType, depthBuffer: false });
  const glow = [4, 8, 16].map(k => [0, 1].map(() => new T.WebGLRenderTarget(Math.ceil(W / k), Math.ceil(H / k), half)));
  const flat = new T.Scene(), eye = new T.OrthographicCamera(-1, 1, 1, -1, 0, 1), quad = new T.Mesh(new T.PlaneGeometry(2, 2)); quad.frustumCulled = false; flat.add(quad);
  const pass = (material, to) => { quad.material = material; R.setRenderTarget(to); R.render(flat, eye); };
  const paint = (code, uniforms, o = {}) => new T.ShaderMaterial({
    vertexShader: 'varying vec2 u;void main(){u=uv;gl_Position=vec4(position.xy,0.,1.);}', fragmentShader: 'varying vec2 u;' + code,
    uniforms: Object.fromEntries(Object.entries(uniforms).map(([k, value]) => [k, { value }])), depthTest: false, depthWrite: false, ...o });
  const plus = { blending: T.CustomBlending, blendSrc: T.OneFactor, blendDst: T.OneFactor, transparent: true };
  const add = paint('uniform sampler2D a;uniform float k;void main(){gl_FragColor=vec4(min(texture2D(a,u).rgb,vec3(14.))*k,1.);}', { a: one.texture, k: 1 }, plus);
  // the air: light from one lamp caught by dust, a few steps along every ray, somewhere else in every sample
  const air = paint(NOISE + `uniform sampler2D z;uniform mat4 inv;uniform vec3 eye,at,to,tint;uniform float cosa,by,seed,k,now,reach,low;
    void main(){float d=texture2D(z,u).r;vec4 q=inv*vec4(u*2.-1.,d*2.-1.,1.);vec3 p=q.xyz/q.w,r=p-eye;float L=min(length(r),reach);r=normalize(r);vec3 ax=normalize(to-at);float s=0.,j=h1(gl_FragCoord.xy+seed*61.7);
      for(int i=0;i<8;i++){float x=(float(i)+j)/8.*L;vec3 w=eye+r*x,l=w-at;float m=length(l);l/=m;float c=smoothstep(cosa,mix(cosa,1.,.55),dot(l,ax));float n=fb3(w.xy*.9+vec2(now*.05,-now*.08)+w.z*.7);s+=c*(.35+1.3*n*n)/(1.+m*m*.12)*smoothstep(low-.02,low+.02,w.y);}
      gl_FragColor=vec4(tint*by*s*L/8.*k,1.);}`, { z: one.depthTexture, inv: new T.Matrix4(), eye: V(), at: V(), to: V(), tint: V(1, 1, 1), cosa: .9, by: 0, seed: 0, k: 1, now: 0, reach: 40, low: -999 }, plus);
  const hot = paint('uniform sampler2D a;void main(){vec3 c=texture2D(a,u).rgb;float l=max(c.r,max(c.g,c.b));gl_FragColor=vec4(c*smoothstep(.75,2.4,l),1.);}', { a: sum.texture });
  const blur = paint('uniform sampler2D a;uniform vec2 d;void main(){vec3 c=vec3(0.);float s=0.;for(int i=-7;i<=7;i++){float w=exp(-float(i*i)/18.);c+=texture2D(a,u+d*float(i)).rgb*w;s+=w;}gl_FragColor=vec4(c/s,1.);}', { a: null, d: new T.Vector2() });
  // the film: soft, slightly coloured corners, halation, a curve with a toe, split colours, a dark frame, and grain that is strongest in the greys
  const develop = paint(NOISE + `uniform sampler2D a,b0,b1,b2;uniform float t,ex,sat,haze,dark,grain,mono,contrast,soft,asp,lift;uniform vec3 lo,hi;uniform vec2 px;
    vec3 film(vec3 x){return clamp((x*(2.51*x+.03))/(x*(2.43*x+.59)+.14),0.,1.);}
    void main(){vec2 v=u-.5;v.x*=min(asp,1.8);float r2=dot(v,v);vec2 dir=(u-.5);float e=smoothstep(.10,.62,r2)*soft;vec3 c=vec3(0.);float ws=0.;
      for(int i=0;i<13;i++){float f=float(i),g=f*2.39996,R=sqrt(f/13.)*e*.0075;vec2 o=vec2(cos(g),sin(g)*asp)*R;vec2 s=u+o;float ca=.0009*soft*(.3+r2*3.);c+=vec3(texture2D(a,s+dir*ca).r,texture2D(a,s).g,texture2D(a,s-dir*ca).b);ws+=1.;}c/=ws;
      vec3 n=(texture2D(a,u+vec2(px.x,0.)).rgb+texture2D(a,u-vec2(px.x,0.)).rgb+texture2D(a,u+vec2(0.,px.y)).rgb+texture2D(a,u-vec2(0.,px.y)).rgb)*.25;c=max(c+(texture2D(a,u).rgb-n)*.45*(1.-e),c*.55);
      c+=haze*(.14*texture2D(b0,u).rgb+.15*texture2D(b1,u).rgb+.2*texture2D(b2,u).rgb*vec3(1.12,1.,.9));
      c*=ex*mix(1.,exp(-r2*3.1),dark);c=film(c);c=pow(c,vec3(1./2.2));float l=dot(c,vec3(.3,.59,.11));
      c=mix(vec3(l),c,sat);c=mix(c,c*c*(3.-2.*c),contrast);c=mix(c,vec3(l)*vec3(1.0,.985,.95),mono);
      c+=lo*(1.-smoothstep(0.,.45,l))+hi*smoothstep(.35,1.,l);c=lift+c*(1.-lift);
      vec2 gp=u/px/max(1.,1./(px.y*1080.));float g=(h1(gp+t*917.)+h1(gp*.5+t*311.)+vn(gp*.45+t*77.))/3.-.5;c+=g*grain*(1.2-abs(l*2.-.8)*.7);gl_FragColor=vec4(c,1.);}`,
  { a: sum.texture, b0: glow[0][0].texture, b1: glow[1][0].texture, b2: glow[2][0].texture, t: 0, ex: 1, sat: 1, haze: 1, dark: 1, grain: .06, mono: 0, contrast: .3, soft: 1, asp: W / H, lift: 0, lo: V(), hi: V(), px: new T.Vector2(1 / W, 1 / H) });
  const FILM = { ex: 1, sat: 1, haze: 1, dark: .85, grain: .075, mono: 0, contrast: .3, soft: 1, lift: .012, lo: [0, .004, .012], hi: [.012, .004, -.012] };

  const dome = new T.DirectionalLight('#fff', 1); dome.castShadow = true; dome.shadow.mapSize.set(1024, 1024); dome.shadow.bias = -.0015; dome.shadow.normalBias = .02; dome.shadow.camera.far = 80;
  /** set: { scene, lamps: [{ light, at, to, size }], dome: { by, top, side, reach }, beam: { lamp, by, tint, angle }, pose(t), draw(t), view(t), film } */
  function shoot(set, t, samples, target = null, shutter = 1 / 50) {
    const D = set.dome || { by: .3 }; if (D.by) { set.scene.add(dome, dome.target); }
    set.draw?.(t);
    R.autoClear = false; R.setRenderTarget(sum); R.setClearColor(0, 1); R.clear(); add.uniforms.k.value = 1 / samples;
    const moves = Math.min(samples, 8); let was = -1, v;
    for (let i = 0; i < samples; i++) {
      const step = Math.min(moves - 1, i * moves / samples | 0);
      if (step !== was) { was = step; const now = t + ((step + .5) / moves - .5) * shutter; set.pose?.(now); v = set.view(now); }
      const r1 = (i * .75487766 + .5) % 1, r2 = (i * .56984029 + .5) % 1, r3 = (i * .6180339 + .25) % 1, r4 = (i * .3247179 + .7) % 1;
      for (const l of set.lamps || []) {
        const g = r1 * 6.28319, r = Math.sqrt(r2) * (l.size ?? .3), p = l.at, d = l.to || V();
        const ax = d.clone().sub(p).normalize(), sx = V(0, 1, .01).cross(ax).normalize(), sy = ax.clone().cross(sx);
        l.light.position.copy(p).addScaledVector(sx, r * Math.cos(g)).addScaledVector(sy, r * Math.sin(g)); l.light.target.position.copy(d); l.light.target.updateMatrixWorld();
      }
      if (D.by) {
        const y = Math.sqrt(1 - r4 * .94), q = Math.sqrt(1 - y * y), b = r3 * 6.28319, c = D.at || v.look, reach = D.reach || 5, f = dome.shadow.camera;
        dome.position.set(c.x + q * Math.cos(b) * 30, c.y + y * 30, c.z + q * Math.sin(b) * 30); dome.target.position.copy(c); dome.target.updateMatrixWorld();
        if (f.right !== reach) { f.left = f.bottom = -reach; f.right = f.top = reach; f.updateProjectionMatrix(); }
        const top = D.top || [1, 1, 1], side = D.side || top, k = y; dome.color.setRGB(lerp(side[0], top[0], k), lerp(side[1], top[1], k), lerp(side[2], top[2], k)); dome.intensity = D.by;
      }
      R.shadowMap.needsUpdate = true;
      const asp = W / H, tall = Math.max(1, 1.7778 * (v.keep ?? .56) / asp);
      cam.fov = 2 * Math.atan(Math.tan(v.fov * Math.PI / 360) * tall) * 180 / Math.PI; cam.position.copy(v.pos); cam.up.set(Math.sin(v.roll || 0), Math.cos(v.roll || 0), 0); if (v.up) cam.up.copy(v.up); cam.lookAt(v.look); cam.updateProjectionMatrix(); cam.updateMatrixWorld();
      const focus = v.focus?.isVector3 ? v.focus.clone().applyMatrix4(cam.matrixWorldInverse).z * -1 : v.focus || v.pos.distanceTo(v.look);
      const right = V().setFromMatrixColumn(cam.matrixWorld, 0), up = V().setFromMatrixColumn(cam.matrixWorld, 1), hh = Math.tan(cam.fov * Math.PI / 360) * focus, hw = hh * asp;
      const L = Math.sqrt((i + .5) / samples) * (v.lens ?? .04), g = i * 2.39996, x = L * Math.cos(g), z = L * Math.sin(g);
      cam.position.addScaledVector(right, x).addScaledVector(up, z); cam.updateMatrixWorld();
      cam.projectionMatrix.elements[8] -= x / hw + (r2 - .5) * 2.2 / W; cam.projectionMatrix.elements[9] -= z / hh + (r3 - .5) * 2.2 / H; cam.projectionMatrixInverse.copy(cam.projectionMatrix).invert();
      R.setRenderTarget(one); R.clear(); R.render(set.scene, cam); pass(add, sum);
      for (const B of set.beams || []) {
        const q = air.uniforms; q.inv.value.copy(cam.matrixWorld).multiply(cam.projectionMatrixInverse); q.eye.value.copy(cam.position); q.at.value.copy(B.at || B.lamp.at); q.to.value.copy(B.to || B.lamp.to || V()); q.tint.value.set(...(B.tint || [1, .9, .7]));
        q.cosa.value = Math.cos(B.angle ?? B.lamp.light.angle); q.by.value = B.by; q.seed.value = i; q.k.value = 1 / samples; q.now.value = t; q.reach.value = B.reach || 40; q.low.value = B.low ?? -999; pass(air, sum);
      }
    }
    let src = sum.texture;
    glow.forEach(([p, q], i) => {
      if (i) { blur.uniforms.a.value = src; blur.uniforms.d.value.set(0, 0); pass(blur, p); } else pass(hot, p);
      for (let k = 0; k < 2; k++) { blur.uniforms.a.value = p.texture; blur.uniforms.d.value.set(1.3 / p.width, 0); pass(blur, q); blur.uniforms.a.value = q.texture; blur.uniforms.d.value.set(0, 1.3 / p.height); pass(blur, p); }
      src = p.texture;
    });
    const f = { ...FILM, ...set.film, ...(v.film || {}) }; for (const k in f) { const q = develop.uniforms[k]; if (Array.isArray(f[k])) q.value.set(...f[k]); else q.value = f[k]; }
    develop.uniforms.t.value = Math.round(t * 30) / 30 % 7.1; pass(develop, target);
    if (D.by) set.scene.remove(dome, dome.target);
  }
  return { R, cam, shoot, pass, paint, W, H };
}
