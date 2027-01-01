// Models for one film only: four rockets that stand on the plain. Metres, the foot at y = 0, straight up. A model may keep parts out of its size with userData.size = false: here the pad it stands on.
import * as T from 'three';
import { lerp } from 'kit/lens.js';
import { put, mat, dressed, turned, rod, ball, tube, wing, soft, LINES } from 'kit/stuff.js';

const TAU = Math.PI * 2, metal = (key, color, rough = .35, o = {}) => dressed(mat(color, rough, { metalness: .85, ...o }), 'r-' + key, { color: 'float w=fbm(own*3.);diffuseColor.rgb*=.75+.5*w;', rough: 'roughnessFactor+=.22*(w-.5);' });
/** Painted tank wall, r metres thick: rings and long seams, rivets, streaks that run down. extra: more code with y (height), a (angle), arc (metres around), black, soot, rib. */
const wall = (key, r, color, extra = '', o = {}) => dressed(new T.MeshPhysicalMaterial({ color, roughness: .42, clearcoat: .45, clearcoatRoughness: .3, envMapIntensity: .9 }), 'wall-' + key, { head: LINES + `float quart(float a,float n){return smoothstep(-.02,.02,sin(a*n));}float mid(float y,float a,float b){return smoothstep(a-.03,a+.03,y)*(1.-smoothstep(b-.03,b+.03,y));}`,
  color: `float y=own.y,a=atan(own.x,own.z),arc=a*${r.toFixed(2)},black=0.,soot=0.,rib=0.;float ring=seam(y,${(o.ring ?? 3).toFixed(2)},${(.004 * r + .006).toFixed(3)}),long_=seam(arc,${(TAU * r / (o.plates ?? 8)).toFixed(4)},.012);float w=fbm(vec3(arc*.5,y*.09,2.)),w2=fbm(vec3(arc*2.6,y*.35,5.)),pin=smoothstep(.5,.9,noise(vec3(arc*9.,y*9.,1.)))*seam(y+.12,${(o.ring ?? 3).toFixed(2)},.05);
    ${extra}
    float ribs=rib*(.5+.5*sin(a*${(o.ribs ?? 180).toFixed(1)}))*clamp(${(r * .10).toFixed(3)}/(fwidth(arc)*6.+1e-5),0.,1.);diffuseColor.rgb=mix(diffuseColor.rgb,vec3(.018,.019,.022),black);diffuseColor.rgb*=.86+.20*w+.06*w2;diffuseColor.rgb*=1.-.26*ribs;
    diffuseColor.rgb*=1.-.34*max(ring,long_*.7)-.14*pin;diffuseColor.rgb=mix(diffuseColor.rgb,vec3(.10,.085,.07),clamp(soot,0.,1.));`,
  rough: 'roughnessFactor=clamp(roughnessFactor+.18*(w2-.5)+.25*soot,.08,1.);', normal: `normal=bump(-vViewPosition,normal,-max(ring,long_)*.012+ribs*${(o.deep ?? .05).toFixed(3)}+w2*.004,1.);` });
