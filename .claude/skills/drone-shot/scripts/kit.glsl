// What every place can use, and how light works. Only sums, so the picture is the same on every computer.

uniform sampler2D uN;                              // random numbers
uniform sampler2D uAsk;                            // points to measure, see ask()
uniform vec2 uRes;
uniform float uT, uFov, uFish, uFar, uShaft;
uniform vec3 uP0, uP1, SUN;                        // the camera when the shutter opens and when it closes
uniform mat3 uM0, uM1;
uniform vec4 uSeed;                                // frame, pass, how many passes

// ---- noise, always between 0 and 1

float h1(float n) { return fract(sin(n * 127.1 + 1.7) * 43758.5453); }
vec2 h2(vec2 p) { return fract(sin(vec2(dot(p, vec2(127.1, 311.7)), dot(p, vec2(269.5, 183.3)))) * 43758.5453); }

float n2(vec2 p) {
  vec2 i = floor(p), f = p - i;
  f = f * f * f * (f * (f * 6. - 15.) + 10.);
  ivec2 a = ivec2(i);
  return mix(mix(texelFetch(uN, a & 255, 0).r, texelFetch(uN, (a + ivec2(1, 0)) & 255, 0).r, f.x),
             mix(texelFetch(uN, (a + ivec2(0, 1)) & 255, 0).r, texelFetch(uN, (a + ivec2(1, 1)) & 255, 0).r, f.x), f.y);
}

float n3(vec3 p) {
  vec3 i = floor(p), f = p - i;
  f = f * f * (3. - 2. * f);
  ivec2 a = ivec2(i.xy) + ivec2(37, 239) * int(i.z);
  vec2 v = mix(mix(texelFetch(uN, a & 255, 0).rg, texelFetch(uN, (a + ivec2(1, 0)) & 255, 0).rg, f.x),
               mix(texelFetch(uN, (a + ivec2(0, 1)) & 255, 0).rg, texelFetch(uN, (a + ivec2(1, 1)) & 255, 0).rg, f.x), f.y);
  return mix(v.x, v.y, f.z);
}

float fbm(vec2 p) { return .53 * n2(p) + .27 * n2(p * 2.03 + 11.) + .13 * n2(p * 4.1 + 23.) + .07 * n2(p * 8.3 + 5.); }

//---- the place comes here

// ---- finding surfaces

// Walks along a ray until it touches something: how far, or -1 for the sky.
float march(vec3 ro, vec3 rd, float t, float far, int n, float eps) {
  for (int i = 0; i < n; i++) {
    vec3 p = ro + rd * t;
    if (t > far || (p.y > TOP && rd.y > 0.)) return -1.;
    float d = map(p, false);
    if (d < eps * t + .004) return t;
    t += d;
  }
  return t;
}

// 1 in the sun, 0 in the shadow.
float shade(vec3 p, int n) {
  float s = 1., t = .7;
  for (int i = 0; i < n; i++) {
    vec3 q = p + SUN * t;
    if (q.y > TOP - 20.) break;
    float d = map(q, false);
    s = min(s, 13. * d / t);
    if (s < .01) return 0.;
    t += clamp(d * 1.25, .5, 26.);
  }
  return s * s * (3. - 2. * s);
}

// Which way a surface looks.
vec3 nrm(vec3 p, float e) {
  const vec2 k = vec2(1., -1.);
  return normalize(k.xyy * map(p + k.xyy * e, true) + k.yyx * map(p + k.yyx * e, true) + k.yxy * map(p + k.yxy * e, true) + k.xxx * map(p + k.xxx * e, true));
}

// Corners and cracks get less light.
float occl(vec3 p, vec3 n) {
  float o = 0., s = 1.;
  for (int i = 0; i < 5; i++) {
    float h = .35 + float(i * i);
    o += max(h * .36 - map(p + n * h, false), 0.) * s / h;
    s *= .82;
  }
  return clamp(1. - 1.05 * o, .12, 1.);
}

// ---- light

vec3 light(vec3 p, vec3 n, vec3 colour, float sun, float open) {
  float sky_ = daylight(p), across = max(dot(n, normalize(vec3(-SUN.x, .10, -SUN.z))), 0.);
  vec3 L = max(dot(n, SUN), 0.) * sun * SUNLIGHT;
  L += (.42 + .58 * n.y) * open * sky_ * SKYLIGHT;
  L += (.25 + .75 * across) * open * GLOW * 1.10 * mix(1.02, .35, sky_);
  L += max(-n.y, 0.) * open * GLOW * .3;
  return colour * L;
}

vec3 air(vec3 c, vec3 rd, float t) {
  float s = max(dot(rd, SUN), 0.), f = 1. - exp(-t * .00062 - pow(t * .00086, 1.7));
  return mix(c, mix(HAZE, HAZE_SUN, .10 + .85 * pow(s, 3.5)), f);
}

vec3 surface(vec3 ro, vec3 rd, float t) {
  vec3 p = ro + rd * t, n = nrm(p, max(.022, t * .0011));
  vec3 colour = ground(p, n, t);
#ifdef WATER
  colour *= 1. - .55 * smoothstep(1.5, .2, p.y - WATER);      // wet at the edge
#endif
  return air(light(p, n, colour, shade(p + n * (.12 + t * .0008), 44), occl(p, n)), rd, t);
}

