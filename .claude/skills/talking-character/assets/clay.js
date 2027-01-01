// Clay and what the little sets are made of. Clay lets light in and gives it back warmer, keeps the thumbs that pressed it, and is never quite straight.
import * as T from 'three';
import { NOISE } from './stuff.js';

/** What all clay shares: how deep the light goes in this sample, which colour comes back from there, and which pose the hands made last. */
export const LIGHT = { fuzz: { value: 0 }, deep: { value: 0 }, through: { value: new T.Vector3(1, 1, 1) }, pose: { value: 0 }, wet: { value: 0 } };
const MARKS = `
uniform float pose,fuzz;
vec3 bumpy(vec3 at,vec3 n,float hi,float k){vec3 x=dFdx(at),y=dFdy(at),r1=cross(y,n),r2=cross(n,x);float d=dot(x,r1),a=abs(d);vec3 g=sign(d)*(dFdx(hi)*r1+dFdy(hi)*r2)*k;float l=length(g),m=a*.85*clamp(dot(n,normalize(at))*-2.6-.12,0.,1.);if(l>m)g*=m/max(l,1e-9);return normalize(a*n-g);}
vec2 thumb(vec3 p,float every){p*=every;vec3 i=floor(p),f=fract(p),w=vec3(0.),r=vec3(9.);float a=9.;for(int x=-1;x<2;x++)for(int y=-1;y<2;y++)for(int z=-1;z<2;z++){vec3 g=vec3(x,y,z),q=g+h33(i+g)-f;float d=dot(q,q);if(d<a){a=d;r=q;w=i+g;}}
  vec3 k=h33(w+5.);float on=step(.50,h31(w+2.)),in_=1.-smoothstep(.16,.52,sqrt(a));vec3 q=r+(k-.5)*.35;float ring=length(q*(.8+.5*k))+.055*noise(p*2.4);return vec2(on*in_,on*in_*sin(ring*150./every*2.6));}`;
const PHYS = T.ShaderChunk.lights_physical_pars_fragment.replace('vec3 irradiance = dotNL * directLight.color;', 'vec3 soak = vec3(.34,.15,.09)*skinny; vec3 irradiance = clamp((dot(geometryNormal,directLight.direction)+soak)/((1.+soak)*(1.+soak)),0.,1.)*directLight.color*mix(vec3(1.),through,skinny);');

function hook(m, key, { uniforms = {}, head = '', color = '', rough = '', normal = '', glow = '', rest = false, skin = 0, vertex = '', begin = '', alone = false }) {
  m.onBeforeCompile = s => {
    Object.assign(s.uniforms, LIGHT, uniforms);
    s.vertexShader = s.vertexShader.replace('#include <common>', `#include <common>\nvarying vec3 own;varying float vDamp;uniform float deep;${rest ? 'attribute vec3 rest;attribute float damp;' : ''}${vertex}`)
      .replace('#include <begin_vertex>', `#include <begin_vertex>\nown=${rest ? 'rest' : 'position'};vDamp=${rest ? 'damp' : '0.'};${begin}`)
      .replace('#include <shadowmap_vertex>', `#include <shadowmap_vertex>\n#if defined(USE_SHADOWMAP) && NUM_DIR_LIGHT_SHADOWS > 1\nvDirectionalShadowCoord[0].z-=deep*${skin.toFixed(2)};vDirectionalShadowCoord[1].z-=deep*${(skin * .25).toFixed(3)};\n#endif`);
    s.fragmentShader = s.fragmentShader.replace('#include <common>', `#include <common>\nvarying vec3 own;varying float vDamp;uniform vec3 through;const float skinny=${skin.toFixed(2)};` + NOISE + MARKS + head).replace('#include <lights_physical_pars_fragment>', PHYS)
      .replace('#include <color_fragment>', '#include <color_fragment>\n' + color).replace('#include <roughnessmap_fragment>', '#include <roughnessmap_fragment>\n' + rough)
      .replace('#include <normal_fragment_maps>', '#include <normal_fragment_maps>\n' + normal).replace('#include <emissivemap_fragment>', '#include <emissivemap_fragment>\n' + glow)
      .replace('#include <opaque_fragment>', `outgoingLight*=mix(1.,.30,clamp(vDamp-1.,0.,1.));\n#include <opaque_fragment>`).replace('#include <lights_fragment_begin>', alone ? T.ShaderChunk.lights_fragment_begin.replace('( NUM_POINT_LIGHTS > 0 )', '( 0 > 1 )') : '#include <lights_fragment_begin>')
      .replace('#include <lights_physical_fragment>', '#include <lights_physical_fragment>\n' + (rest ? 'material.clearcoat*=clamp(vDamp,0.,1.);' : ''));
  };
  m.customProgramCacheKey = () => key; return m;
}
const base = (color, roughness, o = {}) => new T.MeshPhysicalMaterial({ color, roughness, ...o });

