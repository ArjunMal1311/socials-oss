// What flies, drops and glows over the map: paper strips, a wall calendar, arrows, planes, ships, smoke, letters, a line that can move. Each throws its shadow on the map.
import * as T from 'three';
import { V, clamp, lerp, ease, NOISE } from './lens.js';
import { at } from './map.js';
import { canvas, strip, leaf, board, rings, cross, plane, jet, ship, warship, letter, shade } from './draw.js';

const RAD = Math.PI / 180, tex = c => { const x = new T.CanvasTexture(c); x.colorSpace = T.SRGBColorSpace; x.anisotropy = 16; return x; }, tone = c => new T.Color(c), glass = { transparent: true, depthTest: false, depthWrite: false, side: T.DoubleSide };
const out = x => 1 - (1 - clamp(x)) ** 3, land = x => { x = clamp(x); return x < .62 ? (x / .62) ** 2 : 1 + .10 * Math.sin((x - .62) / .38 * Math.PI) * (1 - x); };
export const alive = (q, t, a = .16, b = .16) => (q.at <= 0 ? 1 : ease((t - q.at) / a)) * (1 - ease((t - (q.until ?? 1e9)) / b));

/** A flat picture that can stand, lie, curl and glow. */
function sheet(scene, c, order, o = {}) {
  const mat = new T.ShaderMaterial({ uniforms: { map: { value: tex(c) }, k: { value: 1 }, gain: { value: o.gain ?? 1 }, curl: { value: 0 } }, ...glass,
    vertexShader: 'uniform float curl;varying vec2 v;varying float s;void main(){v=uv;vec3 p=position;float q=max(0.,.62-uv.y);p.z+=curl*q*q*1.9;p.y+=curl*q*q*.75;s=curl*q;gl_Position=projectionMatrix*modelViewMatrix*vec4(p,1.);}',
    fragmentShader: 'uniform sampler2D map;uniform float k,gain;varying vec2 v;varying float s;void main(){vec4 c=texture2D(map,v);vec3 q=c.rgb*(1.-.55*clamp(s,0.,1.));if(!gl_FrontFacing)q=mix(q,vec3(.75,.72,.66),.85);gl_FragColor=vec4(q*gain,c.a*k);}' });
  const m = new T.Mesh(o.curl ? new T.PlaneGeometry(1, 1, 1, 24) : new T.PlaneGeometry(1, 1), mat); m.renderOrder = order; m.frustumCulled = false; scene.add(m); return { m, u: mat.uniforms, by: c.height / c.width };
}
const put = (s, p, w, turn = 0, lean = 0, k = 1) => { s.m.visible = k > .003; s.m.position.copy(p); s.m.scale.set(w, w * s.by, w); s.m.rotation.set(lean, 0, turn, 'ZXY'); s.u.k.value = k; };
/** A sheet and its shadow on the map. rise = how high it hangs, in widths of the picture. */
function lifted(scene, c, order, o = {}) { const d = shade(c, o.blur ?? 40), a = sheet(scene, d.c, order - .5), b = sheet(scene, c, order, o); return { b, a, set(p, w, turn, lean, k, rise, eye, dark = .5) { put(b, p.clone().add(V(0, 0, rise * eye.wide)), w, turn, lean, k); put(a, p.clone().add(V(rise * eye.wide * .55, -rise * eye.wide * .75, 0)), w * d.by[0], turn, lean, k * dark); } }; }

