// Draws a place from where the camera is. start(), light(), frame(), ask() and motion() are called by fly.py.
let gl, W, H, place, film, noiseT, light_, lightF, fly, shot, middle, sun, eye = [[0, 1], [1, 1]];

function program(code, name, main) {
  const p = gl.createProgram();
  const parts = [
    [gl.VERTEX_SHADER, "const vec2 q[3]=vec2[](vec2(-1,-1),vec2(3,-1),vec2(-1,3));void main(){gl_Position=vec4(q[gl_VertexID],0,1);}"],
    [gl.FRAGMENT_SHADER, "out vec4 o;\n" + (main ? code.replace("void main()", "void unused()").replace("void ask()", "void main()") : code)],
  ];
  for (const [kind, text] of parts) {
    const s = gl.createShader(kind);
    gl.shaderSource(s, "#version 300 es\nprecision highp float;precision highp int;precision highp sampler2D;\n" + text);
    gl.compileShader(s);
    if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw Error(`${name}: ${gl.getShaderInfoLog(s).slice(0, 500)}`);
    gl.attachShader(p, s);
  }
  gl.linkProgram(p);
  if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw Error(`${name}: ${gl.getProgramInfoLog(p)}`);
  const at = {};
  return { p, u: (n) => (at[n] ??= gl.getUniformLocation(p, n)) };
}

function texture(format, w, h, levels = 1, data) {
  const t = gl.createTexture();
  gl.bindTexture(gl.TEXTURE_2D, t);
  gl.texStorage2D(gl.TEXTURE_2D, levels, format, w, h);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, levels > 1 ? gl.LINEAR_MIPMAP_LINEAR : gl.NEAREST);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, levels > 1 ? gl.LINEAR : gl.NEAREST);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, levels > 1 ? gl.CLAMP_TO_EDGE : gl.REPEAT);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, levels > 1 ? gl.CLAMP_TO_EDGE : gl.REPEAT);
  if (data) gl.texSubImage2D(gl.TEXTURE_2D, 0, 0, 0, w, h, format === gl.RG32F ? gl.RG : gl.RGBA, gl.FLOAT, data);
  return t;
}

const holding = (t) => {
  const f = gl.createFramebuffer();
  gl.bindFramebuffer(gl.FRAMEBUFFER, f);
  gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, t, 0);
  return f;
};

/** The same 65536 random numbers on every computer. The second number of a pair is the first one of another place: that makes 3D noise. */
function noise() {
  const n = 256, one = new Float32Array(n * n), two = new Float32Array(n * n * 2);
  let s = 20261224;
  for (let i = 0; i < n * n; i++) {
    s = (s + 0x6d2b79f5) | 0;
    let t = Math.imul(s ^ (s >>> 15), 1 | s);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    one[i] = ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  }
  for (let y = 0; y < n; y++)
    for (let x = 0; x < n; x++) {
      two[(y * n + x) * 2] = one[y * n + x];
      two[(y * n + x) * 2 + 1] = one[((y + 239) & 255) * n + ((x + 37) & 255)];
    }
  return texture(gl.RG32F, n, n, 1, two);
}

