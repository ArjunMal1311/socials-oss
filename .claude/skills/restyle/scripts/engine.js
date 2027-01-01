// Draws a picture in a look, on the graphics card.
// For every frame it works out, once: the drawn lines, the direction shapes run in, the flat areas. Then the look draws.
// The looks are in looks/. What a look can use is in kit.glsl, which is also the start of every pass below.

const TRIANGLE = `#version 300 es
void main() { vec2 p = vec2((gl_VertexID << 1) & 2, gl_VertexID & 2); gl_Position = vec4(p * 2. - 1., 0., 1.); }`;

const PASSES = {
  // how fast the colours change, across and down
  change: `
    uniform sampler2D uS;
    vec3 at(float x, float y) { return textureLod(uS, (gl_FragCoord.xy + vec2(x, y)) * uPx, 1.).rgb; }
    void main() {
      vec3 x = (at(1., -1.) + 2. * at(1., 0.) + at(1., 1.) - at(-1., -1.) - 2. * at(-1., 0.) - at(-1., 1.)) / 4.;
      vec3 y = (at(-1., 1.) + 2. * at(0., 1.) + at(1., 1.) - at(-1., -1.) - 2. * at(0., -1.) - at(1., -1.)) / 4.;
      o = vec4(dot(x, x), dot(y, y), dot(x, y), 1.);
    }`,

  blur: `
    uniform sampler2D uS;
    uniform vec2 uD;
    uniform float uSize;
    void main() {
      vec4 a = vec4(0.);
      float n = 0.;
      int r = int(ceil(uSize * 2.4));
      for (int i = -r; i <= r; i++) {
        float w = exp(-float(i * i) / (2. * uSize * uSize));
        a += texture(uS, gl_FragCoord.xy * uPx + uD * float(i)) * w;
        n += w;
      }
      o = a / n;
    }`,

  // the direction shapes run in: along the edge, where colours change least
  flow: `
    uniform sampler2D uS;
    void main() {
      vec3 g = texture(uS, gl_FragCoord.xy * uPx).xyz;
      float d = sqrt((g.x - g.y) * (g.x - g.y) + 4. * g.z * g.z), most = .5 * (g.x + g.y + d), least = .5 * (g.x + g.y - d);
      vec2 v = vec2(most - g.x, -g.z);
      v = length(v) > 1e-7 ? normalize(v) : vec2(0., 1.);
      o = vec4(v.x, -v.y, most + least > 1e-6 ? (most - least) / (most + least) : 0., clamp(sqrt(max(most, 0.)) * 6., 0., 1.));
    }`,

  // flat areas with clean edges (a Kuwahara filter): of eight slices around a point, the calmest ones decide its colour
  soft: `
    uniform sampler2D uS;
    void main() {
      vec2 u = gl_FragCoord.xy * uPx;
      vec4 m[8];
      vec3 s[8];
      for (int k = 0; k < 8; k++) { m[k] = vec4(0.); s[k] = vec3(0.); }
      for (int j = -5; j <= 5; j++) for (int i = -5; i <= 5; i++) {
        vec2 v = vec2(i, j) / 5.;
        float r2 = dot(v, v);
        if (r2 > 1.05) continue;
        vec3 c = textureLod(uS, u + vec2(i, j) * uPx, 1.).rgb;
        float a = atan(v.y, v.x) / .7853982, g = exp(-2.2 * r2);
        for (int k = 0; k < 8; k++) {
          float d = abs(mod(a - float(k) + 4., 8.) - 4.), w = (r2 < .01 ? .125 : max(1. - d, 0.)) * g;
          m[k] += vec4(c * w, w);
          s[k] += c * c * w;
        }
      }
      vec4 a = vec4(0.);
      for (int k = 0; k < 8; k++) {
        m[k].rgb /= m[k].w;
        s[k] = abs(s[k] / m[k].w - m[k].rgb * m[k].rgb);
        float w = 1. / (1. + pow(600. * (s[k].r + s[k].g + s[k].b), 4.));
        a += vec4(m[k].rgb * w, w);
      }
      o = vec4(a.rgb / a.w, 1.);
    }`,

  // lines, step 1: across the edge. Is this point darker than what is around it? x: fine, y: bold
  across: `
    uniform sampler2D uS, uV;
    float dark(vec2 u, vec2 n, float s) {
      float a = 0., b = 0., wa = 0., wb = 0.;
      int r = int(ceil(s * 3.6));
      for (int i = -r; i <= r; i++) {
        float x = float(i), l = lum(textureLod(uS, u + n * x * uPx, .5).rgb);
        float p = exp(-x * x / (2. * s * s)), q = exp(-x * x / (2. * s * s * 2.56));
        a += l * p;
        wa += p;
        b += l * q;
        wb += q;
      }
      return a / wa - .985 * b / wb;
    }
    void main() {
      vec2 u = gl_FragCoord.xy * uPx, t = texture(uV, u).xy * vec2(1., -1.), n = vec2(-t.y, t.x);
      o = vec4(dark(u, n, 1.1 * U) * .5 + .5, dark(u, n, 2.6 * U) * .5 + .5, 0., 1.);
    }`,

  // lines, step 2: along the edge, so short bits join up
  along: `
    uniform sampler2D uS, uV;
    void main() {
      vec2 u = gl_FragCoord.xy * uPx, a = texture(uS, u).rg;
      float n = 1.;
      for (int s = -1; s <= 1; s += 2) {
        vec2 p = u, last = texture(uV, u).xy * vec2(1., -1.) * float(s);
        for (int i = 1; i <= 9; i++) {
          vec2 d = texture(uV, p).xy * vec2(1., -1.);
          if (dot(d, last) < 0.) d = -d;
          last = d;
          p += d * uPx * 1.3 * U;
          float w = exp(-float(i * i) / 34.);
          a += texture(uS, p).rg * w;
          n += w;
        }
      }
      a = (a / n - .5) * 2.;
      o = vec4(1. - smoothstep(-.012, .004, a.x), 1. - smoothstep(-.016, .004, a.y), 0., 1.);
    }`,

  // which of the clip's own colours is nearest, as a number
  region: `
    uniform sampler2D uS;
    void main() {
      vec3 c = texture(uS, gl_FragCoord.xy * uPx).rgb;
      float best = 9.;
      int k = 0;
      for (int i = 0; i < NP; i++) {
        vec3 d = (PAL[i] - c) * vec3(.9, 1.3, .7);
        if (dot(d, d) < best) { best = dot(d, d); k = i; }
      }
      o = vec4(float(k) / 255., 0., 0., 1.);
    }`,

  // the last touch: light on the heights a look wrote, glow, grain
  finish: `
    uniform sampler2D uS, uB;
    uniform float uRelief, uGlow, uGrain;
    void main() {
      vec2 u = gl_FragCoord.xy * uPx, x = uPx * vec2(1.2, 0.), y = uPx * vec2(0., 1.2);
      vec4 c = texture(uS, u);
      if (uRelief > 0.) {
        vec2 h = vec2(texture(uS, u + x).a - texture(uS, u - x).a, texture(uS, u + y).a - texture(uS, u - y).a);
        float l = dot(normalize(vec3(-h * 3., .55)), normalize(vec3(-.55, .65, .62)));
        c.rgb *= 1. + uRelief * (l - .65);
        c.rgb += uRelief * .30 * pow(max(l, 0.), 26.);
      }
      if (uGlow > 0.) c.rgb += texture(uB, u).rgb * uGlow;
      c.rgb += (h1(gl_FragCoord.xy + F * 13.7) - .5) * uGrain;
      o = vec4(c.rgb, 1.);
    }`,
};

