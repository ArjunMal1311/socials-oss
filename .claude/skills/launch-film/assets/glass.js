/* Two full-screen shaders: a camera looking at a picture of a page (old monitor or clean product shot), and the coloured halo. */
import * as THREE from 'three';
const quad = new THREE.PlaneGeometry(2, 2), flat = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1), V = 'varying vec2 v; void main(){ v = uv; gl_Position = vec4(position.xy, 0., 1.); }';
const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x)), lerp = (a, b, p) => a + (b - a) * p, inout = p => p < .5 ? 4 * p ** 3 : 1 - (-2 * p + 2) ** 3 / 2, out5 = p => 1 - (1 - p) ** 5;
const pass = (frag, uniforms) => { const m = new THREE.ShaderMaterial({ vertexShader: V, fragmentShader: frag, uniforms, depthTest: false, depthWrite: false }), s = new THREE.Scene(); s.add(new THREE.Mesh(quad, m)); return [s, m.uniforms]; };

export function makeLens(R, W, H, colors) {
  const A = W / H, tilt = 1.9, U = { tex: { value: null }, size: { value: new THREE.Vector2(1, 1) }, a: { value: A }, cam: { value: new THREE.Vector4() }, was: { value: new THREE.Vector4() }, turn: { value: new THREE.Matrix3() }, old: { value: 0 }, t: { value: 0 }, n: { value: 0 },
    mark: { value: Array.from({ length: 8 }, () => new THREE.Vector4()) }, on: { value: new Float32Array(8) }, press: { value: new THREE.Vector4() }, pressed: { value: 0 }, back: { value: new THREE.Color(colors.back).convertLinearToSRGB() }, back2: { value: new THREE.Color(colors.back2).convertLinearToSRGB() }, px: { value: 1 / H } };
  const [scene, u] = pass(`precision highp float; varying vec2 v; uniform sampler2D tex; uniform vec2 size; uniform float a, old, t, px, pressed; uniform vec4 cam, was, press; uniform mat3 turn; uniform vec4 mark[8]; uniform float on[8]; uniform vec3 back, back2;
    float hash(vec2 p){ return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453); }
    float box(vec2 p, vec2 b, float r){ vec2 q = abs(p) - b + r; return length(max(q, 0.)) + min(max(q.x, q.y), 0.) - r; }
    vec4 page(vec2 p, float blur){ vec2 q = p / size; vec3 col = texture2D(tex, vec2(q.x, 1. - q.y), blur).rgb;
      for (int i = 0; i < 8; i++) if (on[i] > 0.) { vec4 m = mark[i]; vec2 d = p - m.xy; float edge = m.z * on[i] + m.w * .12 * sin(d.y / m.w * 5. + float(i)); float k = smoothstep(-2., 2., d.x + m.w * .08) * smoothstep(2., -2., d.x - edge) * smoothstep(-2., 2., d.y) * smoothstep(2., -2., d.y - m.w); col = mix(col, col * vec3(1., .93, .16), k * .9); }
      if (pressed > 0.) { vec2 d = p - press.xy; if (d.x > 0. && d.y > 0. && d.x < press.z && d.y < press.w) col = mix(col, col * .62 + .1, pressed); }
      return vec4(col, 1.); }
    vec2 hit(vec2 p, vec4 k){ vec3 d = turn * normalize(vec3(p, -${tilt.toFixed(2)})), o = turn * vec3(0., 0., ${tilt.toFixed(2)}); float s = -o.z / d.z; vec2 q = (o + d * s).xy; return k.xy + vec2(q.x, -q.y) * k.z * .5 / a; }
    void main(){ vec2 p = (v * 2. - 1.) * vec2(a, 1.); float r2 = dot(p, p) / (1. + a * a); if (old > .5) p *= 1. + r2 * .13; vec3 col = vec3(0.); float grey = hash(gl_FragCoord.xy + t);
      for (int i = 0; i < 10; i++) { float f = (float(i) + grey) / 10.; vec4 k = mix(was, cam, f); vec2 q = hit(p, k); vec2 b = size * .5; float d = box(q - b, b, old > .5 ? 0. : 26.); float soft = k.z / a * px * .5; vec3 x;
        if (old > .5) { x = page(clamp(q, vec2(0.), size), max(0., r2 - .22) * 5.).rgb; x *= smoothstep(k.z * .012, -k.z * .012, d); }
        else { vec3 ground = mix(back, back2, clamp(v.y * .75 + v.x * .25, 0., 1.)); float sh = exp(-pow(max(0., box(q - b - vec2(0., k.z * .02), b, 26.)) / (k.z * .05), 1.)) * .2; ground *= 1. - sh; x = mix(ground, page(clamp(q, vec2(0.), size), 0.).rgb, smoothstep(soft, -soft, d)); }
        col += x; } col /= 10.;
      if (old > .5) { vec2 g = gl_FragCoord.xy; float l = dot(col, vec3(.3, .59, .11)); col = mix(vec3(l), col, .82); col = pow(col, vec3(1.12)) * vec3(.80, .785, .79) + .012;
        vec2 m = p - vec2(.75 * a, .15); float ring = sin(dot(m, m) * 46. + t * .9) * sin(dot(p + vec2(.9 * a, -.5), p + vec2(.9 * a, -.5)) * 31. - t * .5); col *= 1. + ring * .045 * smoothstep(.02, .5, r2 + .1); col += ring * vec3(.008, -.004, .012);
        col *= 1. + .035 * sin(g.y * 1.7 + t * 40.) ; col *= .985 + .015 * sin(t * 61.); float side = smoothstep(1.02, .72, abs(v.x * 2. - 1.)) * smoothstep(1.12, .7, abs(v.y * 2. - 1.)); col *= mix(.1, 1., side); }
      col += (hash(gl_FragCoord.xy * 1.3 + t) - .5) * (old > .5 ? .035 : .006); gl_FragColor = vec4(col, 1.); }`, U);
  const u0 = u, cache = new WeakMap(), max = R.capabilities.getMaxAnisotropy(); let last;
  function texture(pic) { let x = cache.get(pic); if (!x) { x = new THREE.Texture(pic); x.colorSpace = THREE.NoColorSpace; x.generateMipmaps = true; x.minFilter = THREE.LinearMipmapLinearFilter; x.anisotropy = max; x.needsUpdate = true; x.seen = pic.version; cache.set(pic, x); } if (x.seen !== pic.version) { x.needsUpdate = true; x.seen = pic.version; } return x; }
  /* where the camera is: [x, y of the middle, width it sees, 0] and how far it leans */
  const seen = (b, m) => Math.max(b[2] * m, b[3] * m * A);
  function eye(s, u) { let k = 0; const P = s.path; while (k < P.length - 1 && u >= P[k + 1].at) k++; const to = P[k], from = P[Math.max(0, k - 1)], p = k ? inout(clamp((u - to.at) / to.move)) : 1, mid = b => [b[0] + b[2] / 2, b[1] + b[3] / 2], [x1, y1] = mid(from.box), [x2, y2] = mid(to.box), z1 = seen(from.box, from.margin), z2 = seen(to.box, to.margin), z = Math.exp(lerp(Math.log(z1), Math.log(z2), p)), q = Math.abs(z2 - z1) > 1 ? lerp(p, (z - z1) / (z2 - z1), .7) : p, rush = k ? 0 : (1 - out5(clamp(u / .9))) * (s.rush || 0);
    const wide = z * (1 - .010 * u) * (1 - rush * .45), high = wide / A, PW = u0.size.value.x, PH = u0.size.value.y, keep = (v, half, full) => full > half * 2.3 ? clamp(v, half * 1.12, full - half * 1.12) : v; /* the monitor fills the frame: stay away from the edges of the page */
    const slip = o => o < .1 ? 0 : o < .2 ? 2 * (o - .1) : o, tidy = (v, half, full) => { half *= 1.01; if (full < half * 2) return v; const lo = (half - v) / half / 2, hi = (v + half - full) / half / 2; return lo > 0 ? half - slip(lo) * half * 2 : hi > 0 ? full - half + slip(hi) * half * 2 : v; }; /* no thin strip of background beside a page */
    const cx = lerp(x1, x2, q), cy = lerp(y1, y2, q), rest = s.kind === 'screen' ? keep : tidy; return { cam: [rest(cx, wide / 2, PW), rest(cy, high / 2, PH), wide, 0], lean: [0, 1, 2].map(i => lerp(from.tilt[i], to.tilt[i], p) + [.25, .5, .12][i] * Math.sin(u * [.5, .37, .31][i] + i)) }; }
  const lens = (pic, s, t, old) => { u.tex.value = texture(pic); u.size.value.set(pic.naturalWidth || pic.width, pic.naturalHeight || pic.height); const e = eye(s, t), w = eye(s, Math.max(0, t - 1 / 50)); u.cam.value.set(...e.cam); u.was.value.set(...w.cam); u.old.value = +old; u.t.value = t; const [x, y, z] = e.lean.map(d => d * Math.PI / 180); u.turn.value.setFromMatrix4(new THREE.Matrix4().makeRotationFromEuler(new THREE.Euler(x, y, z)));
    const M = s.marks || []; for (let i = 0; i < 8; i++) { u.on.value[i] = M[i] ? inout(clamp((t - M[i].at) / .45)) : 0; if (M[i]) u.mark.value[i].set(...M[i].box); } u.pressed.value = s.click ? Math.sin(Math.PI * clamp((t - s.click.at) / .3)) : 0; if (s.click) u.press.value.set(...s.click.box);
    last = e; R.setRenderTarget(null); R.render(scene, flat); return R.domElement; };
  /* a point of the page -> where it is in the frame */
  lens.where = (x, y) => { const [cx, cy, z] = last.cam, q = new THREE.Vector3((x - cx) * 2 * A / z, -(y - cy) * 2 * A / z, 0), m = new THREE.Matrix4().makeRotationFromEuler(new THREE.Euler(...last.lean.map(d => d * Math.PI / 180))).invert(); q.applyMatrix4(m); const k = tilt / (tilt - q.z); return [(q.x * k / A + 1) / 2 * W, (1 - q.y * k) / 2 * H]; };
  return lens;
}