function start(x) {
  [W, H] = x.size;
  const canvas = document.getElementById("c");
  canvas.width = W;
  canvas.height = H;
  gl = canvas.getContext("webgl2", { preserveDrawingBuffer: true, antialias: false });
  if (!gl || !gl.getExtension("EXT_color_buffer_float")) throw Error("no WebGL 2 with float pictures");
  gl.bindVertexArray(gl.createVertexArray());
  shot = x.shot;
  sun = nrm(shot.sun || x.place.sun);
  const info = gl.getExtension("WEBGL_debug_renderer_info"), card = info ? gl.getParameter(info.UNMASKED_RENDERER_WEBGL) : "a graphics card";
  const waves = x.place.middle, num = (v) => (Number.isInteger(v) ? v + "." : String(v));
  middle = (z) => waves.reduce((s, [a, f, p]) => s + a * Math.sin(z * f + p), 0);
  const lines =
    `float middle(float z) { return 0.${waves.map(([a, f, p]) => ` + ${num(a)} * sin(z * ${num(f)} + ${num(p)})`).join("")}; }\n` +
    `#define NO_CARD ${/swiftshader|llvmpipe|software/i.test(card)}\nfloat slope(float z) { return 0.${waves.map(([a, f, p]) => ` + ${num(a * f)} * cos(z * ${num(f)} + ${num(p)})`).join("")}; }\n#define TOP ${num(x.place.top)}\n`;
  const code = x.kit.replace("//---- the place comes here", lines + "#line 1\n" + x.place.code);
  noiseT = noise();
  place = program(code, x.place.name);
  place.ask = program(code, x.place.name, "ask");
  film = program(x.film, "film.glsl");
  light_ = texture(gl.RGBA16F, W, H, 1 + Math.floor(Math.log2(Math.max(W, H))));
  lightF = holding(light_);
  fly = flight(shot, middle);
  const walks = fly.holder === "hand";
  if (walks || shot.above === "ground") {
    // a walker feels every step of the ground, a drone starts to climb before the hill comes
    const ts = [], near = (a, i, n) => a.slice(Math.max(0, i - n), i + n + 1), mean = (a) => a.reduce((s, x) => s + x, 0) / a.length;
    for (let t = fly.first - 0.8; t <= fly.last + 0.8; t += 0.1) ts.push(t);
    const y = asked(ts.map((t) => { const p = fly.path(t); return walks ? p : [p[0], x.place.top, p[2]]; })).map((a) => a[1]);
    const over = walks ? y : y.map((_, i) => Math.max(...near(y, i, 5)));
    fly = flight(shot, middle, ts.map((t, i) => [t, mean(ts.map((_, j) => j).filter((j) => Math.abs(j - i) <= (walks ? 2 : 5)).map((j) => mean(near(over, j, walks ? 1 : 4))))]));
  }
  return card;
}

/** Adds up `samples` pictures with the shutter open, each pixel at its own moment. That is what makes motion blur. */
function expose(t, samples, w, h, frame, open) {
  const cams = [fly.at(t - open / 60), fly.at(t + open / 60)], u = place.u, l = fly.lens;
  gl.bindFramebuffer(gl.FRAMEBUFFER, lightF);
  gl.viewport(0, 0, w, h);
  gl.disable(gl.SCISSOR_TEST);
  gl.clearColor(0, 0, 0, 0);
  gl.clear(gl.COLOR_BUFFER_BIT);
  gl.useProgram(place.p);
  gl.activeTexture(gl.TEXTURE0);
  gl.bindTexture(gl.TEXTURE_2D, noiseT);
  gl.uniform1i(u("uN"), 0);
  gl.uniform2f(u("uRes"), w, h);
  gl.uniform3fv(u("SUN"), sun);
  for (const [n, v] of [["uT", t], ["uFov", (l.fov * Math.PI) / 180], ["uFish", l.fish], ["uFar", 2600], ["uShaft", 1]]) gl.uniform1f(u(n), v);
  cams.forEach((c, i) => {
    gl.uniform3fv(u("uP" + i), c.p);
    gl.uniformMatrix3fv(u("uM" + i), false, [...c.r, ...c.u, ...c.f]);
  });
  gl.enable(gl.BLEND);
  gl.blendFunc(gl.ONE, gl.ONE);
  gl.enable(gl.SCISSOR_TEST);
  const strips = Math.max(1, Math.round((w * h) / 350000)), line = (k) => Math.floor((h * k) / strips); // small bites, so the screen never freezes
  for (let i = 0; i < samples; i++) {
    for (let k = 0; k < strips; k++) {
      gl.uniform4f(u("uSeed"), (frame * 7.31 + i * 1.618) % 97, i, samples, 0);
      gl.scissor(0, line(k), w, line(k + 1) - line(k));
      gl.drawArrays(gl.TRIANGLES, 0, 3);
    }
    gl.finish();
  }
  gl.disable(gl.SCISSOR_TEST);
  gl.disable(gl.BLEND);
}

