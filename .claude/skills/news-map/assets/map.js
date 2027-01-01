// The flat map: a satellite picture seen from above, with sharp coasts, painted shallow water, and countries filled with their flag.
// One unit = one degree of longitude. x runs east, y runs north on a Mercator map, z comes towards the camera.
import * as T from 'three';
import { NOISE, V, clamp, ease } from './lens.js';
import { canvas, flag } from './draw.js';
import { island } from './islands.js';
const RAD = Math.PI / 180, EARTH = 6371;
export const north = lat => Math.log(Math.tan(Math.PI / 4 + lat * RAD / 2)) / RAD;
export const at = ([lat, lon], z = 0) => V(lon, north(lat), z);
const HIGH = 285.12, LOW = 116.17;                                             // the picture runs from 75 south to 84 north: so many units tall, so many of them south of the equator

const GROUND = NOISE + `
uniform sampler2D pic,form,isle,f0,f1;uniform vec4 spot;uniform vec4 r0,r1;uniform vec3 g0,g1;uniform float has,land,rise,near;varying vec2 m;
float lat(float y){return degrees(2.*atan(exp(radians(y)))-1.5707963);}
vec3 water(vec2 p,vec3 raw,float d){float b=smoothstep(.10,.60,raw.b),q=fbm(vec3(p*.55,1.)),q2=fbm(vec3(p*3.1,4.));vec3 c=mix(vec3(.022,.200,.300),vec3(.060,.375,.480),clamp(b*1.05+(q-.5)*.34,0.,1.));float s=smoothstep(-5.,-.2,d+(q-.5)*3.);c=mix(c,vec3(.170,.520,.570),max(s*.62,smoothstep(.62,1.,b)*.75)*(.72+.5*q2));c=mix(c,vec3(.115,.560,.590)*(.86+.28*q),near*smoothstep(.50,.86,raw.b)*.80);c*=mix(1.,.50+.26*q,near*(1.-smoothstep(.34,.66,raw.b)));return c*(.95+.10*q2);}
vec3 flagged(sampler2D f,vec4 r,vec3 g,vec2 p,float shade,float edge,vec3 c){vec2 q=(p-r.xy)/r.zw;if(g.x<=0.||q.x<-.03||q.x>1.03||q.y<-.03||q.y>1.03)return c;float on=smoothstep(0.,.05,g.x*1.5-(q.x*.7+(1.-q.y)*.3)-.02);vec3 k=pow(texture2D(f,clamp(q,0.,1.)).rgb,vec3(1.));k=mix(k*shade,vec3(1.,.93,.88),edge*.85)+g.y*vec3(1.,.95,.9);return mix(c,k,on);}
void main(){
  vec2 pu=vec2(m.x/360.+.5,(m.y+${LOW.toFixed(2)})/${HIGH.toFixed(2)});float la=lat(m.y);vec3 raw=texture2D(pic,pu).rgb,fo=texture2D(form,vec2(m.x/360.+.5,la/180.+.5)).rgb;float d=(fo.r*255.-128.)/6.;vec3 c;
  if(land>.5){vec3 k=raw;float blue=smoothstep(-.02,.05,raw.b-raw.r);k=mix(k,mix(vec3(.085,.125,.045),vec3(.36,.30,.17),smoothstep(.20,.42,texture2D(pic,pu,4.).r)),blue);float q=fbm(vec3(m*2.3,2.)),q2=fbm(vec3(m*9.,7.));k=pow(k,vec3(.78))*vec3(1.08,1.08,.90);float l=dot(k,vec3(.3,.6,.1));k=mix(vec3(l),k,1.06)*mix(1.,.72,smoothstep(.45,.95,l));k=mix(k,vec3(.37,.35,.25)*(.8+.5*q2),smoothstep(.42,.72,l)*smoothstep(42.,54.,la)*.85);k=k*vec3(1.16,1.06,1.02)+vec3(.022,.014,.006);k*=(.80+.40*q)*(.88+.24*q2);k*=.46+1.08*fo.g;c=k;}
  else c=water(m,raw,d);
  if(has>.5){vec2 q=vec2((m.x-spot.y)*111.195*cos(radians(spot.x)),(la-spot.x)*111.195)/spot.z+.5;
    if(q.x>0.&&q.y>0.&&q.x<1.&&q.y<1.){float e=smoothstep(0.,.12,min(min(q.x,1.-q.x),min(q.y,1.-q.y)));vec4 i=texture2D(isle,q);vec2 km=q*spot.z;float n=fbm(vec3(km*.23,3.)),n2=fbm(vec3(km*1.3,8.)),s=i.g;
      vec3 sea=water(m,raw,d);
      float far=max(0.,-s+(n-.5)*3.);sea=mix(sea,vec3(.16,.62,.62),near*(1.-smoothstep(.5,7.,far))*.70);sea=mix(sea,vec3(.74,.90,.86),near*(1.-smoothstep(0.,1.5,far))*.35);
      float t=1.6/spot.z;vec2 g=vec2(texture2D(isle,q+vec2(t,0.)).r-texture2D(isle,q-vec2(t,0.)).r,texture2D(isle,q+vec2(0.,t)).r-texture2D(isle,q-vec2(0.,t)).r)*rise;float light=clamp(dot(normalize(vec3(-g*2.4,1.)),normalize(vec3(-.55,.62,.72))),0.,1.)*1.32;
      vec3 ground=mix(vec3(.20,.29,.10),vec3(.10,.20,.07),smoothstep(.1,.8,i.r));ground=mix(ground,vec3(.42,.38,.20),smoothstep(.55,.75,n2)*.5);ground=mix(vec3(.80,.72,.52),ground,smoothstep(.15,.7,s))*(.35+.85*light);
      float w=max(fwidth(s),.02),edge=1.-smoothstep(1.2*w,3.4*w,abs(s-1.2*w));float shade=(.42+.60*light)*(.93+.14*n2);vec2 p=m;
      ground=flagged(f0,r0,g0,p,shade,edge,ground);ground=flagged(f1,r1,g1,p,shade,edge,ground);c=mix(c,mix(sea,ground,smoothstep(-w,w*.6,s)),e);}
  }
  gl_FragColor=vec4(pow(max(c,0.),vec3(2.2)),1.);}`;

