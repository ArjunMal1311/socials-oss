// What the browser is asked for: start(shot, w, h, samples) builds one shot, frame(t) gives one picture of it.
import { studio } from './lens.js';
import * as table from './shots/table.js';
import * as maps from './shots/maps.js';
import * as dark from './shots/dark.js';
import * as places from './shots/places.js';
export const SHOTS = { ...table.SHOTS, ...maps.SHOTS, ...dark.SHOTS, ...places.SHOTS };
const canvas = document.getElementById('gl'); let S, set, n = 16;
async function picture(url) { const i = new Image(); i.src = url; await i.decode(); return i; }
window.start = async (shot, w, h, samples) => {
  await Promise.all(['400 40px Poster', '500 40px Hand', '700 40px Hand', '40px Script', '400 40px News', '900 40px News', '500 40px Mono', '400 40px Book', '600 40px Book', 'italic 400 40px Book'].map(f => document.fonts.load(f)));
  S = studio(canvas, w, h); n = samples; S.picture = picture; S.SHOTS = SHOTS;
  if (!SHOTS[shot.kind]) throw new Error(`there is no shot called ${shot.kind}`);
  set = await SHOTS[shot.kind](S, shot); return true;
};
window.frame = (t, quality = .94) => { S.shoot(set, t, n); return canvas.toDataURL('image/jpeg', quality).split(',')[1]; };
window.loaded = true;
