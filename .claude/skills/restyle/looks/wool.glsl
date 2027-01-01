// wool - knitted, stitch by stitch
// number: 10
// by: socials
// poses: 15
// redraw: 10
// relief: .35

vec3 look(vec2 p) {
  p += shake(p, 3.);
  vec2 s = vec2(21., 16.5) * U;
  float best = -9.;
  vec3 col = vec3(.03);
  for (int j = 0; j <= 2; j++) for (int side = 0; side < 2; side++) {
    float sx = side == 0 ? -1. : 1.;
    vec2 c = vec2(floor(p.x / s.x), floor(p.y / s.y) - 1. + float(j));
    vec2 o_ = (p - (c + vec2(.5, .5)) * s) / s;
    vec2 q = o_ - vec2(sx * .245, -.10);
    float a = sx * .46;
    q.y *= s.y / s.x;
    q = rot(a) * q;
    vec2 e = q / vec2(.250, .66);
    float d = dot(e, e);
    if (d > 1.) continue;
    float z = float(2 - j) * .55 + (1. - d) * .8;
    if (z < best) continue;
    best = z;
    vec3 k = sat(near(sat(src((c + .5) * s, 8. * U), 1.25)), 1.22);
    k *= .93 + .14 * h1(c);
    float ply = .5 + .5 * sin((q.y * 1.0 + q.x * sx * -1.1) * 31.), fz = noise(p / (1.6 * U)) - .5;
    k *= (.50 + .62 * sqrt(1. - d)) * (.80 + .24 * ply) + .16 * fz;
    col = k * 1.12 + .012;
    H = sqrt(1. - d) * .8 + .12 * ply;
  }
  return col;
}
