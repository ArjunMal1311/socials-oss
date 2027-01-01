#version 300 es
// Everything a look can use. A look is one file in looks/ with one function:
//
//     vec3 look(vec2 p) { return src(p); }
//
// It gets a place in the picture and returns the colour there (red, green, blue, each 0 to 1).
// p is counted in pixels from the top left. Multiply every size by U, so the look is the same at any resolution:
// U is 1 when the short side of the picture is 1080 pixels.
precision highp float;
precision highp int;
out vec4 o;

uniform vec2 R;          // the size of the picture in pixels
uniform float U;         // the unit for sizes: 10. * U is ten pixels on a 1080 wide picture
uniform float T;         // seconds since the clip began
uniform float F;         // which drawing this is. It moves on `redraw` times a second: use it as a seed for strokes
uniform vec3 PAL[16];    // the clip's own colours, the one that covers most first
uniform int NP;          // how many of them there are
uniform vec2 uPx;
float H = 0.;            // write a height here (0 to 1) and the light picks it up, if the look has a `relief` line

uniform sampler2D uSrc, uSoft, uFlow, uLine, uReg, uGlyph;

// ---- the clip
vec2 uv(vec2 p) { return vec2(p.x / R.x, 1. - p.y / R.y); }

// the clip as it is
vec3 src(vec2 p) { return textureLod(uSrc, uv(p), 0.).rgb; }

// the clip, blurred over about `blur` pixels: the colour of a whole tile
vec3 src(vec2 p, float blur) { return textureLod(uSrc, uv(p), log2(max(blur, 1.))).rgb; }

// the clip as if it was painted: flat areas, clean edges
vec3 soft(vec2 p) { return texture(uSoft, uv(p)).rgb; }

// xy: the direction shapes run in here. z: how clear that direction is. w: how strong the edge is (0 to 1)
vec4 flow(vec2 p) { return texture(uFlow, uv(p)); }

// drawn lines, 0 to 1. x: fine ones, y: bold ones
vec2 line(vec2 p) { return texture(uLine, uv(p)).rg; }

// which of the clip's own colours is here, as a number in PAL
int region(vec2 p) {
  return int(texelFetch(uReg, ivec2(clamp(uv(p) * R, vec2(0.), R - 1.)), 0).r * 255. + .5);
}

// ---- chance: always the same answer for the same place, so nothing flickers unless you add F
float h1(vec2 p) {
  vec3 q = fract(vec3(p.xyx) * .1031);
  q += dot(q, q.yzx + 33.33);
  return fract((q.x + q.y) * q.z);
}

vec2 h2(vec2 p) {
  vec3 q = fract(vec3(p.xyx) * vec3(.1031, .1030, .0973));
  q += dot(q, q.yzx + 33.33);
  return fract((q.xx + q.yz) * q.zy);
}

// soft bumps, one per unit: noise(p / (20. * U)) has bumps of 20 pixels
float noise(vec2 p) {
  vec2 i = floor(p), f = p - i;
  f = f * f * (3. - 2. * f);
  return mix(mix(h1(i), h1(i + vec2(1, 0)), f.x), mix(h1(i + vec2(0, 1)), h1(i + 1.), f.x), f.y);
}

// bumps with smaller bumps on them: clouds, stains, old paper
float fbm(vec2 p) { return (noise(p) + .5 * noise(p * 2.03 + 7.1) + .25 * noise(p * 4.1 + 3.7)) / 1.75; }

// ---- helpers
mat2 rot(float a) { return mat2(cos(a), sin(a), -sin(a), cos(a)); }

// how light a colour is
float lum(vec3 c) { return dot(c, vec3(.299, .587, .114)); }

// more colour (k above 1) or less
vec3 sat(vec3 c, float k) { return max(mix(vec3(lum(c)), c, k), 0.); }

// the nearest of the clip's own colours
vec3 near(vec3 c) {
  float best = 9.;
  vec3 r = c;
  for (int i = 0; i < NP; i++) {
    vec3 d = (PAL[i] - c) * vec3(.9, 1.3, .7);
    if (dot(d, d) < best) {
      best = dot(d, d);
      r = PAL[i];
    }
  }
  return r;
}

// strokes along the direction d, w pixels wide, 0 to 1. Another seed gives other strokes
float streak(vec2 p, vec2 d, float w, float seed) {
  float a = 0.;
  for (int k = -5; k <= 5; k++) a += noise((p + d * float(k) * w * 1.7) / w + seed * 17.3);
  return clamp((a / 11. - .5) * 2.6 + .5, 0., 1.);
}

// a hand is never quite still: add this to p and the drawing moves up to px pixels with every new drawing
vec2 shake(vec2 p, float px) {
  vec2 q = p / (90. * U) + F * 3.1;
  return (vec2(fbm(q), fbm(q + 40.)) - .5) * 2. * px * U;
}

// letters and signs, for looks made of text. i picks one of the 64, q runs from 0 to 1 inside it. The sheet, from 0:
//  .:-=+*#%@/\|_(){}<>[];01constlefuihrwaypmdg$&!?~^"'`,xvzkbjq234     (0 is the empty one, 23 is "0")
vec4 glyph(int i, vec2 q) {
  return texture(uGlyph, vec2((float(i) + clamp(q.x, .02, .98)) / 64., 1. - clamp(q.y, .01, .99)));
}
