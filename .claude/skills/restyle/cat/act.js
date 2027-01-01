// The cat's performance, in time with the music. B = one beat.
const B = 0.6,
  L1 = 3 * B,
  STEP = 2 * B,
  NL = window.NUDGES || 3,
  EDGE_T = L1 + (NL - 1) * STEP,
  TAP = EDGE_T + 2.25 * B,
  CRASH = TAP + 0.56,
  WALL = EDGE_T + 7 * B,
  END = WALL + 9 * B;
const PUSH = [0.7, 0.85, 0.9, 0.75, 1.0, 0.8, 0.95, 0.85, 0.95, 0.8].slice(-NL),
  X0 = 9.7 - PUSH.reduce((a, b) => a + b, 0),
  T0 = (k) => (k === 0 ? 2 * B - 0.06 : L1 + (k - 1) * STEP + 0.1),
  SL = 0.2; // when nudge k starts, how long the glass slides
const eo = (x) => 1 - Math.pow(1 - clamp(x), 3),
  back = (x) => {
    x = clamp(x);
    return 1 + 2.2 * Math.pow(x - 1, 3) + 1.2 * Math.pow(x - 1, 2);
  };
const gx = (t) => {
  let x = X0;
  for (let k = 0; k < NL; k++) x += PUSH[k] * eo((t - T0(k)) / SL);
  return x;
};
// the head goes from one place to the next: [time, yaw, pitch, roll]
const LOOKC = [-0.4, 0.04],
  LOOKG = (x) => [0.36 + 0.012 * x, 0.34 - 0.004 * x];