const LOOKS = {
  shadow: 'gl_FragColor=vec4(0.,0.,0.,k*on*.5*(1.-smoothstep(.1,1.,y))*smoothstep(0.,.12,v.x));',
  side: 'float q=1.-v.y;gl_FragColor=vec4(a,k*.62*pow(q,1.6)*smoothstep(0.,.18,v.x)*smoothstep(1.,.82,v.x));',
  line: 'float c=1.-smoothstep(.10,.20,y),h=pow(1.-y,2.6),e=smoothstep(0.,.10,v.x)*smoothstep(1.,.90,v.x);gl_FragColor=vec4(mix(a*1.5,b*2.2,c),k*on*e*max(c,h*.85));',
  arrow: 'float c=1.-smoothstep(.36,.50,y),h=pow(1.-y,1.8)*.7,s=.75+.5*smoothstep(.3,1.,sin(v.x*16.-t*15.)*.5+.5),tail=smoothstep(0.,.35,v.x);gl_FragColor=vec4(mix(a*1.5,b*1.9,c*(1.-smoothstep(0.,.42,y)))*s,k*on*tail*max(c,h));',
  wake: 'float q=v.x/max(grow,.01);if(q>1.)discard;float w=smoothstep(.0,1.,q),e=smoothstep(.55,.95,y)*(1.-smoothstep(.95,1.,y))+.5*(1.-smoothstep(0.,.5,y))*(.6+.4*sin(v.x*260.));gl_FragColor=vec4(vec3(.85,.95,.97),k*e*w*w*.62);',
  trail: 'float q=v.x/max(grow,.01);if(q>.985)discard;gl_FragColor=vec4(vec3(1.),k*.42*q*q*(1.-smoothstep(.2,1.,y)));',
};
/** A band along a line of points. It grows from its start to its end. */
function band(scene, order, look, a = '#ff8a00', b = '#fff2a0') {
  const n = 80, g = new T.BufferGeometry(), pos = new Float32Array((n + 1) * 6), uv = new Float32Array((n + 1) * 4), ix = []; for (let i = 0; i <= n; i++) { uv.set([i / n, 0, i / n, 1], i * 4); if (i < n) ix.push(i * 2, i * 2 + 1, i * 2 + 2, i * 2 + 2, i * 2 + 1, i * 2 + 3); } g.setIndex(ix); g.setAttribute('position', new T.BufferAttribute(pos, 3)); g.setAttribute('uv', new T.BufferAttribute(uv, 2));
  const mat = new T.ShaderMaterial({ uniforms: { a: { value: tone(a) }, b: { value: tone(b) }, grow: { value: 1 }, k: { value: 1 }, t: { value: 0 } }, ...glass, vertexShader: 'varying vec2 v;void main(){v=uv;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}', fragmentShader: `uniform vec3 a,b;uniform float grow,k,t;varying vec2 v;void main(){float y=abs(v.y*2.-1.),on=step(v.x,grow);${LOOKS[look]}}` });
  const m = new T.Mesh(g, mat); m.renderOrder = order; m.frustumCulled = false; scene.add(m);
  return { m, u: mat.uniforms, trace(f, w, side = 0) { let q = f(0); for (let i = 0; i <= n; i++) { const p = f(i / n), r = i < n ? f((i + 1) / n) : p.clone().multiplyScalar(2).sub(q), l = Math.hypot(r.x - p.x, r.y - p.y) || 1, x = -(r.y - p.y) / l, y = (r.x - p.x) / l, W = typeof w === 'function' ? w(i / n) : w; if (side) pos.set([p.x, p.y, 0, p.x + side * W, p.y, 0], i * 6); else pos.set([p.x + x * W, p.y + y * W, p.z, p.x - x * W, p.y - y * W, p.z], i * 6); q = p; } g.attributes.position.needsUpdate = true; } };
}
/** The way from a to b: a bow over the map, and as high as the bow is wide. */
const way = (q, eye) => { const a = at(q.from), b = at(q.to); a.x += eye.wrap(a.x); b.x += 360 * Math.round((a.x - b.x) / 360); const d = b.clone().sub(a), l = Math.hypot(d.x, d.y), c = a.clone().add(b).multiplyScalar(.5).add(V(-d.y, d.x).multiplyScalar(q.bow ?? .2)); return (u, high = 1) => V(lerp(lerp(a.x, c.x, u), lerp(c.x, b.x, u), u), lerp(lerp(a.y, c.y, u), lerp(c.y, b.y, u), u), Math.sin(Math.PI * clamp(u)) * l * .16 * high); };

