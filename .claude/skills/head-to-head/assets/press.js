/* The print shop: everything that gives the film its look. Three jobs, all on the graphics card:
   torn()  pushes the edges of flat shapes about, like letters cut out with a knife
   tone()  prints a real picture or clip in the three colours of the film
   smash() draws the opening: a thing, a falling drop of colour, the hit, and the flood
   Everything depends only on what is passed in, so a frame always looks the same. */
import * as THREE from 'three';
import { GLTFLoader } from './three/loaders/GLTFLoader.js';
import { SVGLoader } from './three/loaders/SVGLoader.js';

const VERT = 'varying vec2 v; void main(){ v = uv; gl_Position = vec4(position.xy, 0., 1.); }';
const NOISE = `float h1(vec2 p){ p = fract(p * vec2(123.34, 456.21)); p += dot(p, p + 45.32); return fract(p.x * p.y); }
  float vn(vec2 p){ vec2 i = floor(p), f = fract(p); f = f * f * (3. - 2. * f); return mix(mix(h1(i), h1(i + vec2(1, 0)), f.x), mix(h1(i + vec2(0, 1)), h1(i + vec2(1, 1)), f.x), f.y); }
  float bayer(vec2 p){ p = mod(floor(p), 8.); float r = 0., k = 32.; for (int i = 0; i < 3; i++) { vec2 b = mod(p, 2.); r += k * (b.x + b.y - 2. * b.x * b.y) + k * .5 * b.y; k *= .25; p = floor(p / 2.); } return (r + .5) / 64.; }
  float dots(vec2 p){ return clamp(mix(bayer(p), h1(floor(p) + 3.7), .13), .012, .988); }`;
const rng = s => () => { s |= 0; s = s + 0x6D2B79F5 | 0; let t = Math.imul(s ^ s >>> 15, 1 | s); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; };
const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const rgb = h => { const n = parseInt(h.slice(1), 16); return new THREE.Vector3((n >> 16) / 255, (n >> 8 & 255) / 255, (n & 255) / 255); };
const CELLS = 72, BALLS = 40;

