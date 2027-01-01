// The camera and the light. One picture is the sum of many samples. In each one every lamp stands at another point of its glass and the pale light from
// above comes from another side, all with shadows, and a few steps of the dust in each beam are added. The sum has soft shadows, dark corners, beams that
// people cut through, a lens and movement blur, without any of the usual tricks.
import * as T from 'three';
export const V = (x = 0, y = 0, z = 0) => new T.Vector3(x, y, z);
export const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x)), lerp = (a, b, k) => a + (b - a) * k;
export const ease = x => { x = clamp(x); return x * x * (3 - 2 * x); }, out = x => 1 - (1 - clamp(x)) ** 3;
export const random = s => () => (s = (s * 16807) % 2147483647) / 2147483647;
/** A value from rows of [seconds, value]; a value may be a number or a list. Smooth between the rows, still before the first and after the last. */
export function along(rows, t, curve = ease) {
  if (!Array.isArray(rows) || !Array.isArray(rows[0])) return rows;
  if (t <= rows[0][0]) return rows[0][1];
  for (let i = 1; i < rows.length; i++) if (t < rows[i][0]) {
    const [a, x] = rows[i - 1], [b, y] = rows[i], k = curve((t - a) / (b - a));
    return Array.isArray(x) ? x.map((q, j) => lerp(q, y[j], k)) : lerp(x, y, k);
  }
  return rows.at(-1)[1];
}
/** Several numbers along one smooth curve through all rows, without stopping at each: for the camera. */
export function glide(rows, t) {
  let i = 0; while (i < rows.length - 2 && t >= rows[i + 1][0]) i++;
  if (rows.length < 2) return rows[0][1];
  const [a, p] = rows[i], [b, q] = rows[i + 1], u = clamp((t - a) / (b - a)), d = b - a;
  const slope = (j, n) => { const l = rows[j - 1], r = rows[j + 1]; if (!l || !r) return 0; const s = (rows[j][1][n] - l[1][n]) / (rows[j][0] - l[0]), e = (r[1][n] - rows[j][1][n]) / (r[0] - rows[j][0]); return s * e <= 0 ? 0 : 2 * s * e / (s + e); };
  const h = u * u * (3 - 2 * u);
  return p.map((x, n) => x * (1 - h) + q[n] * h + d * (u * (1 - u) * (1 - u) * slope(i, n) - u * u * (1 - u) * slope(i + 1, n)));
}

