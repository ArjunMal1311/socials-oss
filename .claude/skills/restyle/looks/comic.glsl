// comic - ink lines, flat colour and printed dots, slightly out of register
// number: 6
// by: socials
// redraw: 12

vec3 look(vec2 p) {
  vec2 q = p + shake(p, 2.), g = q + vec2(4., -3.) * U;
  vec3 a = soft(g);
  float l = lum(a);
  vec3 hue = a / max(max(a.r, max(a.g, a.b)), .04);
  hue = clamp(sat(hue, 1.55), 0., 1.);
  hue = floor(hue * 5. + .5) / 5.;
  vec3 lite = mix(hue, vec3(1., .965, .86), .12), mid = hue * vec3(.80, .74, .80), c = l > .46 ? lite : mid;
  float s = 12.5 * U;
  vec2 d = rot(.38) * g / s;
  float r = length(fract(d) - .5);
  float want = l > .46 ? smoothstep(.80, .46, l) : smoothstep(.46, .14, l);
  vec3 dot_ = l > .46 ? mid : hue * vec3(.34, .26, .46);
  c = mix(c, dot_, smoothstep(.06, -.06, r - .66 * want));
  c = mix(vec3(.99, .955, .85), c, .95);
  float ink = max(line(q).y, line(q).x * .8);
  float dark = smoothstep(.135, .105, lum(soft(q)));
  vec2 e = rot(.38) * q / (9. * U);
  dark *= smoothstep(.0, .2, .5 - abs(fract(e.y) - .5) - (lum(soft(q)) - .055) * 4.6);
  c = mix(c, vec3(.075, .05, .10), clamp(max(ink * 1.15, dark), 0., 1.));
  return c * (.965 + .05 * noise(p / (2. * U)));
}