const picture = src => new Promise((ok, no) => new T.TextureLoader().load(src, x => { x.colorSpace = T.NoColorSpace; x.wrapS = T.RepeatWrapping; x.anisotropy = 16; ok(x); }, undefined, () => no(new Error(`no picture ${src}`))));
const inside = (ring, lat, lon) => { let c = false; for (let i = 0, j = ring.length - 2; i < ring.length; j = i, i += 2) { const x = ring[i] / 100, y = ring[i + 1] / 100, u = ring[j] / 100, v = ring[j + 1] / 100; if ((y > lat) !== (v > lat) && lon < (u - x) * (lat - y) / (v - y) + x) c = !c; } return c; };

/** Where the camera comes close, a coast gets the small bends the picture is too coarse for: every stretch is split twice and its middle moved a little, always the same way. */
function finer(coasts, near) {
  if (!near) return; const k = near.km / 200, [a, o] = near.at, h = (x, y) => { const s = Math.sin(x * 12.9898 + y * 78.233) * 43758.5453; return s - Math.floor(s) - .5; };
  const split = r => { const out = []; for (let i = 0; i < r.length; i += 2) { const j = (i + 2) % r.length, x = r[i], y = r[i + 1], u = r[j], v = r[j + 1], l = Math.hypot(u - x, v - y); out.push(x, y); if (l > .9 && l < 400 && Math.abs(y / 100 - a) < k && Math.abs(x / 100 - o) < k * 1.2) { const s = h(x + u, y + v) * .34; out.push((x + u) / 2 - (v - y) * s, (y + v) / 2 + (u - x) * s); } } return out; };
  for (let n = 0; n < 4; n++) coasts.land = coasts.land.map(split);
}

