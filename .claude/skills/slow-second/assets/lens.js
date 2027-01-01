// The camera. One picture is the sum of many samples: for each of them the lamp moves over its own size, the soft light over the whole room and the eye
// over the opening of the lens. That gives soft shadows, a blurred background and steam that glows, with nothing painted on. Lengths are centimetres.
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
/** Several numbers along one smooth curve through all rows, without stopping at each: for the camera and the clock. It never runs past a row. */
export function glide(rows, t) {
  let i = 0; while (i < rows.length - 2 && t >= rows[i + 1][0]) i++;
  if (rows.length < 2) return rows[0][1];
  const [a, p] = rows[i], [b, q] = rows[i + 1], u = clamp((t - a) / (b - a)), d = b - a;
  const slope = (j, n) => { const l = rows[j - 1], r = rows[j + 1]; if (!l || !r) return 0; const s = (rows[j][1][n] - l[1][n]) / (rows[j][0] - l[0]), e = (r[1][n] - rows[j][1][n]) / (r[0] - rows[j][0]); return s * e <= 0 ? 0 : 2 * s * e / (s + e); };
  const h = u * u * (3 - 2 * u);
  return p.map((x, n) => x * (1 - h) + q[n] * h + d * (u * (1 - u) * (1 - u) * slope(i, n) - u * u * (1 - u) * slope(i + 1, n)));
}

/** What every material knows: where the lamp and the soft light stand in this one sample, and what time it is. */
export const U = { sunL: { value: V(0, 1, 0) }, skyL: { value: V(0, 1, 0) }, t: { value: 0 }, ms: { value: 0 }, under: { value: 0 }, jit: { value: 0 } };