/** A tube of revolution from [radius, height] rows with hard corners between the pieces. */
const stack = (g, skin, rows, n = 96) => { for (let i = 0; i < rows.length - 1; i++) put(g, turned([rows[i], [lerp(rows[i][0], rows[i + 1][0], .5), lerp(rows[i][1], rows[i + 1][1], .5)], rows[i + 1]], n, 0), skin); };
const bell = (r, h) => turned([[r * .30, h], [r * .34, h * .86], [r * .62, h * .56], [r * .86, h * .24], [r, 0], [r * .95, .02 * h], [r * .80, h * .26], [r * .56, h * .56], [r * .2, h * .84]], 40, 60);
/** The pad: old concrete with a steel ring. It is not part of the rocket. */
function pad(g, r, h) {
  const q = new T.Group(); q.userData.size = false; g.add(q); const c = dressed(mat('#8d877e', .92), 'pad', { head: LINES, color: 'float w=fbm(own*.8),w2=fbm(own*5.);diffuseColor.rgb*=.62+.5*w+.25*w2;diffuseColor.rgb*=1.-.4*seam(own.x,3.2,.03)-.4*seam(own.z,3.2,.03);diffuseColor.rgb=mix(diffuseColor.rgb,vec3(.10,.09,.08),smoothstep(1.,.2,length(own.xz)/' + (r * .8).toFixed(2) + ')*.75);', normal: 'normal=bump(-vViewPosition,normal,w2*.02,1.);' });
  const side = turned([[r * 1.12, -h], [r * 1.04, -h * .45], [r, -h * .40]], 8, 0), top = new T.CircleGeometry(r, 8); top.rotateX(-Math.PI / 2); put(q, side, c); put(q, top.rotateY(Math.PI / 2 * 0 + Math.PI / 8 * 0), c, 0, -h * .40, 0);
  const s = metal('ring', '#6a6c70', .5); for (let i = 0; i < 4; i++) { const a = (i + .5) * TAU / 4; put(q, soft(r * .16, h * .52, r * .16, .02), s, Math.sin(a) * r * .52, -h * .15, Math.cos(a) * r * .52).rotation.y = a; } return q;
}
/** A lattice tower of steel tubes from y0 to y1. */
function lattice(g, m, y0, y1, w0, w1, n, t) { const at = (i, k) => { const a = (i + .5) * TAU / 4, w = lerp(w0, w1, k); return [Math.sin(a) * w, lerp(y0, y1, k), Math.cos(a) * w]; }; for (let i = 0; i < 4; i++) { put(g, tube([at(i, 0), at(i, 1)], t, 8, 2), m); for (let j = 0; j < n; j++) { put(g, tube([at(i, j / n), at(i + 1, (j + 1) / n)], t * .7, 6, 2), m); put(g, tube([at(i + 1, j / n), at(i, (j + 1) / n)], t * .7, 6, 2), m); put(g, tube([at(i, (j + 1) / n), at(i + 1, (j + 1) / n)], t * .7, 6, 2), m); } } }
const fins = (g, m, n, [r, y0, y1, out, low, high], thick, turn = 0) => { for (let i = 0; i < n; i++) { const F = wing([{ x: r * .9, y: 0, lead: y1, chord: y1 - y0, thick, camber: 0 }, { x: r + out, y: 0, lead: high, chord: high - low, thick: thick * .8, camber: 0 }], 24); F.rotateX(-Math.PI / 2); put(g, F, m).rotation.y = turn + i * TAU / n; } };

