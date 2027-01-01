// oil - thick strokes of paint, laid along the shapes, small ones only where there is detail
// number: 7
// by: socials
// redraw: 8
// relief: .7

void dab(inout vec3 col, vec2 p, float s, float seed, float keep, float lng) {
  vec2 cell = vec2(s * .78), base = floor(p / cell);
  float top = -1.;
  vec3 c1 = col;
  float h1_ = H;
  for (int j = -2; j <= 2; j++) for (int i = -2; i <= 2; i++) {
    vec2 id = base + vec2(i, j);
    vec2 r = h2(id + seed * 31.7 + F * 7.3), c = (id + r) * cell;
    float z = h1(id + seed * 11.3 + F * 3.1);
    if (z < top) continue;
    vec4 f = flow(c);
    if (keep > 0. && f.w < keep * (.6 + .8 * r.x)) continue;
    float a = 6.283 * fbm(c / (330. * U) + 3.) * 1.5;
    vec2 sw = vec2(cos(a), sin(a)), d = normalize(mix(sw, f.xy * sign(dot(f.xy, sw) + 1e-4), smoothstep(.10, .45, f.z) * smoothstep(.02, .12, f.w)));
    vec2 o_ = p - c, q = vec2(dot(o_, d), dot(o_, vec2(-d.y, d.x))) / vec2(s * lng, s * .36);
    q.y += .22 * q.x * q.x * (r.y - .5) * 2.;
    float br = noise(vec2(q.y * 8. + z * 90., q.x * 1.3 + z * 20.)), e = 1. - max(abs(q.x) + .38 * (br - .5) - .06, abs(q.y));
    if (e < 0.) continue;
    if (br < .20 && abs(q.x) > .35) continue;
    top = z;
    vec3 k = src(c, s * .32);
    k = sat(k, 1.42);
    k *= .86 + .30 * r.y;
    k += (vec3(r.x, r.y, z) - .5) * .075;
    c1 = k * (.90 + .22 * br);
    h1_ = (.35 + .55 * br + .5 * smoothstep(0., .35, e)) * (1.1 - .2 * seed) + .3 * seed;
  }
  col = c1;
  H = h1_;
}

vec3 look(vec2 p) {
  vec3 c = sat(soft(p), 1.3) * .8;
  H = .2;
  dab(c, p, 60. * U, 1., 0., 1.35);
  dab(c, p, 38. * U, 2., .05, 1.45);
  dab(c, p, 23. * U, 3., .13, 1.6);
  dab(c, p, 13. * U, 4., .30, 1.75);
  return pow(c, vec3(.95));
}