/** air: { code, uniforms }: code has vec4 air(vec3 eye, vec3 way, float far, float jitter) -> light added, light let through. clock: a canvas that stands behind the subject. */
export function studio(canvas, W, H, air, clock) {
  const R = new T.WebGLRenderer({ canvas, antialias: false, preserveDrawingBuffer: true, powerPreference: 'high-performance' });
  R.setSize(W, H, false); R.shadowMap.enabled = true; R.shadowMap.type = T.PCFShadowMap; R.shadowMap.autoUpdate = false; R.toneMapping = T.NoToneMapping;
  const cam = new T.PerspectiveCamera(40, W / H, .3, 260), back = new T.PerspectiveCamera(), half = { type: T.HalfFloatType, depthBuffer: false };
  const one = new T.WebGLRenderTarget(W, H, { type: T.HalfFloatType, depthTexture: new T.DepthTexture(W, H, T.UnsignedIntType) }), sum = new T.WebGLRenderTarget(W, H, { type: T.FloatType, depthBuffer: false });
  const mirror = new T.WebGLRenderTarget(W * .5 | 0, H * .5 | 0, { type: T.HalfFloatType }), face = new T.CanvasTexture(clock);
  const glow = [4, 8, 16].map(k => [0, 1].map(() => new T.WebGLRenderTarget(W / k | 0, H / k | 0, half)));
  const flat = new T.Scene(), eye = new T.OrthographicCamera(-1, 1, 1, -1, 0, 1), quad = new T.Mesh(new T.PlaneGeometry(2, 2)); quad.frustumCulled = false; flat.add(quad);
  const pass = (material, to) => { quad.material = material; R.setRenderTarget(to); R.render(flat, eye); };
  const paint = (code, uniforms, o = {}, more = {}) => new T.ShaderMaterial({
    vertexShader: 'varying vec2 u;void main(){u=uv;gl_Position=vec4(position.xy,0.,1.);}', fragmentShader: 'varying vec2 u;' + code,
    uniforms: { ...Object.fromEntries(Object.entries(uniforms).map(([k, value]) => [k, { value }])), ...more }, depthTest: false, depthWrite: false, ...o });
  const add = paint(`uniform sampler2D a,z,face;uniform mat4 inv;uniform vec3 at,fwd;uniform float k,top,behind,bright;${air.code}
    void main(){vec3 c=min(texture2D(a,u).rgb,vec3(top));vec4 w=inv*vec4(u*2.-1.,texture2D(z,u).r*2.-1.,1.);vec3 p=w.xyz/w.w-at;float far=length(p);
      if(dot(p,fwd)>behind){c*=1.-.62*smoothstep(.66,.84,u.y);vec4 s=texture2D(face,u);c=mix(c,s.rgb*bright,s.a);}
      float j=fract(jit+fract(52.9829189*fract(dot(gl_FragCoord.xy,vec2(.06711056,.00583715)))));vec4 f=air(at,p/far,far,j);gl_FragColor=vec4((c*f.a+f.rgb)*k,1.);}`,
  { a: one.texture, z: one.depthTexture, face, inv: new T.Matrix4(), at: V(), fwd: V(), k: 1, top: 9, behind: 5, bright: 1.5 }, { blending: T.CustomBlending, blendSrc: T.OneFactor, blendDst: T.OneFactor }, { ...air.uniforms, ...U });
  const hot = paint('uniform sampler2D a;void main(){vec3 c=texture2D(a,u).rgb;float l=max(c.r,max(c.g,c.b));gl_FragColor=vec4(c*smoothstep(.95,2.4,l),1.);}', { a: sum.texture });
  const blur = paint('uniform sampler2D a;uniform vec2 d;void main(){vec3 c=vec3(0.);float s=0.;for(int i=-7;i<=7;i++){float w=exp(-float(i*i)/18.);c+=texture2D(a,u+d*float(i)).rgb*w;s+=w;}gl_FragColor=vec4(c/s,1.);}', { a: null, d: new T.Vector2() });
  const develop = paint(`uniform sampler2D a,b0,b1,b2;uniform float t,ex,sat;uniform vec2 px;
    vec3 film(vec3 x){return clamp((x*(2.51*x+.03))/(x*(2.43*x+.59)+.14),0.,1.);}
    float h(vec2 p){return fract(sin(dot(p,vec2(12.98,78.23)))*43758.5);}
    void main(){vec3 c=texture2D(a,u).rgb;
      vec3 n=(texture2D(a,u+vec2(px.x,0.)).rgb+texture2D(a,u-vec2(px.x,0.)).rgb+texture2D(a,u+vec2(0.,px.y)).rgb+texture2D(a,u-vec2(0.,px.y)).rgb)*.25;
      c=max(c+(c-n)*.35,c*.6);
      c+=.10*texture2D(b0,u).rgb+.12*texture2D(b1,u).rgb+.16*texture2D(b2,u).rgb;
      vec2 v=u-.5;c*=ex*(1.-.6*dot(v,v));c=film(c);c=pow(c,vec3(1./2.2));
      float l=dot(c,vec3(.3,.59,.11));c=mix(vec3(l),c,sat);c=mix(c,c*c*(3.-2.*c),.30);c+=(h(u*vec2(1080.,1920.)+t)-.5)*.016;gl_FragColor=vec4(c,1.);}`,
  { a: sum.texture, b0: glow[0][0].texture, b1: glow[1][0].texture, b2: glow[2][0].texture, t: 0, ex: 1, sat: 1.06, px: new T.Vector2(1 / W, 1 / H) });

  /** set: { scene, oil, sun: {light, dir, size}, sky: {light}, pose(t), casts }. view: { pos, look, fov, focus, lens, ex, roll, moves, glint } */
  function shoot(set, t, samples, view, shutter = 1 / 50) {
    let was = -1, v = view(t); samples = Math.max(1, Math.round(samples * (v.more || 1))); const moves = Math.min(v.moves || 1, samples), u = add.uniforms;
    R.autoClear = false; R.setRenderTarget(sum); R.setClearColor(0, 1); R.clear(); u.k.value = 1 / samples; u.top.value = v.glint || 9; face.needsUpdate = true;
    for (let i = 0; i < samples; i++) {
      const step = Math.min(moves - 1, i * moves / samples | 0);
      if (step !== was) { was = step; const now = t + ((step + .5) / moves - .5) * (v.shutter || shutter); v = view(now); set.pose(now, v, R); }
      const h1 = (i * .75487766 + .5) % 1, h2 = (i * .56984029 + .5) % 1, h3 = (i * .6180339 + .25) % 1, h4 = (i * .3247179 + .7) % 1;
      const a = h1 * 6.28319, r = Math.sqrt(h2) * set.sun.size, y = Math.sqrt(1 - h4 * .97), q = Math.sqrt(1 - y * y), b = h3 * 6.28319;
      U.sunL.value.copy(set.sun.dir).add(V(r * Math.cos(a), r * Math.sin(a), r * Math.sin(a * 2) * .5)).normalize(); U.skyL.value.set(q * Math.cos(b), y, q * Math.sin(b)); U.jit.value = h3; U.under.value = 0;
      if (set.casts) {
        const wide = 9, lit = (lamp, dir) => { lamp.position.copy(v.look).addScaledVector(dir, 40); lamp.target.position.copy(v.look); const c = lamp.shadow.camera, px = 2 * wide / lamp.shadow.mapSize.x; Object.assign(c, { left: -wide, right: wide, top: wide, bottom: -wide, near: 5, far: 80 }); c.updateProjectionMatrix(); lamp.shadow.bias = -px * .7 / 75; lamp.shadow.normalBias = px * 1.1; };
        lit(set.sun.light, U.sunL.value); lit(set.sky.light, U.skyL.value); R.shadowMap.needsUpdate = true;
      }
      cam.near = v.near ?? .4; cam.far = 220; cam.fov = v.fov; cam.position.copy(v.pos); cam.up.set(Math.sin(v.roll || 0), Math.cos(v.roll || 0), 0); cam.lookAt(v.look); cam.updateProjectionMatrix(); cam.updateMatrixWorld();
      const right = V().setFromMatrixColumn(cam.matrixWorld, 0), up = V().setFromMatrixColumn(cam.matrixWorld, 1), hh = Math.tan(v.fov * Math.PI / 360) * v.focus, hw = hh * W / H;
      const l = Math.sqrt((i + .5) / samples) * v.lens, g = i * 2.39996, x = l * Math.cos(g), z = l * Math.sin(g);
      cam.position.addScaledVector(right, x).addScaledVector(up, z); cam.updateMatrixWorld(); const e = cam.projectionMatrix.elements, sx = x / hw + (h2 - .5) * 2.4 / W, sy = z / hh + (h3 - .5) * 2.4 / H;
      e[8] -= sx; e[9] -= sy; cam.projectionMatrixInverse.copy(cam.projectionMatrix).invert(); const m = V().setFromMatrixColumn(cam.matrixWorld, 2);
      if (set.oil) {                                                  // first what the oil sees: the same camera, below the surface
        const n = cam.position; back.position.set(n.x, -n.y, n.z); back.up.set(up.x, -up.y, up.z).negate(); back.lookAt(n.x - m.x, -n.y + m.y, n.z - m.z); back.projectionMatrix.copy(cam.projectionMatrix); back.projectionMatrix.elements[9] *= -1; back.projectionMatrixInverse.copy(back.projectionMatrix).invert(); back.updateMatrixWorld();
        set.oil.u.mirrorAt.value.set(.5, 0, 0, .5, 0, .5, 0, .5, 0, 0, .5, .5, 0, 0, 0, 1).multiply(back.projectionMatrix).multiply(back.matrixWorldInverse); set.oil.u.mirror.value = null; set.oil.mesh.visible = false; U.under.value = 1; R.setRenderTarget(mirror); R.clear(); R.render(set.scene, back);
        set.oil.mesh.visible = true; set.oil.u.mirror.value = mirror.texture; U.under.value = 0;
      }
      R.setRenderTarget(one); R.clear(); R.render(set.scene, cam);
      u.inv.value.multiplyMatrices(cam.matrixWorld, cam.projectionMatrixInverse); u.at.value.copy(cam.position); u.fwd.value.copy(m).negate(); u.behind.value = v.focus + (v.behind ?? 1.2); pass(add, sum);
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