/** Looks at small pictures of the whole shot and says how far the eye opens at each moment, half a second late. */
function light() {
  const w = 40, h = Math.round((40 * H) / W), px = new Float32Array(w * h * 4), out = [];
  let open = 0;
  for (let t = fly.first; t <= fly.last + 0.01; t += 0.125) {
    expose(t, 2, Math.min(W, w), Math.min(H, h), 1, 0);
    gl.readPixels(0, 0, w, h, gl.RGBA, gl.FLOAT, px);
    let sum = 0, n = 0;
    for (let i = 0; i < px.length; i += 4) {
      const b = Math.min(1.6, (px[i] * 0.3 + px[i + 1] * 0.59 + px[i + 2] * 0.11) / 2);
      sum += Math.log(b + 0.01);
      n++;
    }
    const want = clamp(Math.pow(0.42 / Math.exp(sum / n), 0.72), 0.7, 2.6);
    open = open ? open + (want - open) * (1 - Math.exp(-0.125 / 0.42)) : want;
    out.push([t, open]);
  }
  alive();
  return out;
}

/** A computer that is too busy or too small drops the drawing without a word, and every picture after that is black. */
function alive() {
  if (gl.isContextLost() || gl.getError()) throw Error("the graphics card stopped drawing");
}

const setLight = (x) => void (eye = x);

function frame(x) {
  const { t, samples } = x, n = Math.round(t * 30), l = fly.lens, c = fly.at(t);
  expose(t, samples, W, H, n, l.open);
  // where the sun is in the picture
  const s = [c.r, c.u, c.f].map((v) => v[0] * sun[0] + v[1] * sun[1] + v[2] * sun[2]), a = Math.acos(clamp(s[2], -1, 1)), half = (l.fov * Math.PI) / 360;
  const far = l.fish > 0.5 ? a / half : Math.tan(Math.min(a, 1.5)) / Math.tan(half), k = (far * 0.5 * Math.max(W, H)) / (Math.hypot(s[0], s[1]) || 1);
  gl.bindFramebuffer(gl.FRAMEBUFFER, null);
  gl.useProgram(film.p);
  gl.bindTexture(gl.TEXTURE_2D, light_);
  gl.generateMipmap(gl.TEXTURE_2D);
  gl.uniform1i(film.u("uA"), 0);
  gl.uniform2f(film.u("uRes"), W, H);
  for (const [name, v] of [["uK", 1 / samples], ["uFrame", n % 997], ["uExp", curve(eye, t)[0]], ["uLens", l.lens]]) gl.uniform1f(film.u(name), v);
  gl.uniform3f(film.u("uSunS"), 0.5 + (s[0] * k) / W, 0.5 + (s[1] * k) / H, s[2] > 0.05 ? 1 : 0);
  gl.drawArrays(gl.TRIANGLES, 0, 3);
  const picture = document.getElementById("c").toDataURL("image/jpeg", x.quality || 0.95).split(",")[1];
  alive();
  return picture;
}

/** For each point: [metres to the nearest solid thing, height of the ground below] */
function asked(points) {
  const w = 1024, h = Math.ceil(points.length / w), data = new Float32Array(w * h * 4), px = new Float32Array(w * h * 4);
  points.forEach((p, i) => data.set(p, i * 4));
  const ask = texture(gl.RGBA32F, w, h, 1, data), f = holding(texture(gl.RGBA32F, w, h)), { p, u } = place.ask;
  gl.viewport(0, 0, w, h);
  gl.useProgram(p);
  gl.activeTexture(gl.TEXTURE1);
  gl.bindTexture(gl.TEXTURE_2D, ask);
  gl.uniform1i(u("uAsk"), 1);
  gl.activeTexture(gl.TEXTURE0);
  gl.bindTexture(gl.TEXTURE_2D, noiseT);
  gl.uniform1i(u("uN"), 0);
  gl.uniform3fv(u("SUN"), sun);
  gl.drawArrays(gl.TRIANGLES, 0, 3);
  gl.readPixels(0, 0, w, h, gl.RGBA, gl.FLOAT, px);
  gl.deleteFramebuffer(f);
  alive();
  return points.map((_, i) => [px[i * 4], px[i * 4 + 1]]);
}

/** The whole flight as numbers, 60 times a second: [seconds, speed, height, metres to the nearest thing, effort, lean] */
function motion() {
  const ts = [];
  for (let t = fly.first; t <= fly.last; t += 1 / 60) ts.push(t);
  const near = asked(ts.map(fly.where)), drone = fly.holder === "drone";
  return ts.map((t, i) => [t, fly.speed(t), fly.where(t)[1], near[i][0], fly.effort(t), drone ? fly.lean(t) : 0].map((x) => +x.toFixed(3)));
}
