// bricks - a wall of plastic toy bricks with studs, in real brick colours
// number: 5
// by: socials
// poses: 15
// redraw: 12

vec3 K(int i) {
  const vec3 k[27] = vec3[27](vec3(.96, .96, .94), vec3(.66, .68, .69), vec3(.38, .40, .41), vec3(.06, .07, .08), vec3(.77, .07, .10), vec3(.45, .04, .06), vec3(.95, .46, .06), vec3(.70, .27, .03), vec3(.98, .68, .16), vec3(.99, .88, .45), vec3(.88, .79, .60), vec3(.55, .46, .33), vec3(.37, .18, .08), vec3(.17, .10, .07), vec3(.00, .52, .24), vec3(.02, .27, .15), vec3(.62, .80, .20), vec3(.00, .33, .72), vec3(.04, .16, .34), vec3(.36, .66, .86), vec3(.03, .47, .50), vec3(.38, .72, .65), vec3(.94, .55, .60), vec3(.42, .22, .52), vec3(.96, .70, .50), vec3(.04, .27, .32), vec3(.03, .18, .22));
  return k[i];
}

int pick(vec2 c, float s) {
  vec2 m = (c + .5) * s;
  vec3 a = sat(src(m, 7. * U), 1.18);
  a = mix(vec3(.5), a, 1.08);
  float ln = 0.;
  for (int i = 0; i < 9; i++) ln += line(m + (vec2(i % 3, i / 3) - 1.) * s * .32).y / 9.;
  a *= 1. - .62 * smoothstep(.30, .62, ln);
  float b = 9.;
  int r = 0;
  for (int i = 0; i < 27; i++) {
    vec3 d = (K(i) - a) * vec3(.95, 1.25, .75);
    float e = dot(d, d);
    if (e < b) {
      b = e;
      r = i;
    }
  }
  return r;
}

vec3 look(vec2 p) {
  float s = 18. * U;
  vec2 c = floor(p / s), f = p / s - c - .5;
  int k = pick(c, s);
  vec3 a = K(k);
  a *= .96 + .08 * h1(c + 3.);
  float w = mod(c.y, 2.) < 1. ? 0. : 1.;
  bool L = mod(c.x + w, 2.) < 1.;
  float seam = 1.;
  vec2 e = .5 - abs(f);
  bool join = pick(c + vec2(L ? 1. : -1., 0.), s) == k && h1(floor((c + vec2(w, 0.)) / vec2(2., 1.))) > .2;
  if (!(join && (L ? f.x > 0. : f.x < 0.))) seam = min(seam, smoothstep(.0, .085, e.x));
  seam = min(seam, smoothstep(.0, .085, e.y));
  float r = length(f), h = smoothstep(.345, .30, r);
  vec2 n = f / max(r, .001);
  float rim = smoothstep(.075, .0, abs(r - .315)), l = dot(n, vec2(-.62, -.78));
  a *= mix(.45, 1., seam);
  a *= 1. - .48 * smoothstep(.52, .30, length(f - vec2(.10, .13))) * (1. - h);  // the stud's shadow on its plate
  a = mix(a, a * 1.08 + .03, h);
  a += rim * (l > 0. ? .36 * l : .24 * l);
  a += .16 * smoothstep(.15, .0, length(f - vec2(-.10, -.13))) * h;
  return a * (1.05 - .08 * p.y / R.y);
}
