// terminal - letters on a black screen, green for the cold parts and amber for the warm ones
// number: 9
// by: socials
// redraw: 15
// glow: .50

vec3 look(vec2 p) {
  vec2 s = vec2(9.6, 16.) * U, c = floor(p / s), f = p / s - c, m = (c + .5) * s;
  vec3 a = src(m, 8. * U);
  float warm = smoothstep(-.02, .16, a.r - a.b), l = max(a.r, max(a.g, a.b));
  l = mix(l * .50, lum(a) * 1.35, warm);
  l = clamp(l, 0., 1.);
  vec4 w = flow(m);
  float e = 0.;
  for (int i = 0; i < 6; i++) e += line(m + (vec2(i % 2, i / 2) - vec2(.5, 1.)) * s * vec2(.5, .33)).y / 6.;
  float r = h1(c + floor(F / 5. + h1(c) * 9.));
  int g;
  if (l < .10) g = 0;
  else if (l < .20) g = r < .5 ? 1 : 2;
  else if (l < .34) g = 2 + int(r * 4.);
  else if (l < .58) g = 23 + int(r * 18.);
  else if (l < .8) g = 41 + int(r * 6.);
  else g = r < .5 ? 7 : 9;
  if (e > .42) {
    l *= .10;
    g = 1;
  }
  float k = glyph(g, f).r;
  vec3 gr = mix(vec3(.00, .30, .12), vec3(.35, 1., .55), l * 1.3), am = mix(vec3(.62, .22, .02), vec3(1., .80, .36), l), cl = mix(gr, am, warm);
  if (a.g > a.r * 1.06 && a.g > a.b * 1.5 && a.g > .35) cl = vec3(.6, 1., .2) * 1.3;
  cl = cl * k * (.35 + 1.0 * l) + cl * .085 * l;
  return cl * 1.35 * (.88 + .12 * sin(p.y / U * 2.1));
}
