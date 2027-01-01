// The place: one wet, living surface that is floor in front and wall at the back, with seats in the wall that light up, and everything that hangs and floats around it.
import * as T from 'three';
import { V, clamp, lerp, ease, random } from './lens.js';
import { NOISE, noise3, fbm3, cell3, put, mat, rod, ball, turned, soft, used, dressed } from './stuff.js';

const BACK = -1.7, BEND = 1.5, FLOOR = 7.5, HIGH = 11, SIDE = 9, MAX = 48;
export { MAX as SEATS };

/** Where the smooth surface is at x and l metres along it: from the front of the floor, round the bend, up the wall. */
function base(x, l) {
  const arc = BEND * Math.PI / 2, flat = FLOOR - BACK - BEND, cx = .045 * x * x; let y, z;
  if (l < flat) { y = 0; z = FLOOR - l; } else if (l < flat + arc) { const a = (l - flat) / BEND; y = BEND * (1 - Math.cos(a)); z = BACK + BEND - BEND * Math.sin(a); } else { y = BEND + l - flat - arc; z = BACK; }
  const h = Math.max(0, y); return V(x, y + .02 * x * x * clamp((z - BACK) / 6), z + cx * clamp(h / 1.5) + .016 * h * h);
}
const slope = (f, x, l, e = .04) => f(x + e, l).sub(f(x - e, l)).cross(f(x, l + e).sub(f(x, l - e))).normalize();
const alongOf = h => FLOOR - BACK - BEND + BEND * Math.PI / 2 + h - BEND;   // how far along the surface height h on the wall is