// ---------------------------------------------------------------- the first one with liquid fuel, 1926: a motor on top, two thin pipes, the tanks below. 10 feet
function first() {
  const g = new T.Group(), iron = metal('iron', '#5d5a57', .42), brass = metal('brass', '#a8793a', .34), tin = metal('tin', '#a9adae', .30), pipe = metal('pipe', '#8a8d90', .32), wood = dressed(mat('#6d4a2c', .7), 'r-wood', { color: 'float w=noise(own*vec3(60.,5.,60.));diffuseColor.rgb*=.6+.8*w;' });
  put(g, turned([[.001, 3.02], [.018, 3.01], [.030, 2.96], [.052, 2.90], [.058, 2.84], [.058, 2.66], [.050, 2.60], [.022, 2.555], [.020, 2.53], [.042, 2.36], [.056, 2.24], [.052, 2.24], [.018, 2.50]], 48, 90), iron); for (const y of [2.86, 2.64]) put(g, new T.TorusGeometry(.060, .006, 10, 40), brass, 0, y, 0).rotation.x = Math.PI / 2;
  put(g, turned([[.001, 1.37], [.03, 1.35], [.105, 1.20], [.106, 1.19], [.03, 1.20]], 48, 40), tin);                     // a cap that keeps the flame off the tanks
  for (const [y0, y1, r, m] of [[.62, 1.12, .085, tin], [.10, .54, .085, tin]]) { put(g, turned([[.001, y0], [r * .7, y0 + .008], [r, y0 + .04], [r, y0 + .06], [r, y1 - .06], [r, y1 - .04], [r * .7, y1 - .008], [.001, y1]], 56, 90), m); for (const y of [y0 + .05, lerp(y0, y1, .5), y1 - .05]) put(g, new T.TorusGeometry(r + .001, .0035, 8, 48), brass, 0, y, 0).rotation.x = Math.PI / 2; }
  for (const s of [-1, 1]) { put(g, tube([[s * .055, 2.80, 0], [s * .135, 2.86, 0], [s * .155, 2.70, 0], [s * .155, 2.0, 0], [s * .155, 1.25, 0], [s * .150, s > 0 ? .95 : .45, 0], [s * .10, s > 0 ? .86 : .32, 0], [s * .07, s > 0 ? .86 : .32, 0]], .0105, 12, 10), pipe); for (const y of [2.62, 1.9, 1.3]) put(g, ball(.018, 18), brass, s * .155, y, 0); }
  put(g, rod(.006, .006, .31, 12), pipe, 0, 1.9, 0).rotation.z = Math.PI / 2; put(g, rod(.05, .06, .10, 28), iron, 0, .05, 0);
  // the frame it was started from
  const q = new T.Group(); q.userData.size = false; g.add(q); for (const s of [-1, 1]) for (const z of [-1, 1]) put(q, tube([[s * .62, 0, z * .42], [s * .30, 1.72, z * .10]], .017, 12, 2), pipe); for (const s of [-1, 1]) { put(q, tube([[s * .62, .02, -.42], [s * .62, .02, .42]], .015, 10, 2), pipe); put(q, tube([[s * .40, 1.18, -.20], [s * .40, 1.18, .20]], .012, 10, 2), pipe); } for (const z of [-1, 1]) put(q, tube([[-.30, 1.72, z * .10], [.30, 1.72, z * .10]], .015, 10, 2), pipe);
  put(q, soft(.52, .05, .34, .01), wood, 0, -.024, 0); return { group: g, sound: '', bob: 0 };
}

// ---------------------------------------------------------------- 1961: one person on a black and white pencil. 25.4 m with the red tower
function redstone() {
  const g = new T.Group(), R = .89, red = dressed(mat('#b3261a', .45, { clearcoat: .4 }), 'r-red', { color: 'diffuseColor.rgb*=.75+.5*fbm(own*4.);' }), dark = metal('dark', '#33363b', .5);
  const skin = wall('redstone', R, '#e9e7e1', 'black=max(mid(y,3.1,5.0)*quart(a,2.),max(mid(y,14.6,16.3)*(1.-quart(a,2.)),mid(y,16.3,16.55)));', { ring: 1.55, plates: 4 });
  stack(g, skin, [[R * 1.02, .75], [R * 1.02, 2.9], [R, 3.1], [R, 16.6], [R, 17.9]]); put(g, bell(.52, 1.1), dark); fins(g, skin, 4, [R, .55, 4.1, .95, .35, 1.7], .055, TAU / 8); fins(g, dark, 4, [R, .35, .62, .62, .32, .6], .05, TAU / 8);
  const hull = wall('capsule', 1, '#1b1c1f', 'rib=mid(y,18.45,20.3);diffuseColor.rgb*=1.+.5*w2;float pane=box(vec2(arc,y-19.6),vec2(.15,.20),.04);diffuseColor.rgb=mix(diffuseColor.rgb,vec3(.03,.05,.09),pane);', { ring: .62, plates: 12, ribs: 96, deep: .012 });
  stack(g, hull, [[R, 17.9], [.95, 18.45], [.42, 20.35], [.40, 20.9], [.36, 21.0], [.34, 21.55], [.16, 21.65]]); lattice(g, red, 21.45, 23.35, .34, .20, 4, .026);
  put(g, turned([[.001, 23.30], [.20, 23.34], [.205, 23.4], [.205, 24.6], [.20, 24.66], [.10, 24.8], [.05, 24.9], [.035, 25.35], [.001, 25.41]], 40, 90), red); for (let i = 0; i < 3; i++) { const a = i * TAU / 3, m = put(g, bell(.085, .36), dark, Math.sin(a) * .26, 23.02, Math.cos(a) * .26); m.rotation.set(Math.cos(a) * -.35, 0, Math.sin(a) * .35); }
  put(g, tube([[R + .05, 3.2, 0], [R + .05, 17.6, 0]], .05, 8, 2), skin); pad(g, 3.6, 1.0); return { group: g, sound: '', bob: 0 };
}