export function press(W, H, K, colours) {
  const R = new THREE.WebGLRenderer({ alpha: true, premultipliedAlpha: true, preserveDrawingBuffer: true, antialias: false }), D = K.dot, w = Math.ceil(W / D), h = Math.ceil(H / D);
  R.outputColorSpace = THREE.LinearSRGBColorSpace; R.setPixelRatio(1); R.setSize(W, H, false); R.autoClear = true;
  const flat = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1), quad = new THREE.PlaneGeometry(2, 2), dark = rgb(colours.dark), light = rgb(colours.light), hot = rgb(colours.color);
  const pass = (frag, u) => { const s = new THREE.Scene(), m = new THREE.ShaderMaterial({ vertexShader: VERT, fragmentShader: 'uniform vec3 dark, light, hot;\n' + NOISE + frag, uniforms: { dark: { value: dark }, light: { value: light }, hot: { value: hot }, ...u }, depthTest: false, depthWrite: false, blending: THREE.NoBlending }); s.add(new THREE.Mesh(quad, m)); return { s, u: m.uniforms }; };
  const texture = c => { const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.NoColorSpace; t.generateMipmaps = false; t.minFilter = t.magFilter = THREE.LinearFilter; return t; };
  const draw = (p, to = null, x = W, y = H) => { R.setRenderTarget(to); R.setClearColor(0, 0); if (!to) R.setViewport(0, 0, x, y); R.clear(); R.render(p.s, flat); R.setRenderTarget(null); return R.domElement; };

  /* ---- torn edges */
  const tornPass = pass(`varying vec2 v; uniform sampler2D x; uniform vec2 size; uniform float amp, seed, u;
    void main(){ vec2 p = v * size / u, s = vec2(seed * 7.31, seed * 3.17); vec2 d = vec2(vn(p / 21. + s) + .55 * vn(p / 8.5 - s) + .25 * vn(p / 3.4 + s), vn(p / 21. + s + 40.) + .55 * vn(p / 8.5 + s + 70.) + .25 * vn(p / 3.4 - s + 90.)) / 1.8 - .5; gl_FragColor = texture2D(x, v + d * 2. * amp * u / size); }`,
    { x: { value: null }, size: { value: new THREE.Vector2(W, H) }, amp: { value: 5 }, seed: { value: 0 }, u: { value: K.u } });
  const sheets = new Map();
  const torn = (c, { amp = 5, seed = 0 } = {}) => { if (!sheets.has(c)) sheets.set(c, texture(c)); const t = sheets.get(c); t.needsUpdate = true; Object.assign(tornPass.u.x, { value: t }); tornPass.u.amp.value = amp; tornPass.u.seed.value = seed; return draw(tornPass); };

  /* ---- real pictures in three colours. dots 0: smooth greys, for screens with text; 1: printed in dots, for clips */
  const tonePass = pass(`varying vec2 v; uniform sampler2D x; uniform vec2 size; uniform float dot_, dots_, lift; vec3 hsv(vec3 c){ float a = max(c.r, max(c.g, c.b)), b = min(c.r, min(c.g, c.b)), d = a - b, k = 0.; if (d > .001) k = a == c.r ? mod((c.g - c.b) / d, 6.) : a == c.g ? (c.b - c.r) / d + 2. : (c.r - c.g) / d + 4.; return vec3(k / 6., a > .001 ? d / a : 0., a); }
    void main(){ vec2 p = floor(v * size / dot_); vec4 c = texture2D(x, dots_ > .5 ? (p + .5) * dot_ / size : v); vec3 q = hsv(c.rgb), k = hsv(hot); float near = abs(fract(q.x - k.x + .5) - .5), l = dot(c.rgb, vec3(.3, .59, .11)), red = smoothstep(.09, .05, near) * smoothstep(.3, .5, q.y) * smoothstep(.2, .35, q.z); l = clamp((l - .5) * 1.18 + .5 + lift, 0., 1.);
      vec3 o; if (dots_ > .5) { float t = dots(p); l = smoothstep(.04, .94, l); o = red > .5 ? (clamp(l * 1.7 + .12, 0., 1.) > t ? hot : dark) : (l > t ? light : dark); } else o = mix(mix(dark, light, l), mix(dark, hot, clamp(l * 1.6 + .2, 0., 1.)), red); gl_FragColor = vec4(o * c.a, c.a); }`,
    { x: { value: null }, size: { value: new THREE.Vector2() }, dot_: { value: D }, dots_: { value: 0 }, lift: { value: 0 } });
  /* dotted: the size of one dot, or 0 */
  const tone = (c, dotted, lift = 0) => { if (!sheets.has(c)) sheets.set(c, texture(c)); const t = sheets.get(c); t.needsUpdate = true; tonePass.u.x.value = t; tonePass.u.size.value.set(c.width, c.height); tonePass.u.dots_.value = dotted ? 1 : 0; tonePass.u.dot_.value = dotted || 1; tonePass.u.lift.value = lift; return draw(tonePass, null, c.width, c.height); }; /* the result sits in the lower left corner, c.width by c.height */

  /* ---- the opening */
  const wideStage = W > H, FOV = 30, DIST = 6, cam = new THREE.PerspectiveCamera(FOV, W / H, .1, 60); cam.position.z = DIST; if (H > W) cam.fov = FOV * 1.45; cam.updateProjectionMatrix();
  const half = Math.tan(cam.fov * Math.PI / 360) * DIST; /* half the height of the stage, at the depth of the thing */
  const stage = new THREE.WebGLRenderTarget(w, h, { type: THREE.FloatType, minFilter: THREE.NearestFilter, magFilter: THREE.NearestFilter }), scene = new THREE.Scene(), thing = new THREE.Group(); scene.add(thing);
  const seeds = Array.from({ length: CELLS }, () => new THREE.Vector3(99, 99, 99)), pieces = [];
  const skin = (o, cell) => new THREE.ShaderMaterial({ side: THREE.DoubleSide, uniforms: { map: { value: o.map || null }, has: { value: o.map ? 1 : 0 }, albedo: { value: o.albedo ?? .7 }, glow: { value: o.glow || 0 }, red: { value: o.red || 0 }, cell: { value: cell }, crack: { value: 0 }, seeds: { value: seeds } },
    vertexShader: 'varying vec3 o, n, e; varying vec2 v; void main(){ v = uv; o = position; n = normalMatrix * normal; vec4 q = modelViewMatrix * vec4(position, 1.); e = q.xyz; gl_Position = projectionMatrix * q; }',
    fragmentShader: `varying vec3 o, n, e; varying vec2 v; uniform sampler2D map; uniform float has, albedo, glow, red, crack; uniform int cell; uniform vec3 seeds[${CELLS}];
      void main(){ float a = 1e9, b = 1e9; int k = -1; if (cell >= 0 || crack > 0.) for (int i = 0; i < ${CELLS}; i++) { vec3 q = o - seeds[i]; float d = dot(q, q); if (d < a) { b = a; a = d; k = i; } else if (d < b) b = d; } if (cell >= 0 && k != cell) discard;
        vec3 m = normalize(n); bool back = dot(m, e) > 0.; if (back) m = -m; vec3 t = has > .5 ? texture2D(map, v).rgb : vec3(1.); float l = dot(t, vec3(.3, .59, .11)) * albedo, key = max(0., dot(m, normalize(vec3(-.5, .75, .75)))), side = max(0., dot(m, normalize(vec3(.95, .1, .35)))), shine = pow(max(0., dot(reflect(normalize(e), m), normalize(vec3(-.45, .8, .45)))), 26.);
        float lum = glow > .5 ? clamp((l - .5) * 1.35 + .5 + shine * .25, 0., 1.) : l * (.07 + 1.05 * key + .16 * side) + shine * .5; if (back) lum = .05 + .22 * key; float line = crack > 0. ? 1. - smoothstep(0., crack, sqrt(b) - sqrt(a)) : 0.; gl_FragColor = vec4(lum * (1. - line), red, line, -e.z); }` });
  const add = (geo, o) => { const mesh = new THREE.Mesh(geo, skin(o, -1)); mesh.o = o; mesh.whole = true; thing.add(mesh); return mesh; };
  let feed = null;

  function phone(paint) { /* a slab with real clips on its screen */
    const PW = 1.02, PH = 2.08, r = .17, T = .13, shape = (a, b, q) => { const s = new THREE.Shape(); s.moveTo(-a + q, -b); s.lineTo(a - q, -b); s.absarc(a - q, -b + q, q, -Math.PI / 2, 0); s.lineTo(a, b - q); s.absarc(a - q, b - q, q, 0, Math.PI / 2); s.lineTo(-a + q, b); s.absarc(-a + q, b - q, q, Math.PI / 2, Math.PI); s.lineTo(-a, -b + q); s.absarc(-a + q, -b + q, q, Math.PI, Math.PI * 1.5); return s; };
    const body = new THREE.ExtrudeGeometry(shape(PW / 2, PH / 2, r), { depth: T, bevelEnabled: true, bevelSize: .03, bevelThickness: .03, bevelSegments: 4, curveSegments: 14 }); body.translate(0, 0, -T / 2); add(body, { albedo: 1.0 });
    const sw = PW - .03, sh = PH - .03, face = new THREE.ShapeGeometry(shape(sw / 2, sh / 2, r - .015), 14), uv = face.attributes.uv, p = face.attributes.position; for (let i = 0; i < uv.count; i++) uv.setXY(i, p.getX(i) / sw + .5, p.getY(i) / sh + .5); face.translate(0, 0, T / 2 + .034);
    const c = Object.assign(document.createElement('canvas'), { width: 300, height: Math.round(300 * sh / sw) }); feed = { c, t: texture(c), paint }; add(face, { map: feed.t, glow: 1, albedo: 1 });
    const edge = new THREE.TorusGeometry(.036, .012, 8, 20); edge.translate(0, PH / 2 - .12, T / 2 + .04); add(edge, { albedo: .1 }); thing.base = [-.1, -.5, wideStage ? -.3 : -.12]; thing.zoom = wideStage ? 1.42 : 1.5;
  }
  function fitTo(group, size, turn) { /* bake every mesh into one space, two units high at most, so the cracks run through all of it */
    group.updateMatrixWorld(true); const box = new THREE.Box3().setFromObject(group), q = box.getSize(new THREE.Vector3()), mid = box.getCenter(new THREE.Vector3()), k = size / Math.max(q.x * .8, q.y, q.z * .8), m = new THREE.Matrix4().makeRotationY(turn * Math.PI / 180).multiply(new THREE.Matrix4().makeScale(k, k, k)).multiply(new THREE.Matrix4().makeTranslation(-mid.x, -mid.y, -mid.z)), list = []; group.traverse(o => { if (o.isMesh) list.push(o); });
    for (const o of list) { const g = o.geometry.clone().applyMatrix4(m.clone().multiply(o.matrixWorld)); const mat = Array.isArray(o.material) ? o.material[0] : o.material; if (mat.transparent || mat.transmission > 0) continue; /* glass would hide what is behind it */ const map = mat.map || null; if (map) map.colorSpace = THREE.NoColorSpace; const c = mat.color || { r: 1, g: 1, b: 1 }; add(g, { map, albedo: (map ? 1.15 : 1) * Math.sqrt(.3 * c.r + .59 * c.g + .11 * c.b) + .04 }); } }
  async function model(url, turn = 0) { const g = (await new GLTFLoader().loadAsync(url)).scene; fitTo(g, 2.15, turn); thing.base = [.16, -.3, 0]; }
  async function logo(url) { /* the flat parts of an SVG, cut out of thick board; the brightness of each part is kept */
    const data = new SVGLoader().parse(await (await fetch(url)).text()), g = new THREE.Group(); let i = 0; for (const p of data.paths) { const f = p.userData.style.fill; if (f === 'none' || p.userData.style.fillOpacity === 0) continue; for (const s of SVGLoader.createShapes(p)) { const e = new THREE.ExtrudeGeometry(s, { depth: 1, bevelEnabled: false, curveSegments: 24 }), b = new THREE.Box2().setFromPoints(s.getPoints(12)), z = Math.max(...b.getSize(new THREE.Vector2()).toArray()); g.add(Object.assign(new THREE.Mesh(e, new THREE.MeshBasicMaterial({ color: p.color })), { big: z, at: i++ })); } }
    const all = Math.max(...g.children.map(o => o.big)); for (const o of g.children) { o.scale.z = all * .13; o.position.z = o.at * all * .012; } const turn = new THREE.Group(); g.scale.y = -1; turn.add(g); fitTo(turn, 2.1, 0); thing.base = [.1, -.32, 0]; }
  function crackUp(hit) { /* cut points: many near the hit, fewer far away */
    const box = new THREE.Box3(); for (const m of thing.children) { m.geometry.computeBoundingBox(); box.union(m.geometry.boundingBox); } const z = box.getSize(new THREE.Vector3()), r = rng(21); for (let i = 0; i < CELLS; i++) { const q = i < CELLS * .45 ? .45 : 1; seeds[i].set(clamp(hit[0] + (r() - .5) * z.x * q * 1.1, box.min.x, box.max.x), clamp(hit[1] + (r() - .5) * z.y * q * 1.1, box.min.y, box.max.y), box.min.z + r() * z.z); if (q === 1) seeds[i].set(box.min.x + r() * z.x, box.min.y + r() * z.y, box.min.z + r() * z.z); }
    const whole = [...thing.children]; for (let i = 0; i < CELLS; i++) { const g = new THREE.Group(), d = seeds[i].clone().sub(new THREE.Vector3(...hit, -.35)); d.normalize(); g.visible = false; for (const o of whole) { const m = new THREE.Mesh(o.geometry, skin(o.o, i)); m.position.copy(seeds[i]).negate(); g.add(m); } thing.add(g); pieces.push({ g, at: seeds[i], d, v: .55 + r() * 1.25, spin: [r() - .5, r() - .5, r() - .5].map(x => x * 5) }); } }

  const ink = pass(`varying vec2 v; uniform sampler2D x; uniform vec2 size; uniform float dist, half_, neg, far, fill, lump, dim; uniform int n; uniform vec4 b[${BALLS}]; uniform vec4 drop;
    float smin(float a, float b, float k){ float q = max(k - abs(a - b), 0.) / k; return min(a, b) - q * q * k * .25; }
    float sd(vec3 p){ float d = 1e3; if (drop.w > 0.) { vec3 q = p - drop.xyz; float r1 = drop.w, r2 = drop.w * .06, hh = drop.w * 3.1, bb = (r1 - r2) / hh, a = sqrt(1. - bb * bb); vec2 s = vec2(length(q.xz), q.y); float k = dot(s, vec2(-bb, a)); d = k < 0. ? length(s) - r1 : k > a * hh ? length(s - vec2(0., hh)) - r2 : dot(s, vec2(a, bb)) - r1; }
      for (int i = 0; i < ${BALLS}; i++) { if (i >= n) break; float e = length(p - b[i].xyz) - b[i].w; if (i == 0 && lump > 0. && e < .5) { vec3 q = p * 2.6 / (.6 + b[0].w); e -= lump * b[0].w * (.10 * sin(q.x * 2.3 + 1.) * sin(q.y * 2.9 + b[0].w) * sin(q.z * 2.1) + .05 * sin(q.x * 6.1 + b[0].w * 2.) * sin(q.y * 5.3 + 2.) * sin(q.z * 5.9 + 1.)); } d = smin(d, e, .16); } return d; }
    void main(){ vec2 p = floor(v * size); vec4 s = texture2D(x, (p + .5) / size); float t = dots(p), z = s.a > 0. ? s.a : 1e3; vec2 q = ((p + .5) / size * 2. - 1.) * vec2(size.x / size.y, 1.) * half_; vec3 o = vec3(0., 0., dist), r = normalize(vec3(q, -dist)); float a = far, d = 1.; bool hit = false;
      if (n > 0 || drop.w > 0.) for (int i = 0; i < 72; i++) { vec3 e = o + r * a; d = sd(e); if (d < .004) { hit = true; break; } a += d * (lump > 0. ? .8 : 1.); if (a > dist + 4.) break; }
      vec4 c = vec4(0.); if (hit && a * -r.z < z) { vec3 e = o + r * a; vec2 k = vec2(.006, 0.); vec3 m = normalize(vec3(sd(e + k.xyy) - sd(e - k.xyy), sd(e + k.yxy) - sd(e - k.yxy), sd(e + k.yyx) - sd(e - k.yyx))); float l = .16 + 1.1 * max(0., dot(m, normalize(vec3(-.55, .62, .62)))), g = pow(max(0., dot(reflect(r, m), normalize(vec3(-.5, .72, .55)))), 22.); l = mix(l, 1., fill); g *= 1. - fill; c = vec4(g * 1.15 > t ? light : l > t ? hot : dark, 1.); }
      else if (s.a > 0.) { float l = s.r * dim; if (neg > .5) l = s.b > .5 ? 1. : l * .28; c = vec4(s.g > .5 ? (l * 1.5 > t ? hot : dark) : (pow(clamp(l, 0., 1.), .9) > t ? light : dark), 1.); }
      else if (neg > .5) c = vec4(light, 1.); gl_FragColor = c; }`,
    { x: { value: stage.texture }, size: { value: new THREE.Vector2(w, h) }, dist: { value: DIST }, half_: { value: half }, far: { value: 1.2 }, neg: { value: 0 }, fill: { value: 0 }, lump: { value: 0 }, dim: { value: 1 }, n: { value: 0 }, b: { value: Array.from({ length: BALLS }, () => new THREE.Vector4()) }, drop: { value: new THREE.Vector4() } });
  const small = new THREE.WebGLRenderTarget(w, h, { minFilter: THREE.NearestFilter, magFilter: THREE.NearestFilter }), blow = pass('varying vec2 v; uniform sampler2D x; uniform vec2 size; void main(){ gl_FragColor = texture2D(x, v * size); }', { x: { value: small.texture }, size: { value: new THREE.Vector2(W / (w * D), H / (h * D)) } });
  const drops = (() => { const r = rng(5), out = []; for (let i = 0; i < BALLS - 1; i++) { const a = r() * Math.PI * 2, e = Math.acos(r() * 1.5 - .5); out.push({ d: new THREE.Vector3(Math.sin(e) * Math.cos(a), Math.sin(e) * Math.sin(a), Math.abs(Math.cos(e)) * .9), v: .35 + r() * 1.5, r: .025 + .1 * r() ** 2 }); } return out; })();
  const show = () => { draw(ink, small, w, h); return draw(blow); };
  const spot = (x, y) => [(x - W / 2) / (H / 2) * half, -(y - H / 2) / (H / 2) * half];

  /* t in seconds; the drop lands at `hit` and the colour has filled the stage half a second later */
  function smash(t, hit) {
    const u = t - hit, at = thing.hitAt, B = ink.u.b.value; thing.rotation.set(thing.base[0] + .05 * Math.sin(t * 1.3), thing.base[1] + t * .16, thing.base[2] + .03 * Math.sin(t)); thing.scale.setScalar((thing.zoom || 1.3) * (1 + .03 * t + (u > 0 ? .04 * Math.exp(-u * 30) : 0)));
    const broken = u > .07, cracked = u > 0 && !broken; for (const m of thing.children) if (m.whole) { m.visible = !broken; m.material.uniforms.crack.value = cracked ? .05 : 0; }
    for (const p of pieces) { p.g.visible = broken; if (broken) { const q = (1 - Math.exp(-(u - .05) * 15)) * .78 + (u - .05) * .45; p.g.position.copy(p.at).addScaledVector(p.d, p.v * q); p.g.rotation.set(...p.spin.map(x => x * q * .55)); } }
    if (feed) { feed.paint(feed.c, t); feed.t.needsUpdate = true; }
    ink.u.neg.value = u > 0 && u < .075 ? 1 : 0; ink.u.fill.value = clamp((u - .4) / .12); ink.u.far.value = 1.2; ink.u.lump.value = u > 0 ? 1 : 0; ink.u.dim.value = 1 - .6 * clamp((u - .07) / .12); /* the splinters go dark as they fly, so that they do not flicker */
    if (u <= 0) { const q = clamp(t / hit), z = at[2] + .16, top = half * (DIST - z) / DIST - .66, y = at[1] + .2 + Math.max(.4, top - at[1] - .2) * (1 - q ** 2.2); /* the whole drop is in the picture from the first frame */ ink.u.drop.value.set(at[0], y, z, .19 + .012 * Math.sin(t * 9)); ink.u.n.value = 0; }
    else { ink.u.drop.value.w = 0; ink.u.n.value = BALLS; const g = clamp((u - .1) / .42); B[0].set(at[0], at[1], at[2] + .1 + 2.2 * g ** 2, .26 + .13 * Math.min(1, u * 9) + 2.6 * g ** 2.3); drops.forEach((p, i) => { const q = ((1 - Math.exp(-u * 9)) * p.v * .95 + 1.7 * clamp((u - .12) / .4) ** 2) * (.8 + .4 * u); B[i + 1].set(at[0] + p.d.x * q, at[1] + p.d.y * q - .5 * u * u, at[2] + .2 + p.d.z * q, p.r * (1.15 + .5 * u)); }); }
    R.setRenderTarget(stage); R.setClearColor(0, 0); R.clear(); R.render(scene, cam); R.setRenderTarget(null); return show();
  }
  /* a drop that falls to one place on the stage and bursts there: the start of the last picture */
  function land(t, hit, x, y, size) {
    const u = t - hit, [a, b] = spot(x, y), k = half / (H / 2), r = size * k, B = ink.u.b.value; R.setRenderTarget(stage); R.setClearColor(0, 0); R.clear(); R.setRenderTarget(null); ink.u.neg.value = 0; ink.u.fill.value = 0; ink.u.far.value = .5; ink.u.lump.value = 0; ink.u.dim.value = 1;
    if (u <= 0) { ink.u.n.value = 0; ink.u.drop.value.set(a, b + (half * 1.5 - b) * (1 - clamp(1 + u / .32) ** 2), 0, r); } else { ink.u.drop.value.w = 0; const live = drops.slice(0, 26); ink.u.n.value = live.length; live.forEach((p, i) => { const q = p.v * (1 - Math.exp(-u * 5)) * .8; B[i].set(a + p.d.x * q, b + Math.abs(p.d.y) * q * .9 - 2.4 * u * u, p.d.z * .3, Math.max(.001, r * (.12 + p.r * 2.2) * (1 - u * .8))); }); }
    return show();
  }
  return { torn, tone, smash, land, phone, model, logo, ready(at) { const z = thing.zoom || 1.3; crackUp(at.slice(0, 2)); thing.hitAt = [at[0] * z, at[1] * z, at[2] * z + .12]; }, size: [w, h] };
}
