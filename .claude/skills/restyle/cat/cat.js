// A ginger cat on a table, next to a glass of milk. One signed-distance figure with real fur (a combed shell of hairs), its own window light, shadows and film finish.
// Cat space: x = its left (right on screen when it faces us), y = up, z = the way it faces. 1 unit is about 1 cm.
const cv = document.getElementById('c'),
  W = cv.width,
  H = cv.height,
  gl = cv.getContext('webgl2', { antialias: false, preserveDrawingBuffer: true, alpha: false });
if (!gl.getExtension('EXT_color_buffer_float')) throw Error('no float targets');
const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x)),
  mixn = (a, b, k) => a + (b - a) * k,
  ez = (a, b, x) => {
    const k = clamp((x - a) / (b - a));
    return k * k * (3 - 2 * k);
  };
const add = (a, b, k = 1) => [a[0] + b[0] * k, a[1] + b[1] * k, a[2] + b[2] * k],
  dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2],
  len = (a) => Math.hypot(...a),
  nrm = (a) => {
    const l = len(a) || 1;
    return a.map((x) => x / l);
  },
  crs = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
const VS = `#version 300 es

void main() {
  vec2 p = vec2((gl_VertexID << 1) & 2, gl_VertexID & 2);
  gl_Position = vec4(p * 2. - 1., 0., 1.);
}`;
function prog(fs, name) {
  const p = gl.createProgram();
  for (const [t, s] of [
    [gl.VERTEX_SHADER, VS],
    [gl.FRAGMENT_SHADER, fs],
  ]) {
    const h = gl.createShader(t);
    gl.shaderSource(h, s);
    gl.compileShader(h);
    if (!gl.getShaderParameter(h, gl.COMPILE_STATUS)) throw Error(name + ': ' + gl.getShaderInfoLog(h));
    gl.attachShader(p, h);
  }
  gl.linkProgram(p);
  if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw Error(name + ': ' + gl.getProgramInfoLog(p));
  const m = {};
  return { p, u: (n) => (n in m ? m[n] : (m[n] = gl.getUniformLocation(p, n))) };
}
function tgt(w, h) {
  const tex = gl.createTexture();
  gl.bindTexture(gl.TEXTURE_2D, tex);
  gl.texStorage2D(gl.TEXTURE_2D, 1, gl.RGBA16F, w, h);
  for (const [k, v] of [
    [gl.TEXTURE_MIN_FILTER, gl.LINEAR],
    [gl.TEXTURE_MAG_FILTER, gl.LINEAR],
    [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE],
    [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE],
  ])
    gl.texParameteri(gl.TEXTURE_2D, k, v);
  const fb = gl.createFramebuffer();
  gl.bindFramebuffer(gl.FRAMEBUFFER, fb);
  gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, tex, 0);
  return { tex, fb, w, h };
}
const N3 = (() => {
  const n = 64,
    d = new Uint8Array(n * n * n * 2);
  let s = 1234567;
  for (let i = 0; i < d.length; i++) {
    s = (Math.imul(s, 1103515245) + 12345) >>> 0;
    d[i] = (s >>> 16) & 255;
  }
  const t = gl.createTexture();
  gl.bindTexture(gl.TEXTURE_3D, t);
  gl.pixelStorei(gl.UNPACK_ALIGNMENT, 1);
  gl.texImage3D(gl.TEXTURE_3D, 0, gl.RG8, n, n, n, 0, gl.RG, gl.UNSIGNED_BYTE, d);
  for (const [k, v] of [
    [gl.TEXTURE_MIN_FILTER, gl.LINEAR],
    [gl.TEXTURE_MAG_FILTER, gl.LINEAR],
    [gl.TEXTURE_WRAP_S, gl.REPEAT],
    [gl.TEXTURE_WRAP_T, gl.REPEAT],
    [gl.TEXTURE_WRAP_R, gl.REPEAT],
  ])
    gl.texParameteri(gl.TEXTURE_3D, k, v);
  return t;
})();
const SCENE = `#version 300 es
precision highp float;
precision highp int;
precision highp sampler3D;
uniform sampler3D uN;
uniform sampler2D uNum;
uniform float uShow;
uniform vec2 uOut, uJ;
uniform vec3 uRo, uRoot, uCh, uHd, uL, uG, uFwd, uRt, uUp;
uniform mat3 uCat, uHR, uGl;
uniform vec3 F[8], T[7];
uniform vec3 uPD;
uniform float uS, uZoom, uSeed, uOpen, uPupil, uEar, uEdge, uWh, uT;
uniform vec2 uGaze;
uniform vec4 uDrop[12];
out vec4 o;

float N(vec3 p) {
  return textureLod(uN, p / 64., 0.).r;
}

float N2(vec3 p) {
  return textureLod(uN, p / 64., 0.).g;
}

float fb(vec3 p) {
  return (N(p) + .5 * N2(p * 2.03 + 7.) + .25 * N(p * 4.1 + 3.)) / 1.75;
}

float smin(float a, float b, float k) {
  float h = max(k - abs(a - b), 0.) / k;
  return min(a, b) - h * h * k * .25;
}

float smax(float a, float b, float k) {
  return -smin(-a, -b, k);
}

float rc(vec3 p, vec3 a, vec3 b, float r1, float r2) {
  vec3 ba = b - a, pa = p - a;
  float h = clamp(dot(pa, ba) / dot(ba, ba), 0., 1.);
  return length(pa - ba * h) - mix(r1, r2, h);
}

float ell(vec3 q, vec3 r) {
  float k0 = length(q / r), k1 = length(q / (r * r));
  return k0 < .001 ? -min(r.x, min(r.y, r.z)) : k0 * (k0 - 1.) / k1;
}
const vec3 EYE = vec3(2.22, .55, 3.20);
const float ER = 1.62, HS = 1.07;

vec3 toH(vec3 b) {
  return uHR * (b - uHd) / HS;
}
// ---- parts, all in cat space

float torso(vec3 b) {
  vec3 m = vec3(abs(b.x), b.yz);
  float d = ell(b - vec3(0., 7.0, -3.6), vec3(7.4, 7.3, 8.2));
  d = smin(d, rc(b, vec3(0., 9., -2.6), vec3(0., 17.4, 1.6) + uCh, 6.8, 5.0), 4.);
  d = smin(d, ell(b - vec3(0., 14.8, 3.1) - uCh * .8, vec3(4.7, 6.6, 4.4)), 3.);
  d = smin(d, rc(b, vec3(0., 17.8, 1.8) + uCh, uHd + vec3(0., -2.8, -1.8), 4.4, 3.5), 2.6);
  d = smin(d, ell(m - vec3(5.5, 5.2, 1.0), vec3(3.4, 5.2, 6.3)), 2.);
  return smin(d, ell(m - vec3(5.4, 1.25, 7.2), vec3(1.75, 1.35, 2.9)), 1.2);
}

float paw(vec3 q) {
  float d = ell(q, vec3(1.55, 1.22, 2.0));
  float x = abs(q.x);
  d = smin(d, length(vec3(x, q.y, q.z) - vec3(.48, -.18, 1.45)) - .74, .35);
  return smin(d, length(vec3(x, q.y, q.z) - vec3(1.12, -.22, .98)) - .66, .35);
}

vec3 pawq(vec3 b, vec3 A, vec3 f) {
  vec3 s = normalize(cross(vec3(0., 1., 0.), f)), u = cross(f, s);
  b -= A;
  return vec3(dot(b, s), dot(b, u), dot(b, f));
}

float leg(vec3 b, int i) {
  vec3 S = F[i], E = F[i + 1], C = F[i + 2], A = F[i + 3];
  float bd = rc(b, S, C, 6., 6.);
  if (bd > 5.) return bd;
  float d = smin(rc(b, S, E, 2.9, 1.95), rc(b, E, C, 1.9, 1.42), 1.4);
  return smin(d, paw(pawq(b, A, i == 0 ? uPD : vec3(0., 0., 1.))), 1.1);
}

vec2 tail(vec3 b) {
  float d = 1e3, w = 0.;
  for (int i = 0; i < 6; i++) {
    vec3 ba = T[i + 1] - T[i], pa = b - T[i];
    float h = clamp(dot(pa, ba) / dot(ba, ba), 0., 1.), k = (float(i) + h) / 6., e = length(pa - ba * h) - mix(1.75, 1.05, k * k);
    if (e < d) {
      d = e;
      w = k;
    }
  }
  return vec2(d, w);
}

float ear(vec3 h, float s) {
  vec3 q = vec3(h.x * s, h.y, h.z) - vec3(2.60, 2.85, -.7);
  float a = uEar * .5 - .30;
  q.xz = mat2(cos(a), sin(a), -sin(a), cos(a)) * q.xz;
  float y = q.y, k = clamp(y / 5.7, 0., 1.), x = q.x - .30 * y + .035 * y * y * .6, z = q.z + .06 * y;
  if (y > 7.5 || abs(x) > 6. || abs(z) > 5.) return length(vec3(q.x - .8, y - 2.6, q.z)) - 3.6;
  float w = 2.42 * pow(1. - k, .82) * mix(.2, 1., smoothstep(-1.2, 1.3, y)) + .10, t = 1.15 * (1. - .78 * k);
  float d = (length(vec2(x / w, z / t)) - 1.) * min(w, t);
  d = max(d, max(-y - 1.5, (y - 5.75) * .9));
  float w2 = w * .76, t2 = t * 1.05;
  float n = (length(vec2(x / w2, (z - t * .92) / t2)) - 1.) * min(w2, t2);
  n = max(n, .5 - y);
  return smax(d, -n, .22) * .8;
}

float face(vec3 h) {
  vec3 m = vec3(abs(h.x), h.yz);
  float d = ell(h - vec3(0., .35, -.5), vec3(5.35, 4.30, 4.75));
  d = smin(d, ell(m - vec3(3.05, -1.30, .9), vec3(2.85, 2.15, 2.7)), 1.6);
  d = smin(d, rc(h, vec3(0., 1.5, 2.7), vec3(0., -.7, 4.55), 1.55, .95), 1.2);
  d = smax(d, -(length((m - vec3(2.3, .58, 4.75)) * vec3(.9, 1.02, 1.)) - 1.42), .55);
  d = smin(d, ell(m - vec3(.92, -1.72, 4.35), vec3(1.25, .98, 1.2)), .6);
  d = smin(d, ell(h - vec3(0., -2.75, 3.55), vec3(1.25, .82, 1.15)), .7);
  return smin(d, min(ear(h, 1.), ear(h, -1.)), .7);
}

vec2 almond(vec3 h) {
  float s = sign(h.x);
  vec3 e = (vec3(abs(h.x), h.yz) - EYE) / ER;
  float c = .966, t = .259 * .8;
  vec2 q = vec2(e.x * c + e.y * t, -e.x * t + e.y * c);
  float up = .80 * uOpen, lo = .62 * mix(.6, 1., uOpen);
  float w = sqrt(max(1. - q.x * q.x / 1.02, 0.));
  return vec2(q.y > 0. ? up * pow(w, .85) - q.y : lo * w + q.y, q.x);
}  // > 0 inside the lids

vec2 eyes(vec3 h) {
  vec3 m = vec3(abs(h.x), h.yz);
  float d = length(m - EYE) - ER;
  float a = almond(h).x;
  float lid = length(m - EYE) - ER - .10;
  lid = max(lid, a * ER * .8);
  return a > 0. && d < lid ? vec2(d, 2.) : vec2(min(lid, d), lid < d ? 1. : 2.);
}

vec2 map(vec3 b) {
  float d = torso(b);
  d = smin(d, leg(b, 0), 1.6);
  d = smin(d, leg(b, 4), 1.6);
  vec2 tl = tail(b);
  d = smin(d, tl.x, .8);
  vec2 r = vec2(d, 1.);
  vec3 h = toH(b);
  float hd = (length(h) - 9.6) * HS;
  if (hd > 3.) {
    r.x = min(r.x, hd);
    return r;
  }
  r.x = smin(r.x, face(h) * HS, 1.3);
  vec2 e = eyes(h);
  e.x *= HS;
  if (e.x < r.x) r = e;
  float ns = ell(h - vec3(0., -.72, 5.38), vec3(.72, .46, .42));
  ns = smin(ns, ell(h - vec3(0., -1.05, 5.32), vec3(.2, .35, .3)), .2) * HS;
  if (ns < r.x) r = vec2(ns, 3.);
  return r;
}

float mapd(vec3 b) {
  return map(b).x;
}

vec3 nor(vec3 p, float e) {
  const vec2 k = vec2(1., -1.);
  return normalize(k.xyy * mapd(p + k.xyy * e) + k.yyx * mapd(p + k.yyx * e) + k.yxy * mapd(p + k.yxy * e) + k.xxx * mapd(p + k.xxx * e));
}
// ---- fur

float headw(vec3 h) {
  return max(smoothstep(9., 5.8, length(h)), smoothstep(.5, 3., h.y) * smoothstep(9.5, 8.5, length(h.xz)));
}

float flen(vec3 b, vec3 h) {
  float head = headw(h), L = .85 + .45 * smoothstep(4., 9., b.z) * smoothstep(8., 13., b.y) * smoothstep(23., 19., b.y);
  L = mix(L, .38, smoothstep(7., 3., b.y) * smoothstep(2., 5., b.z));
  L = mix(L, .62, head);
  L = mix(L, .20, smoothstep(4.6, 2.4, length(h - vec3(0., -.6, 4.9))));
  vec3 m = vec3(abs(h.x), h.yz);
  L = mix(L, .10, smoothstep(2.4, 1.7, length(m - EYE)));
  L = mix(L, .95, head * smoothstep(3.2, 4.6, m.x) * smoothstep(1.5, -1.5, h.y));
  L = mix(L, mix(.26, .10, smoothstep(6.5, 8., h.y)), smoothstep(3.6, 4.6, h.y) * head);
  L = mix(L, .36, smoothstep(2.4, .9, min(rc(b, F[1], F[3], 1.6, 1.5), rc(b, F[5], F[7], 1.6, 1.5))));
  L = mix(L, .34, smoothstep(3.6, 2.4, length(b - F[3])));
  return L;
}

vec3 flow(vec3 b, vec3 h, vec3 n) {
  vec3 v = vec3(b.x * .035, -1., -.25);
  float head = headw(h);
  vec3 w = h - vec3(0., -.7, 5.6);
  w = transpose(uHR) * normalize(w + vec3(0., .4, 0.));
  v = mix(v, w, head);
  vec2 tl = tail(b);
  if (tl.x < 1.6) {
    int i = int(clamp(tl.y * 6., 0., 5.));
    v = normalize(T[i + 1] - T[i]);
  }
  float lg = rc(b, F[1], F[3], 1.6, 1.5);
  if (lg < 1.4) v = normalize(F[3] - F[1]);
  return normalize(v - n * dot(v, n) + 1e-4);
}

float hairs(vec3 p, vec3 f, float q) {
  float s = 0.;
  for (int k = -3; k <= 3; k++) s += N((p + f * float(k) * .15) * q);
  return clamp((s / 7. - .5) * 2.7 + .5, 0., 1.);
}

vec3 coat(vec3 b, vec3 h, out float wh) {  // ginger tabby with a white bib, muzzle and socks
  float head = headw(h), wob = fb(b * .55) * 2. - 1.;
  vec3 lite = vec3(.63, .268, .085), base = vec3(.47, .150, .032), dark = vec3(.215, .048, .008);
  vec3 m = vec3(abs(h.x), h.yz);
  float s = b.y * 1.05 - b.z * .42 + abs(b.x) * .30 + 2.2 * wob, st = smoothstep(.35, .85, .5 + .5 * sin(s * 1.75));
  vec2 tl = tail(b);
  if (tl.x < 1.3) st = smoothstep(.25, .8, .5 + .5 * sin(tl.y * 44. + wob)) + smoothstep(.9, .97, tl.y);
  float hs = .5 + .5 * cos(m.x * 3.9 + .8 * sin(h.y * .9) + wob), fore = smoothstep(1.4, 2.6, h.y) * smoothstep(-3., 0., h.z);
  float ck = .5 + .5 * cos(h.y * 3.1 + m.x * .9 + wob * 1.2), side = smoothstep(3., 4., m.x) * smoothstep(2.2, .6, h.y);
  st = mix(st, max(smoothstep(.45, .9, hs) * fore, smoothstep(.5, .95, ck) * side * .9), head);
  vec3 c = mix(mix(base, lite, .45 + .55 * fb(b * .9 + 5.)), dark, clamp(st, 0., 1.) * .82);
  float bib = smoothstep(4.4, 1.7, abs(b.x - uCh.x) + 1.5 * wob + .9 * smoothstep(13., 6., b.y)) * smoothstep(2.2, 4.4, b.z - uCh.z) * smoothstep(4., 8., b.y) * (1. - head), mz = smoothstep(2.9, 2.0, length((h - vec3(0., -2.15, 4.4)) * vec3(.82, 1.1, .8)) + .25 * wob);
  mz = max(mz, smoothstep(.95, .3, m.x + .3 * wob) * smoothstep(2.6, .5, h.y) * smoothstep(2.5, 4., h.z) * .8);
  float sock = max(smoothstep(4.4, 3.4, length(b - F[3])), smoothstep(4.2, 3.0, length(b - F[7])));
  if (tl.x < 1.3) sock = 0.;
  sock = max(sock, step(1.3, tl.x) * smoothstep(3.6, 2.7, length(vec3(abs(b.x), b.yz) - vec3(5.4, 1., 8.2))));
  wh = clamp(max(max(bib, mz * head), sock), 0., 1.);
  c = mix(c, vec3(.80, .745, .66), wh);
  {
    vec3 q = m - vec3(2.60, 2.85, -.7);
    float a = -.30;
    q.xz = mat2(cos(a), sin(a), -sin(a), cos(a)) * q.xz;
    float k = clamp(q.y / 5.7, 0., 1.), w = 2.42 * pow(1. - k, .82) + .10, x = q.x - .30 * q.y + .021 * q.y * q.y;
    if (head > .1 && q.z + .06 * q.y > -.25) c = mix(c, vec3(.74, .34, .26) * (.75 + .5 * N(b * 9.)), .9 * smoothstep(1.5, 2.5, q.y) * smoothstep(.86, .60, abs(x) / w) * smoothstep(5.4, 4.2, q.y));
  }
  c = mix(c, dark * .6, head * .75 * smoothstep(.42, .05, abs(almond(h).x)) * step(length(m - EYE), 2.3));
  c = mix(c, lite * 1.15, head * .5 * smoothstep(.75, .4, abs(almond(h).x + .62)) * step(length(m - EYE), 2.8));
  float ml = min(abs(h.x) + step(-1.15, h.y) * 9. + step(h.y, -1.95) * 9., abs(length(vec2(m.x - .78, h.y + 1.62)) - .80) + step(-1.95, h.y) * 9.);
  if (h.z > 4.2) c = mix(c, vec3(.16, .05, .03), smoothstep(.13, .03, ml) * .85);
  return c;
}
// ---- the glass of milk
const float GR = 2.55, GH = 8.8, MH = 6.1;

float glassd(vec3 w) {
  vec3 g = uGl * (w - uG);
  vec2 d = abs(vec2(length(g.xz), g.y - GH * .5)) - vec2(GR, GH * .5);
  return min(max(d.x, d.y), 0.) + length(max(d, 0.));
}

float lightTo(vec3 w, vec3 n, float k) {
  float t = .5, s = 1.;
  vec3 q0 = w + n * .35;
  for (int i = 0; i < 34; i++) {
    vec3 q = q0 + uL * t;
    float d = min(mapd(uCat * (q - uRoot) / uS) * uS - .35, glassd(q));
    s = min(s, k * d / t);
    if (s < .005 || t > 60.) break;
    t += clamp(d, .35, 5.);
  }
  return smoothstep(0., 1., clamp(s, 0., 1.));
}

float occ(vec3 b, vec3 n) {
  float a = 0., k = 1.;
  for (int i = 1; i <= 5; i++) {
    float h = .32 * float(i * i);
    a += (h - mapd(b + n * h)) * k;
    k *= .62;
  }
  return clamp(1. - .19 * a, 0., 1.);
}

float win(vec2 q, float s) {
  vec2 a = smoothstep(-s, s, q + 1.) * smoothstep(s, -s, q - 1.);
  float bx = smoothstep(.05 - s * .5, .05 + s * .5, abs(q.x)), by = smoothstep(.045 - s * .5, .045 + s * .5, abs(abs(q.y) - .34));
  return a.x * a.y * mix(1., bx, .85) * mix(1., by, .85);
}

vec3 wall(vec3 ro, vec3 rd) {  // far out of focus: a teal wall with the window's light on it, a plant, a floor
  float t = (-78. - ro.z) / rd.z;
  vec3 p = ro + rd * t;
  vec3 c = vec3(.030, .098, .112) * (.75 + .5 * smoothstep(-10., 60., p.y));
  vec2 q = vec2((p.x + 3. + (p.y - 26.) * .36) / 25., (p.y - 27.) / 24.);
  float lw = win(q, .16);
  c += vec3(.62, .60, .42) * vec3(.42, .92, .86) * lw * .52;
  if (uShow > 0.) {
    vec2 m = (p.xy - vec2(15.0, 21.5)) / vec2(26., 26.) + .5;
    if (m.x > 0. && m.x < 1. && m.y > 0. && m.y < 1.) {
      float a = textureLod(uNum, m, 1.).r * uShow;
      c = mix(c, vec3(.80, .77, .70) * (vec3(.52, .60, .62) + vec3(.95, .85, .62) * lw), a * .97);
    }
  }
  c *= 1. - .35 * smoothstep(30., -20., p.y);
  float fl = smoothstep(-26., -34., p.y);
  c = mix(c, vec3(.040, .026, .018), fl);
  return c;
}

vec3 env(vec3 r) {
  vec3 c = mix(vec3(.05, .055, .05), vec3(.10, .17, .19), smoothstep(-.3, .6, r.y));
  vec2 q = vec2(dot(r, normalize(cross(vec3(0., 1., 0.), uL))) / .36, (r.y - uL.y) / .40);
  return c + vec3(3.4, 2.9, 2.2) * win(q, .10) * step(0., dot(r, uL));
}
const vec3 SUN = vec3(2.62, 2.10, 1.52);

vec3 wood(vec3 p, out float gls) {
  float pl = floor((p.z + 100.) / 7.2), z = fract((p.z + 100.) / 7.2);
  float r = N(vec3(pl * 7.3, 3., 9.));
  float x = p.x + r * 60.;
  float g = fb(vec3(x * .10, p.z * 1.9 + 2.2 * fb(vec3(x * .05, p.z * .22, pl)), pl));
  float g2 = N(vec3(x * .35, p.z * 9., pl + 5.));
  vec3 c = mix(vec3(.105, .046, .020), vec3(.30, .148, .066), smoothstep(.25, .8, g)) * (.82 + .3 * g2) * (.85 + .3 * r);
  c *= 1. - .7 * smoothstep(.035, .0, min(z, 1. - z));
  gls = .55 + .45 * g2;
  return c;
}
bool cat(vec3 ro, vec3 rd, float t0, float tm, int n, out float t, out vec2 m, out vec3 b, out vec3 dir) {  // to the tips of the fur
  vec3 o_ = uCat * (ro - uRoot) / uS;
  dir = uCat * rd;
  vec3 c = vec3(0., 16., 0.);
  float B = dot(o_ - c, dir), C = dot(o_ - c, o_ - c) - 26. * 26., D = B * B - C;
  t = 0.;
  m = vec2(0.);
  b = o_;
  if (D < 0.) return false;
  t = max(-B - sqrt(D), t0 / uS);
  float te = min(-B + sqrt(D), tm / uS);
  for (int i = 0; i < n; i++) {
    b = o_ + dir * t;
    m = map(b);
    float L = m.y == 1. ? 1. : 0., d = m.x - 1.35 * L;
    if (m.y == 1. && d < .3) d = m.x - flen(b, toH(b));
    if (d < .012) {
      t *= uS;
      return true;
    }
    t += max(d * .82, .02);
    if (t > te) break;
  }
  return false;
}

vec3 lit(vec3 al, vec3 n, float sh, float ao, float wrap, vec3 w) {
  float nl = clamp((dot(n, uL) + wrap) / (1. + wrap), 0., 1.);
  vec3 am = mix(vec3(.13, .085, .055), vec3(.155, .235, .27), .5 + .5 * n.y);
  return al * (SUN * nl * sh + am * ao * 1.25);
}
vec4 fur(vec3 b, vec3 rd, vec3 n0, float sh, float ao, float jit, out float far) {
  vec4 acc = vec4(0.);
  vec3 h0 = toH(b);
  float L = flen(b, h0);
  vec3 fl = flow(b, h0, n0);
  vec3 Lc = uCat * uL;
  float st = max(L, .16) / 13., tr = 1. / max(.35, -dot(rd, n0));
  st *= clamp(tr, 1., 2.0);
  vec3 p = b + rd * st * jit;
  float wh;
  vec3 al = coat(b + rd * L * .5, toH(b + rd * L * .5), wh);
  float inear = smoothstep(4.4, 5.4, h0.y) * step(.0, h0.z + 1.2);
  ao = mix(ao, max(ao, .75), inear);
  vec3 glow = al * SUN * .34 * inear;
  for (int i = 0; i < 26; i++) {
    float d = mapd(p);
    if (d > L * 1.25 && i > 3) break;
    float h = clamp(d / L, 0., 1.);
    vec3 rt = p - n0 * d * .9 - fl * h * h * L * 1.5;
    float s = hairs(rt, fl, 7.8), s2 = N2(rt * 17.);
    float den = d < 0. ? 1. : smoothstep(h * .95 - .16, h * .95 + .10, s) * (1. - h * h * .55);
    if (den > .01) {
      vec3 T_ = normalize(fl * (.55 + .7 * h) + n0 * .75), hv = normalize(Lc - rd);
      float th = dot(T_, hv), sp = pow(max(1. - th * th, 0.), 28.);
      vec3 nn = normalize(n0 + fl * (s - .5) * .7);
      float k = mix(.30, 1.18, smoothstep(0., .85, h)) * (.72 + .56 * s2);
      vec3 c = lit(al * k, transpose(uCat) * nn, sh, ao, .30, vec3(0.)) + glow * k;
      c += SUN * sh * sp * .060 * h * (.5 + s2) * mix(vec3(1., .72, .42), vec3(1.), wh);
      float rim = pow(1. - max(dot(-rd, n0), 0.), 3.);
      c += al * SUN * rim * .55 * smoothstep(-.5, .4, dot(n0, Lc)) * (.4 + .6 * sh);
      c += al * vec3(.20, .42, .48) * rim * .9 * smoothstep(-.2, .8, dot(n0, normalize(vec3(.9, .3, -.5))));
      float a = den * (d < 0. ? 1. : .62);
      acc += vec4(c, 1.) * a * (1. - acc.a);
    }
    if (acc.a > .985 || d < 0.) break;
    p += rd * st;
  }
  far = dot(p - b, rd);
  return acc;
}

vec3 eye(vec3 b, vec3 rd, vec3 n, float sh, float ao) {
  vec3 h = toH(b);
  float s = sign(h.x);
  vec3 e = (vec3(abs(h.x), h.yz) - EYE) / ER;
  vec2 g = vec2(uGaze.x * s, uGaze.y) + vec2(-.10, -.02), q = e.xy - g;
  float r = length(q), a = atan(q.y, q.x);
  float ir = .93, pu = length(q / vec2(mix(.13, .56, uPupil), mix(.62, .60, uPupil)));
  float fib = N(vec3(a * 9., r * 5., 3.)) * .6 + N2(vec3(a * 22., r * 9., 8.)) * .4;
  vec3 c = mix(vec3(.62, .52, .07), vec3(.13, .30, .07), smoothstep(.25, .75, r)) * (.55 + .8 * fib);
  c = mix(c, vec3(.70, .42, .05), .6 * smoothstep(.45, .22, r));
  c *= mix(1., .25, smoothstep(ir - .16, ir, r));
  c = mix(c, vec3(.34, .27, .22), smoothstep(ir, ir + .08, r));
  c *= smoothstep(.88, 1.08, pu) * .98 + .02;
  float al = almond(h).x;
  float ls = smoothstep(0., .55, al + (e.y > 0. ? 0. : .5));
  vec3 nw = transpose(uCat) * n;
  vec3 col = lit(c, nw, max(sh, .45), 1., .5, vec3(0.)) * (.30 + .85 * ls) * 1.25;
  col += c * smoothstep(.1, -.6, dot(e.xy, normalize(uL.xy * vec2(s, 1.)))) * vec3(1.1, .9, .5) * .8;  // light pools on the far side of the iris
  vec3 R = reflect(transpose(uCat) * rd, nw);
  float fr = .05 + .5 * pow(1. - max(dot(n, -rd), 0.), 4.);
  col += env(R) * fr * 1.1 * smoothstep(.02, .25, al);
  vec2 hl = e.xy - vec2(-.30 * s, .36);
  col += vec3(3.2, 3.0, 2.7) * win(hl / vec2(.155, .20), .25) * .9 * smoothstep(.0, .1, al);
  return col * smoothstep(-.02, .10, al);
}

vec3 milk(vec3 n, float sh, float ao) {
  return lit(vec3(.88, .85, .79), n, sh, ao, .55, vec3(0.)) * vec3(1., .985, .96) + vec3(.05, .045, .035);
}

void main() {
  vec2 px = (gl_FragCoord.xy + uJ - .5 * uOut) / uOut.y;
  vec3 rd = normalize(uFwd * uZoom + uRt * px.x + uUp * px.y), ro = uRo;
  float jit = fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(.06711056, .00583715))) + uSeed * .618034);
  float tm = 1e4;
  vec3 c = wall(ro, rd);
  float gt;
  vec3 tn = vec3(0.);
  // table
  float tt = -ro.y / rd.y;
  vec3 tp = ro + rd * tt;
  float ff = (15. - ro.z) / rd.z;
  vec3 fp = ro + rd * ff;
  bool top = tt > 0. && tp.x < uEdge && tp.z < 15. && tp.z > -34., fr = !top && fp.y < 0. && fp.y > -2.5 && fp.x < uEdge;
  if (top || fr) {
    tm = top ? tt : ff;
    vec3 p = top ? tp : fp;
    float g;
    vec3 al = wood(top ? p : vec3(p.x, 0., 15. + p.y * .7), g);
    vec3 n = top ? normalize(vec3(.02 * (N(p * 6.) - .5), 1., .03 * (N(p * 6. + 9.) - .5))) : vec3(0., 0., 1.);
    float e = top ? smoothstep(14.4, 15., p.z) : smoothstep(-.6, 0., p.y);
    n = normalize(n + e * (top ? vec3(0., 0., .7) : vec3(0., .7, 0.)));
    e = top ? smoothstep(uEdge - .55, uEdge, p.x) : 0.;
    n = normalize(n + e * vec3(.7, 0., 0.));
    float sh = lightTo(p, vec3(0., 1., 0.), 10.);
    vec3 b = uCat * (p - uRoot) / uS;
    float cd = max(mapd(b), 0.) * uS, gd = max(glassd(p), 0.);
    float ao = (1. - .78 * exp(-cd * .42)) * (1. - .55 * exp(-gd * .7));
    if (!top) ao *= mix(.45, .9, smoothstep(-2.5, 0., p.y));
    c = lit(al, n, sh * (top ? 1. : .55), ao, 0., p);
    if (top) {
      vec3 r = reflect(rd, normalize(n + .055 * (vec3(N(p * 31. + jit * 40.), .5, N2(p * 31. + jit * 40.)) - .5)));
      float F_ = .035 + .55 * pow(1. - max(dot(-rd, n), 0.), 5.);
      float t2;
      vec2 m2;
      vec3 b2, d2;
      vec3 rc_ = env(r) * .55;
      if (cat(p + n * .2, r, 0., 60., 40, t2, m2, b2, d2)) {
        float w_;
        rc_ = coat(b2, toH(b2), w_) * .55;
      }
      vec3 g0 = uGl * (p - uG), gr = uGl * r;
      float A = dot(gr.xz, gr.xz), B_ = dot(g0.xz, gr.xz), D = B_ * B_ - A * (dot(g0.xz, g0.xz) - GR * GR);
      if (D > 0. && B_ < 0.) {
        float y = g0.y + gr.y * (-B_ - sqrt(D)) / A;
        if (y > 0. && y < GH) rc_ = y < MH ? vec3(.75, .72, .66) : mix(rc_, vec3(.6), .3);
      }
      c += rc_ * F_ * 1.6 * g;
    }
  }
  // cat
  float t;
  vec2 m;
  vec3 b, dir;
  vec4 cc = vec4(0.);
  float ct = 1e4;
  bool hc = false;
  float ts = 0.;
  for (int k = 0; k < 4; k++) {
    if (!cat(ro, rd, ts, tm, k == 0 ? 110 : 60, t, m, b, dir)) break;
    if (!hc) ct = t;
    hc = true;
    vec3 w = ro + rd * t;
    float L = m.y == 1. ? flen(b, toH(b)) : 0.;
    vec3 n = nor(b, m.y == 1. ? .10 : .02), nw = transpose(uCat) * n;
    float sh = lightTo(w - nw * L * uS * .5, nw, 9.), ao = occ(b, n), far = 0.;
    vec4 q;
    if (m.y == 1.) q = fur(b, dir, n, sh, ao, jit, far);
    else if (m.y == 2.) q = vec4(eye(b, dir, n, sh, ao), 1.);
    else {
      vec3 al = vec3(.62, .20, .17) * (.8 + .4 * N(b * 22.));
      vec3 h = toH(b);
      al *= 1. - .8 * smoothstep(.22, .08, length(vec2(abs(h.x) - .30, h.y + .92)));
      q = vec4(lit(al, nw, sh, ao, .3, w) + env(reflect(rd, nw)) * .045, 1.);
    }
    cc += q * (1. - cc.a);
    if (cc.a > .97) break;
    ts = t + max(far, .03) * uS + .02;
  }
  if (cc.a > .001) cc.rgb /= cc.a;
  // whiskers
  if (uWh > 0.) for (int i = 0; i < 10; i++) {
    float s = i < 5 ? 1. : -1., k = mod(float(i), 5.);
    vec3 a = vec3(s * (1.15 + .22 * mod(k, 2.)), -1.55 - .22 * k * .7, 4.9 - .12 * k), d = vec3(s * (6.6 + 1.2 * sin(k * 2.)), 1.6 - k * 1.05, -.6 - .4 * k);
    vec3 q0 = uHd + transpose(uHR) * a * HS;
    vec3 pr = q0;
    for (int j = 1; j <= 4; j++) {
      float u = float(j) / 4.;
      vec3 q1 = uHd + transpose(uHR) * HS * (a + d * u - vec3(0., 1.6 * u * u + .15 * sin(uT * 3. + k) * u, 0.));
      vec3 A = uRoot + transpose(uCat) * pr * uS, B = uRoot + transpose(uCat) * q1 * uS;
      vec3 ab = B - A, ao_ = A - ro;
      vec3 cr = cross(rd, ab);
      float dd = abs(dot(ao_, cr)) / length(cr);
      float ta = dot(cross(ao_, ab), cr) / dot(cr, cr), sa = dot(cross(ao_, rd), cr) / dot(cr, cr);
      if (sa > 0. && sa < 1. && ta < ct + 1.5 && ta > 0.) {
        float wdt = mix(.052, .018, (float(j) - 1. + sa) / 4.);
        float cov = smoothstep(wdt + .035, max(wdt - .02, 0.), dd) * .8;
        vec3 wc = vec3(.95, .88, .78) * (.55 + SUN * .22);
        cc.rgb = mix(cc.rgb, wc, cov);
        cc.a = mix(cc.a, 1., cov);
      }
      pr = q1;
    }
  }
  // glass
  vec3 g0 = uGl * (ro - uG), gr = uGl * rd;
  float A = dot(gr.xz, gr.xz), B_ = dot(g0.xz, gr.xz), D = B_ * B_ - A * (dot(g0.xz, g0.xz) - GR * GR);
  vec4 gc = vec4(0.);
  float g1 = 1e4;
  vec3 up = uGl * vec3(0., 1., 0.);
  vec3 under = c;
  if (hc) under = mix(c, cc.rgb, cc.a);
  if (D > 0.) {
    float q = sqrt(D), ta = (-B_ - q) / A, tb = (-B_ + q) / A;
    vec3 pa = g0 + gr * ta, pb = g0 + gr * tb;
    vec3 mc = vec3(0., MH, 0.);
    float pl = dot(mc - g0, up) / dot(gr, up);
    vec3 pt = g0 + gr * pl;
    bool ins = dot(pt.xz, pt.xz) < (GR - .16) * (GR - .16) && pt.y > .5 && pt.y < GH;
    vec3 nrmA = vec3(pa.x, 0., pa.z) / GR;
    bool side = pa.y > 0. && pa.y < GH;
    bool back = pb.y > 0. && pb.y < GH;
    bool wet = side && pa.y > .55 && dot(pa - mc, up) < 0.;
    if (side || ins || back) {
      g1 = side ? ta : ins ? pl : tb;
      vec3 wp = ro + rd * g1;
      if (g1 < tm + .01 && !(top && wp.y < -.02)) {
        vec3 nA = transpose(uGl) * nrmA;
        float sh = lightTo(wp, nA, 9.), f = side ? pow(1. - abs(dot(gr, nrmA)), 3.) : 0.;
        vec3 col = under;
        float solid = 0.;
        if (back && !wet && !ins) {
          float fb_ = pow(1. - abs(dot(gr, vec3(pb.x, 0., pb.z) / GR)), 3.);
          col = mix(col, vec3(.55, .66, .66), .10 + .45 * fb_);
          float rim = smoothstep(.30, .05, abs(pb.y - GH + .12));
          col = mix(col, vec3(.95, .97, .95) * .8, rim * .6);
        }
        if (ins && !wet) {
          float e = length(pt.xz) / GR;
          col = milk(vec3(0., 1., 0.), max(sh, .35), .85) * mix(1., .78, smoothstep(.75, .95, e));
          solid = 1.;
        }
        if (wet) {
          vec3 mn = nA;
          float ao = mix(.55, 1., smoothstep(0., 2.5, wp.y));
          col = milk(mn, sh, ao);
          solid = 1.;
        }
        if (side) {
          if (pa.y < .55) col = mix(under * .5, vec3(.55, .60, .58), .35 + .3 * f);
          col = mix(col, vec3(.60, .72, .72) * .75, (solid > .5 ? .10 : .10) + .38 * f);
          vec3 R = reflect(rd, nA);
          col += env(R) * (.045 + .55 * f) * .9;
          float rim = smoothstep(.26, .04, abs(pa.y - GH + .12));
          col = mix(col, vec3(1.15, 1.1, 1.0), rim * .55);
        }
        gc = vec4(col, 1.);
      } else  g1 = 1e4;
    }
  }
  if (hc || cc.a > 0.) {
    if (g1 < ct) {
      c = mix(c, cc.rgb, cc.a);
      c = mix(c, gc.rgb, gc.a);
    } else {
      c = mix(c, gc.rgb, gc.a);
      c = mix(c, cc.rgb, cc.a);
    }
  } else  c = mix(c, gc.rgb, gc.a);
  for (int i = 0; i < 12; i++) if (uDrop[i].w > 0.) {
    vec3 oc = ro - uDrop[i].xyz;
    float bb = dot(oc, rd), dd = bb * bb - dot(oc, oc) + uDrop[i].w * uDrop[i].w;
    if (dd > 0.) {
      float td = -bb - sqrt(dd);
      if (td < min(min(ct, tm), g1)) {
        vec3 n = normalize(oc + rd * td);
        c = milk(n, 1., .9) + env(reflect(rd, n)) * .05;
      }
    }
  }
  o = vec4(max(c, 0.), 1.);
}`;
const BLUR = `#version 300 es
precision highp float;
uniform sampler2D uS;
uniform vec2 uD;
uniform vec2 uOut;
uniform float uCut;
out vec4 o;

void main() {
  vec2 u = gl_FragCoord.xy / uOut;
  vec3 c = vec3(0.);
  float n = 0.;
  for (int i = -12; i <= 12; i++) {
    float w = exp(-float(i * i) / 60.);
    vec3 s = texture(uS, u + uD * float(i)).rgb;
    float l = max(s.r, max(s.g, s.b));
    s *= max(l - uCut, 0.) / max(l, 1e-3);
    c += s * w;
    n += w;
  }
  o = vec4(c / n, 1.);
}`;
const FILM = `#version 300 es
precision highp float;
uniform sampler2D uS, uB;
uniform vec2 uOut;
uniform float uN, uF, uGrain;
out vec4 o;

float h1(vec2 p) {
  vec3 q = fract(vec3(p.xyx) * .1031);
  q += dot(q, q.yzx + 33.33);
  return fract((q.x + q.y) * q.z);
}

vec3 aces(vec3 x) {
  return clamp((x * (2.51 * x + .03)) / (x * (2.43 * x + .59) + .14), 0., 1.);
}

void main() {
  vec2 u = gl_FragCoord.xy / uOut;
  vec3 c = texture(uS, u).rgb / uN + texture(uB, u).rgb / uN * .16;
  vec2 v = (u - .5) * vec2(.80, 1.);
  c *= 1. - .55 * dot(v, v) * 1.6;
  c = aces(c * .92);
  c = pow(c, vec3(1. / 2.2));
  c = mix(vec3(dot(c, vec3(.3, .59, .11))), c, 1.06);
  c = mix(c, c * c * (3. - 2. * c), .22);
  float g = h1(gl_FragCoord.xy + uF * 17.3) + h1(gl_FragCoord.xy * .5 + uF * 9.1) - 1.;
  o = vec4(c + g * uGrain * (1. - .5 * c.g), 1.);
}`;
const NUMT = gl.createTexture(),
  NUMC = document.createElement('canvas');