// ---------------------------------------------------------------- the one that lands again: soot from earlier flights, folded legs, fins like waffles. 70 m
function lander() {
  const g = new T.Group(), R = 1.83, dark = metal('dark9', '#26282c', .45), black = wall('leg9', 1, '#15171a', 'diffuseColor.rgb*=1.+.6*w2;', { ring: 2.4, plates: 3 }), grid = metal('grid', '#8b8782', .4);
  const skin = wall('lander', R, '#eeece7', 'black=max(mid(y,.0,2.9),mid(y,41.2,47.6));float run=fbm(vec3(a*7.,y*.05,3.));soot=(.80*smoothstep(34.,6.,y)*smoothstep(.30,.75,run+.25*smoothstep(20.,3.,y))+.55*smoothstep(26.,41.,y)*smoothstep(.45,.8,run))*step(y,41.2)*.62;', { ring: 4.4, plates: 4 });
  stack(g, skin, [[R * .98, 1.05], [R, 2.9], [R, 41.2], [R, 47.6], [R, 56.6], [2.6, 57.9]]); put(g, turned([[2.6, 57.9], [2.6, 58.1], [2.6, 63.0], [2.56, 64.6], [2.28, 66.6], [1.72, 68.2], [.95, 69.4], [.35, 69.85], [.001, 69.95]], 96, 90), wall('nose9', 2.6, '#f0efea', 'long_*=.3;', { ring: 5.9, plates: 2 }));
  for (let i = 0; i < 9; i++) { const a = i * TAU / 8, r = i < 8 ? 1.32 : 0; put(g, bell(.46, 1.25), dark, Math.sin(a) * r, 0, Math.cos(a) * r); } put(g, turned([[.001, 1.0], [R * .97, 1.0], [R * .98, 1.1]], 64, 0), dark);
  for (let i = 0; i < 4; i++) { const a = (i + .5) * TAU / 4, q = new T.Group(); q.rotation.y = a; g.add(q); const L = put(q, turned([[.001, 0], [.62, .15], [.74, .8], [.60, 4.4], [.36, 8.2], [.12, 10.2], [.001, 10.5]], 24, 60), black, 0, 1.5, R - .02); L.scale.z = .42; const f = new T.Group(); f.position.set(0, 45.4, R); q.add(f);
    for (let k = 0; k < 6; k++) { put(f, soft(1.30, .05, .20, .008), grid, 0, -.62 + k * .25, .30); put(f, soft(.05, 1.30, .20, .008), grid, -.62 + k * .25, 0, .30); } put(f, rod(.12, .14, .5, 20), dark, 0, 0, .08).rotation.x = Math.PI / 2; }
  put(g, soft(.34, 38, .16, .03), skin, 0, 22, R + .02); pad(g, 7.5, 2.0); return { group: g, sound: '', bob: 0 };
}

