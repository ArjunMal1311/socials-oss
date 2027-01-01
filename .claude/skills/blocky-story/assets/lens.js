// The camera and the light. One picture is the sum of many samples: in each one the sun, the sky, the edge light and the spot stand a little elsewhere, all
// four with shadows, and people and camera have moved a little on. The sum has soft shadows, dark corners, depth and movement blur.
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

const sRGB = c => new T.Color(c);
export function studio(canvas, W, H, scene) {
  const R = new T.WebGLRenderer({ canvas, antialias: false, preserveDrawingBuffer: true, powerPreference: 'high-performance' });
  R.setSize(W, H, false); R.shadowMap.enabled = true; R.shadowMap.type = T.PCFShadowMap; R.shadowMap.autoUpdate = true; R.toneMapping = T.NoToneMapping;
  const cam = new T.PerspectiveCamera(40, W / H, .08, 400), half = { type: T.HalfFloatType, depthBuffer: false };
  const sun = (px) => { const l = new T.DirectionalLight('#fff', 1); l.castShadow = true; l.shadow.mapSize.set(px, px); l.shadow.bias = -.0006; l.shadow.normalBias = .022; l.shadow.camera.near = 1; l.shadow.camera.far = 90; l.shadow.autoUpdate = false; scene.add(l, l.target); return l; };
  const key = sun(2048), dome = sun(1536), rim = sun(1536), hemi = new T.HemisphereLight('#fff', '#fff', .2), spot = new T.SpotLight('#fff', 0, 0, .6, .6, 2), points = [0, 1, 2].map(() => new T.PointLight('#fff', 0, 0, 2));
  let first = true; spot.castShadow = true; spot.shadow.mapSize.set(1536, 1536); spot.shadow.bias = -.0008; spot.shadow.normalBias = .02; spot.shadow.camera.near = .15; spot.shadow.autoUpdate = false; scene.add(hemi, spot, spot.target, ...points);
  const one = new T.WebGLRenderTarget(W, H, { type: T.HalfFloatType }), sum = new T.WebGLRenderTarget(W, H, { type: T.FloatType, depthBuffer: false });
  const glow = [4, 8, 16].map(k => [0, 1].map(() => new T.WebGLRenderTarget(W / k | 0, H / k | 0, half)));
  const flat = new T.Scene(), eye = new T.OrthographicCamera(-1, 1, 1, -1, 0, 1), quad = new T.Mesh(new T.PlaneGeometry(2, 2)); quad.frustumCulled = false; flat.add(quad);
  const pass = (material, to) => { quad.material = material; R.setRenderTarget(to); R.render(flat, eye); };
  const paint = (code, uniforms, o = {}) => new T.ShaderMaterial({
    vertexShader: 'varying vec2 u;void main(){u=uv;gl_Position=vec4(position.xy,0.,1.);}', fragmentShader: 'varying vec2 u;' + code,
    uniforms: Object.fromEntries(Object.entries(uniforms).map(([k, value]) => [k, { value }])), depthTest: false, depthWrite: false, ...o });
  const add = paint('uniform sampler2D a;uniform float k;void main(){gl_FragColor=vec4(min(texture2D(a,u).rgb,vec3(9.))*k,1.);}', { a: one.texture, k: 1 }, { blending: T.CustomBlending, blendSrc: T.OneFactor, blendDst: T.OneFactor });
  const hot = paint('uniform sampler2D a;void main(){vec3 c=texture2D(a,u).rgb;float l=max(c.r,max(c.g,c.b));gl_FragColor=vec4(c*smoothstep(1.0,3.2,l),1.);}', { a: sum.texture });
  const blur = paint('uniform sampler2D a;uniform vec2 d;void main(){vec3 c=vec3(0.);float s=0.;for(int i=-7;i<=7;i++){float w=exp(-float(i*i)/18.);c+=texture2D(a,u+d*float(i)).rgb*w;s+=w;}gl_FragColor=vec4(c/s,1.);}', { a: null, d: new T.Vector2() });
  const develop = paint(`uniform sampler2D a,b0,b1,b2;uniform float t,ex,sat,haze,flash;uniform vec3 low,high;uniform vec2 px;
    vec3 film(vec3 x){return clamp((x*(2.51*x+.03))/(x*(2.43*x+.59)+.14),0.,1.);}
    float h(vec2 p){return fract(sin(dot(p,vec2(12.98,78.23)))*43758.5);}
    void main(){vec3 c=texture2D(a,u).rgb;
      vec3 n=(texture2D(a,u+vec2(px.x,0.)).rgb+texture2D(a,u-vec2(px.x,0.)).rgb+texture2D(a,u+vec2(0.,px.y)).rgb+texture2D(a,u-vec2(0.,px.y)).rgb)*.25;
      c=max(c+(c-n)*.12,c*.6);
      c+=haze*(.20*texture2D(b0,u).rgb+.20*texture2D(b1,u).rgb+.26*texture2D(b2,u).rgb);
      vec2 v=u-.5;c*=ex*(1.-.75*dot(v,v));c=film(c);c=pow(c,vec3(1./2.2));
      float l=dot(c,vec3(.3,.59,.11));c=mix(vec3(l),c,sat);c=mix(c,c*c*(3.-2.*c),.30);c+=low*(1.-smoothstep(.0,.45,l));c*=mix(vec3(1.),high,smoothstep(.3,1.,l));c=mix(c,vec3(1.),flash);c+=(h(u*vec2(1080.,1920.)+t)-.5)*.014;gl_FragColor=vec4(c,1.);}`,
  { a: sum.texture, b0: glow[0][0].texture, b1: glow[1][0].texture, b2: glow[2][0].texture, t: 0, ex: 1, sat: 1.14, haze: 1, flash: 0, low: V(), high: V(1, 1, 1), px: new T.Vector2(1 / W, 1 / H) });

  /** light: { key: {from, size, color, by}, sky: {up, side, low, by}, rim: {from, size, color, by}, bounce: {sky, ground, by}, spot: {p, to, angle, color, by, size}, points: [{p, color, by, r}] } */
  function shoot(t, samples, moment, shutter = 1 / 60, moves = 10) {
    moves = Math.min(moves, samples); R.autoClear = false; R.setRenderTarget(sum); R.setClearColor(0, 1); R.clear(); add.uniforms.k.value = 1 / samples; let was = -1, v, Lg;
    for (let i = 0; i < samples; i++) {
      const step = Math.min(moves - 1, i * moves / samples | 0); if (step !== was) { was = step; v = moment(t + ((step + .5) / moves - .5) * shutter, t); Lg = v.light; }
      const h1 = (i * .75487766 + .5) % 1, h2 = (i * .56984029 + .5) % 1, h3 = (i * .6180339 + .25) % 1, h4 = (i * .3247179 + .7) % 1, a = h1 * 6.28319, c = v.look, reach = v.reach || 7;
      const aim = (l, d) => { l.position.copy(c).add(d); l.target.position.copy(c); const f = l.shadow.camera; if (f.right !== reach) { f.left = f.bottom = -reach; f.right = f.top = reach; f.updateProjectionMatrix(); } l.shadow.needsUpdate = l.intensity > 0; };
      const disc = (l, s) => { const from = V(...s.from).normalize(), u = V(0, 1, .01).cross(from).normalize(), w = from.clone().cross(u), r = Math.sqrt(h2) * (s.size ?? .08); l.color.copy(sRGB(s.color)); l.intensity = s.by; aim(l, from.addScaledVector(u, r * Math.cos(a)).addScaledVector(w, r * Math.sin(a)).normalize().multiplyScalar(40)); };
      disc(key, Lg.key); disc(rim, Lg.rim);
      { const y = Math.sqrt(1 - h4 * .985), q = Math.sqrt(1 - y * y), b = h3 * 6.28319, d = V(q * Math.cos(b), y, q * Math.sin(b)), s = Lg.sky; dome.color.copy(sRGB(s.side)).lerp(sRGB(s.up), y); if (s.left) dome.color.lerp(sRGB(d.x < 0 ? s.left : s.right), q * Math.abs(d.x)); dome.intensity = s.by; aim(dome, d.multiplyScalar(40)); }
      hemi.color.copy(sRGB(Lg.bounce.sky)); hemi.groundColor.copy(sRGB(Lg.bounce.ground)); hemi.intensity = Lg.bounce.by;
      const s = Lg.spot; spot.intensity = s ? s.by : 0; if (s && s.by > 0) { const r = Math.sqrt(h2) * (s.size ?? .15); spot.color.copy(sRGB(s.color)); spot.position.set(s.p[0] + r * Math.cos(a), s.p[1] + r * Math.sin(a) * .4, s.p[2] + r * Math.sin(a)); spot.target.position.set(...s.to); spot.angle = s.angle ?? .7; spot.penumbra = s.soft ?? .7; spot.shadow.needsUpdate = true; }
      points.forEach((l, j) => { const q = Lg.points?.[j]; l.intensity = q ? q.by : 0; if (q) { const r = q.r ?? .12; l.color.copy(sRGB(q.color)); l.position.set(q.p[0] + r * Math.cos(a), q.p[1] + r * (h4 - .5) * 2, q.p[2] + r * Math.sin(a)); } });
      if (first) { first = false; for (const l of [key, dome, rim, spot]) l.shadow.needsUpdate = true; }   // every shadow picture has to exist once
      cam.fov = v.fov; cam.position.copy(v.pos); cam.up.set(Math.sin(v.roll || 0), Math.cos(v.roll || 0), 0); cam.lookAt(v.look); cam.updateProjectionMatrix(); cam.updateMatrixWorld();
      const right = V().setFromMatrixColumn(cam.matrixWorld, 0), up = V().setFromMatrixColumn(cam.matrixWorld, 1), hh = Math.tan(v.fov * Math.PI / 360) * v.focus, hw = hh * W / H, L = Math.sqrt((i + .5) / samples) * v.lens, g = i * 2.39996, x = L * Math.cos(g), z = L * Math.sin(g);
      cam.position.addScaledVector(right, x).addScaledVector(up, z); cam.updateMatrixWorld(); cam.projectionMatrix.elements[8] -= x / hw + (h2 - .5) * 2.4 / W; cam.projectionMatrix.elements[9] -= z / hh + (h3 - .5) * 2.4 / H; cam.projectionMatrixInverse.copy(cam.projectionMatrix).invert();
      R.setRenderTarget(one); R.clear(); R.render(scene, cam); pass(add, sum);
    }
    let src = sum.texture;
    glow.forEach(([p, q], i) => { if (i) { blur.uniforms.a.value = src; blur.uniforms.d.value.set(0, 0); pass(blur, p); } else pass(hot, p); for (let k = 0; k < 2; k++) { blur.uniforms.a.value = p.texture; blur.uniforms.d.value.set(1.3 / p.width, 0); pass(blur, q); blur.uniforms.a.value = q.texture; blur.uniforms.d.value.set(0, 1.3 / p.height); pass(blur, p); } src = p.texture; });
    const D = develop.uniforms; D.t.value = t % 1; D.ex.value = v.ex ?? 1; D.haze.value = v.haze ?? 1; D.flash.value = v.flash ?? 0; D.sat.value = v.sat ?? 1.14; D.low.value.set(...(v.low || [0, 0, .01])); D.high.value.set(...(v.high || [1, 1, 1])); pass(develop, null); return v;
  }
  return { R, cam, shoot };
}
