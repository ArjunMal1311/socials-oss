// canyon - red rock at the end of the day, a green river and a stone arch
// by: socials
// middle: 62 .0068 .6, 30 .0157 1.9, 9 .036 .4
// sun: -.52 .36 .66
// top: 292

// One unit is one metre. The river runs along z and its middle line is middle(z).
// The rim is about 150 high and 85 to 125 from the river. The arch stands at z = 372: fly under it between 6 and 26.
#define WATER 0.
const vec3 SUNLIGHT = vec3(5.60, 3.72, 2.10), SKYLIGHT = vec3(.70, .92, 1.37), GLOW = vec3(.86, .42, .20);   // GLOW: red walls light each other
const vec3 HAZE = vec3(.50, .575, .67), HAZE_SUN = vec3(1.05, .74, .47), BEAMS = vec3(1., .66, .38);
const vec3 DEEP = vec3(.060, .098, .066), SHALLOW = vec3(.30, .21, .125), FOAM = vec3(.80, .77, .70);
const float ARCH = 372.;

// How far the rock stands back at this height: cliff, ledge, cliff, ledge.
float wall(float y) {
  float s = max(y, 0.) / 17., i = floor(s), f = s - i, c = .50 + .27 * h1(i + 3.);
  return i * 9.6 + (f < c ? f / c * 1.1 : 1.1 + (f - c) / (1. - c) * 8.5) + 13. * smoothstep(0., 9., y);
}

// The layers of rock are not quite level.
float layers(vec3 p) { return p.y + (n2(p.xz * .012 + 40.) - .5) * 11.; }

float plateau(vec2 q) { return 146. + 13. * n2(q * .0065) + 2.4 * n2(q * .06); }

// Low round bushes: how high they stand here.
float bush(vec2 q) {
  float high = 0.;
  for (int k = 0; k < 2; k++) {
    float s = k == 0 ? 3.1 : 1.35;
    vec2 g = q / s + float(k) * 7., i = floor(g), r = h2(i), c = g - i - .5 - (h2(i + 9.) - .5) * .45;
    float z = .15 + .30 * r.x, m = 1. - dot(c, c) / (z * z);
    if (m > 0. && r.y > (k == 0 ? .52 : .60)) high = max(high, m * (1.5 - .5 * m) * z * s * .62);
  }
  return high * smoothstep(.36, .60, n2(q * .031 + 60.));
}

// Gravel and loose stones, only for the light on the ground.
float stones(vec2 q) {
  float gravel = .10 * n2(q * 3.3) + .035 * n2(q * 11.);
  vec2 g = (q + .22 * vec2(n2(q * 4.), n2(q * 4. + 30.))) / .42, i = floor(g), r = h2(i + 31.), c = g - i - .5 - (h2(i + 5.) - .5) * .5;
  float z = .10 + .28 * r.x * r.x;
  return gravel + (r.y > .40 ? .20 * smoothstep(z, z * .35, length(c)) * z : 0.);
}

// How far is the nearest solid thing? Never say more than the truth, or the ray flies through it. `fine` adds what only the light needs.
float map(vec3 p, bool fine) {
  float e = abs(p.x - middle(p.z)) / sqrt(1. + slope(p.z) * slope(p.z)), up = smoothstep(2., 46., p.y);
  float rough = (n2(p.xz * .0105 + 7.) - .5) * 46. * up + (n2(p.xz * .029) - .5) * (9. + 15. * up);
  rough += (n3(p * vec3(.105, .045, .105)) - .5) * 7.5 + (n3(p * vec3(.43, .20, .43)) - .5) * 2.4;
  if (fine) rough += (n3(p * vec3(1.5, .9, 1.5)) - .5) * .75 + (n3(p * vec3(4.6, 3.1, 4.6)) - .5) * .22;
  float walls = (10. + wall(layers(p)) - e - rough) * .36;

  float rim = plateau(p.xz), above = p.y - rim, flat_ = (above - (fine ? .5 * n2(p.xz * .7) + stones(p.xz) : 0.)) * .62;
  if (above > -1. && above < 3.) {
    float b = bush(p.xz);
    if (b > .02) flat_ = min(flat_, (above - b - (.20 * n3(p * 4.) + .06 * n3(p * 11.) - .11) * min(b * 3., 1.) - (fine ? .09 * n3(p * 13.) + .07 * n3(p * 31.) : 0.)) * .36);
  }

  // table mountains, far from the river
  float away = smoothstep(150., 330., e);
  if (away > 0.) {
    float m = n2(p.xz * .0024 + 3.) * away + (n2(p.xz * .021) - .5) * .05;
    flat_ = min(flat_, max((.63 - m) * 104. + wall(above) * .26 - rough * .16, (above - 104. - 10. * n2(p.xz * .02)) * .5));
  }
  float d = max(walls, flat_);

  // the arch, across the river
  vec2 q = p.xz - vec2(middle(ARCH), ARCH), way = normalize(vec2(slope(ARCH), 1.));
  float along = dot(q, way);
  if (abs(along) < 60.) {
    float ring = length(vec2(dot(q, vec2(way.y, -way.x)), (p.y - 8.) * .86)) - 33., thick = 7.2 + 3.6 * smoothstep(10., 40., p.y) + rough * .22;
    float a = (length(vec2(ring, along * .82)) - thick) * .62, h = clamp(.5 + .5 * (d - a) / 9., 0., 1.);
    d = mix(d, a, h) - 9. * h * (1. - h) * .8;
  }

  float bed = -1.6 + 4.2 * smoothstep(7.5, 17., e + (n2(p.xz * .05) - .5) * 9.) + (fine ? (n3(p * .9) - .5) * .5 : 0.);
  return min(d, (p.y - bed) * .7);
}