export const LAMPS = 3;                                              // so many lamps throw shadows at once; more take turns
export function studio(canvas, W, H) {
  const R = new T.WebGLRenderer({ canvas, antialias: false, preserveDrawingBuffer: true, powerPreference: 'high-performance' });
  R.setSize(W, H, false); R.shadowMap.enabled = true; R.shadowMap.type = T.PCFShadowMap; R.shadowMap.autoUpdate = false; R.toneMapping = T.NoToneMapping;
  const cam = new T.PerspectiveCamera(40, W / H, .04, 160), back = new T.PerspectiveCamera(), half = { type: T.HalfFloatType, depthBuffer: false };
  const one = new T.WebGLRenderTarget(W, H, { type: T.HalfFloatType, depthTexture: new T.DepthTexture(W, H) }), sum = new T.WebGLRenderTarget(W, H, { type: T.FloatType, depthBuffer: false });
  const mist = new T.WebGLRenderTarget(W >> 1, H >> 1, { type: T.FloatType, depthBuffer: false }), mirror = new T.WebGLRenderTarget(W * .7 | 0, H * .7 | 0, { type: T.HalfFloatType });
  const glow = [4, 8, 16].map(k => [0, 1].map(() => new T.WebGLRenderTarget(W / k | 0, H / k | 0, half)));
  const flat = new T.Scene(), eye = new T.OrthographicCamera(-1, 1, 1, -1, 0, 1), quad = new T.Mesh(new T.PlaneGeometry(2, 2)); quad.frustumCulled = false; flat.add(quad);
  const pass = (material, to) => { quad.material = material; R.setRenderTarget(to); R.render(flat, eye); };
  const paint = (code, uniforms, o = {}) => new T.ShaderMaterial({
    vertexShader: 'varying vec2 u;void main(){u=uv;gl_Position=vec4(position.xy,0.,1.);}', fragmentShader: 'varying vec2 u;' + code,
    uniforms: Object.fromEntries(Object.entries(uniforms).map(([k, value]) => [k, { value }])), depthTest: false, depthWrite: false, ...o });
  const SAFE = 'vec3 ok(vec3 c){float s=c.r+c.g+c.b;return s>=0.&&s<3e4?c:vec3(0.);}';                                           // one pixel without a number would eat the whole picture in the glow
  const plus = { blending: T.CustomBlending, blendSrc: T.OneFactor, blendDst: T.OneFactor };
  const add = paint(SAFE + 'uniform sampler2D a;uniform float k;void main(){vec3 c=ok(texture2D(a,u).rgb);gl_FragColor=vec4(min(c,vec3(8.))*k,1.);}', { a: one.texture, k: 1 }, plus);
  // the dust in one beam: a few points on the way of the eye, most of them near the lamp, each one asks the lamp's shadow map whether it is lit
  const dust = paint(SAFE + `uniform sampler2D deep;uniform highp sampler2DShadow map;uniform mat4 back,room,lamp;uniform vec3 eye,at,dir,tone;uniform vec2 cone;uniform float k,seed,t;
    float h(vec2 p){return fract(sin(dot(p,vec2(12.9898,78.233)))*43758.5453);}
    float q3(vec3 p){vec3 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);vec2 o=vec2(0.,1.);
      #define g(a) fract(sin(dot(i+a,vec3(12.98,78.23,37.71)))*43758.5)
      return mix(mix(mix(g(o.xxx),g(o.yxx),f.x),mix(g(o.xyx),g(o.yyx),f.x),f.y),mix(mix(g(o.xxy),g(o.yxy),f.x),mix(g(o.xyy),g(o.yyy),f.x),f.y),f.z);}
    void main(){float z=texture2D(deep,u).r;vec4 p=back*vec4(vec3(u,z)*2.-1.,1.);vec3 w=(room*vec4(p.xyz/p.w,1.)).xyz,d=w-eye;float far=min(length(d),26.);d=normalize(d);
      float near=dot(at-eye,d),D=max(.12,length(eye+d*near-at)),a=atan(-near/D),b=atan((far-near)/D),s=0.;
      for(int i=0;i<5;i++){float e=(float(i)+fract(h(u*917.+seed)+seed*.618))/5.,x=near+D*tan(mix(a,b,e));vec3 q=eye+d*x,l=q-at;float r=length(l);l/=r;float c=dot(l,dir),in_=smoothstep(cone.x,cone.y,c);
        if(in_>0.){vec4 m=lamp*vec4(q,1.);in_*=texture(map,vec3(m.xy/m.w,m.z/m.w-.0004));float f=max(0.,dot(l,-d)),fw=.35+1.9*pow(max(0.,dot(l,d*-1.)*.5+.5),6.);s+=in_*fw*(.45+1.1*q3(q*2.6+vec3(t*.10,t*-.06,t*.05))*q3(q*.9+3.));}}
      gl_FragColor=vec4(min(ok(tone*s*(b-a)/(D*5.)*k),vec3(4.)),1.);}`,
  { deep: one.depthTexture, map: null, back: new T.Matrix4(), room: new T.Matrix4(), lamp: new T.Matrix4(), eye: V(), at: V(), dir: V(), tone: V(), cone: new T.Vector2(), k: 1, seed: 0, t: 0 }, plus);
  const hot = paint(SAFE + 'uniform sampler2D a,m;void main(){vec3 c=ok(texture2D(a,u).rgb+texture2D(m,u).rgb);float l=max(c.r,max(c.g,c.b));gl_FragColor=vec4(c*smoothstep(.9,2.8,l),1.);}', { a: sum.texture, m: mist.texture });
  const blur = paint('uniform sampler2D a;uniform vec2 d;void main(){vec3 c=vec3(0.);float s=0.;for(int i=-7;i<=7;i++){float w=exp(-float(i*i)/18.);c+=texture2D(a,u+d*float(i)).rgb*w;s+=w;}gl_FragColor=vec4(c/s,1.);}', { a: null, d: new T.Vector2() });
  const develop = paint(`uniform sampler2D a,m,b0,b1,b2;uniform float t,ex,sat;uniform vec2 px;
    vec3 film(vec3 x){return clamp((x*(2.51*x+.03))/(x*(2.43*x+.59)+.14),0.,1.);}
    float h(vec2 p){return fract(sin(dot(p,vec2(12.98,78.23)))*43758.5);}
    void main(){vec3 c=texture2D(a,u).rgb;
      vec3 n=(texture2D(a,u+vec2(px.x,0.)).rgb+texture2D(a,u-vec2(px.x,0.)).rgb+texture2D(a,u+vec2(0.,px.y)).rgb+texture2D(a,u-vec2(0.,px.y)).rgb)*.25;
      c=max(c+(c-n)*.30,c*.6);vec2 q=px*2.;c+=(texture2D(m,u).rgb*2.+texture2D(m,u+q).rgb+texture2D(m,u-q).rgb+texture2D(m,u+vec2(q.x,-q.y)).rgb+texture2D(m,u+vec2(-q.x,q.y)).rgb)/6.;
      c+=.13*texture2D(b0,u).rgb+.14*texture2D(b1,u).rgb+.16*texture2D(b2,u).rgb;
      vec2 v=u-.5;c*=ex*(1.-.95*dot(v,v));c=film(c);c=pow(c,vec3(1./2.2));
      float l=dot(c,vec3(.3,.59,.11));c=mix(vec3(l),c,sat);c=mix(c,c*c*(3.-2.*c),.34);c+=vec3(-.004,.004,.014)*(1.-smoothstep(.0,.35,l));c+=(h(u*vec2(1080.,1920.)+t)-.5)*.016;gl_FragColor=vec4(c,1.);}`,
  { a: sum.texture, m: mist.texture, b0: glow[0][0].texture, b1: glow[1][0].texture, b2: glow[2][0].texture, t: 0, ex: 1, sat: 1.08, px: new T.Vector2(1 / W, 1 / H) });

  /** set: { scene, sky: { light, tint(d) }, spots: [SpotLight], small: [PointLight], pose(t), now(t): { lamps, glows, air, sky, ground } }. view(t): { pos, look, fov, focus, lens, ex, roll } */
  function shoot(set, t, samples, view, shutter = 1 / 55, moves = 24) {
    moves = Math.min(moves, samples); R.autoClear = false; R.setClearColor(0, 1); for (const s of [sum, mist]) { R.setRenderTarget(s); R.clear(); } add.uniforms.k.value = 1 / samples;
    let was = -1, v, now;
    for (let i = 0; i < samples; i++) {
      const step = Math.min(moves - 1, i * moves / samples | 0);
      if (step !== was) { was = step; const at = set.within(t + ((step + .5) / moves - .5) * shutter, t); set.pose(at); v = view(at, t); now = set.now(at); }
      const h1 = (i * .75487766 + .5) % 1, h2 = (i * .56984029 + .5) % 1, h3 = (i * .6180339 + .25) % 1, h4 = (i * .3247179 + .7) % 1, a = h1 * 6.28319, disc = Math.sqrt(h2);
      // the pale light from above
      const reach = v.reach, y = Math.sqrt(1 - h4 * .93), q = Math.sqrt(1 - y * y), b = h3 * 6.28319, d = [q * Math.cos(b), y, q * Math.sin(b)], S = set.sky.light, c = S.shadow.camera, px = 2 * reach / S.shadow.mapSize.x;
      S.position.set(v.look.x + d[0] * 30, v.look.y + d[1] * 30, v.look.z + d[2] * 30); S.target.position.copy(v.look); Object.assign(c, { left: -reach, right: reach, top: reach, bottom: -reach, near: 1, far: 60 }); c.updateProjectionMatrix(); S.shadow.bias = -px * .7 / 60; S.shadow.normalBias = px * 1.2; S.color.setRGB(...set.sky.tint(d)); S.intensity = now.sky;
      // the lamps: the first ones always, the others take turns and count for those that wait
      const L = now.lamps, keep = L.length > LAMPS ? LAMPS - 1 : LAMPS, rest = Math.max(1, L.length - keep), turn = L.length > LAMPS ? keep + i % rest : 0, times = L.length > LAMPS ? samples / (Math.floor(samples / rest) + (turn - keep < samples % rest ? 1 : 0)) : 1;
      set.spots.forEach((s, j) => { const l = j < keep ? L[j] : L.length > LAMPS ? L[turn] : null, w = l?.size ?? .02; s.userData.air = 0; if (!l) { s.intensity = 0; s.position.set(0, -500, 0); s.target.position.set(0, -501, 0); s.angle = .05; return; } const r = disc * w; s.position.copy(l.p).add(V(r * Math.cos(a), r * Math.sin(a * 2) * .5, r * Math.sin(a))); s.target.position.copy(l.to); s.color.copy(l.c); s.intensity = l.by * (j < keep ? 1 : times); s.angle = l.angle; s.penumbra = l.soft ?? .6; s.distance = 0; s.shadow.camera.near = l.near ?? .06; s.shadow.camera.far = 40; s.shadow.bias = -.0004; s.shadow.normalBias = .006; s.userData.air = l.air ?? 1; });
      const G = now.glows, K = set.small.length, all = samples * K; set.small.forEach((l, j) => { const k = i * K + j, n = G.length; if (!n || (n >= all && k >= n)) { l.intensity = 0; return; } const o = G[k % n], m = Math.floor(all / n) + (k % n < all % n ? 1 : 0), w = o.r ?? .05; l.color.copy(o.c); l.intensity = o.by * samples / m; l.position.set(o.p.x + w * Math.cos(a), o.p.y + w * (h4 - .5), o.p.z + w * Math.sin(a)); });
      R.shadowMap.needsUpdate = true;
      cam.near = v.near ?? .04; cam.fov = v.fov; cam.position.copy(v.pos); cam.up.set(Math.sin(v.roll || 0), Math.cos(v.roll || 0), 0); cam.lookAt(v.look); cam.updateProjectionMatrix(); cam.updateMatrixWorld();
      const right = V().setFromMatrixColumn(cam.matrixWorld, 0), up = V().setFromMatrixColumn(cam.matrixWorld, 1), hh = Math.tan(v.fov * Math.PI / 360) * v.focus, hw = hh * W / H;
      const l = Math.sqrt((i + .5) / samples) * v.lens, g = i * 2.39996, x = l * Math.cos(g), z = l * Math.sin(g);
      cam.position.addScaledVector(right, x).addScaledVector(up, z); cam.updateMatrixWorld(); const e = cam.projectionMatrix.elements;
      e[8] -= x / hw + (h2 - .5) * 2.4 / W; e[9] -= z / hh + (h3 - .5) * 2.4 / H; cam.projectionMatrixInverse.copy(cam.projectionMatrix).invert();
      if (now.ground) {                                               // what the wet ground sees: the same camera, below it
        const m = V().setFromMatrixColumn(cam.matrixWorld, 2), n = cam.position; back.position.set(n.x, -n.y, n.z); back.up.set(up.x, -up.y, up.z).negate(); back.lookAt(n.x - m.x, -n.y + m.y, n.z - m.z); back.projectionMatrix.copy(cam.projectionMatrix); back.projectionMatrix.elements[9] *= -1; back.projectionMatrixInverse.copy(back.projectionMatrix).invert(); back.updateMatrixWorld();
        const G = now.ground; G.u.mirrorAt.value.set(.5, 0, 0, .5, 0, .5, 0, .5, 0, 0, .5, .5, 0, 0, 0, 1).multiply(back.projectionMatrix).multiply(back.matrixWorldInverse); G.u.mirror.value = null; for (const o of G.hide) o.visible = false; R.setRenderTarget(mirror); R.clear(); R.render(set.scene, back);
        for (const o of G.hide) o.visible = true; G.u.mirror.value = mirror.texture; const s = Math.sqrt(h4), k = h1 * 6.28319; G.u.stir.value.set(s * Math.cos(k), s * Math.sin(k));
      }
      R.setRenderTarget(one); R.clear(); R.render(set.scene, cam); pass(add, sum);
      if (now.air > 0) for (const s of set.spots) if (s.userData.air > 0 && s.intensity > 0 && s.shadow.map) {
        const u = dust.uniforms; u.map.value = s.shadow.map.depthTexture || s.shadow.map.texture; u.back.value.copy(cam.projectionMatrixInverse); u.room.value.copy(cam.matrixWorld); u.lamp.value.copy(s.shadow.matrix); u.eye.value.copy(cam.position); u.at.value.copy(s.position); u.dir.value.copy(s.target.position).sub(s.position).normalize(); u.tone.value.set(s.color.r, s.color.g, s.color.b).multiplyScalar(s.intensity); u.cone.value.set(Math.cos(s.angle), Math.cos(s.angle * (1 - s.penumbra))); u.k.value = now.air * s.userData.air * .035 / samples; u.seed.value = i * 1.37 + 1; u.t.value = t; pass(dust, mist);
      }
    }
    let src = sum.texture;
    glow.forEach(([p, q], i) => {
      if (i) { blur.uniforms.a.value = src; blur.uniforms.d.value.set(0, 0); pass(blur, p); } else pass(hot, p);
      for (let k = 0; k < 2; k++) { blur.uniforms.a.value = p.texture; blur.uniforms.d.value.set(1.3 / p.width, 0); pass(blur, q); blur.uniforms.a.value = q.texture; blur.uniforms.d.value.set(0, 1.3 / p.height); pass(blur, p); }
      src = p.texture;
    });
    develop.uniforms.t.value = t % 1; develop.uniforms.ex.value = v.ex; pass(develop, null);
    return v;
  }
  return { R, cam, shoot };
}
