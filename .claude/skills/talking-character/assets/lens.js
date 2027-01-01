// The camera and the light. One picture is the sum of many samples. In each one the work light stands at another point of its disc, a second lamp
// somewhere else on the dome above, both with shadows, and a few of the many small lamps take their turn. The sum has soft shadows, dark corners,
// dozens of lamps, a lens and movement blur, without any of the usual tricks. For clay each sample also lets the light in to another depth: near the
// edge of a shadow the red comes through first, as it does in an ear held against a lamp.
import * as T from 'three';
import { LIGHT } from './clay.js';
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

export function studio(canvas, W, H) {
  const R = new T.WebGLRenderer({ canvas, antialias: false, preserveDrawingBuffer: true, powerPreference: 'high-performance' });
  R.setSize(W, H, false); R.shadowMap.enabled = true; R.shadowMap.type = T.PCFShadowMap; R.shadowMap.autoUpdate = false; R.toneMapping = T.NoToneMapping;
  const cam = new T.PerspectiveCamera(40, W / H, .06, 120), half = { type: T.HalfFloatType, depthBuffer: false };
  const one = new T.WebGLRenderTarget(W, H, { type: T.HalfFloatType }), sum = new T.WebGLRenderTarget(W, H, { type: T.FloatType, depthBuffer: false });
  const glow = [4, 8, 16].map(k => [0, 1].map(() => new T.WebGLRenderTarget(W / k | 0, H / k | 0, half)));
  const flat = new T.Scene(), eye = new T.OrthographicCamera(-1, 1, 1, -1, 0, 1), quad = new T.Mesh(new T.PlaneGeometry(2, 2)); quad.frustumCulled = false; flat.add(quad);
  const pass = (material, to) => { quad.material = material; R.setRenderTarget(to); R.render(flat, eye); };
  const paint = (code, uniforms, o = {}) => new T.ShaderMaterial({
    vertexShader: 'varying vec2 u;void main(){u=uv;gl_Position=vec4(position.xy,0.,1.);}', fragmentShader: 'varying vec2 u;' + code,
    uniforms: Object.fromEntries(Object.entries(uniforms).map(([k, value]) => [k, { value }])), depthTest: false, depthWrite: false, ...o });
  const add = paint('uniform sampler2D a;uniform float k;void main(){vec3 c=texture2D(a,u).rgb;float s=max(c.r,max(c.g,c.b));if(!(s>=0.)||s>1e4)c=vec3(0.);else if(s>4.)c*=4./s;gl_FragColor=vec4(c*k,1.);}', { a: one.texture, k: 1 }, { blending: T.CustomBlending, blendSrc: T.OneFactor, blendDst: T.OneFactor });
  const hot = paint('uniform sampler2D a;void main(){vec3 c=texture2D(a,u).rgb;float l=max(c.r,max(c.g,c.b));gl_FragColor=vec4(c*smoothstep(.9,2.8,l),1.);}', { a: sum.texture });
  const blur = paint('uniform sampler2D a;uniform vec2 d;void main(){vec3 c=vec3(0.);float s=0.;for(int i=-7;i<=7;i++){float w=exp(-float(i*i)/18.);c+=texture2D(a,u+d*float(i)).rgb*w;s+=w;}gl_FragColor=vec4(c/s,1.);}', { a: null, d: new T.Vector2() });
  const develop = paint(`uniform sampler2D a,b0,b1,b2;uniform float t,ex,sat,haze;uniform vec2 px;
    vec3 film(vec3 x){return clamp((x*(2.51*x+.03))/(x*(2.43*x+.59)+.14),0.,1.);}
    float h(vec2 p){return fract(sin(dot(p,vec2(12.98,78.23)))*43758.5);}
    void main(){vec3 c=texture2D(a,u).rgb;
      vec3 n=(texture2D(a,u+vec2(px.x,0.)).rgb+texture2D(a,u-vec2(px.x,0.)).rgb+texture2D(a,u+vec2(0.,px.y)).rgb+texture2D(a,u-vec2(0.,px.y)).rgb)*.25;
      c=max(c+(c-n)*.35,c*.6);
      c+=haze*(.16*texture2D(b0,u).rgb+.17*texture2D(b1,u).rgb+.22*texture2D(b2,u).rgb);
      vec2 v=u-.5;c*=ex*(1.-1.05*dot(v,v));c=film(c);c=pow(c,vec3(1./2.2));
      float l=dot(c,vec3(.3,.59,.11));c=mix(vec3(l),c,sat);c=mix(c,c*c*(3.-2.*c),.30);c+=vec3(-.006,.004,.016)*(1.-smoothstep(.0,.35,l));c+=(h(u*vec2(1080.,1920.)+t)-.5)*.014;gl_FragColor=vec4(c,1.);}`,
  { a: sum.texture, b0: glow[0][0].texture, b1: glow[1][0].texture, b2: glow[2][0].texture, t: 0, ex: 1, sat: 1.06, haze: 1, px: new T.Vector2(1 / W, 1 / H) });

  /** set: { scene, key: {light, at, size}, dome: {light, tint, axis, by}, rim: {at, size, color, by}, small: [PointLight], lamps(): [{p, c, by, r}], pose(t) }. view: { pos, look, fov, focus, lens, ex, roll, reach } */
  function shoot(set, t, samples, view, shutter = 1 / 60, moves = 12) {
    moves = Math.min(moves, samples); R.autoClear = false; R.setRenderTarget(sum); R.setClearColor(0, 1); R.clear(); add.uniforms.k.value = 1 / samples;
    let was = -1, v, on = [], K = set.small.length; const SIG = [.064, .046, .038], dep = Array.from({ length: samples }, (_, i) => -Math.log(1 - .97 * ((i * .41421356 + .3) % 1)) * SIG[0] * .8), thr = dep.map(d => SIG.map(s => SIG[0] / s * Math.exp(-d * (1 / s - 1 / SIG[0])))), mean = [0, 1, 2].map(k => thr.reduce((a, q) => a + q[k], 0) / samples);
    for (let i = 0; i < samples; i++) {
      const step = Math.min(moves - 1, i * moves / samples | 0);
      if (step !== was) { was = step; const now = set.within(t + ((step + .5) / moves - .5) * shutter, t); set.pose(now); v = view(now, t); if (!i) on = set.lamps().filter(l => l.by > .004); }
      const h1 = (i * .75487766 + .5) % 1, h2 = (i * .56984029 + .5) % 1, h3 = (i * .6180339 + .25) % 1, h4 = (i * .3247179 + .7) % 1;
      const a = h1 * 6.28319, r = Math.sqrt(h2) * set.key.size, s = set.key.at, c = v.look, reach = v.reach || 5;
      const aim = (l, x, y, z) => { l.position.set(c.x + x, c.y + y, c.z + z); l.target.position.copy(c); const f = l.shadow.camera; if (f.right !== reach) { f.left = f.bottom = -reach; f.right = f.top = reach; f.updateProjectionMatrix(); } };
      aim(set.key.light, s[0] + r * Math.cos(a), s[1] + r * Math.sin(a) * .7, s[2] + r * Math.sin(a) * .7);
      const y = Math.sqrt(1 - h4 * .97), q = Math.sqrt(1 - y * y), b = h3 * 6.28319, A = set.dome.axis, d = V(q * Math.cos(b), q * Math.sin(b), y).applyQuaternion(A);
      LIGHT.deep.value = dep[i] / 43.5; LIGHT.through.value.set(...thr[i].map((q, k) => q / mean[k]));
      // every third sample the second lamp is not the dome but the lamp behind, that draws the edge of the head
      const rim = set.rim && samples > 3 && i % 3 === 1, nr = Math.floor((samples + 1) / 3); if (rim) { const e = set.rim, q = e.size ?? 2; aim(set.dome.light, e.at[0] + q * (h3 - .5) * 2, e.at[1] + q * (h4 - .5) * 2, e.at[2]); set.dome.light.color.set(e.color); set.dome.light.intensity = e.by * samples / nr; }
      else { aim(set.dome.light, d.x * 18, d.y * 18, d.z * 18); set.dome.light.color.setRGB(...set.dome.tint(d)); set.dome.light.intensity = set.dome.by * (set.rim && samples > 3 ? samples / (samples - nr) : 1); }
      // the small lamps: every one is used equally often, and counts as much as it was left out
      const N = on.length, all = samples * K; set.small.forEach((l, j) => { const k = i * K + j; if (!N || (N >= all && k >= N)) { l.intensity = 0; return; } const n = k % N, times = Math.floor(all / N) + (n < all % N ? 1 : 0), o = on[n], w = o.r ?? .1; l.color.copy(o.c); l.intensity = o.by * samples / times; l.position.set(o.p.x + w * Math.cos(a), o.p.y + w * Math.sin(a), o.p.z + w * (h4 - .5)); });
      R.shadowMap.needsUpdate = true;
      cam.fov = v.fov; cam.position.copy(v.pos); cam.up.set(Math.sin(v.roll || 0), Math.cos(v.roll || 0), 0); cam.lookAt(v.look); cam.updateProjectionMatrix(); cam.updateMatrixWorld();
      const right = V().setFromMatrixColumn(cam.matrixWorld, 0), up = V().setFromMatrixColumn(cam.matrixWorld, 1), hh = Math.tan(v.fov * Math.PI / 360) * v.focus, hw = hh * W / H;
      const L = Math.sqrt((i + .5) / samples) * v.lens, g = i * 2.39996, x = L * Math.cos(g), z = L * Math.sin(g);
      cam.position.addScaledVector(right, x).addScaledVector(up, z); cam.updateMatrixWorld();
      cam.projectionMatrix.elements[8] -= x / hw + (h2 - .5) * 2.4 / W; cam.projectionMatrix.elements[9] -= z / hh + (h3 - .5) * 2.4 / H; cam.projectionMatrixInverse.copy(cam.projectionMatrix).invert();
      R.setRenderTarget(one); R.clear(); R.render(set.scene, cam); pass(add, sum);
    }
    let src = sum.texture;
    glow.forEach(([p, q], i) => {
      if (i) { blur.uniforms.a.value = src; blur.uniforms.d.value.set(0, 0); pass(blur, p); } else pass(hot, p);
      for (let k = 0; k < 2; k++) { blur.uniforms.a.value = p.texture; blur.uniforms.d.value.set(1.3 / p.width, 0); pass(blur, q); blur.uniforms.a.value = q.texture; blur.uniforms.d.value.set(0, 1.3 / p.height); pass(blur, p); }
      src = p.texture;
    });
    develop.uniforms.t.value = t % 1; develop.uniforms.ex.value = v.ex; develop.uniforms.haze.value = v.haze ?? 1; pass(develop, null);
    return v;
  }
  return { R, cam, shoot };
}
