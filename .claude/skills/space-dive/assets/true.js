// The numbers that have to be true, away from the drawing, so a test can check them. Lengths are in radii of the hole (1 is the line of no return).
export const LIGHT = 299792.458;                                   // km a second
export const SUN = 2.95325;                                        // km: the radius of a hole that is as heavy as the sun
/** km from the middle to the line, for a hole that doesn't turn. suns: how many suns it weighs */
export const radius = suns => suns * SUN;
/** Falling from rest far away: speed as a share of the speed of light, measured by somebody who hovers where you pass. 1 at the line. */
export const speed = r => Math.sqrt(1 / r);
/** Where you are when `left` of `all` seconds behind the line are left. All falls from far away have this shape. */
export const inside = (left, all) => Math.max(0, left / all) ** (2 / 3);
/** Half the width of the dark disc in degrees, for somebody who falls: 42 at the line, 90 at the end. */
export function dark(r) {
  const s = Math.sqrt(1 / r), b = Math.sqrt(27) / 2; let lo = Math.PI / 2, hi = Math.PI;             // angle from "straight out"
  if (r > 1.5) { for (let i = 0; i < 60; i++) { const m = (lo + hi) / 2; if (Math.cos(m) + s < 0 && r * Math.sin(m) / (1 + s * Math.cos(m)) < b) hi = m; else lo = m; } return 180 - hi * 180 / Math.PI; }
  // closer than 1.5 radii the last light that gets away starts outwards: look for the edge between "too steep" and "out"
  lo = 0; hi = Math.PI; const out = a => { const e = 1 + s * Math.cos(a), k = e / (r * Math.sin(a)); return Math.cos(a) + s > 0 && e > 0 && k > 1 / b; };
  for (let i = 0; i < 60; i++) { const m = (lo + hi) / 2; if (out(m)) lo = m; else hi = m; } return 180 - lo * 180 / Math.PI;
}
/** 64 200 000 with thin gaps, rounded so that it doesn't pretend to know more than it does. */
export const spaced = (x, digits = 3) => { const p = 10 ** Math.max(0, Math.floor(Math.log10(Math.max(1, x))) + 1 - digits); return String(Math.round(x / p) * p).replace(/\B(?=(\d{3})+$)/g, '\u2009'); };