NUMC.width = NUMC.height = 1024;
let numNow = '';
function paint(n) {
  if (n === numNow) return;
  numNow = n;
  const k = NUMC.getContext('2d');
  k.fillStyle = '#000';
  k.fillRect(0, 0, 1024, 1024);
  k.fillStyle = '#fff';
  const two = String(n).length > 1;
  k.font = `800 ${two ? 570 : 860}px I`;
  k.textAlign = 'center';
  k.textBaseline = 'alphabetic';
  k.letterSpacing = '-50px';
  k.fillText(n, two ? 610 : 490, two ? 715 : 820);
  gl.activeTexture(gl.TEXTURE1);
  gl.bindTexture(gl.TEXTURE_2D, NUMT);
  gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, true);
  gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, NUMC);
  gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, false);
  gl.generateMipmap(gl.TEXTURE_2D);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
  gl.activeTexture(gl.TEXTURE0);
}
const PS = prog(SCENE, 'cat'),
  PB = prog(BLUR, 'blur'),
  PF = prog(FILM, 'film'),
  ACC = tgt(W, H),
  B1 = tgt(W / 4, H / 4),
  B2 = tgt(W / 4, H / 4);
const Rx = (a) => [1, 0, 0, 0, Math.cos(a), Math.sin(a), 0, -Math.sin(a), Math.cos(a)],
  Ry = (a) => [Math.cos(a), 0, -Math.sin(a), 0, 1, 0, Math.sin(a), 0, Math.cos(a)],
  Rz = (a) => [Math.cos(a), Math.sin(a), 0, -Math.sin(a), Math.cos(a), 0, 0, 0, 1]; // columns
