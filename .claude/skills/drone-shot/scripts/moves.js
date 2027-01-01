// Where the camera is at every moment, and what holds it.
// A shot's path is a list of [seconds, metres along, metres beside the middle line (left is minus), height].
// The height counts from zero, or from the ground below when the shot says "above": "ground".

const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const nrm = (a) => { const l = Math.hypot(...a) || 1; return a.map((x) => x / l); };
const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];

/** A soft curve through the points: [[seconds, ...values], ...] */
function curve(points, t) {
  let i = 0;
  while (i < points.length - 2 && points[i + 1][0] <= t) i++;
  const a = points[Math.max(0, i - 1)], b = points[i], c = points[i + 1] || b, d = points[Math.min(points.length - 1, i + 2)];
  const h = c[0] - b[0] || 1, u = clamp((t - b[0]) / h), u2 = u * u, u3 = u2 * u;
  return b.slice(1).map((_, k) => {
    const j = k + 1, m0 = ((c[j] - a[j]) / (c[0] - a[0] || 1)) * h, m1 = ((d[j] - b[j]) / (d[0] - b[0] || 1)) * h;
    return (2 * u3 - 3 * u2 + 1) * b[j] + (u3 - 2 * u2 + u) * m0 + (3 * u2 - 2 * u3) * c[j] + (u3 - u2) * m1;
  });
}

/** Turns a camera to the right, up, and around its own axis (radians). */
function turned(cam, right, up, roll) {
  const mix = (a, b, q) => [a.map((x, i) => x * Math.cos(q) + b[i] * Math.sin(q)), b.map((x, i) => x * Math.cos(q) - a[i] * Math.sin(q))];
  let { r, u, f } = cam;
  [f, r] = mix(f, r, right);
  [f, u] = mix(f, u, up);
  [r, u] = mix(r, u, roll);
  return { p: cam.p, r, u, f };
}

// many small movements at once never look like a machine
const buzz = (t, k) =>
  Math.sin(t * 43.1 + k * 7.7) * 0.42 + Math.sin(t * 71.7 + k * 3.1) * 0.3 + Math.sin(t * 118.3 + k * 11.3) * 0.2 + Math.sin(t * 17.3 + k * 5.9) * 0.55;

const LENS = {
  drone: { fov: 116, fish: 1, lens: 1, open: 0.4 },
  hand: { fov: 66, fish: 0, lens: 0.4, open: 0.5 },
  boat: { fov: 74, fish: 0, lens: 0.5, open: 0.5 },
  rail: { fov: 62, fish: 0, lens: 0.2, open: 0.5 },
};

/** shot + the middle line of the place + the ground below as [[seconds, height], ...] -> at(t): { p, r, u, f } = position, right, up, forward */
function flight(shot, middle, ground) {
  const holder = shot.holder || "drone", first = shot.path[0][0], last = shot.path[shot.path.length - 1][0];
  const where = (t) => {
    const [z, side, y] = curve(shot.path, t), s = (middle(z + 1) - middle(z - 1)) / 2, k = 1 / Math.hypot(1, s);
    const low = ground ? curve(ground, t)[0] : 0;
    return [middle(z) + side * k, ground && holder === "hand" ? low + 1.65 : low + y, z - side * s * k];
  };
  const inside = (t) => clamp(t, first + 0.07, last - 0.07);
  const speed = (t) => { const a = where(inside(t) - 0.06), b = where(inside(t) + 0.06); return a.map((x, i) => (b[i] - x) / 0.12); };
  const push = (t) => { const a = speed(t - 0.12), b = speed(t + 0.12); return a.map((x, i) => (b[i] - x) / 0.24); };
  const mean = (f, t, a, b, n = 9) => {
    const o = [0, 0, 0];
    for (let i = 0; i < n; i++) f(t + a + ((b - a) * i) / (n - 1)).forEach((v, j) => (o[j] += v / n));
    return o;
  };
  // a drone leans into a turn as far as the turn pushes it, a little late, and never past 46 degrees
  const lean = (t) => {
    let sum = 0;
    for (let i = -4; i < 5; i++) {
      const x = t - 0.2 + 0.055 * i, v = speed(x), a = mean(push, x, -0.1, 0.1, 3), side = (a[0] * v[2] - a[2] * v[0]) / (Math.hypot(v[0], v[2]) || 1);
      sum += (0.8 * Math.tanh((Math.atan(side / 9.8) * 0.95) / 0.8)) / 9;
    }
    return sum;
  };
  const look = (t) => (shot.look ? curve(shot.look, t).map((x) => (x * Math.PI) / 180) : [0, 0]);

  function at(t) {
    const [right, up] = look(t), late = holder === "drone" ? 0.12 : 0.6;
    const v = mean(speed, t, -late, holder === "drone" ? 0.2 : 0.6), f = [v[0], v[1] > 0 ? v[1] * 0.45 : v[1], v[2]], p = where(clamp(t, first, last));
    if (holder === "boat") p[1] = 1.45 + 0.22 * Math.sin(t * 2.1) + 0.12 * Math.sin(t * 3.7 + 1);
    const step = t * 1.85 * Math.PI;
    if (holder === "hand") p[1] += 0.045 * Math.abs(Math.sin(step));
    if (holder !== "drone") f[1] *= holder === "boat" ? 0 : 0.6;
    const r = nrm(cross([0, 1, 0], nrm(f))), cam = { p, r, u: cross(nrm(f), r), f: nrm(f) };
    if (holder === "drone") {
      const q = 0.0022 + 0.0014 * Math.min(1.6, Math.hypot(...v) / 40), bank = shot.bank ? curve(shot.bank, t)[0] : 1;
      return turned(cam, right + buzz(t, 1) * q, up - 0.02 + buzz(t + 3, 2) * q, buzz(t + 9, 3) * q * 1.3 - lean(t) * bank);
    }
    if (holder === "hand")
      return turned(cam, right + 0.012 * Math.sin(step / 2) + 0.05 * Math.sin(t * 0.9) + 0.01 * Math.sin(t * 5.1), up + 0.01 * Math.sin(step) + 0.03 * Math.sin(t * 1.3 + 1) + 0.007 * Math.sin(t * 7.3), 0.016 * Math.sin(step / 2 + 0.6) + 0.006 * Math.sin(t * 6.1));
    if (holder === "boat")
      return turned(cam, right + 0.03 * Math.sin(t * 0.8), up + 0.028 * Math.sin(t * 2.1 + 0.9) + 0.012 * Math.sin(t * 4.3), 0.05 * Math.sin(t * 1.35) + 0.02 * Math.sin(t * 3.1));
    return turned(cam, right, up, 0);
  }
  const effort = (t) => { const a = mean(push, t, -0.05, 0.05, 3); return Math.hypot(a[0], a[1] + 9.8, a[2]) / 9.8; };
  return { at, lean, effort, where: (t) => at(t).p, path: where, speed: (t) => Math.hypot(...speed(t)), first: Math.max(0, first), last, lens: { ...LENS[holder], ...(shot.lens || {}) }, holder };
}
if (typeof module !== "undefined") module.exports = { curve, flight, LENS };
