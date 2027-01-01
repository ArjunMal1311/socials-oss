// pencil - graphite on paper, the strokes follow the shapes
// number: 2
// by: socials
// redraw: 8

vec3 look(vec2 p) {
  vec2 q = p + shake(p, 3.);
  vec4 f = flow(q);
  float page = smoothstep(0., 190. * U, min(min(p.x, R.x - p.x), min(p.y, R.y - p.y)) + 150. * U * (streak(p, vec2(.77, -.64), 7. * U, F) - .5));
  float t = 1. - pow(lum(mix(soft(q), src(q, 2.), .45)), .72);
  t = clamp(t * 1.22 - .10, 0., 1.) * page;
  vec2 d = normalize(mix(vec2(.77, -.64), f.xy * sign(dot(f.xy, vec2(.77, -.64)) + 1e-4), smoothstep(.25, .7, f.z) * smoothstep(.03, .2, f.w)));
  float a = streak(q, d, 2.3 * U, F), b = streak(q, rot(1.05) * d, 2.5 * U, F + 5.), c = streak(q, rot(-.8) * d, 2.2 * U, F + 9.), tooth = noise(p / (1.5 * U)) * .6 + noise(p / (3.4 * U) + 9.) * .4;
  float ink = .50 * smoothstep(a - .16, a + .16, t * 1.05) + .34 * smoothstep(b - .14, b + .14, t * 1.5 - .55) + .30 * smoothstep(c - .1, c + .1, t * 2.0 - 1.15);
  ink = max(ink, line(q + shake(p, 1.5)).x * .92 * page);
  ink = max(ink, line(q - shake(p.yx, 4.)).x * .4 * page);
  ink *= .55 + .75 * tooth;
  return mix(vec3(.955, .945, .915) - .035 * tooth - .03 * fbm(p / (240. * U)), vec3(.135, .135, .150), clamp(ink, 0., 1.));
}