#ifdef WATER
// Waves, what they mirror, and white foam that drifts towards you.
vec3 water(vec3 ro, vec3 rd, float t) {
  vec3 p = ro + rd * t;
  float beside = p.x - middle(p.z);
  vec2 q = vec2(beside, p.z - uT * 3.2), g = vec2(0.);
  for (int i = 0; i < 4; i++) {
    float s = i == 0 ? .22 : i == 1 ? .75 : i == 2 ? 2.3 : 6.7, high = i == 0 ? .30 : i == 1 ? .26 : i == 2 ? .18 : .15 * smoothstep(60., 10., t);
    vec2 u = q * s * vec2(1., .55) + float(i) * 13. + .35 * uT * float(i);
    float a = n2(u);
    g += vec2(n2(u + vec2(.35, 0.)) - a, n2(u + vec2(0., .35)) - a) * high;
  }
  g *= 1.5 / (1. + t * .012);
  vec3 n = normalize(vec3(-g.x, 1., -g.y)), r = reflect(rd, n);
  r.y = abs(r.y);
  float mirror = .025 + .975 * pow(1. - max(dot(n, -rd), 0.), 5.);
  vec3 R = sky(r) * (NO_CARD ? .45 : 1.);            // without a graphics card water mirrors only the sky: more is too much for it
  float tr = NO_CARD ? -1. : march(p + vec3(0., .05, 0.), r, .3, 520., 70, .004);
  if (tr > 0.) {
    vec3 h = p + r * tr, m = nrm(h, .12 + tr * .004);
    R = air(light(h, m, ground(h, m, 200.), shade(h + m * .4, 14), .8), r, tr);
  }
  float shallow = smoothstep(4., 15., abs(beside));
  vec3 c = mix(DEEP, SHALLOW, shallow) * (.95 + 1.3 * shade(p + vec3(0., .4, 0.), 18));
  c = mix(c, R, .05 + .95 * mirror);
  vec2 f = q + vec2(3.2 * (n2(q * .35) - .5), 0.);
  float rapid = smoothstep(.50, .74, n2(vec2(p.z * .021, 5.)) + .16 * shallow);
  float foam = n2(f * vec2(1.1, .11)) * .34 + n2(f * vec2(3.3, .62) + 7.) * .27 + n2(f * vec2(8.5, 2.6) + 3.) * .21 + n2(f * vec2(23., 9.)) * .18;
  foam = smoothstep(.66 - .20 * rapid, .84 - .16 * rapid, foam) * (.42 + .4 * rapid) / (1. + t * .006);
  return air(mix(c, FOAM * (.55 + .9 * shade(p + vec3(0., .4, 0.), 12)), foam), rd, t);
}
#endif

vec3 scene(vec3 ro, vec3 rd, float jitter) {
  float t = march(ro, rd, .05, uFar, 210, .00085), end = t < 0. ? uFar : t;
  vec3 c = vec3(-1.);
#ifdef WATER
  float w = rd.y < 0. ? (WATER - ro.y) / rd.y : -1.;
  if (w > 0. && w < end) {
    c = water(ro, rd, w);
    end = w;
  }
#endif
  if (c.x < 0.) c = t < 0. ? sky(rd) : surface(ro, rd, t);
  // sunbeams in the air
  float L = min(end, 460.), sum = 0.;
  for (int i = 0; i < 3; i++) {
    float u = (float(i) + jitter) / 3.;
    vec3 p = ro + rd * L * u * u;
    sum += (daylight(p) > .999 ? 1. : shade(p, 16)) * 2. * u / 3.;
  }
  return c + BEAMS * sum * L * (.00006 + .00052 * pow(max(dot(rd, SUN), 0.), 4.)) * uShaft;
}

// ---- one pass over the picture: every pixel looks a little beside its middle, at its own moment while the shutter is open

void main() {
  uvec3 v = uvec3(gl_FragCoord.xy, uint(uSeed.x * 1000.) * 4u + uint(uSeed.y) * 7919u) * 1664525u + 1013904223u;
  v.x += v.y * v.z; v.y += v.z * v.x; v.z += v.x * v.y;
  v ^= v >> 16u;
  v.x += v.y * v.z; v.y += v.z * v.x; v.z += v.x * v.y;
  vec3 r = vec3(v) / 4294967295.;
  float u = (uSeed.y + r.x) / uSeed.z;
  vec2 q = (gl_FragCoord.xy + (r.yz - .5) * 1.1 - .5 * uRes) / (.5 * max(uRes.x, uRes.y));
  float l = max(length(q), 1e-5), h = .5 * uFov;
  vec3 straight = normalize(vec3(q * tan(min(h, 1.2)), 1.)), round_ = vec3(q / l * sin(l * h), cos(l * h));
  vec3 rd = normalize((uM0 * (1. - u) + uM1 * u) * normalize(mix(straight, round_, uFish)));
  o = vec4(clamp(scene(mix(uP0, uP1, u), rd, fract(float(v.x >> 8u) * .00000371)), 0., 40.), 1.);
}

// How far is the nearest solid thing, and how high is the ground below? For the check and for walking.
void ask() {
  vec3 p = texelFetch(uAsk, ivec2(gl_FragCoord.xy), 0).xyz;
  float t = march(p, vec3(0., -1., 0.), 0., 400., 90, .0002);
  o = vec4(map(p, true), p.y - (t < 0. ? 400. : t), 0., 1.);
}