const KEYS = (() => {
  const K = [
    [-1, ...LOOKC, 0.05],
    [0.62, ...LOOKC, 0.05],
    [0.84, ...LOOKG(1), 0],
  ];
  for (let k = 0; k < NL; k++) {
    const a = T0(k),
      g = LOOKG(gx(a));
    if (k) K.push([a - 0.12, ...g, 0]);
    K.push([a + 0.36, ...g, -0.03]);
    const r = [0.06, -0.1, 0.12, -0.02, 0.16, -0.12, 0.04, 0.1, -0.08, 0.05][k];
    K.push([a + 0.54, LOOKC[0], LOOKC[1] + (k === 4 ? 0.06 : 0), r]);
    if (k < NL - 1) K.push([T0(k + 1) - 0.3, LOOKC[0], LOOKC[1], r * 0.8]);
  }
  K.push(
    [EDGE_T + 0.3, ...LOOKG(9), 0],
    [EDGE_T + 0.75, ...LOOKG(9), 0],
    [EDGE_T + 0.95, ...LOOKC, 0.1],
    [TAP - 0.12, ...LOOKC, 0.12],
    [TAP + 0.16, 0.52, 0.4, 0],
    [CRASH - 0.05, 0.7, 0.74, 0.04],
    [CRASH + 0.55, 0.72, 0.78, 0.04],
    [CRASH + 0.85, -0.36, 0.1, -0.1],
    [WALL + 1.1, -0.4, 0.06, -0.12],
    [WALL + 1.4, 0.3, 0.52, 0.05],
    [WALL + 2.3, 0.32, 0.52, 0.05],
    [WALL + 2.6, -0.4, 0.03, 0.08],
    [END + 1, -0.4, 0.02, 0.08],
  );
  return K;
})();
const head = (t) => {
  let i = 0;
  while (i < KEYS.length - 2 && KEYS[i + 1][0] <= t) i++;
  const a = KEYS[i],
    b = KEYS[i + 1],
    k = ez(a[0], b[0], t);
  return [1, 2, 3].map((j) => mixn(a[j], b[j], k));
};
const bump = (t, a, b, c) => ez(a, b, t) * (1 - ez(b, c, t));
function act(t) {
  const [yaw, pitch, roll] = head(t),
    x = gx(t);
  let k = 0;
  while (k < NL - 1 && t >= T0(k + 1) - 0.16) k++;
  const a = T0(k);
  let s = 0;
  s = t < a ? ez(a - 0.16, a, t) : 1 - ez(a + SL + 0.04, a + SL + 0.22, t);
  if (t < 0.5) s = Math.max(s, 0.75); // s = 1: the paw is on the glass
  const cam = 1 - clamp((yaw + 0.4) / 0.7),
    lean = clamp((x - 1.15) / 8.5) * 0.92 + 0.04,
    fell = t > TAP + 0.06,
    F = t - TAP - 0.06;
  let gl_ = { x, y: 0, z: 3.2, tilt: 0 };
  if (t > EDGE_T && !fell) {
    const w = t - EDGE_T;
    gl_.tilt = 0.075 * Math.sin(w * 11) * Math.exp(-w * 0.9) * ez(0, 0.15, w) + 0.1 * ez(TAP - 0.02, TAP + 0.06, t);
    gl_.y = 0;
  }
  if (fell) {
    const r = clamp(F / 0.5, 0, 3);
    gl_ = { x: x + ((1.0 * F) / 0.1) * 0.36 + 1.8 * F, y: -95 * F * F - 2 * F, z: 3.2, tilt: 0.1 + 1.5 * F + 6.5 * F * F };
  }
  const px = Math.min(x, 9.6) - 2.55 - 1.15;
  let paw = [px - 1.5 * (1 - s), 5.7 + 0.9 * (1 - s), 3.7 + 0.4 * (1 - s)];
  if (t > EDGE_T + 0.1) {
    const m = ez(TAP - 0.2, TAP - 0.02, t) * (1 - ez(TAP + 0.1, TAP + 0.3, t));
    paw = [px - 1.7 + 1.75 * m, 6.5 + 0.9 * m, 3.8];
  }
  const down = ez(CRASH + 0.4, CRASH + 0.8, t),
    reach = 1 - down,
    drops = [];
  if (fell)
    for (let i = 0; i < 12; i++) {
      const h = (n) => {
        const q = Math.sin(i * 127.1 + n * 311.7) * 43758.5;
        return q - Math.floor(q);
      };
      if (t < CRASH) {
        const f = F - 0.1 - 0.025 * i;
        if (f > 0) {
          const bx = x + 3.6 * (F - f) + 4.4 + 1.6 * h(1),
            by = -95 * (F - f) ** 2 + 5.2;
          drops.push([bx + (4 + 7 * h(2)) * f, by + (3 + 9 * h(3)) * f - 95 * f * f, 3.2 + (h(4) - 0.5) * 4, 0.2 + 0.3 * h(5)]);
        }
      } else {
        const f = t - CRASH;
        drops.push([
          13.6 + (h(1) - 0.5) * 3 + (h(2) - 0.45) * 15 * f,
          -21 + (38 + 40 * h(3)) * f - 62 * f * f,
          5 + (h(4) - 0.5) * 6,
          0.16 + 0.4 * h(5) * h(1) + 0.1,
        ]);
      }
    }
  let open = 1;
  for (const [c, w] of [
    ...(NL > 7
      ? [
          [5.72, 0.3],
          [9.3, 0.11],
        ]
      : [[2.62, 0.1]]),
    [CRASH + 1.5, 0.09],
    [CRASH + 1.72, 0.09],
    [WALL + 2.95, 0.12],
  ])
    open = Math.min(open, 1 - 0.97 * bump(t, c - w, c, c + w));
  open *= 1 - 0.2 * bump(t, EDGE_T + 0.9, EDGE_T + 1.1, TAP);
  const wide = mixn(0.3, 0.8, clamp((yaw + 0.4) / 0.75)) + 0.55 * ez(CRASH + 0.7, CRASH + 1.0, t),
    flick =
      PUSH.slice(1)
        .map((_, i) => i)
        .reduce((m, i) => Math.max(m, bump(t, L1 + i * STEP + 0.62, L1 + i * STEP + 0.74, L1 + i * STEP + 1.02)), 0) *
        0.6 +
      0.5 * bump(t, WALL + 0.5, WALL + 0.65, WALL + 1);
  return {
    t,
    yaw,
    pitch: pitch + 0.012 * Math.sin(t * 2.2),
    roll,
    gaze: [0.2 * clamp((yaw + 0.1) / 0.5, -0.2, 1), -0.16 * clamp((pitch - 0.1) / 0.3)],
    pupil: clamp(wide),
    open,
    lean: lean * (1 - 0.62 * down) + 0.12 * s * (1 - down),
    reach,
    paw,
    ear:
      -0.5 * ez(CRASH, CRASH + 0.1, t) * (1 - ez(CRASH + 0.8, CRASH + 1.1, t)) +
      0.35 * bump(t, 3.35, 3.45, 3.62) +
      (NL > 7 ? 0.4 * bump(t, 8.1, 8.2, 8.4) : 0),
    flick,
    glass: gl_,
    drops,
    hy: -0.35 * s,
  };
}
