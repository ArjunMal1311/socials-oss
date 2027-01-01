// The numbers that have to be true, away from the drawing, so a test can check them.
export const RAD = Math.PI / 180, EARTH = 6371;                    // km
/** Where the sun stands straight overhead at a moment (milliseconds since 1970): latitude and longitude in degrees. Good to about a hundredth of a degree. */
export function sun(ms) {
  const d = ms / 864e5 + 2440587.5 - 2451545, g = (357.529 + .98560028 * d) * RAD, q = 280.459 + .98564736 * d, l = (q + 1.915 * Math.sin(g) + .020 * Math.sin(2 * g)) * RAD, e = (23.439 - 3.6e-7 * d) * RAD;
  const ra = Math.atan2(Math.cos(e) * Math.sin(l), Math.cos(l)) / RAD, star = 280.46061837 + 360.98564736629 * d;
  return { lat: Math.asin(Math.sin(e) * Math.sin(l)) / RAD, lon: ((ra - star) % 360 + 540) % 360 - 180 };
}
/** A place as a direction from the middle of the earth: north is up, longitude 0 points to +x. */
export const unit = (lat, lon) => { const a = lat * RAD, b = lon * RAD; return [Math.cos(a) * Math.cos(b), Math.sin(a), -Math.cos(a) * Math.sin(b)]; };
/** km over the ground between two places. */
export const apart = (a, b) => { const p = unit(...a), q = unit(...b); return Math.acos(Math.min(1, Math.max(-1, p[0] * q[0] + p[1] * q[1] + p[2] * q[2]))) * EARTH; };
/** The date line, as longitude for a latitude: it leaves 180 degrees for Kiribati, Samoa, Tonga and the Bering strait. */
export const LINE = [[90, 180], [75, 180], [68, -169], [65.5, -169], [53, 170], [48, 180], [5.5, 180], [5, -160], [4.5, -150], [-10.5, -150], [-11, -156], [-13, -171.1], [-15.2, -171.1], [-15.6, -172.5], [-45, -172.5], [-51.5, 180], [-90, 180]];
export function dateline(lat) { const u = x => x < 0 ? x + 360 : x; for (let i = 1; i < LINE.length; i++) if (lat >= LINE[i][0]) { const [a, x] = LINE[i - 1], [b, y] = LINE[i], v = u(x) + (u(y) - u(x)) * (a - lat) / (a - b); return v > 180 ? v - 360 : v; } return 180; }
/** Longitude counted from the date line's early side (up to 210) to its late side (down to -190), so that "further west" always means "gets the day later". */
export const unrolled = (lat, lon) => { const l = dateline(lat); return l < 0 ? (lon < l ? lon + 360 : lon) : lon > l + 1e-9 ? lon - 360 : lon; };
const MONTH = ['JAN', 'FEB', 'MAR', 'APR', 'MAY', 'JUN', 'JUL', 'AUG', 'SEP', 'OCT', 'NOV', 'DEC'];
/** What a clock on the wall shows, `off` hours ahead of UTC. */
export function wall(ms, off) { const d = new Date(Math.floor(ms / 1000 + .5) * 1000 + off * 36e5), two = x => String(x).padStart(2, '0'); return { time: `${two(d.getUTCHours())}:${two(d.getUTCMinutes())}`, date: `${d.getUTCDate()} ${MONTH[d.getUTCMonth()]} ${d.getUTCFullYear()}`, year: d.getUTCFullYear() }; }