const kinds = {
  strips(q, scene, unit) { const c = lifted(scene, strip(q), 30 + (q.above ?? 0)), side = q.side ?? 1; return (t, eye) => { const k = alive(q, t, .12, .14), u = q.at <= 0 ? 1 : out((t - q.at) / .30), w = q.size * unit, gone = ease((t - (q.until ?? 1e9)) / .2), p = eye.near(q, unit).add(V(side * (1 - u) * unit * .9 + (t - q.at) * unit * .004, (1 - u) * unit * .15 + gone * unit * .5, 0)); c.set(p, w * (1 + .12 * (1 - u)), ((q.turn ?? 0) + (1 - u) * side * -16 + (t - q.at) * .25) * RAD + eye.turn, 0, k, .028 + .05 * (1 - u), eye); }; },
  flyers(q, scene, unit) { const c = lifted(scene, q.leaf ? leaf(q.leaf) : strip(q), 34, { curl: 1 }); return (t, eye) => { const r = clamp((t - q.at) / (q.until - q.at)), u = r <= 0 || r >= 1 ? r : .5 + .5 * lerp((2 * r - 1) ** 3, 2 * r - 1, .38), w = q.size * unit, p = eye.near({ spot: q.spot, shift: q.from }, unit).lerp(eye.near({ spot: q.spot, shift: q.to }, unit), u); c.b.u.curl.value = .10 + .09 * Math.sin(t * 5); c.set(p, w, lerp(q.turn ?? -20, q.turned ?? 18, u) * RAD + eye.turn, 0, u > 0 && u < 1 ? 1 : 0, .07, eye, .45); }; },
  calendars(q, scene, unit) {
    const back = lifted(scene, board(), 40), n = q.leaves.length, pages = q.leaves.map((l, i) => ({ s: sheet(scene, leaf(l), 41 + (n - i) * .1, { curl: 1 }), l })), top = sheet(scene, rings(), 43), [mc, mg] = canvas(720, 760), mark = sheet(scene, mc, 42.5); let was = -1;
    return (t, eye) => {
      const u = q.at <= 0 ? 1 : land((t - q.at) / .34), k = alive(q, t, .10, .16), gone = ease((t - (q.until ?? 1e9)) / .2), w = q.size * unit, turn = (q.turn ?? -3) * RAD + eye.turn, lean = eye.tilt * (q.stand ?? .8), foot = eye.near(q, unit), up = V(0, Math.cos(lean), Math.sin(lean)).applyAxisAngle(V(0, 0, 1), turn), right = V(Math.cos(turn), Math.sin(turn), 0), size = w * (1 + .55 * (1 - Math.min(1, u))) * (1 - .15 * gone), mid = foot.clone().addScaledVector(up, size * .56);
      put(back.b, mid, size, turn, lean, k); put(back.a, foot.clone().add(V(w * .16, w * .50, 0)), w * 1.25, turn, 0, k * .5); const face = mid.clone().addScaledVector(up, -size * .035), wide = size * .925;
      pages.forEach(({ s, l }, i) => { const go = l.goes ?? 1e9, f = clamp((t - go) / (l.long ?? .62)), g = f * f, p = face.clone().addScaledVector(right, size * (g * 1.5 + f * .1) * (l.side ?? 1)).addScaledVector(up, size * (.55 * Math.sin(f * 2.2) - .75 * g)).add(V(0, 0, size * .8 * f)); s.u.curl.value = Math.min(1.5, Math.max(0, (t - go + .22) / .22) * .55 + f * 1.5); put(s, p, wide * (1 + .25 * f), turn - f * 1.9 * (l.side ?? 1), lean - f * .7, f >= 1 ? 0 : k); s.m.renderOrder = f > 0 ? 44 : 41 + (n - i) * .1; });
      const c = pages.find(p => p.l.cross !== undefined), x = c ? clamp((t - c.l.cross) / .34) : 0; if (x > 0 && t < (c.l.goes ?? 1e9) - .02) { if (x !== was) { mg.clearRect(0, 0, 720, 760); cross(mg, 720, 760, x); mark.u.map.value.needsUpdate = true; was = x; } put(mark, face, wide, turn, lean, k); } else mark.m.visible = false;
      put(top, mid.clone().addScaledVector(up, size * .505), size, turn, lean, k);
    };
  },
  words(q, scene, unit) {
    const glow = (q.style ?? 'glow') === 'glow', L = [...q.says].map(c => c === ' ' ? { w: .34 } : { ...letter(c, q.style ?? 'glow', q.tone || '#ffc400') }); let x = 0; for (const l of L) { l.x = x + l.w / 2; x += l.w + (glow ? .01 : .10); if (l.c) { const d = shade(l.c, 40); l.d = sheet(scene, d.c, 49.4); l.s = sheet(scene, l.c, 50); l.s.u.gain.value = glow ? 1.45 : 1; l.k = d.by[0]; } }
    return (t, eye) => { const h = q.size * unit * (1 + .012 * (t - q.at)), turn = (q.turn ?? 0) * RAD + eye.turn, lean = eye.tilt * .55 + (q.lean ?? 0) * RAD, base = eye.near(q, unit), right = V(Math.cos(turn), Math.sin(turn), 0), gone = 1 - ease((t - (q.until ?? 1e9)) / .15); L.forEach((l, i) => { if (!l.s) return; const s = t - q.at - i * (q.by ?? .045), u = q.at <= 0 ? 1 : land(s / .30), k = (q.at <= 0 ? 1 : clamp(s / .08)) * gone, p = base.clone().addScaledVector(right, (l.x - x / 2) * h), z = 1 + 1.5 * (1 - Math.min(1, u)); put(l.s, p.clone().add(V(0, (1 - Math.min(1, u)) * unit * .10, 0)), l.full[0] * h * z, turn, lean, k); put(l.d, p.clone().add(V(.10 * h, -.16 * h, 0)), l.full[0] * h * l.k, turn, 0, k * (glow ? .55 : .6)); }); };
  },
  arrows(q, scene) {
    const d = band(scene, 20, 'shadow'), a = band(scene, 21, 'arrow', q.tone, q.core), [hc, g] = canvas(256, 256), tip = (...p) => { g.beginPath(); p.forEach(([x, y], i) => g[i ? 'lineTo' : 'moveTo'](x, y)); g.closePath(); g.fill(); }; g.shadowColor = g.fillStyle = q.tone || '#ff8a00'; g.shadowBlur = 40; for (let i = 0; i < 2; i++) tip([128, 34], [222, 206], [128, 160], [34, 206]); g.shadowBlur = 0; g.fillStyle = q.core || '#ffd94a'; tip([128, 72], [190, 184], [128, 146], [66, 184]); const head = sheet(scene, hc, 22, { gain: 1.5 });
    return (t, eye) => { const f = way(q, eye), k = alive(q, t, .05, .2), u = ease((t - q.at) / (q.long ?? .5)), w = (q.size ?? .02) * eye.wide; for (const b of [a, d]) { b.m.visible = k > .003; b.u.grow.value = u; b.u.k.value = k; b.u.t.value = t; } a.trace(f, i => w * (.35 + .65 * i)); d.trace(i => f(i, 0).add(V(w * 1.3, -w * 1.9, 0)), i => w * (.5 + .8 * i)); const p = f(u), o = f(Math.max(0, u - .02)); put(head, p, w * 6.4, Math.atan2(p.y - o.y, p.x - o.x) - Math.PI / 2, 0, k * clamp(u * 8)); };
  },
  movers(q, scene) {
    const boat = /ship/.test(q.is), pic = { plane, jet, ship, warship }[q.is]; if (!pic) throw new Error(`movers: there is no "${q.is}". There are plane, jet, ship, warship`); const trail = band(scene, 19, boat ? 'wake' : 'trail'), c = lifted(scene, pic(), boat ? 23 : 26, { blur: boat ? 14 : 30 });
    return (t, eye) => { const f = way({ bow: 0, ...q }, eye), k = alive(q, t, .1, .15), u = clamp(lerp(q.start ?? 0, 1, (t - q.at) / (q.until + .2 - q.at))), w = q.size * eye.wide, p = f(u, boat ? 0 : .8), o = f(Math.max(0, u - .01), 0), n = f(Math.min(1, u + .01), 0), turn = Math.atan2(n.y - o.y, n.x - o.x) - Math.PI / 2; c.set(p, w, turn, 0, k, boat ? .004 : .045, eye, boat ? .6 : .5); trail.m.visible = k > .003; trail.u.grow.value = u; trail.u.k.value = k; trail.trace(i => f(i, boat ? 0 : .8), boat ? i => w * (.35 + 1.9 * clamp((u - i) * 3.2)) : w * .07); };
  },
  /** Smoke that stands over a place and leans with the wind; its foot can glow. */
  smokes(q, scene, unit) {
    const mat = new T.ShaderMaterial({ uniforms: { t: { value: 0 }, k: { value: 1 }, up: { value: 1 }, fire: { value: q.fire ?? 1 }, seed: { value: q.seed ?? 1 } }, ...glass, vertexShader: 'varying vec2 v;void main(){v=uv;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',
      fragmentShader: NOISE + 'uniform float t,k,up,fire,seed;varying vec2 v;void main(){float base=v.y-.09,fall=max(0.,base)/.91,y=fall/max(up,.02);if(y>1.)discard;float a=fbm(vec3(v.x*3.+seed,v.y*3.4-t*.75,t*.22)),b=fbm(vec3(v.x*8.+a*2.2,v.y*8.5-t*1.5,seed+t*.35));float mid=.30+.38*v.y*v.y+(a-.5)*.30*v.y,w=.06+.27*pow(v.y,.75),x=abs(v.x-mid)/w,d=(1.-smoothstep(.25,1.05,x+(b-.5)*1.25))*smoothstep(0.,.035,base)*(1.-smoothstep(.45,1.,y+(b-.5)*.35));float lit=clamp((b-.30)*1.9+(mid-v.x)/w*.22,0.,1.);vec3 c=mix(vec3(.010,.009,.010),vec3(.115,.105,.100),lit);float hot=exp(-fall*16.)*fire*(.5+.8*b)*(.86+.14*sin(t*23.+seed*5.));c+=vec3(1.6,.42,.05)*hot;vec2 e=vec2(v.x-.30,base)*vec2(8.5,base<0.?27.:11.);float halo=exp(-dot(e,e))*fire*.8;d=min(1.,d*1.15);gl_FragColor=vec4((c*d+vec3(1.8,.62,.10)*halo*(1.-d*.6))/max(d+halo*(1.-d*.6),.001),k*clamp(d+halo*(1.-d*.6),0.,1.));}' });
    const m = new T.Mesh(new T.PlaneGeometry(1, 1), mat); m.renderOrder = 27; m.frustumCulled = false; const [sc, g] = canvas(256, 256), r = g.createRadialGradient(128, 128, 0, 128, 128, 128); r.addColorStop(0, 'rgba(0,0,0,.9)'); r.addColorStop(1, 'rgba(0,0,0,0)'); g.fillStyle = r; g.fillRect(0, 0, 256, 256); const s = sheet(scene, sc, 26.5); scene.add(m);
    return (t, eye) => { const u = q.at <= 0 ? 1 : out((t - q.at) / 1.3), h = q.size * unit, k = alive(q, t, .15, .25), p = eye.near(q, unit), lean = eye.tilt * .9; m.visible = k > .003; m.scale.set(h * .8, h, 1); m.rotation.set(lean, 0, eye.turn, 'ZXY'); m.position.copy(p).add(V(h * .16, h * .41, h * .1)); mat.uniforms.t.value = t; mat.uniforms.k.value = k; mat.uniforms.up.value = u; put(s, p.clone().add(V(h * .22, -h * .04, 0)), h * .75 * u, 0, 0, k * .55); };
  },
  lines(q, scene) {
    const sides = q.sides ? q.sides.map(c => band(scene, 15, 'side', c)) : [], a = band(scene, 24, 'line', q.tone || '#ff2a1c', q.core || '#ffe9d8'), curve = p => new T.CatmullRomCurve3(p.map(x => at(x)), false, 'centripetal'), A = curve(q.path), B = q.moved ? curve(q.moved) : A;
    return (t, eye) => { const k = alive(q, t, .1, .2), x = eye.wrap(A.points[0].x), j = q.moved ? (t - q.jumps) / (q.long ?? .7) : 0, spring = u => { u = clamp(u); return u >= 1 ? 1 : 1 - Math.exp(-6.5 * u) * Math.cos(u * 10) * (1 - u); }, f = u => { const p = A.getPoint(u).lerp(B.getPoint(u), spring(j * 1.25 - Math.abs(u - .5) * .45)); p.x += x; return p; }; a.m.visible = k > .003; a.u.k.value = k; a.u.grow.value = q.at <= 0 ? 1 : ease((t - q.at) / .45); a.trace(f, (q.size ?? .03) * eye.wide); sides.forEach((s, i) => { s.m.visible = k > .003; s.u.k.value = k * (q.wash ?? .6); s.trace(f, eye.wide * .75, i ? 1 : -1); }); };
  },
};
/** Everything above from the scene file -> pose(t, eye) */
export function things(film, scene, wideAt) { const all = Object.keys(kinds).flatMap(kind => (film[kind] || []).map(q => { const from = new Set(scene.children), pose = kinds[kind](q, scene, wideAt(q.settled ?? Math.min(q.until ?? 1e9, q.at + .7))), mine = scene.children.filter(c => !from.has(c)); return (t, eye) => { if (t < q.at || t > (q.until ?? 1e9) + .4) { for (const m of mine) m.visible = false; return; } pose(t, eye); }; })); return (t, eye) => { for (const f of all) f(t, eye); }; }