/** Clay. skin: how much light goes in (0 to 1), print: how clearly thumbs show, gloss: 0 dry to 1, fur: scratched in with a tool along a direction */
export function clay(color, { skin = .55, print = 1, gloss = 0, rest = false, vertexColors = false, fur = 0, size = 1, tone = .16, alone = skin >= .9 } = {}) {
  const k = size.toFixed(2);
  return hook(base(color, .58 - .3 * gloss, { vertexColors, clearcoat: rest ? 1 : gloss * .5, clearcoatRoughness: rest ? .28 : .35, sheen: .22, sheenRoughness: .55, sheenColor: new T.Color('#ffd9c0') }), `clay${alone}${skin}${print}${rest}${vertexColors}${fur}${k}${tone}${gloss}`, { rest, skin, alone,
    color: `vec3 P=own*${k};float c1=fbm(P*2.3+3.),c2=fbm(P*9.),c3=noise(P*46.),dry=1.-clamp(vDamp*1.3,0.,1.);vec2 th=thumb(P,2.3);${fur ? `float fa=noise(vec3(own.x*26.+own.y*7.*sign(own.x),own.y*5.,own.z*24.)),fb=noise(vec3(own.x*58.+own.y*16.*sign(own.x),own.y*11.,own.z*52.)+9.);float fu=(fa*.65+fb*.35);` : 'float fu=0.;'}
      diffuseColor.rgb*=1.+${tone.toFixed(3)}*((c1-.5)*1.5+(c2-.5)*.8+(c3-.5)*.35)*dry;diffuseColor.rgb*=1.-.05*th.y*dry*${print.toFixed(2)};${fur ? `diffuseColor.rgb*=1.+${fur === 'dial' ? 'fuzz' : (+fur).toFixed(2)}*(fu-.5)*.95;` : ''}`,
    rough: 'roughnessFactor=mix(clamp(roughnessFactor+(c2-.5)*.25-.10*th.x,.05,1.),.22,clamp(vDamp,0.,1.));',
    normal: `float hi=dry*((c1*.050+c2*.0125+c3*.0016+noise(P*5.+pose*7.31)*.0075)+${print.toFixed(2)}*(-.0085*th.x+.00105*th.y)${fur ? `+${fur === 'dial' ? 'fuzz*dry' : (+fur).toFixed(2)}*fu*.024` : ''})+(1.-dry)*c2*.006;normal=bumpy(-vViewPosition,normal,hi/${k},1.);
      vec3 back=normalize(vViewPosition);normal=normalize(normal+back*max(0.,.16-dot(normal,back)));nonPerturbedNormal=normalize(nonPerturbedNormal+back*max(0.,.16-dot(nonPerturbedNormal,back)));`   // no spot of clay looks away from the camera: that gave bright scratches along the jaw
  });
}
/** Anything wet or varnished: eyes, a tongue. */
export function wet(color, { gloss = .22, coat = 1, uniforms = {}, head = '', color: paint = '', key = '' } = {}) {
  return hook(base(color, gloss, { clearcoat: coat, clearcoatRoughness: .13 }), 'wet' + key, { uniforms, head, skin: .4, alone: true, color: paint, normal: key ? '' : 'normal=bumpy(-vViewPosition,normal,fbm(own*30.)*.012,1.);' });
}
/** Knitted wool: rows of small v. around: columns to a unit, on what the front of a body shows */
export function knit(color, { every = 13, second = null, band = '0.', off = .6, wide = 1.25 } = {}) {
  const c2 = new T.Color(second || color);
  return hook(base(color, .92, { sheen: .35, sheenRoughness: .6, sheenColor: new T.Color(color).lerp(new T.Color('#fff'), .5) }), `knit${every}${band}${off}${wide}`, { skin: 0, uniforms: { other: { value: c2 } }, head: 'uniform vec3 other;',
    color: `float an=atan(own.x,own.z+${off.toFixed(2)})*${wide.toFixed(3)};vec2 g=vec2(an,own.y)*${(every).toFixed(1)}*vec2(1.,1.18);g+=.10*vec2(noise(own*9.),noise(own*8.+4.));float cx=floor(g.x),sx=fract(g.x)-.5,yy=g.y+abs(sx)*1.15,ro=fract(yy)-.5;float half_=(abs(sx)-.24)/.24;float hh=clamp(1.-half_*half_-pow(abs(ro)/.52,2.4),0.,1.);float fz=noise(own*150.),st=noise(vec3(g.x*9.+ro*5.*sign(sx),yy*3.,1.));
      diffuseColor.rgb=mix(diffuseColor.rgb,other,${band});diffuseColor.rgb*=(.30+.80*sqrt(hh))*(.82+.22*fz+.16*st);`,
    normal: 'normal=bumpy(-vViewPosition,normal,sqrt(hh)*.034+st*.006+fz*.004,1.);' });
}
/** Woven cloth, leather, oilskin: weave threads to a unit, crease: how much it folds, coat: shiny as a raincoat */
export function cloth(color, { weave = 90, crease = 1, coat = 0, rough = .85, tone = .3 } = {}) {
  return hook(base(color, rough, { clearcoat: coat, clearcoatRoughness: .25, sheen: coat ? 0 : .5, sheenRoughness: .7, sheenColor: new T.Color(color).lerp(new T.Color('#fff'), .4) }), `cloth${weave}${crease}${coat}${tone}`, { skin: 0,
    color: `float w1=fbm(own*3.1),w2=fbm(own*vec3(7.,3.,7.)+4.),wv=${weave ? `sin(own.x*${weave.toFixed(1)}*3.14159)*sin(own.y*${weave.toFixed(1)}*3.14159)` : '0.'},w3=noise(own*60.);diffuseColor.rgb*=1.+${tone.toFixed(2)}*((w1-.5)*1.3+(w3-.5)*.4+wv*.35);`,
    rough: 'roughnessFactor=clamp(roughnessFactor+(w1-.5)*.3,.05,1.);', normal: `normal=bumpy(-vViewPosition,normal,${crease.toFixed(2)}*(w2*.085+w1*.05)+wv*.0022+w3*.002,1.);` });
}
/** Wood with its grain along x, y or z; used metal */
export function wood(color, { along = 'x', size = 1, gloss = .1, tone = .75 } = {}) {
  const s = { x: 'vec3(.55,7.,7.)', y: 'vec3(7.,.55,7.)', z: 'vec3(7.,7.,.55)' }[along];
  return hook(base(color, .62 - .3 * gloss, { clearcoat: gloss, clearcoatRoughness: .3 }), `wood${along}${size}${gloss}${tone}`, { skin: 0,
    color: `vec3 q=own*${s}*${size.toFixed(2)};float g1=fbm(q*1.1+fbm(q*.45)*2.2),g2=noise(q*vec3(5.)),ring=.5+.5*sin((g1*7.+q.${along === 'y' ? 'x' : 'y'}*1.2)*6.);diffuseColor.rgb*=1.+${tone.toFixed(2)}*((ring-.5)*.42+(g2-.5)*.38+(g1-.5)*.9);diffuseColor.rgb*=.86+.28*noise(own*1.7*${size.toFixed(2)});`,
    rough: 'roughnessFactor=clamp(roughnessFactor+(g1-.5)*.4,.05,1.);', normal: 'normal=bumpy(-vViewPosition,normal,g2*.010+ring*.006,1.);' });
}
export function metal(color, { rough = .32, dirt = .5 } = {}) {
  return hook(base(color, rough, { metalness: 1 }), `metal${dirt}`, { skin: 0, color: `float d1=fbm(own*7.),d2=noise(own*70.);diffuseColor.rgb*=1.-${dirt.toFixed(2)}*smoothstep(.45,.8,d1)*.75;`, rough: 'roughnessFactor=clamp(roughnessFactor+(d1-.5)*.5+(d2-.5)*.12,.05,1.);', normal: 'normal=bumpy(-vViewPosition,normal,d1*.012+d2*.0015,1.);' });
}
export const glass = (color = '#ffffff', o = {}) => new T.MeshPhysicalMaterial({ color, roughness: .03, transparent: true, opacity: .035, clearcoat: 1, clearcoatRoughness: .10, envMapIntensity: 1.1, depthWrite: false, ...o });
export const lit = (color, by = 1) => new T.MeshBasicMaterial({ color: new T.Color(color).multiplyScalar(by) });
export { hook };