export function makeWorld(scene, spec, R) {
  const look = { flesh: '#94405f', deep: '#241038', vein: '#2a2468', light: '#ff9440', dim: '#2b4cff', cool: '#4f86ff', far: '#070b24', villi: '#b85c88', ...(spec.colors || {}) };
  const C = k => new T.Color(look[k]), r = random(spec.seed ?? 11), seats = [], s = { across: 5, rows: 6, gap: 1.3, low: .98, size: 1, ...(spec.seats || {}) };
  if (spec.seats !== false) for (let j = 0; j < s.rows; j++) for (let i = 0; i < s.across - (j % 2); i++) { const x = (i - (s.across - 1 - (j % 2)) / 2) * s.gap + (j ? .16 * (r() - .5) : 0), h = s.low + j * s.gap * .84 + (j ? .14 * (r() - .5) : 0), l = h < BEND ? FLOOR - BACK - BEND + BEND * Math.acos(1 - h / BEND) : alongOf(h); if (seats.length < MAX) seats.push({ x, h, l, row: j, col: i }); }

  // the surface, with a mound round every seat and a hole in it
  const calm = (x, l) => { const p = base(x, l); return 1 - .72 * (1 - ease((p.y - .15) / .9)) * (1 - ease((Math.abs(x) - 3.4) / 2.4)) * (1 - ease((p.z - 4.4) / 2)); };
  const lift = (x, l) => {
    const p = base(x, l), k = calm(x, l), [a, b] = cell3(p.x * 1.55 + .4 * fbm3(p.x, p.y, p.z), p.y * 1.55, p.z * 1.55), [c, d] = cell3(p.x * 4.2, p.y * 4.2, p.z * 4.2);
    let e = k * (1.15 * (fbm3(p.x * .42, p.y * .42, p.z * .42 + 5) - .5) + .26 * (Math.min(1, (b - a) * 1.6) - .5)) + lerp(.45, 1, k) * .055 * Math.min(1, (d - c) * 1.8) + .05 * (fbm3(p.x * 3, p.y * 3, p.z * 3) - .5), hole = 0;
    for (const q of seats) { const g = Math.hypot(q.x - x, q.l - l) / s.size; if (g < 1.2) { const m = Math.exp(-((g / .62) ** 4)); e = lerp(e, .10, m); hole = Math.max(hole, 1 - ease((g - .24) / .12)); } }
    return [e, hole];
  };
  const at = (x, l, up = 0) => { const p = base(x, l); return p.addScaledVector(slope(base, x, l), lift(x, l)[0] + up); };
  for (const q of seats) { q.p = at(q.x, q.l); q.n = slope(base, q.x, q.l); q.turn = new T.Quaternion().setFromUnitVectors(V(0, 1, 0), q.n); }
  const NX = 460, NL = 640, long = alongOf(HIGH), pos = new Float32Array((NX + 1) * (NL + 1) * 3), idx = [];
  for (let j = 0, o = 0; j <= NL; j++) for (let i = 0; i <= NX; i++, o += 3) { const u = i / NX * 2 - 1, x = SIDE * (.72 * u + .28 * u * u * u), l = long * j / NL, [e, h] = lift(x, l), p = base(x, l).addScaledVector(slope(base, x, l), e - .75 * h); pos[o] = p.x; pos[o + 1] = p.y; pos[o + 2] = p.z; }
  for (let j = 0; j < NL; j++) for (let i = 0; i < NX; i++) { const a = j * (NX + 1) + i, b = a + 1, c = a + NX + 1, d = c + 1; idx.push(a, b, c, c, b, d); }
  const g = new T.BufferGeometry(); g.setAttribute('position', new T.BufferAttribute(pos, 3)); g.setIndex(idx); g.computeVertexNormals();

  const u = { time: { value: 0 }, seatP: { value: Array.from({ length: MAX }, () => new T.Vector4(0, -99, 0, 0)) }, seatC: { value: Array.from({ length: MAX }, () => new T.Color(0, 0, 0)) }, flesh: { value: C('flesh') }, deepC: { value: C('deep') }, veinC: { value: C('vein') }, coolC: { value: C('cool') }, wake: { value: 1 } };
  const LIT = `uniform float time,wake;uniform vec4 seatP[${MAX}];uniform vec3 seatC[${MAX}];uniform vec3 flesh,deepC,veinC,coolC;
    vec3 lit(vec3 p){vec3 s=vec3(0.);for(int i=0;i<${MAX};i++){if(seatP[i].w<.004)continue;vec3 d=p-seatP[i].xyz;float q=dot(d,d);s+=seatC[i]*seatP[i].w*(.75*exp(-q*5.5)+.13*exp(-q*1.1));}return s;}`;
  // light goes into wet tissue and comes out beside: that is what lit() adds, stronger where the skin is thin
  const skin = dressed(new T.MeshPhysicalMaterial({ color: '#ffffff', roughness: .5, clearcoat: .8, clearcoatRoughness: .36, envMapIntensity: .34 }), 'flesh', { coat: .55, uniforms: u, head: LIT,
    color: `float f1=fbm(own*1.1),f2=fbm(own*4.6+3.),f3=noise(own*34.);vec3 wq=own+.10*vec3(f2,noise(own*3.1+4.),f1);vec2 cl=cell(wq*4.4),cs=cell(wq*11.5+3.);float ridge=1.-smoothstep(.12,.78,cl.x),pore=1.-smoothstep(.10,.72,cs.x);
      float vn=1.-abs(2.*fbm(own*vec3(1.5,1.1,1.5)+9.)-1.),big=smoothstep(.86,.985,vn),v2=1.-abs(2.*noise(own*5.3+f1*3.)-1.),thin=smoothstep(.90,.99,v2)*smoothstep(.42,.6,f2);
      vec3 tis=mix(deepC,flesh,smoothstep(.26,.80,f1*.62+f2*.42));tis*=mix(.42,1.12,ridge)*mix(.74,1.12,pore)*(.90+.20*f3);tis=mix(tis,veinC,big*.62);tis=mix(tis,flesh*vec3(1.1,.22,.30),thin*.6);diffuseColor.rgb=tis;`,
    rough: 'roughnessFactor=clamp(.40+.30*f2-.10*ridge,.1,1.);', normal: 'float lie=1.-smoothstep(.05,.5,own.y);normal=bump(-vViewPosition,normal,ridge*mix(.040,.015,lie)+pore*mix(.0095,.005,lie)+f2*.016+big*.016,1.);',
    glow: `float nv=clamp(dot(normal,normalize(vViewPosition)),0.,1.),fr=pow(1.-nv,3.);vec3 th=lit(own);totalEmissiveRadiance+=th*(tis*1.5+.10*vec3(1.,.30,.16))*(.45+1.1*f2)*(.75+.8*fr)*mix(1.25,.55,big);totalEmissiveRadiance+=tis*flesh*.10*wake+coolC*fr*.045*(1.2-wake*.6);` });
  const wall = new T.Mesh(g, skin); wall.castShadow = wall.receiveShadow = true; wall.frustumCulled = false; scene.add(wall);

  // the seats: a fleshy ring with a glowing throat and a wreath of little lights that stays visible when something sits in it
  const ring = []; { const A = 132, prof = [[.60, -.10, 0], [.535, .015, 0], [.485, .085, .05], [.43, .125, .12], [.375, .115, .2], [.335, .06, .32], [.31, -.03, .5], [.295, -.14, .72], [.27, -.27, .9], [.20, -.38, 1], [.10, -.42, 1], [.001, -.43, 1]], B = 44, cur = new T.CatmullRomCurve3(prof.map(p => V(...p))).getPoints(B); const P = [], G = [], I = [];
    for (let j = 0; j <= B; j++) for (let i = 0; i <= A; i++) { const a = i / A * 2 * Math.PI, c = cur[j], w = Math.exp(-(((c.x - .42) / .12) ** 2)), pet = Math.abs(Math.sin(a * 4.5)), rr = c.x * (1 + .055 * w * (pet - .5) + .012 * Math.sin(a * 3 + 1)), y = c.y + w * (.052 * pet - .02) + .012 * w * Math.sin(a * 2); P.push(rr * Math.cos(a), y, rr * Math.sin(a)); G.push(c.z); }
    for (let j = 0; j < B; j++) for (let i = 0; i < A; i++) { const a = j * (A + 1) + i, c = a + A + 1; I.push(a, a + 1, c, c, a + 1, c + 1); }
    for (let k = 0; k < 18; k++) { const a = (k + .5) / 18 * 2 * Math.PI, b = new T.SphereGeometry(.021, 12, 9), o = P.length / 3, q = b.attributes.position; for (let i = 0; i < q.count; i++) { P.push(q.getX(i) + .435 * Math.cos(a), q.getY(i) + .138, q.getZ(i) + .435 * Math.sin(a)); G.push(2); } for (const i of b.index.array) I.push(i + o); }
    const h = new T.BufferGeometry(); h.setAttribute('position', new T.Float32BufferAttribute(P, 3)); h.setAttribute('deep', new T.Float32BufferAttribute(G, 1)); h.setIndex(I); h.computeVertexNormals(); ring.push(h); }
  const n = Math.max(1, seats.length), state = new T.InstancedBufferAttribute(new Float32Array(n * 4), 4), tint = new T.InstancedBufferAttribute(new Float32Array(n * 3), 3); ring[0].setAttribute('state', state); ring[0].setAttribute('tint', tint);
  const lip = dressed(new T.MeshPhysicalMaterial({ color: '#ffffff', roughness: .38, clearcoat: 1, clearcoatRoughness: .10, envMapIntensity: .75, side: T.DoubleSide }), 'seat', { uniforms: u, head: LIT + 'varying float dp;varying vec4 st;varying vec3 tn;varying vec3 wp;',
    vertex: 'attribute float deep;attribute vec4 state;attribute vec3 tint;varying float dp;varying vec4 st;varying vec3 tn;varying vec3 wp;uniform float time;', begin: 'dp=deep;st=state;tn=tint;float br=1.+.022*sin(time*1.7+state.w*6.)+state.y;if(deep<.6||deep>1.5){transformed.xz*=br;transformed.y*=1.+state.z;}wp=(instanceMatrix*vec4(transformed,1.)).xyz;',
    color: `float q1=fbm(own*9.+st.w*17.),q2=noise(own*46.);vec3 lp=mix(flesh,mix(flesh,vec3(.80,.40,.40),.55),smoothstep(.0,.2,dp))*(.50+.85*q1)*(.92+.16*q2);lp=mix(lp,deepC,smoothstep(.25,.7,dp));if(dp>1.5)lp=mix(vec3(.10,.07,.09),tn,.25);diffuseColor.rgb=lp;`,
    rough: 'roughnessFactor=clamp(.30+.3*q1,.05,1.);', normal: 'normal=bump(-vViewPosition,normal,q1*.022+q2*.0035,1.);',
    glow: `if(dp>1.5)totalEmissiveRadiance+=tn*(2.6*st.x+.02);else{float an=atan(own.x,own.z),fold=.5+.5*sin(an*11.+3.*q1+dp*5.),core=smoothstep(.80,1.,dp),side=smoothstep(.24,.75,dp);totalEmissiveRadiance+=tn*st.x*(core*(1.15+.12*sin(time*6.+st.w*40.))*(.55+.75*q1)+side*(1.-core)*(.07+.36*fold*fold)*(.4+.9*q1)+.16*smoothstep(.0,.3,dp)*(.4+q1))+lp*lit(wp)*.42;}` });
  const seatMesh = new T.InstancedMesh(ring[0], lip, n); seatMesh.castShadow = seatMesh.receiveShadow = true; seatMesh.frustumCulled = false; seats.forEach((q, i) => { seatMesh.setMatrixAt(i, new T.Matrix4().compose(q.p, q.turn, V(s.size, s.size, s.size))); q.seed = r(); }); if (seats.length) scene.add(seatMesh);

  // small soft fingers all over it, thick at the edges, none where the crew walks
  { const N = Math.round(5200 * (spec.villi ?? 1)), pts = [[.0, 0], [.024, .0], [.020, .10], [.015, .28], [.016, .40], [.022, .47], [.016, .53], [.0, .55]], fg = turned(pts, 10, 16), w = [], M = new T.Matrix4(), q = new T.Quaternion(); let left = N * 6;
    while (w.length < N && left--) { const x = (r() * 2 - 1) * SIDE * .97, l = r() * long, p0 = base(x, l); if (fbm3(x * .8, l * .8, 3) < .46 + .10 * r()) continue; if (p0.y < .4 && Math.abs(x) < 3.9 && p0.z < 4.8) continue; if (seats.some(q => Math.hypot(q.x - x, q.l - l) < .60 * s.size)) continue; const nn = slope(base, x, l), p = at(x, l, -.02), k = .45 + .9 * r() ** 2; w.push([p, nn, k, r()]); }
    const vm = dressed(new T.MeshPhysicalMaterial({ color: '#ffffff', roughness: .42, clearcoat: 1, clearcoatRoughness: .14, envMapIntensity: .6 }), 'villi', { uniforms: { ...u, vil: { value: C('villi') } }, head: LIT + 'uniform vec3 vil;varying float hi;varying vec3 wp;varying float sd;', vertex: 'attribute float seed;varying float hi;varying vec3 wp;varying float sd;uniform float time;',
      begin: 'hi=position.y/.55;sd=seed;transformed.x+=.07*hi*hi*sin(time*1.3+seed*40.+instanceMatrix[3].x*1.4);transformed.z+=.06*hi*hi*sin(time*1.05+seed*23.+instanceMatrix[3].y*1.7);wp=(instanceMatrix*vec4(transformed,1.)).xyz;',
      color: 'diffuseColor.rgb=mix(deepC*1.1,mix(flesh,vil,sd),smoothstep(.05,.9,hi))*(.75+.5*sd);', glow: 'float nv=clamp(dot(normal,normalize(vViewPosition)),0.,1.);totalEmissiveRadiance+=lit(wp)*diffuseColor.rgb*(1.1+1.6*hi)+vil*pow(1.-nv,2.5)*(.05+.05*hi);' });
    const m = new T.InstancedMesh(fg, vm, w.length); fg.setAttribute('seed', new T.InstancedBufferAttribute(new Float32Array(w.map(a => a[3])), 1)); w.forEach(([p, nn, k], i) => { q.setFromUnitVectors(V(0, 1, 0), nn.clone().add(V(r() - .5, r() - .2, r() - .5).multiplyScalar(.7)).normalize()); m.setMatrixAt(i, M.compose(p, q, V(k, k * (.7 + .7 * r()), k))); }); m.castShadow = m.receiveShadow = true; m.frustumCulled = false; scene.add(m); }

  // far away: a dark blue nothing, and big nerve cells hanging in it with a spark running along their arms
  const sky = new T.Mesh(new T.SphereGeometry(60, 32, 20), new T.ShaderMaterial({ side: T.BackSide, depthWrite: false, uniforms: { a: { value: C('far') }, b: { value: C('cool') }, wake: u.wake }, vertexShader: 'varying vec3 p;void main(){p=normalize(position);gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}', fragmentShader: NOISE + 'varying vec3 p;uniform vec3 a,b;uniform float wake;void main(){float k=fbm(p*3.);gl_FragColor=vec4(a*(.5+1.1*k)+b*.10*pow(k,3.),1.);}' })); sky.frustumCulled = false; scene.add(sky);
  const nerve = dressed(new T.MeshPhysicalMaterial({ color: '#ffffff', roughness: .45, clearcoat: .8, clearcoatRoughness: .2, envMapIntensity: .6 }), 'nerve', { uniforms: { ...u, nc: { value: new T.Color(look.nerve || '#4d5fae') } }, head: 'uniform vec3 nc;uniform float time,wake;varying float arm;', vertex: 'attribute float run;varying float arm;', begin: 'arm=run;',
    color: 'float n1=fbm(own*3.);diffuseColor.rgb=nc*(.35+.9*n1);', normal: 'normal=bump(-vViewPosition,normal,n1*.06,1.);', glow: 'float nv=clamp(dot(normal,normalize(vViewPosition)),0.,1.);float sp=fract(time*.42-arm*.16);totalEmissiveRadiance+=nc*pow(1.-nv,2.)*.55+vec3(1.,.62,.28)*exp(-pow((sp-.5)*9.,2.))*wake*1.1*step(.05,arm);' });
  const cellAt = (c, size, seed) => { const q = random(seed), P = [], N = [], U = [], I = [], tube = (pts, r0, r1, u0) => { const cv = new T.CatmullRomCurve3(pts), n = 26, k = 10, fr = cv.computeFrenetFrames(n, false), o = P.length / 3; for (let i = 0; i <= n; i++) { const p = cv.getPointAt(i / n), rr = lerp(r0, r1, (i / n) ** .6) * (1 + .22 * Math.sin(i * 1.9 + seed)); for (let j = 0; j <= k; j++) { const a = j / k * 6.28319, d = fr.normals[i].clone().multiplyScalar(Math.cos(a)).addScaledVector(fr.binormals[i], Math.sin(a)); P.push(p.x + d.x * rr, p.y + d.y * rr, p.z + d.z * rr); N.push(d.x, d.y, d.z); U.push(u0 + i / n); } } for (let i = 0; i < n; i++) for (let j = 0; j < k; j++) { const a = o + i * (k + 1) + j, b = a + k + 1; I.push(a, a + 1, b, b, a + 1, b + 1); } };
    const grow = (p, d, long, rr, deep, u0) => { const mid = p.clone().addScaledVector(d, long * .5).add(V(q() - .5, q() - .5, q() - .5).multiplyScalar(long * .45)), end = p.clone().addScaledVector(d, long).add(V(q() - .5, q() - .5, q() - .5).multiplyScalar(long * .4)); tube([p, mid, end], rr, rr * .42, u0); if (deep) for (let i = 0; i < 2 + (q() > .6); i++) grow(end, d.clone().add(V(q() - .5, q() - .5, q() - .5).multiplyScalar(1.5)).normalize(), long * .62, rr * .45, deep - 1, u0 + 1); };
    const arms = 7; for (let i = 0; i < arms; i++) { const d = V(q() * 2 - 1, q() * 2 - 1, q() * 2 - 1).normalize(); grow(d.clone().multiplyScalar(.28), d, 1.2 + q(), .19, 2, 0); }
    const b = new T.IcosahedronGeometry(.46, 12), o = P.length / 3, bp = b.attributes.position; for (let i = 0; i < bp.count; i++) { const v = V().fromBufferAttribute(bp, i), k = 1 + .25 * (fbm3(v.x * 4, v.y * 4, v.z * 4 + seed) - .5); P.push(v.x * k, v.y * k, v.z * k); v.normalize(); N.push(v.x, v.y, v.z); U.push(0); I.push(o + i); }
    const h = new T.BufferGeometry(); h.setAttribute('position', new T.Float32BufferAttribute(P, 3)); h.setAttribute('normal', new T.Float32BufferAttribute(N, 3)); h.setAttribute('run', new T.Float32BufferAttribute(U, 1)); h.setIndex(I); const m = new T.Mesh(h, nerve); m.position.set(...c); m.scale.setScalar(size); m.castShadow = m.receiveShadow = true; m.frustumCulled = false; scene.add(m); return m; };
  const nerves = (spec.nerves ?? [[-5.6, 4.6, 2.2, 1.0], [5.8, 6.2, 1.6, 1.15], [-6.5, 8.6, 5.5, 1.5], [6.6, 3.2, 5.6, 1.0], [2.6, 9.6, 5, 1.1]]).map(([x, y, z, k], i) => cellAt([x, y, z], k, 31 + i * 7));

  // dust in the water, some of it glowing
  const N = 1500, dust = new T.InstancedMesh(new T.SphereGeometry(1, 8, 6), new T.MeshBasicMaterial({ color: '#ffffff', transparent: true, opacity: .8, depthWrite: false }), N), D = Array.from({ length: N }, () => ({ p: V((r() * 2 - 1) * 6.5, r() * 9, BACK + .8 + r() * 10), k: .004 + .012 * r() ** 3, a: r() * 6.3, b: r() * 6.3, v: .04 + .10 * r() })), dc = new T.Color();
  D.forEach((d, i) => dust.setColorAt(i, dc.set(r() < .6 ? '#ffb070' : '#7fb0ff').multiplyScalar(.10 + 1.3 * r() ** 4))); dust.frustumCulled = false; scene.add(dust);

  // hanging planks for the crew, and lamps on a cable
  const small = [], wood = used('#8a5a34', { rough: .62, grain: .8, stripe: 1.2, lift: .004 }), rope = dressed(mat('#b99a6c', .9), 'rope', { color: 'float tw=sin(own.y*240.+atan(own.x,own.z)*2.);diffuseColor.rgb*=.72+.28*tw;', normal: 'normal=bump(-vViewPosition,normal,tw*.0022,1.);' }), iron = used('#59616b', { rough: .38, grain: .8, o: { metalness: .85 } }), glass = new T.MeshPhysicalMaterial({ color: '#ffd9a0', roughness: .2, emissive: new T.Color('#ffa845'), emissiveIntensity: 6.5, clearcoat: 1 });
  const lantern = (parent, x, y, z, k = 1) => { const G = new T.Group(); G.position.set(x, y, z); G.scale.setScalar(k); parent.add(G); put(G, turned([[.001, -.115], [.045, -.10], [.062, -.03], [.058, .04], [.032, .085], [.001, .095]], 24), glass).castShadow = false; put(G, turned([[.001, .155], [.03, .15], [.05, .12], [.075, .09], [.078, .078], [.001, .078]], 24, 0), iron); put(G, turned([[.001, -.135], [.055, -.13], [.066, -.108], [.05, -.10], [.001, -.10]], 24, 0), iron); for (let i = 0; i < 5; i++) { const a = i / 5 * 6.283, m = put(G, rod(.0055, .0055, .20, 6), iron, .071 * Math.cos(a), -.012, .071 * Math.sin(a)); m.castShadow = false; } for (const h of [-.045, .03]) { const m = put(G, new T.TorusGeometry(.071, .005, 6, 28), iron, 0, h, 0); m.rotation.x = Math.PI / 2; m.castShadow = false; } put(G, new T.TorusGeometry(.028, .006, 8, 20), iron, 0, .18, 0); return G; };
  const lampAt = (o, by = 1.2, color = '#ffa850', r = .06) => { const l = { p: V(), c: new T.Color(color), by, r, o, full: by }; small.push(l); return l; };
  const planks = (spec.planks || []).map(([x, y, z, w = 1.9]) => { const G = new T.Group(); G.position.set(x, y, z); scene.add(G); for (let i = 0; i < 4; i++) { const m = put(G, soft(w, .055, .165, .014), wood, (i % 2 - .5) * .03, -.03, (i - 1.5) * .175); m.rotation.y = (r() - .5) * .012; } for (const e of [-1, 1]) { put(G, soft(.07, .06, .74, .012), wood, e * (w / 2 - .2), -.088, 0); for (const f of [-1, 1]) { put(G, rod(.017, .017, 9, 10), rope, e * (w / 2 - .2), 4.45, f * .33); const k = put(G, ball(.036, 14), rope, e * (w / 2 - .2), .02, f * .33); k.scale.y = 1.5; } } const L = lantern(G, w / 2 - .06, -.27, .33); lampAt(L, .95); return { G, x, y, z, w }; });
  for (const [a, b, drop, k] of spec.strings || []) { const A = V(...a), B = V(...b), f = q => A.clone().lerp(B, q).add(V(0, -drop * 4 * q * (1 - q), 0)), cv = new T.CatmullRomCurve3(Array.from({ length: 20 }, (_, i) => f(i / 19))); put(scene, new T.TubeGeometry(cv, 80, .013, 8), used('#22242c', { rough: .6 })); for (let i = 0; i < k; i++) { const p = f((i + .5) / k), L = lantern(scene, p.x, p.y - .2, p.z, .92); L.rotation.z = (r() - .5) * .16; lampAt(L, .85); } }

  const w = {
    u, seats, look, planks, wall, seatMesh, lamps: small, nerves,
    /** height of the floor under x, z */
    floor(x, z) { let l = FLOOR - z, p; for (let i = 0; i < 5; i++) { p = at(x, l); l += p.z - z; } return p.y; },
    at, base, slope: (x, l) => slope(base, x, l), alongOf,
    /** on: [{by, color, squeeze}] for each seat; wake: 0 asleep, 1 awake */
    set(t, on, wake) {
      u.time.value = t; u.wake.value = wake; seats.forEach((q, i) => { const a = on[i]; state.setXYZW(i, a.by, a.squeeze || 0, a.rise || 0, q.seed); tint.setXYZ(i, a.color.r, a.color.g, a.color.b); u.seatP.value[i].set(q.p.x + q.n.x * .05, q.p.y + q.n.y * .05, q.p.z + q.n.z * .05, a.by); u.seatC.value[i].copy(a.color); }); state.needsUpdate = tint.needsUpdate = true;
      const M = new T.Matrix4(), q0 = new T.Quaternion(), c = V(); D.forEach((d, i) => { const y = (d.p.y + d.v * t) % 9; c.set(d.p.x + .25 * Math.sin(t * .4 + d.a), y, d.p.z + .25 * Math.sin(t * .33 + d.b)); M.compose(c, q0, V(d.k, d.k, d.k)); dust.setMatrixAt(i, M); }); dust.instanceMatrix.needsUpdate = true;
      nerves.forEach((m, i) => { m.rotation.set(.10 * Math.sin(t * .23 + i), i * 1.3 + .05 * t, .08 * Math.sin(t * .31 + i * 2)); m.position.y += 0; });
      planks.forEach((p, i) => { p.G.rotation.z = .012 * Math.sin(t * 1.1 + i * 2); p.G.position.x = p.x + .02 * Math.sin(t * .9 + i); });
      glass.emissiveIntensity = 1.2 + 5.3 * wake; for (const l of small) { l.o.getWorldPosition(l.p); l.p.y -= .02; l.by = l.full * (.22 + .78 * wake); }
    },
  };
  return w;
}