const mm = (a, b) => {
    const r = [];
    for (let c = 0; c < 3; c++) for (let i = 0; i < 3; i++) r.push(a[i] * b[c * 3] + a[3 + i] * b[c * 3 + 1] + a[6 + i] * b[c * 3 + 2]);
    return r;
  },
  tr = (m) => [m[0], m[3], m[6], m[1], m[4], m[7], m[2], m[5], m[8]],
  mv = (m, v) => [m[0] * v[0] + m[3] * v[1] + m[6] * v[2], m[1] * v[0] + m[4] * v[1] + m[7] * v[2], m[2] * v[0] + m[5] * v[1] + m[8] * v[2]];
const ik = (a, t, l1, l2, pole) => {
  let d = add(t, a, -1);
  const D = len(d),
    L = Math.min(D, (l1 + l2) * 0.999);
  d = nrm(d);
  const p = nrm(add(pole, d, -dot(pole, d))),
    c = clamp((l1 * l1 + L * L - l2 * l2) / (2 * l1 * L), -1, 1),
    s = Math.sqrt(1 - c * c);
  return add(add(a, d, l1 * c), p, l1 * s);
};
const SUNL = nrm([-0.56, 0.6, 0.57]),
  EDGE = 9.7,
  CATS = 1.08,
  ROOT = [-6.6, 0, -4.5],
  YAW = 0.42;
