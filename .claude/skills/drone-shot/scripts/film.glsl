// the camera: light into film
uniform sampler2D uA; uniform vec2 uRes; uniform float uFrame, uExp, uLens, uK; uniform vec3 uSunS;
float h(vec2 p) { return fract(sin(dot(p, vec2(12.9898, 78.233)) + uFrame * 3.17) * 43758.5453); }
vec3 at(vec2 u) { return texture(uA, clamp(u, .0005, .9995)).rgb * uK; }
vec3 blur(vec2 u, float l) { vec2 d = exp2(l) / uRes; return (textureLod(uA, u + d * vec2(.5, .5), l) + textureLod(uA, u + d * vec2(-.5, .5), l) + textureLod(uA, u + d * vec2(.5, -.5), l) + textureLod(uA, u + d * vec2(-.5, -.5), l)).rgb * .25 * uK; }
vec3 tone(vec3 x) { x *= .72; return clamp((x * (2.51 * x + .03)) / (x * (2.43 * x + .59) + .14), 0., 1.); }
void main() {
  vec2 u = gl_FragCoord.xy / uRes, q = u - .5; float r2 = dot(q * vec2(uRes.x / uRes.y, 1.), q * vec2(uRes.x / uRes.y, 1.)); float ca = .0042 * uLens * r2;
  vec3 c = vec3(at(u + q * ca).r, at(u).g, at(u - q * ca).b); vec3 b = (blur(u, 3.) + blur(u, 4.5) + blur(u, 6.) + blur(u, 7.2)) * .25; c = mix(c, b, .075 + .05 * uLens);
  if (uLens > 0. && uSunS.z > 0.) { float v = smoothstep(2.5, 9., dot(blur(uSunS.xy, 3.5), vec3(.33))) * step(0., uSunS.x) * step(uSunS.x, 1.) * step(0., uSunS.y) * step(uSunS.y, 1.); vec2 asp = vec2(uRes.x / uRes.y, 1.), d = (u - uSunS.xy) * asp; c += v * uLens * vec3(1., .62, .34) * .34 * exp(-length(d) * 3.4); for (int i = 0; i < 4; i++) { float k = i == 0 ? -.55 : i == 1 ? -.9 : i == 2 ? .42 : -1.35, s = i == 0 ? .035 : i == 1 ? .085 : i == 2 ? .022 : .13; vec2 g = (q - (uSunS.xy - .5) * k) * asp; float e = smoothstep(s, s * .82, length(g)) * (.35 + .65 * smoothstep(s * .3, s, length(g))); c += v * uLens * e * (i == 1 ? vec3(.16, .28, .20) : i == 3 ? vec3(.10, .12, .22) : vec3(.34, .22, .12)) * .32; } }
  c = tone(c * uExp); c = mix(vec3(dot(c, vec3(.299, .587, .114))), c, 1.10); c = mix(c, c * c * (3. - 2. * c), .34); c *= 1. - .62 * r2 * (.6 + .6 * uLens); c = pow(c, vec3(.96, 1., 1.05));
  c += (h(gl_FragCoord.xy) + h(gl_FragCoord.xy + 91.) - 1.) * (.022 + .020 * uLens) * (1. - .5 * c); o = vec4(c, 1.);
}
