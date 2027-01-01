// neon - glass tubes on a brick wall at night
// number: 8
// by: socials
// redraw: 12
// glow: 1.05
// grain: .03

float rim(vec2 p, float r) {
  int k = region(p);
  float n = 0.;
  for (int i = 0; i < 8; i++) {
    float a = float(i) * .7854;
    if (region(p + vec2(cos(a), sin(a)) * r) != k) n += 1.;
  }
  return n / 8.;
}

vec3 look(vec2 p) {
  vec2 b = p / vec2(112., 46.) / U;
  b.x += .5 * mod(floor(b.y), 2.);
  vec2 bf = abs(fract(b) - .5);
  float mortar = max(smoothstep(.47, .49, bf.x), smoothstep(.44, .47, bf.y));
  vec3 wall_ = vec3(.040, .030, .055) * (.55 + .8 * fbm(p / (9. * U)) + .5 * h1(floor(b))) * (1. - .55 * mortar);
  float a_ = 0.;
  for (int i = 0; i < 13; i++) {
    vec2 o_ = i == 0 ? vec2(0.) : vec2(cos(float(i) * 1.0472), sin(float(i) * 1.0472)) * (i < 7 ? 3. : 6.) * U;
    a_ += line(p + o_).y * (i == 0 ? 1.4 : i < 7 ? 1. : .55);
  }
  float tube = smoothstep(2.3, 7.0, a_);
  float big = 0.;
  for (int i = 0; i < 5; i++) {
    vec2 o_ = i == 0 ? vec2(0.) : vec2(i < 3 ? 1. : -1., i % 2 == 0 ? 1. : -1.) * 2.6 * U;
    big += rim(p + o_, 6.5 * U) / 5.;
  }
  tube = max(tube, smoothstep(.20, .52, big) * .80);
  vec3 a = src(p, 26. * U);
  float mx = max(a.r, max(a.g, a.b)), mn = min(a.r, min(a.g, a.b));
  vec3 hue = clamp((a - mn) / max(mx - mn, .03), 0., 1.);
  hue = mix(vec3(1., .30, .75), hue, smoothstep(.03, .12, mx - mn));
  hue = pow(hue, vec3(1.25));
  hue = max(hue, vec3(.05, .05, .12));
  float fl = .90 + .10 * h1(vec2(F, 3.));
  vec3 c = wall_ + hue * tube * 1.7 * fl;
  return mix(c, mix(hue, vec3(1.), .72) * 1.25, smoothstep(.80, 1., tube) * .60);
}
