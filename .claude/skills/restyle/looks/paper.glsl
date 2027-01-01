// paper - every colour is a sheet of paper, torn and glued
// number: 3
// by: socials
// poses: 15
// redraw: 8
// relief: .55

vec3 look(vec2 p) {
  vec2 q = p + shake(p, 5.) + (vec2(noise(p / (7. * U)), noise(p / (7. * U) + 30.)) - .5) * 5. * U;
  int k = region(q);
  float near_ = 0., shade = 0.;
  for (int i = 0; i < 16; i++) {
    float a = float(i) * .3927;
    int o = region(q + vec2(cos(a), sin(a)) * (4.5 + 5. * noise(p / (11. * U) + 5.)) * U);
    if (o < k) near_ += smoothstep(.10, .34, distance(PAL[o], PAL[k]));
  }
  for (int j = 1; j <= 9; j++) {
    int o = region(q + vec2(-.66, -.75) * float(j) * 3.0 * U);
    if (o > k) shade = max(shade, (1. - float(j - 1) / 9.) * smoothstep(.06, .32, distance(PAL[o], PAL[k])));
  }
  vec3 c = sat(PAL[k], 1.18);
  float fib = streak(p, rot(float(k) * 1.7) * vec2(1., 0.), 1.7 * U, float(k)), big = fbm(p / (60. * U) + float(k) * 9.);
  c = c * (.90 + .13 * fib + .12 * (big - .5)) + .02;
  float torn = smoothstep(1.5, 4.5, near_);
  c = mix(c, vec3(.95, .93, .885) * (.86 + .18 * fib), torn);
  H = .55 * fib + .9 * (1. - torn) + .3 * big;
  return c * (1. - .58 * shade * shade);
}