const SIGNS = ' .:-=+*#%@/\\|_(){}<>[];01constlefuihrwaypmdg$&!?~^"\'`,xvzkbjq234';

class Restyle {
  constructor(canvas, kit) {
    const gl = canvas.getContext('webgl2', { antialias: false, preserveDrawingBuffer: true, alpha: false });
    if (!gl || !gl.getExtension('EXT_color_buffer_float')) throw Error('this browser cannot draw the looks (it needs WebGL2)');
    Object.assign(this, { canvas, kit, gl, W: canvas.width, H: canvas.height, looks: {}, palette: [[0.5, 0.5, 0.5]] });
    this.U = Math.min(this.W, this.H) / 1080;
    this.pass = {};
    for (const name in PASSES) this.pass[name] = this.program(kit + PASSES[name], name);

    const full = [this.W, this.H],
      half = full.map((x) => x >> 1),
      quarter = full.map((x) => x >> 2),
      eighth = full.map((x) => x >> 3);
    this.clip = gl.createTexture();
    gl.bindTexture(gl.TEXTURE_2D, this.clip);
    this.filter(gl.LINEAR_MIPMAP_LINEAR);
    this.to = {
      a: this.target(half),
      b: this.target(half),
      flow: this.target(half),
      soft: this.target(half, gl.RGBA8),
      across: this.target(full),
      line: this.target(full, gl.RGBA8),
      region: this.target(full, gl.RGBA8, gl.NEAREST),
      look: this.target(full),
      glow1: this.target(quarter),
      glow2: this.target(quarter),
      glow3: this.target(eighth),
      glow4: this.target(eighth),
    };
    this.signs = this.signSheet();
  }

