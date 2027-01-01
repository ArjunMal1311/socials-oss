// motion.js: the motion engine of templates/react-native/motion.ts for a video drawn in code (canvas or SVG).
// Ported to plain JavaScript for socials-oss; the shaping helpers are unchanged. There is no clock here: pass each
// frame's time in ms, so every frame depends on `t` alone and can be rendered in any order.
//   track keys: [ms, value] or [ms, value, 'out'].  flow keys: [ms, value].

/** CSS cubic-bezier(x1, y1, x2, y2) as a function of progress 0..1. */
export function bezier(x1, y1, x2, y2) {
  const at = (a, b, u) => 3 * a * u * (1 - u) ** 2 + 3 * b * u * u * (1 - u) + u ** 3;
  return (x) => {
    if (x <= 0) return 0;
    if (x >= 1) return 1;
    let lo = 0, hi = 1;
    for (let i = 0; i < 40; i++) { const m = (lo + hi) / 2; if (at(x1, x2, m) < x) lo = m; else hi = m; }
    return at(y1, y2, (lo + hi) / 2);
  };
}
/** Things that travel (gaze, sway, a head turning, a lid closing). */
export const EASE_IN_OUT = bezier(0.77, 0, 0.175, 1);
/** Things that open or arrive (a mouth, a lid reopening, a prop appearing). */
export const EASE_OUT = bezier(0.23, 1, 0.32, 1);
/** Only for things leaving or falling away. */
export const EASE_IN = bezier(0.55, 0, 1, 0.45);


/** The value of a track at time `t`. The last key should equal the first, so loops never jump. */
export function track(t, keys) {
  if (t <= keys[0][0]) return keys[0][1];
  for (let i = 1; i < keys.length; i++) {
    const k1 = keys[i];
    if (t <= k1[0]) {
      const k0 = keys[i - 1];
      const span = k1[0] - k0[0];
      const p = span > 0 ? (t - k0[0]) / span : 1;
      const e = k1[2] === 'out' ? EASE_OUT(p) : EASE_IN_OUT(p);
      return k0[1] + (k1[1] - k0[1]) * e;
    }
  }
  return keys[keys.length - 1][1];
}


/**
 * A smooth track through key poses, for acting (a body, arms, a head turn).
 * `track` eases in and out of EVERY key, so the motion stops at each one: fine for one
 * move (a blink, a lid), but a chain of poses then reads as stop-and-go, like a robot.
 * `flow` passes through the keys with a continuous speed and never overshoots one
 * (a monotone cubic). Repeat a value to hold, and layer idle life on top of the hold.
 */
export function flow(t, k) {
  const n = k.length;
  if (t <= k[0][0]) return k[0][1];
  if (t >= k[n - 1][0]) return k[n - 1][1];
  let i = 0;
  while (k[i + 1][0] < t) i++;
  function slope(j) {
    return (k[j + 1][1] - k[j][1]) / (k[j + 1][0] - k[j][0]);
  }
  function tangent(j) {
    if (j === 0 || j === n - 1) return 0;
    const a = slope(j - 1);
    const b = slope(j);
    if (a * b <= 0) return 0;
    const h0 = k[j][0] - k[j - 1][0];
    const h1 = k[j + 1][0] - k[j][0];
    const w0 = 2 * h1 + h0;
    const w1 = h1 + 2 * h0;
    return (w0 + w1) / (w0 / a + w1 / b);
  }
  const h = k[i + 1][0] - k[i][0];
  const s = (t - k[i][0]) / h;
  const s2 = s * s;
  const s3 = s2 * s;
  return (
    (2 * s3 - 3 * s2 + 1) * k[i][1] +
    (s3 - 2 * s2 + s) * h * tangent(i) +
    (-2 * s3 + 3 * s2) * k[i + 1][1] +
    (s3 - s2) * h * tangent(i + 1)
  );
}

/** 0 → 1 inside the window [a, b] of a clock (eased), 0 before it, 1 after. One beat of a scene. */
export function seg(t, a, b, curve = 'out') {
  if (t <= a) return 0;
  if (t >= b) return 1;
  const p = (t - a) / (b - a);
  return curve === 'out' ? EASE_OUT(p) : EASE_IN_OUT(p);
}

/** A smooth back-and-forth from -1 to 1. `phase` (0 to 1) offsets one item from the next. */
export function wave(t, period, phase = 0) {
  return Math.sin((t / period + phase) * Math.PI * 2);
}

/** Progress through a loop, 0 to 1, with a phase (for drifting or falling items). */
export function loop(t, period, phase = 0) {
  const p = (t / period + phase) % 1;
  return p < 0 ? p + 1 : p;
}

/** 0 at both ends of a loop and 1 in the middle: fade in and out (steam, sparkles, ripples). */
export function bell(p) {
  return Math.sin(Math.PI * Math.min(1, Math.max(0, p)));
}

/** A stable pseudo-random number in [0, 1) for item `i`: variety that is the same every render. */
export function seeded(i, salt = 0) {
  const x = Math.sin(i * 12.9898 + salt * 78.233) * 43758.5453;
  return x - Math.floor(x);
}

/** Time inside a loop of `period` ms: use it as the clock of anything that idles forever. */
export const loopTime = (t, period) => ((t % period) + period) % period;