export function makeHalo(R, W, H) {
  const [scene, u] = pass(`precision highp float; varying vec2 v; uniform float a, t, size, flash; uniform vec3 tint, tint2; float hash(vec2 p){ return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453); }
    float ring(vec2 p, float r, float turn){ float an = atan(p.y, p.x) + turn, n = 12.; float k = abs(sin(an * n * .5)); return length(p) - r * (1. + .055 * sqrt(k)); }
    vec3 glow(vec3 col, vec2 p, float r, float turn, float s){ float d = ring(p, r, turn) / r; vec3 in1 = tint2, out1 = tint; float rim = exp(-pow((d + .02) / .085, 2.)), mid = exp(-pow((d + .17) / .15, 2.)); col = mix(col, in1, mid * .82 * s); col = mix(col, out1, rim * .85 * s); return col; }
    void main(){ vec2 p = (v * 2. - 1.) * vec2(a, 1.); float k = min(a, 1.); vec3 col = vec3(.992, .989, .985); col = glow(col, p, size * 2. * mix(1., k, .75) , t * .12, 1.); if (flash > 0.) col = glow(col, p, (1. - flash) * 3.2 * max(a, 1.) + .3, -t * .2, flash); gl_FragColor = vec4(col + (hash(gl_FragCoord.xy) - .5) * .008, 1.); }`,
    { a: { value: W / H }, t: { value: 0 }, size: { value: .4 }, flash: { value: 0 }, tint: { value: new THREE.Color() }, tint2: { value: new THREE.Color() } });
  return (t, o) => { u.t.value = t; u.size.value = o.size; u.flash.value = o.flash; u.tint.value.set(o.tint).convertLinearToSRGB(); u.tint2.value.set(o.tint2).convertLinearToSRGB(); R.setRenderTarget(null); R.render(scene, flat); return R.domElement; };
}