  program(code, name) {
    const gl = this.gl,
      p = gl.createProgram(),
      places = {};
    for (const [type, text] of [
      [gl.VERTEX_SHADER, TRIANGLE],
      [gl.FRAGMENT_SHADER, code],
    ]) {
      const s = gl.createShader(type);
      gl.shaderSource(s, text);
      gl.compileShader(s);
      if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw Error(`${name}: ${gl.getShaderInfoLog(s)}`);
      gl.attachShader(p, s);
    }
    gl.linkProgram(p);
    if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw Error(`${name}: ${gl.getProgramInfoLog(p)}`);
    return { p, at: (n) => (n in places ? places[n] : (places[n] = gl.getUniformLocation(p, n))) };
  }

  filter(small) {
    const gl = this.gl,
      T = gl.TEXTURE_2D;
    gl.texParameteri(T, gl.TEXTURE_MIN_FILTER, small);
    gl.texParameteri(T, gl.TEXTURE_MAG_FILTER, small === gl.NEAREST ? gl.NEAREST : gl.LINEAR);
    gl.texParameteri(T, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
    gl.texParameteri(T, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
  }

  target([w, h], format, small) {
    const gl = this.gl,
      tex = gl.createTexture(),
      buffer = gl.createFramebuffer();
    gl.bindTexture(gl.TEXTURE_2D, tex);
    gl.texStorage2D(gl.TEXTURE_2D, 1, format || gl.RGBA16F, w, h);
    this.filter(small || gl.LINEAR);
    gl.bindFramebuffer(gl.FRAMEBUFFER, buffer);
    gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, tex, 0);
    return { tex, buffer, w, h };
  }

  signSheet() {
    const c = document.createElement('canvas'),
      k = c.getContext('2d'),
      gl = this.gl,
      tex = gl.createTexture();
    c.width = 64 * 24;
    c.height = 40;
    Object.assign(k, {
      fillStyle: '#fff',
      font: '700 32px "DejaVu Sans Mono", Menlo, Consolas, monospace',
      textAlign: 'center',
      textBaseline: 'middle',
    });
    [...SIGNS].forEach((s, i) => k.fillText(s, i * 24 + 12, 21));
    gl.bindTexture(gl.TEXTURE_2D, tex);
    gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, true);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, c);
    this.filter(gl.LINEAR);
    return tex;
  }

  run(program, to, textures, numbers = {}) {
    const gl = this.gl,
      { p, at } = program,
      [w, h] = to ? [to.w, to.h] : [this.W, this.H];
    gl.bindFramebuffer(gl.FRAMEBUFFER, to ? to.buffer : null);
    gl.viewport(0, 0, w, h);
    gl.useProgram(p);
    Object.entries(textures).forEach(([name, t], i) => {
      gl.activeTexture(gl.TEXTURE0 + i);
      gl.bindTexture(gl.TEXTURE_2D, t.tex || t);
      gl.uniform1i(at(name), i);
    });
    gl.uniform2f(at('uPx'), 1 / w, 1 / h);
    gl.uniform2f(at('R'), this.W, this.H);
    gl.uniform1f(at('U'), this.U);
    for (const [name, v] of Object.entries(numbers)) Array.isArray(v) ? gl.uniform2fv(at(name), v) : gl.uniform1f(at(name), v);
    gl.uniform3fv(
      at('PAL[0]'),
      Float32Array.from({ length: 48 }, (_, i) => (this.palette[Math.floor(i / 3)] || [0, 0, 0])[i % 3]),
    );
    gl.uniform1i(at('NP'), this.palette.length);
    gl.drawArrays(gl.TRIANGLES, 0, 3);
  }

  // look: { code, redraw, relief, glow, grain }
  add(name, look) {
    const main = '\nvoid main() { vec3 c = look(vec2(gl_FragCoord.x, R.y - gl_FragCoord.y)); o = vec4(c, H); }';
    this.looks[name] = { ...look, program: this.program(this.kit + '\n#line 1\n' + look.code + main, name) };
  }

  // The clip's own colours: 13 that share the picture out, and 3 small strong ones, like the green of a cat's eyes.
  colours(pictures) {
    const [w, h] = this.W > this.H ? [96, 54] : [54, 96],
      c = document.createElement('canvas'),
      points = [];
    Object.assign(c, { width: w, height: h });
    const k = c.getContext('2d', { willReadFrequently: true });
    for (const p of pictures) {
      k.drawImage(p, 0, 0, w, h);
      const d = k.getImageData(0, 0, w, h).data;
      for (let i = 0; i < d.length; i += 8) points.push([d[i] / 255, d[i + 1] / 255, d[i + 2] / 255]);
    }
    const far = (a, b) => ((a[0] - b[0]) * 0.9) ** 2 + ((a[1] - b[1]) * 1.3) ** 2 + ((a[2] - b[2]) * 0.7) ** 2;
    const nearest = (p, list) => list.reduce((best, q, i) => (far(p, q) < best[0] ? [far(p, q), i] : best), [9, 0]);
    const mean = (list) => [0, 1, 2].map((j) => list.reduce((a, p) => a + p[j], 0) / list.length);

    const found = [points[0]];
    while (found.length < 13) {
      let most = -1,
        pick = null;
      for (let i = 0; i < points.length; i += 3) {
        const [d] = nearest(points[i], found);
        if (d > most) [most, pick] = [d, points[i]];
      }
      found.push(pick);
    }
    let groups;
    for (let round = 0; round < 14; round++) {
      groups = found.map(() => []);
      for (const p of points) groups[nearest(p, found)[1]].push(p);
      groups.forEach((g, i) => {
        if (g.length) found[i] = mean(g);
      });
    }
    const count = groups.map((g) => g.length);
    for (let extra = 0; extra < 3; extra++) {
      let most = -1,
        pick = null;
      for (const p of points) {
        const d = nearest(p, found)[0] * (0.35 + Math.max(...p) - Math.min(...p));
        if (d > most) [most, pick] = [d, p];
      }
      const like = points.filter((p) => far(p, pick) < 0.02);
      found.push(mean(like));
      count.push(like.length);
    }
    this.palette = found
      .map((p, i) => [p, count[i]])
      .filter((x) => x[1])
      .sort((a, b) => b[1] - a[1])
      .map((x) => x[0]);
  }

  // one frame of the clip
  load(picture) {
    const gl = this.gl,
      { pass, to } = this,
      size = 3.2 * this.U;
    gl.activeTexture(gl.TEXTURE0);
    gl.bindTexture(gl.TEXTURE_2D, this.clip);
    gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, true);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, picture);
    gl.generateMipmap(gl.TEXTURE_2D);
    this.run(pass.change, to.a, { uS: this.clip });
    this.run(pass.blur, to.b, { uS: to.a }, { uD: [1 / to.a.w, 0], uSize: size });
    this.run(pass.blur, to.a, { uS: to.b }, { uD: [0, 1 / to.a.h], uSize: size });
    this.run(pass.flow, to.flow, { uS: to.a });
    this.run(pass.soft, to.soft, { uS: this.clip });
    this.run(pass.across, to.across, { uS: this.clip, uV: to.flow });
    this.run(pass.along, to.line, { uS: to.across, uV: to.flow });
    this.run(pass.region, to.region, { uS: to.soft });
  }

  // the loaded frame in a look. A look with "// redraw: 8" is drawn anew 8 times a second, like a hand would
  draw(name, t) {
    const look = this.looks[name],
      { pass, to } = this;
    const time = { T: t, F: look.redraw ? Math.floor(t * look.redraw + 1e-6) : Math.round(t * 30) };
    this.run(look.program, to.look, { uSrc: this.clip, uSoft: to.soft, uFlow: to.flow, uLine: to.line, uReg: to.region, uGlyph: this.signs }, time);
    if (look.glow) {
      this.run(pass.blur, to.glow1, { uS: to.look }, { uD: [4 / this.W, 0], uSize: 5 });
      this.run(pass.blur, to.glow2, { uS: to.glow1 }, { uD: [0, 4 / this.H], uSize: 5 });
      this.run(pass.blur, to.glow3, { uS: to.glow2 }, { uD: [8 / this.W, 0], uSize: 8 });
      this.run(pass.blur, to.glow4, { uS: to.glow3 }, { uD: [0, 8 / this.H], uSize: 8 });
    }
    this.run(
      pass.finish,
      null,
      { uS: to.look, uB: to.glow4 },
      { ...time, uRelief: look.relief || 0, uGlow: look.glow || 0, uGrain: look.grain || 0 },
    );
  }
}