// How much of the sky a point sees: little at the bottom, everything (1) above the rim.
float daylight(vec3 p) { return mix(.40, 1., smoothstep(-6., 150., p.y)); }

vec3 sky(vec3 rd) {
  float y = max(rd.y, 0.), s = max(dot(rd, SUN), 0.);
  vec3 c = mix(vec3(.62, .66, .70), vec3(.10, .23, .50), pow(y, .52));
  c = mix(c, vec3(1.0, .74, .47), pow(s, 5.) * .62 * exp(-y * 1.2));
  c += vec3(1., .66, .34) * (pow(s, 60.) * .55 + pow(s, 1500.) * 24.);
  if (rd.y > .03) {                                // clouds
    vec2 q = rd.xz / (rd.y + .10) * .85;
    float f = smoothstep(.50, .86, fbm(q * vec2(.9, 1.6) + 3.) + .30 * fbm(q * 5. + 9.) - .15) * smoothstep(.03, .20, rd.y);
    c = mix(c, vec3(1.15, .93, .78) * (.72 + 1.5 * pow(s, 4.)), f * .62);
  }
  return c * 1.05;
}

// The colour of the ground at p. n is where it looks, t how far away it is.
vec3 ground(vec3 p, vec3 n, float t) {
  float y = layers(p) + 1.1 * n2(p.xz * .23), above = p.y - plateau(p.xz);
  vec3 c = mix(vec3(.40, .145, .068), vec3(.68, .325, .158), n2(vec2(y * .15, 3.5)));
  c = mix(c, vec3(.78, .56, .38), smoothstep(.60, .84, n2(vec2(y * .52, 9.5)) + .34 * (n2(p.xz * .045 + y * .05) - .5)) * .54);
  c *= .74 + .30 * n2(vec2(y * 1.9, 17.5)) + .32 * n2(vec2(y * 4.3, (p.x + p.z) * .11));
  c *= (.72 + .56 * n3(p * .33)) * (.80 + .40 * n3(p * vec3(2.1, 1.2, 2.1)));

  // dark stains where rain runs down
  float steep = smoothstep(.62, .25, n.y), rain = n2(vec2((p.x + p.z) * .42, p.y * .030)) * .6 + n2(vec2((p.x - p.z) * 1.35 + 9., p.y * .055)) * .4;
  c = mix(c, vec3(.088, .060, .056), smoothstep(.50, .74, rain) * steep * .74);

  // sand on everything flat, gravel when you are close
  float top = smoothstep(2., .5, abs(above)), level = max(smoothstep(.52, .84, n.y), top * .8), near = smoothstep(60., 6., t);
  vec3 sand = mix(vec3(.62, .385, .235), vec3(.47, .245, .13), n2(p.xz * .21)) * (.78 + .44 * n2(p.xz * 2.7));
  sand *= 1. + near * (.55 * (n2(p.xz * 9.) - .5) + .5 * (n2(p.xz * 34.) - .5));
  c = mix(c, sand, level * .88);

  // bushes, and only a green tint when they are too far away to see
  float dense = smoothstep(.36, .60, n2(p.xz * .031 + 60.)), green = mix(smoothstep(.03, .16, bush(p.xz)), .24 * dense, smoothstep(160., 420., t));
  vec3 leaf = mix(vec3(.135, .150, .062), vec3(.205, .200, .115), near) * (.62 + .76 * n3(p * 5.)) * (1. + near * 1.3 * (n3(p * 31.) - .5));
  return mix(c, leaf, green * level * .92 * smoothstep(1.4, 3., p.y));
}
