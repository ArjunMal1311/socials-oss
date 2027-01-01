// toast - burnt into a slice of bread, a new slice for every drawing
// by: socials
// poses: 10
// redraw: 10
// relief: .55

// how far inside the slice we are, in pixels: a tall box
// with the two bumps of a loaf on top
float slice(vec2 p) {
  vec2 c = R * vec2(.5, .53), h = R * vec2(.46, .39);
  vec2 q = abs(p - c) - h + 70. * U;
  float r = R.x * .255, top = c.y - h.y + r * .55;
  float box = 70. * U - length(max(q, 0.)) - min(max(q.x, q.y), 0.);
  vec2 a = vec2(c.x - h.x + r * .93, top);
  vec2 b = vec2(c.x + h.x - r * .93, top);
  return max(box, r - min(length(p - a), length(p - b)));
}

vec3 look(vec2 p) {
  float seed = F * 7.7;
  float bent = (fbm(p / (60. * U) + seed) - .5) * 26. * U;
  float in_ = slice(p + bent);
  if (in_ < 0.) return vec3(.30, .19, .12);

  // the crumb: bubbles of air in four sizes, none of them round
  vec2 q = p + 16. * U * vec2(noise(p / (19. * U) + seed),
                              noise(p / (19. * U) - seed));
  float holes = 0., s = 58. * U;
  for (int i = 0; i < 4; i++, s *= .52) {
    vec2 cell = floor(q / s) + seed + float(i) * 9.;
    vec2 r = h2(cell), f = fract(q / s) - .5 - (r - .5) * .5;
    float d = length(f * vec2(1., .55 + .9 * r.x));
    float air = smoothstep(1., .3, d / (.10 + .22 * r.y));
    holes = max(holes, air * step(.44, h1(cell + 3.)));
  }
  float crumb = .6 * noise(p / (5. * U) + seed)
              + .4 * noise(p / (12. * U) + seed);

  // the burn: dark places toast longer, lines most of all,
  // and the inside of a bubble stays pale
  vec3 seen = mix(soft(p), src(p, 3.), .3);
  float dark = 1. - pow(lum(seen), .75);
  float burn = smoothstep(.12, .95, dark) * .95 + line(p).y * .62;
  burn += .14 * (crumb - .5);
  burn += .20 * (fbm(p / (120. * U) + seed) - .5);
  burn = clamp((burn + .10) * (1. - .50 * holes), 0., 1.);
  vec3 c = vec3(.98, .89, .70);
  c = mix(c, vec3(.88, .61, .28), smoothstep(.05, .38, burn));
  c = mix(c, vec3(.50, .25, .09), smoothstep(.34, .66, burn));
  c = mix(c, vec3(.12, .065, .04), smoothstep(.62, .98, burn));
  c *= 1. - .20 * holes;

  float crust = smoothstep(36. * U, 12. * U, in_);
  c = mix(c, vec3(.52, .28, .11) * (.75 + .5 * crumb), crust);
  H = .22 * crumb - .75 * holes;
  H += .6 * crust * smoothstep(0., 16. * U, in_);
  return c;
}