// ---------------------------------------------------------------- the one that went to the moon, 1967 to 1973: 110.6 m
function moon() {
  const g = new T.Group(), R = 5.03, r = 3.3, dark = metal('darkV', '#3a3531', .42), silver = metal('silver', '#c9ccd0', .22), white = mat('#ecebe6', .5);
  const low = wall('stage1', R, '#eeede8', 'black=max(mid(y,4.6,13.4)*quart(a,2.),max(mid(y,21.2,26.4)*(1.-quart(a,2.)),mid(y,38.4,42.)*quart(a,2.)));rib=max(max(mid(y,21.2,26.4),mid(y,38.4,42.)),mid(y,4.6,9.));', { ring: 2.9, plates: 4, ribs: 216, deep: .06 });
  const next = wall('stage2', R, '#f1f0ec', 'black=mid(y,46.2,47.1);rib=max(mid(y,42.,46.2),mid(y,62.6,66.9));', { ring: 2.45, plates: 4, ribs: 216, deep: .05 });
  const top = wall('stage3', r, '#f1f0ec', 'black=max(mid(y,73.4,76.2)*quart(a,2.),mid(y,84.7,85.7));rib=max(mid(y,66.9,73.4),mid(y,82.,84.7));', { ring: 2.2, plates: 4, ribs: 144, deep: .04 });
  stack(g, low, [[R, 3.6], [R, 13.4], [R, 42]]); stack(g, next, [[R, 42], [R, 66.9]]); stack(g, top, [[R, 66.9], [r, 73.2], [r, 85.7], [1.96, 94.2]]);
  fins(g, low, 4, [R, 3.7, 9.4, 2.7, 3.6, 5.6], .07, TAU / 8); for (let i = 0; i < 4; i++) { const a = (i + .5) * TAU / 4, c = put(g, turned([[1.75, 2.9], [1.72, 4.4], [1.2, 8.2], [.35, 12.6], [.02, 13.4]], 48, 60), low, Math.sin(a) * (R - .55), 0, Math.cos(a) * (R - .55)); c.scale.setScalar(1); put(g, bell(1.80, 5.2), dark, Math.sin(a) * (R - .55), 0, Math.cos(a) * (R - .55)); } put(g, bell(1.80, 5.2), dark); put(g, turned([[.001, 4.0], [R * .98, 4.0], [R, 3.6]], 64, 0), dark);
  put(g, turned([[1.96, 94.2], [1.96, 94.4], [1.96, 100.4], [1.96, 100.5]], 72, 0), dressed(silver.clone(), 'service', { head: LINES, color: 'float a=atan(own.x,own.z);diffuseColor.rgb*=.8+.35*fbm(own*1.4);diffuseColor.rgb*=1.-.4*max(seam(a,1.0472,.004),seam(own.y,2.05,.015));diffuseColor.rgb=mix(diffuseColor.rgb,vec3(.9),step(abs(own.y-97.6),1.1)*step(.6,sin(a*4.)));' }));
  put(g, turned([[1.96, 100.5], [1.90, 100.75], [.62, 103.3], [.30, 103.7], [.001, 103.8]], 72, 60), wall('command', 1.9, '#e6e5e0', '', { ring: .9, plates: 6 })); lattice(g, white, 102.7, 106.0, .74, .34, 4, .05);
  put(g, turned([[.001, 105.9], [.52, 105.95], [.36, 106.5], [.33, 106.6], [.33, 109.4], [.30, 109.6], [.14, 110.3], [.05, 110.5], [.001, 110.62]], 44, 90), white); for (const y of [44.2]) for (let i = 0; i < 8; i++) { const a = (i + .5) * TAU / 8, q = put(g, turned([[.001, 2.4], [.20, 2.0], [.28, 1.6], [.28, -1.6], [.20, -1.8]], 20, 40), white, Math.sin(a) * (R + .22), y, Math.cos(a) * (R + .22)); q.castShadow = true; }
  put(g, soft(.8, 34, .5, .08), low, 0, 24, R + .1); pad(g, 15, 3.2); return { group: g, sound: '', bob: 0 };
}
export const MODELS = { first, redstone, lander, moon };