// s = { t, yaw, pitch, roll (head), gaze:[x,y], open, pupil, lean, reach (0..1), paw:[x,y,z] world, ear, glass:{x, tilt, y, z}, drops, whiskers }
function solve(s) {
  const cat = Ry(YAW),
    inv = tr(cat),
    toCat = (w) => mv(inv, add(w, ROOT, -1)).map((x) => x / CATS),
    br = 0.16 * Math.sin(s.t * 2.2),
    lean = s.lean || 0,
    L = add([0, br * 0.5, 0], mv(inv, [lean * 3.4, -lean * 1.5, lean * 0.8])),
    Hd = add(add([0, 25.4, 4.2], L), mv(inv, [lean * 1.3 + (s.hx || 0), s.hy || 0, 0]));
  const HR = mm(mm(Ry(s.yaw || 0), Rx(s.pitch || 0)), Rz(s.roll || 0)),
    S0 = add([3.5, 14.6, 2.7], L, 0.9),
    S1 = add([-3.5, 14.6, 2.7], L, 0.8),
    rest = [2.5, 1.2, 7.0],
    tg = s.paw ? toCat(s.paw) : rest,
    k = s.reach || 0,
    A = [0, 1, 2].map((i) => mixn(rest[i], tg[i], k)),
    pd = nrm([0, 1, 2].map((i) => mixn([0, 0, 1][i], nrm(add(tg, S0, -1))[i], k * 0.9)));
  const Wr = add(add(A, pd, -1.5), [0, 1.25 * (1 - 0.55 * k), 0]),
    El = ik(S0, Wr, 7.3, 7.0, [0.35, -0.2 - 0.5 * k, -1]),
    A1 = [-2.5, 1.2, 7.0],
    W1 = [-2.55, 2.45, 5.5],
    E1 = ik(S1, W1, 6.6, 6.3, [-0.25, 0, -1]);
  const w = (i) => Math.sin(s.t * 2.1 - i * 0.75) * (i / 6),
    fl = s.flick || 0,
    T = [
      [-3.2, 2.4, -9.5],
      [-8.0, 1.9, -9.6],
      [-10.6, 1.7, -5.6],
      [-11.2, 1.6, -0.4],
      [-10.6 + w(4) * 0.4, 1.5 + fl * 0.3, 4.0],
      [-9.2 + w(5) * 0.6, 1.5 + fl * 1.4 + 0.4 * Math.max(0, w(5)), 7.4],
      [-6.9 + w(6) * 0.9, 1.7 + fl * 3.6 + 0.9 * Math.max(0, w(6)), 9.8],
    ];
  const g = s.glass || { x: 1 },
    G = [g.x, g.y || 0, g.z ?? 3.2];
  return { cat, inv, Ch: L, Hd, HR: tr(HR), F: [S0, El, Wr, A, S1, E1, W1, A1], T, PD: pd, G, Gl: tr(Rz(-(g.tilt || 0))) };
}
const CAMP = { ro: [0, 50.8, 168], at: [0, 18.4, 0], cover: 69 };
function draw(s, cam, jx, jy, seed) {
  const p = solve(s),
    f = nrm(add(cam.at, cam.ro, -1)),
    r = nrm(crs(f, [0, 1, 0])),
    u = crs(r, f),
    D = len(add(cam.at, cam.ro, -1));
  gl.useProgram(PS.p);
  const U = (n, ...v) => gl['uniform' + v.length + 'f'](PS.u(n), ...v),
    M = (n, m) => gl.uniformMatrix3fv(PS.u(n), false, m);
  gl.activeTexture(gl.TEXTURE0);
  gl.bindTexture(gl.TEXTURE_3D, N3);
  gl.uniform1i(PS.u('uN'), 0);
  U('uOut', W, H);
  U('uJ', jx, jy);
  U('uRo', ...cam.ro);
  U('uFwd', ...f);
  U('uRt', ...r);
  U('uUp', ...u);
  U('uZoom', D / cam.cover);
  U('uRoot', ...ROOT);
  U('uS', CATS);
  M('uCat', p.inv);
  U('uCh', ...p.Ch);
  U('uHd', ...p.Hd);
  M('uHR', p.HR);
  M('uGl', p.Gl);
  U('uG', ...p.G);
  U('uL', ...SUNL);
  U('uEdge', EDGE);
  U('uPD', ...p.PD);
  gl.uniform3fv(PS.u('F[0]'), p.F.flat());
  gl.uniform3fv(PS.u('T[0]'), p.T.flat());
  U('uSeed', seed);
  gl.activeTexture(gl.TEXTURE1);
  gl.bindTexture(gl.TEXTURE_2D, NUMT);
  gl.uniform1i(PS.u('uNum'), 1);
  U('uShow', s.num ? 1 : 0);
  gl.activeTexture(gl.TEXTURE0);
  U('uOpen', s.open ?? 1);
  U('uPupil', s.pupil ?? 0.35);
  U('uEar', s.ear || 0);
  U('uWh', 1);
  U('uT', s.t);
  U('uGaze', ...(s.gaze || [0, 0]));
  const dr = new Float32Array(48);
  (s.drops || []).slice(0, 12).forEach((d, i) => dr.set(d, i * 4));
  gl.uniform4fv(PS.u('uDrop[0]'), dr);
  gl.drawArrays(gl.TRIANGLES, 0, 3);
}
function picture(state, t, n, frame, cam = CAMP, grain = 0.022, shutter = 0.5 / 30) {
  gl.bindFramebuffer(gl.FRAMEBUFFER, ACC.fb);
  gl.viewport(0, 0, W, H);
  gl.clearColor(0, 0, 0, 0);
  gl.clear(gl.COLOR_BUFFER_BIT);
  gl.enable(gl.BLEND);
  gl.blendFunc(gl.ONE, gl.ONE);
  for (let i = 0; i < n; i++) {
    const a = (((i + 0.5) * 0.7548776662) % 1) - 0.5,
      b = (((i + 0.5) * 0.5698402909) % 1) - 0.5;
    draw(state(t + (n > 1 ? ((i + 0.5) / n) * shutter : 0)), typeof cam === 'function' ? cam(t) : cam, a, b, i + (frame % 16) * n);
    gl.finish();
  }
  gl.disable(gl.BLEND);
  for (const [src, dst, dx, dy, cut] of [
    [ACC, B1, 2.2 / W, 0, 1.3 * n],
    [B1, B2, 0, 9 / H, 0],
    [B2, B1, 16 / W, 0, 0],
    [B1, B2, 0, 16 / H, 0],
  ]) {
    gl.bindFramebuffer(gl.FRAMEBUFFER, dst.fb);
    gl.viewport(0, 0, dst.w, dst.h);
    gl.useProgram(PB.p);
    gl.activeTexture(gl.TEXTURE0);
    gl.bindTexture(gl.TEXTURE_2D, src.tex);
    gl.uniform1i(PB.u('uS'), 0);
    gl.uniform2f(PB.u('uOut'), dst.w, dst.h);
    gl.uniform2f(PB.u('uD'), dx, dy);
    gl.uniform1f(PB.u('uCut'), cut);
    gl.drawArrays(gl.TRIANGLES, 0, 3);
  }
  gl.bindFramebuffer(gl.FRAMEBUFFER, null);
  gl.viewport(0, 0, W, H);
  gl.useProgram(PF.p);
  gl.activeTexture(gl.TEXTURE0);
  gl.bindTexture(gl.TEXTURE_2D, ACC.tex);
  gl.uniform1i(PF.u('uS'), 0);
  gl.activeTexture(gl.TEXTURE1);
  gl.bindTexture(gl.TEXTURE_2D, B2.tex);
  gl.uniform1i(PF.u('uB'), 1);
  gl.uniform2f(PF.u('uOut'), W, H);
  gl.uniform1f(PF.u('uN'), n);
  gl.uniform1f(PF.u('uF'), frame);
  gl.uniform1f(PF.u('uGrain'), grain);
  gl.drawArrays(gl.TRIANGLES, 0, 3);
  gl.activeTexture(gl.TEXTURE0);
}
