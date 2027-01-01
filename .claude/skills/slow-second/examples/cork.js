// A champagne cork, the neck of its bottle, and the jet of gas between them. The gas is the steam of the stage, only colder and faster.
import * as T from 'three';
import { V } from 'kit/lens.js';
import { turned, dressed } from 'kit/stuff.js';

export function cork() {
  const all = new T.Group(), top = new T.Group(); all.add(top); let hero;
  const mesh = (g, m, to = all) => { const q = new T.Mesh(g, m); q.castShadow = q.receiveShadow = true; to.add(q); return q; };
  const glass = dressed(new T.MeshPhysicalMaterial({ color: '#0d2a17', roughness: .05, clearcoat: 1, clearcoatRoughness: .03, envMapIntensity: 1.5, side: T.DoubleSide }), 'bottle', {
    glow: 'float e=pow(1.-abs(dot(normal,normalize(vViewPosition))),2.);totalEmissiveRadiance+=vec3(.05,.30,.10)*e*.9;', normal: 'normal=bump(-vViewPosition,normal,noise(own*vec3(1.2,.5,1.2))*.010,1.);' });
  mesh(turned([[4.3, -17], [4.2, -13], [3.0, -9.5], [1.75, -6.5], [1.50, -3.5], [1.45, -1.55], [1.64, -1.35], [1.68, -1.0], [1.62, -.62], [1.44, -.50], [1.42, -.12], [1.26, .0], [1.0, -.04], [.90, -.25], [.88, -3], [.88, -7]], 128, 220), glass);
  const foil = dressed(new T.MeshPhysicalMaterial({ color: '#caa04a', metalness: 1, roughness: .34, envMapIntensity: 1.5, side: T.DoubleSide }), 'foil', {
    color: 'float cut=-2.55+.16*noise(vec3(atan(own.x,own.z)*5.,1.,1.))+.05*noise(vec3(atan(own.x,own.z)*29.,1.,1.));if(own.y>cut)discard;', normal: 'normal=bump(-vViewPosition,normal,.07*fbm(own*vec3(3.,1.1,3.))+.018*noise(own*vec3(16.,4.,16.)),1.);', rough: 'roughnessFactor=.24+.26*fbm(own*5.);' });
  mesh(turned([[4.4, -17], [4.3, -13], [3.08, -9.5], [1.82, -6.5], [1.57, -3.5], [1.53, -2.3]], 128, 120), foil);
  const bark = dressed(new T.MeshStandardMaterial({ color: '#c2935c', roughness: .88, envMapIntensity: .5 }), 'cork', {
    color: 'vec2 k=cell(own*vec3(7.,11.,7.));float pit=smoothstep(.50,.62,noise(own*vec3(5.,8.,5.)))*smoothstep(.30,.62,k.x),band=smoothstep(.05,.0,abs(own.y-1.05));diffuseColor.rgb*=.78+.34*fbm(own*4.)+.14*noise(own*38.);diffuseColor.rgb=mix(diffuseColor.rgb,vec3(.17,.075,.03),pit*.85);diffuseColor.rgb*=1.-.22*band;if(own.y<.35)diffuseColor.rgb*=.72;',
    normal: 'normal=bump(-vViewPosition,normal,-.05*pit+.018*noise(own*17.),1.);' });
  mesh(turned([[.01, 0], [.82, .0], [.93, .10], [.97, .9], [1.02, 1.8], [1.24, 2.35], [1.50, 2.75], [1.56, 3.3], [1.38, 3.85], [.8, 4.12], [.01, 4.18]], 96, 160), bark, top);
  hero = {
    meshes: true, at: () => V(0, 1.6, 0),
    build(stage) { stage.scene.add(all); },
    pose(ms) { const y = -1.75 + 2.2 * Math.max(0, ms); top.position.set(.05 * ms, y, 0); top.rotation.set(.03 * ms, .3, -.05 * ms); },
    /** One straight jet out of the neck, and a ring of cold gas that the cork throws to the sides. */
    jets(ms) {
      if (ms < .03) return []; const out = [], end = Math.max(.1, -1.75 + 2.2 * ms), soft = Math.min(1, ms / .12);
      out.push({ at: V(0, -.3, 0), way: V(0, 1, 0), r: .82, wide: .10, age: ms * 26, long: end + .8, strong: 1.9 * soft });
      for (let i = 0; i < 6; i++) { const a = i * 1.047 + .4, up = .10 + .25 * ((i * 7) % 3) / 2; out.push({ at: V(Math.sin(a) * .7, Math.max(.05, end * .55), Math.cos(a) * .7), way: V(Math.sin(a), up, Math.cos(a)).normalize(), r: .34, wide: .46, age: ms * 22, long: 5.2 * (1 - Math.exp(-ms / .55)), strong: 1.15 * soft }); }
      return out;
    },
  };
  return hero;
}
export const MODELS = { cork };
