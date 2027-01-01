// pixels - an old game, 108 dots wide, with the clip's own few colours
// number: 4
// by: socials
// redraw: 12

vec3 look(vec2 p) {
  float s = 10. * U;
  vec2 c = floor(p / s), m = (c + .5) * s;
  vec3 a = pow(sat(src(m, 9. * U), 1.35), vec3(.92));
  ivec2 b = ivec2(c) & 3;
  int bx = b.x ^ b.y;
  float th = float(((bx & 1) << 3) | ((b.y & 1) << 2) | ((bx & 2)) | ((b.y & 2) >> 1)) / 16. - .47;
  vec3 r = near(a + th * .105);
  r = sat(r, 1.30);
  float ln = 0.;
  for (int i = 0; i < 9; i++) ln += line(m + (vec2(i % 3, i / 3) - 1.) * s * .33).y;
  if (ln / 9. > .44) r *= vec3(.34, .28, .40);
  return r;
}