export async function ground(film, scene) {
  const coasts = await (await fetch('map/coasts.json')).json(), _ = finer(coasts, film.islands), ringAt = ([a, o]) => { const r = coasts.land.find(q => inside(q, a, o)); if (!r) throw new Error(`there is no land at ${a}, ${o}`); return r; }, [pic, form] = await Promise.all([picture('map/world.webp'), picture('map/form.webp')]), I = film.islands && { rough: film.islands.parts ? undefined : 0, ...film.islands, parts: film.islands.parts || coasts.land.filter(r => { const k = film.islands.km / 180, [a, o] = film.islands.at; let n = 99, s = -99, e = -999, w = 999; for (let i = 0; i < r.length; i += 2) { const x = r[i] / 100, y = r[i + 1] / 100; n = Math.min(n, y); s = Math.max(s, y); w = Math.min(w, x); e = Math.max(e, x); } return n < a + k && s > a - k && w < o + k * 1.2 && e > o - k * 1.2; }).map(r => { const outline = []; for (let i = 0; i < r.length; i += 2) outline.push([r[i + 1] / 100, r[i] / 100]); return { outline }; }) }, none = new T.DataTexture(new Uint8Array(4), 1, 1); none.needsUpdate = true;
  const box = pts => { const x = pts.map(p => p[1]), y = pts.map(p => north(p[0])), a = Math.min(...x), b = Math.min(...y); return [a, b, Math.max(...x) - a, Math.max(...y) - b]; };
  const art = f => { const c = new T.CanvasTexture(flag(f.is, 2048, 1024)); c.colorSpace = T.NoColorSpace; c.anisotropy = 16; return c; }, on = (I?.flags || []).slice(0, 2), U = { pic: { value: pic }, form: { value: form }, has: { value: I ? 1 : 0 }, isle: { value: I ? island({ ...I, is: I.is || 'volcano' }) : none }, spot: { value: new T.Vector4(I?.at[0], I?.at[1], I?.km, 0) }, rise: { value: I?.rise ?? 1.3 }, near: { value: 1 } };
  for (const k of [0, 1]) { const f = on[k], b = f ? box(f.parts.flatMap(p => I.parts[p].outline)) : [0, 0, 1, 1]; U['f' + k] = { value: f ? art(f) : none }; U['r' + k] = { value: new T.Vector4(...b) }; U['g' + k] = { value: V() }; }
  const make = land => new T.ShaderMaterial({ uniforms: { ...U, land: { value: land } }, vertexShader: 'varying vec2 m;void main(){m=position.xy;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}', fragmentShader: GROUND, depthTest: false, depthWrite: false, transparent: true });
  const sea = new T.Mesh(new T.PlaneGeometry(1440, HIGH), make(0)); sea.renderOrder = 0; sea.frustumCulled = false; scene.add(sea);
  // the land: real outlines, so a coast stays sharp from any height
  const shape = r => { const s = []; for (let i = 0; i < r.length; i += 2) s.push(new T.Vector2(r[i] / 100, north(clamp(r[i + 1] / 100, -84, 84)))); return new T.Shape(s); }, away = r => { if (!film.islands?.parts) return true; const [a, b] = [r[0] / 100, r[1] / 100], k = I.km / 222; return Math.abs(b - I.at[0]) > k || Math.abs(a - I.at[1]) > k * 1.1; };
  const dry = new T.ShapeGeometry(coasts.land.filter(away).map(shape)), wet = new T.ShapeGeometry(coasts.lakes.map(shape)), soil = make(1), lake = make(0);
  for (const k of [-360, 0, 360]) for (const [g, m, o] of [[dry, soil, 1], [wet, lake, 2]]) { const x = new T.Mesh(g, m); x.position.x = k; x.renderOrder = o; x.frustumCulled = false; scene.add(x); }
  // countries in their flag: the flag is cut along the coast (and the border) on a canvas and laid on the map
  const flags = (film.flags || []).map((f, n) => {
    const rings = f.of.map(ringAt), pts = [];
    for (const r of rings) for (let i = 0; i < r.length; i += 2) { const p = [r[i + 1] / 100, r[i] / 100]; if (!f.border || inside(f.border.flatMap(b => [b[1] * 100, b[0] * 100]), ...p)) pts.push(p); } if (f.border) for (const b of f.border) if (rings.some(r => inside(r, ...b))) pts.push(b);
    const [x, y, w, h] = box(pts), k = Math.min(9000, Math.max(3000, 150 * Math.max(w, h))) / Math.max(w, h), pad = 60, [c, g] = canvas(w * k + pad * 2, h * k + pad * 2), X = lon => (lon - x) * k + pad, Y = lat => (y + h - north(lat)) * k + pad, path = r => { const p = new Path2D(); const m = r.length, q = i => [X(r[(i + m) % m] / 100), Y(r[(i + 1 + m) % m] / 100)]; for (let i = 0; i < m; i += 2) { const [a, b] = q(i - 2), [c, d] = q(i), [e, f] = q(i + 2); if (!i) p.moveTo((a + c) / 2, (b + d) / 2); p.quadraticCurveTo(c, d, (c + e) / 2, (d + f) / 2); } p.closePath(); return p; }, line = new Path2D(); for (const r of rings) line.addPath(path(r));
    const edge = new Path2D(); (f.border || []).forEach((b, i) => edge[i ? 'lineTo' : 'moveTo'](X(b[1]), Y(b[0]))); edge.closePath();
    g.save(); if (f.border) g.clip(edge); g.fillStyle = '#000'; g.shadowColor = 'rgba(0,0,0,.55)'; g.shadowBlur = 26; g.fill(line); g.shadowBlur = 0; g.save(); g.clip(line); g.drawImage(flag(f.is, 2048, 2048 * h / w), pad, pad, w * k, h * k); g.restore(); g.strokeStyle = 'rgba(255,238,228,.9)'; g.lineWidth = 4; g.lineJoin = 'round'; g.stroke(line); if (f.border) { g.save(); g.clip(line); g.strokeStyle = 'rgba(255,238,228,.9)'; g.lineWidth = 6; g.stroke(edge); g.restore(); } g.globalCompositeOperation = 'destination-out'; for (const l of coasts.lakes) g.fill(path(l)); g.globalCompositeOperation = 'source-over'; g.restore();
    const tex = new T.CanvasTexture(c); tex.anisotropy = 16; tex.colorSpace = T.NoColorSpace; const W = c.width / k, H = c.height / k, mid = V(x + w / 2, y + h / 2), mat = new T.ShaderMaterial({ uniforms: { map: { value: tex }, form: U.form, near: U.near, k: { value: 0 }, flash: { value: 0 } }, transparent: true, depthTest: false, depthWrite: false, vertexShader: 'varying vec2 v,m;void main(){v=uv;vec4 w=modelMatrix*vec4(position,1.);m=w.xy;gl_Position=projectionMatrix*viewMatrix*w;}',
      fragmentShader: NOISE + 'uniform sampler2D map,form;uniform float k,flash,near;varying vec2 v,m;void main(){vec4 c=texture2D(map,v);float la=degrees(2.*atan(exp(radians(m.y)))-1.5707963);float g=texture2D(form,vec2(m.x/360.+.5,la/180.+.5)).g,q=fbm(vec3(m*2.1,2.));g=mix(g,.5,near*.75);vec3 o=c.rgb*(.62+.74*g)*(.93+.13*q)+flash*vec3(1.,.95,.88);gl_FragColor=vec4(pow(max(o,0.),vec3(2.2)),c.a*k);}' });
    const mesh = new T.Mesh(new T.PlaneGeometry(W, H), mat); mesh.renderOrder = 4 + n * .01; mesh.frustumCulled = false; scene.add(mesh); return { f, mesh, mat, mid, boxes: rings.map(r => { let a = 1e9, b = 1e9, c = -1e9, d = -1e9; for (let i = 0; i < r.length; i += 2) { const u = r[i] / 100, w = north(r[i + 1] / 100); a = Math.min(a, u); c = Math.max(c, u); b = Math.min(b, w); d = Math.max(d, w); } return [a, b, c, d]; }) };
  });
  const pose = (t, eye) => {
    U.near.value = 1 - ease((eye.wide - 14) / 40); const hit = f => Math.max(0, 1 - (t - f.at - .13) / .38) * (t > f.at + .1 ? .75 : 0), here = f => f.at <= 0 ? 1 : clamp((t - f.at) / .16);
    on.forEach((f, k) => U['g' + k].value.set(f.at <= 0 ? 1 : clamp((t - f.at) / .28), f.at <= 0 ? 0 : hit(f) * .8, 0));
    U.spot.value.y = I ? I.at[1] + eye.wrap(I.at[1]) : 0; for (const k of [0, 1]) if (on[k]) U['r' + k].value.x = box(on[k].parts.flatMap(p => I.parts[p].outline))[0] + eye.wrap(I.at[1]);
    for (const { f, mesh, mat, mid } of flags) { const a = here(f), z = 1 + .5 * (1 - a) ** 2; mesh.visible = t >= f.at && t < (f.until ?? 1e9) + .2; mesh.position.set(mid.x + eye.wrap(mid.x), mid.y, 0); mesh.scale.set(z, z, 1); mat.uniforms.k.value = a * (1 - clamp((t - (f.until ?? 1e9)) / .2)); mat.uniforms.flash.value = f.at <= 0 ? 0 : hit(f); }
  };
  /** Coloured pieces of land at second t, as [west, south, east, north] on the map. */
  pose.coloured = t => flags.filter(({ f }) => t >= f.at && t < (f.until ?? 1e9)).flatMap(f => f.boxes); return pose;
}
