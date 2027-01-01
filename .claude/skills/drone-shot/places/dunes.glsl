// dunes - nothing but sand at sunrise. The shortest place: start here when you make your own
// by: socials
// middle: 46 .0075 0, 15 .021 2
// sun: -.80 .25 .54
// top: 95

const vec3 SUNLIGHT = vec3(5.6, 3.5, 1.9), SKYLIGHT = vec3(.60, .82, 1.35), GLOW = vec3(.80, .46, .24);
const vec3 HAZE = vec3(.56, .56, .62), HAZE_SUN = vec3(1.20, .78, .46), BEAMS = vec3(1., .66, .38);

// One row of dunes behind the other: a long slope against the wind, a sharp crest, a short steep slope behind it.
float rows(vec2 q, float size) {
  float f = fract(q.x / size + 1.5 * n2(q / size * vec2(.35, .55)));
  float up = f / .7, down = (1. - f) / .3;
  return (f < .7 ? up * up * (2.2 - 1.2 * up) : down * down * (2.4 - 1.4 * down)) * (.25 + .75 * n2(q / size * vec2(.5, .8) + 9.));
}

float height(vec2 q) { return 46. * rows(q, 150.) + 9. * rows(q * mat2(.8, -.6, .6, .8), 52.) + 12. * n2(q * .006); }

float map(vec3 p, bool fine) {
  float h = height(p.xz);
  if (fine) h += .030 * sin(p.x * 11. + p.z * 3. + 7. * n2(p.xz * .5)) + .02 * n2(p.xz * 9.);      // what the wind draws
  return (p.y - h) * .52;
}

float daylight(vec3 p) { return 1.; }

vec3 sky(vec3 rd) {
  float y = max(rd.y, 0.), s = max(dot(rd, SUN), 0.);
  vec3 c = mix(vec3(.80, .66, .58), vec3(.13, .25, .50), pow(y, .45));
  c = mix(c, vec3(1.3, .74, .38), pow(s, 6.) * .8 * exp(-y * 1.5));
  return c + vec3(1., .66, .34) * (pow(s, 60.) * .6 + pow(s, 1500.) * 24.);
}

vec3 ground(vec3 p, vec3 n, float t) {
  vec3 c = mix(vec3(.66, .37, .19), vec3(.80, .50, .29), n2(p.xz * .03 + p.y * .05));
  return c * (.92 + .16 * n2(p.xz * 1.7)) * (1. + .5 * smoothstep(30., 3., t) * (n2(p.xz * 60.) - .5));
}
