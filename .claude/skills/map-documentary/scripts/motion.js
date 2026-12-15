// map-documentary motion. Reads CUES, DUR, AC (written by build.py). Seek-safe: every change is a GSAP tween or set on one
// paused timeline, so any frame can be rendered on its own.
//  - scene change: a 0.35 s dissolve (the old scene stays underneath until the new one is fully in)
//  - map: the camera is the plane's x / y / scale (flies from one point to another, or pushes in 18%), and the tilt eases
//    between two angles, so the ground seems to slide under you
//  - pins pop, the ring grows out of its centre, the route draws like a pen, a number counts up as it is said
function fmt(v, like) {
  if (/[KM]$/.test(like)) {
    if (v >= 999500) return (Math.round(v / 1e5) / 10).toString().replace(/\.0$/, "") + "M";
    if (v >= 1000) return Math.round(v / 1000) + "K";
    return Math.round(v).toString();
  }
  const m = like.match(/^(\D*)([\d,]*\.?\d*)(.*)$/) || [];
  const dec = (m[2] || "").includes(".") ? m[2].split(".")[1].length : 0;
  let s = v.toFixed(dec);
  if ((m[2] || "").includes(",")) s = Number(s).toLocaleString("en-US", { minimumFractionDigits: dec, maximumFractionDigits: dec });
  return (m[1] || "") + s + (m[3] || "");
}
function fit() {
  document.querySelectorAll(".big").forEach(el => {
    const max = +el.dataset.max || 940, w = el.scrollWidth, fs = parseFloat(getComputedStyle(el).fontSize);
    if (w > max) el.style.fontSize = Math.floor(fs * max / w) + "px";
  });
  document.querySelectorAll(".ttl").forEach(el => {
    const max = document.getElementById("root").clientWidth - 140, w = el.scrollWidth, fs = parseFloat(getComputedStyle(el).fontSize);
    if (w > max) el.style.fontSize = Math.max(70, Math.floor(fs * max / w)) + "px";
  });
}
const VOX = () => document.getElementById("root").classList.contains("vox");
const FADE = 0.35;
function build() {
  fit();
  const tl = gsap.timeline({ paused: true });
  CUES.forEach(c => tl.set("#s" + c.i, { opacity: 0, zIndex: c.i + 1 }, 0));
  for (const c of CUES) {
    const i = c.i, s = "#s" + i, T = c.t0;
    const t1 = CUES[i + 1] ? CUES[i + 1].t0 + FADE : DUR;
    // ---- scene in / out
    if (i === 0) tl.fromTo(s, { opacity: 0 }, { opacity: 1, duration: 0.5, ease: "power1.out", immediateRender: false }, 0);
    else {
      tl.fromTo(s, { opacity: 0 }, { opacity: 1, duration: FADE, ease: "power1.out", immediateRender: false }, T);
      tl.set("#s" + (i - 1), { opacity: 0 }, T + FADE + 0.02);
    }
    const ready = i === 0 ? 0.2 : T + 0.15;
    // ---- camera
    if (c.from_cam) {
      const f = c.from_cam, g = c.to_cam, span = Math.max(0.5, t1 - T);
      tl.fromTo("#cm" + i, { x: f.x, y: f.y, scale: f.s, transformOrigin: "0 0" },
        { x: g.x, y: g.y, scale: g.s, duration: span, ease: c.fly ? "sine.inOut" : "none", immediateRender: false }, T);
      const bear = c.bearing || [0, 0];
      tl.fromTo("#hd" + i, { rotation: bear[0], transformOrigin: "50% " + (FOCUS * 100) + "%" },
        { rotation: bear[1], duration: span, ease: c.fly ? "sine.inOut" : "none", immediateRender: false }, T);
      const k = c.tilt[1] > 20 || c.tilt[0] > 20 ? 1.32 : 1;
      tl.fromTo("#tl" + i, { rotateX: c.tilt[0], scale: k, transformOrigin: "50% " + (FOCUS * 100) + "%" },
        { rotateX: c.tilt[1], scale: k, duration: span, ease: "none", immediateRender: false }, T);
      if (c.route !== null && c.route !== undefined)
        tl.fromTo("#rt" + i, { strokeDashoffset: 1 }, { strokeDashoffset: 0, duration: Math.min(2.6, Math.max(0.8, t1 - c.route - 0.6)), ease: "power1.inOut", immediateRender: false }, c.route);
      if (c.ring !== null && c.ring !== undefined) {
        tl.fromTo("#rg" + i, { opacity: 0, scale: 0.15, transformOrigin: "50% 50%" }, { opacity: 1, scale: 1, duration: 0.7, ease: "power3.out", immediateRender: false }, c.ring);
        if (document.getElementById("rl" + i)) tl.fromTo("#rl" + i, { opacity: 0, y: 10 }, { opacity: 1, y: 0, duration: 0.3, ease: "power2.out", immediateRender: false }, c.ring + 0.5);
      }
      c.pins.forEach((tp, j) => tl.fromTo("#px" + i + "_" + j + " .pop", { opacity: 0, scale: 0.3 }, { opacity: 1, scale: 1, duration: 0.35, ease: "back.out(2.2)", immediateRender: false }, tp));
    }
    // ---- 3D blocks rise out of the ground, can be hit (top band red) and sink (scale on the third axis only; opacity
    //      would flatten them)
    (c.blocks || []).forEach((b, j) => {
      const el = document.getElementById("bk" + i + "_" + j), o = { p: b.grow ? 0.001 : 1 }, rot = +el.dataset.rot || 0;
      b.o = o;
      const draw = () => { el.style.transform = "rotateZ(" + rot + "deg) scale3d(1, 1, " + Math.max(0.001, o.p) + ")"; };
      tl.set(el, { visibility: "visible" }, b.rise);
      tl.fromTo(o, { p: 0.001 }, { p: 1, duration: b.grow ? 0.9 : 0.01, ease: "power3.out", immediateRender: false, onUpdate: draw }, b.rise);
      if (b.hit !== null) tl.set(el, { "--hc": AC }, b.hit);
      if (b.fall !== null) {
        tl.fromTo(o, { p: 1 }, { p: 0.001, duration: 1.4, ease: "power2.in", immediateRender: false, onUpdate: draw }, b.fall);
        tl.set(el, { visibility: "hidden" }, b.fall + 1.4);
      }
    });
    // ---- planes flying a route: the icon moves leg by leg on the map, the trail draws with it (same clock, same ease)
    (c.movers || []).forEach((mv, j) => {
      const el = "#mv" + i + "_" + j, rot = el + " .rot", s0 = mv.segs[0];
      tl.set(el, { opacity: 1, x: s0.x, y: s0.y }, mv.t);
      mv.segs.forEach((g, k) => {
        tl.set(rot, { rotation: g.rot }, mv.t + g.t);
        tl.fromTo(el, { x: g.x, y: g.y }, { x: g.x1, y: g.y1, duration: g.d, ease: "none", immediateRender: false }, mv.t + g.t);
        tl.fromTo("#tr" + i + "_" + j + "_" + k, { attr: { x2: g.x, y2: g.y } },
          { attr: { x2: g.x1, y2: g.y1 }, duration: g.d, ease: "none", immediateRender: false }, mv.t + g.t);
      });
      if (mv.hide) tl.set(el, { opacity: 0 }, mv.t + mv.dur);
    });
    // ---- a sky full of planes, then they land one by one
    if (c.swarm) for (let k = 0; k < c.swarm.n; k++) {
      const el = "#sw" + i + "_" + k, r = ((k * 7919) % 1000) / 1000;
      tl.fromTo(el, { opacity: 0 }, { opacity: 1, duration: 0.25, immediateRender: false }, c.swarm.t + 0.9 * r);
      if (c.swarm.land !== null) tl.to(el, { opacity: 0, duration: 0.25 }, c.swarm.land + c.swarm.over * ((k * 3571) % 1000) / 1000);
    }
    // ---- photo
    const ph = document.getElementById("ph" + i);
    if (ph) tl.fromTo(ph, { scale: 1.0 }, { scale: 1.14, duration: Math.max(0.5, t1 - T), ease: "none", immediateRender: false }, T);
    // ---- title card
    if (document.getElementById("tt" + i)) {
      tl.fromTo("#kk" + i, { opacity: 0, y: 10 }, { opacity: 0.85, y: 0, duration: 0.5, ease: "power2.out", immediateRender: false }, ready);
      tl.fromTo("#tt" + i, { opacity: 0, y: 24, filter: "blur(10px)" }, { opacity: 1, y: 0, filter: "blur(0px)", duration: 0.7, ease: "power2.out", immediateRender: false }, ready + 0.15);
    }
    // ---- place / date stamp
    if (document.getElementById("pb" + i))
      tl.fromTo("#pb" + i, { opacity: 0, y: -10 }, { opacity: 1, y: 0, duration: 0.4, ease: "power2.out", immediateRender: false }, ready + 0.1);
    // ---- the number
    const big = document.getElementById("bg" + i);
    if (big) {
      const at = Math.max(ready, c.at - 0.3);
      if (VOX()) tl.fromTo("#nb" + i, { opacity: 0, scale: 0.9, transformOrigin: "0% 100%" }, { opacity: 1, scale: 1, duration: 0.35, ease: "back.out(1.8)", immediateRender: false }, at);
      else tl.fromTo(big, { opacity: 0, scale: 0.94, filter: "blur(14px)" }, { opacity: 1, scale: 1, filter: "blur(0px)", duration: 0.45, ease: "power2.out", immediateRender: false }, at);
      if (c.count !== null && c.count !== undefined) {
        const o = { v: c.from };
        big.textContent = fmt(c.from, c.big);
        tl.fromTo(o, { v: c.from }, { v: c.count, duration: Math.min(1.6, Math.max(0.6, t1 - at - 0.4)), ease: "power2.out", immediateRender: false,
          onUpdate: () => { big.textContent = fmt(o.v, c.big); } }, at);
      }
      if (!VOX() && document.getElementById("un" + i)) tl.fromTo("#un" + i, { opacity: 0, y: 14 }, { opacity: 1, y: 0, duration: 0.4, ease: "power2.out", immediateRender: false }, at + 0.35);
    }
    // ---- caption chips: each line on its word, its pieces wiping in one after another
    (c.chips || []).forEach((tc, k) => {
      document.querySelectorAll("#cl" + i + "_" + k + " span").forEach((sp, n) => {
        const at = Math.max(ready, tc) + 0.09 * n;
        if (sp.classList.contains("ck")) tl.fromTo(sp, { opacity: 0, clipPath: "inset(0% 100% 0% 0%)" }, { opacity: 1, clipPath: "inset(0% 0% 0% 0%)", duration: 0.28, ease: "power2.out", immediateRender: false }, at);
        else tl.fromTo(sp, { opacity: 0, y: 12 }, { opacity: 1, y: 0, duration: 0.3, ease: "power2.out", immediateRender: false }, at);
      });
    });
    // ---- caption
    if (document.getElementById("cp" + i))
      tl.fromTo("#cp" + i, { opacity: 0, y: 18 }, { opacity: 1, y: 0, duration: 0.5, ease: "power2.out", immediateRender: false }, Math.max(ready, c.cap));
  }
  // pins, planes and the swarm are drawn flat on screen at the point of their map position. Projected with arithmetic
  // from GSAP's own values (camera x/y/scale, tilt angle and scale), the CSS perspective and its origin: no DOM
  // measuring, so every frame is the same whatever order the frames are rendered in.
  const root = document.getElementById("root"), RW = root.offsetWidth, RH = root.offsetHeight;
  const proj = (i, x, y, h = 0) => {          // map point (x, y), h px above the ground -> screen point
    const cm = document.getElementById("cm" + i), tlt = document.getElementById("tl" + i), hd = document.getElementById("hd" + i);
    const s = gsap.getProperty(cm, "scaleX"), X = gsap.getProperty(cm, "x") + s * x, Y = gsap.getProperty(cm, "y") + s * y;
    const ox = RW / 2, oy = RH * FOCUS, be = gsap.getProperty(hd, "rotation") * Math.PI / 180;
    const rx = Math.cos(be) * (X - ox) - Math.sin(be) * (Y - oy), ry = Math.sin(be) * (X - ox) + Math.cos(be) * (Y - oy);
    const k = gsap.getProperty(tlt, "scaleX"), th = gsap.getProperty(tlt, "rotationX") * Math.PI / 180;
    const dx = k * rx, dy = k * ry * Math.cos(th) - h * Math.sin(th), z = k * ry * Math.sin(th) + h * Math.cos(th);
    const f = PERSP / (PERSP - z);
    return [ox + dx * f, oy + dy * f];
  };
  const put = (el, xy) => { el.style.transform = "translate(" + xy[0].toFixed(1) + "px," + xy[1].toFixed(1) + "px)"; };
  const blabels = [...document.querySelectorAll(".bkl")].map(el => ({ el, i: +el.dataset.s, j: +el.dataset.b, x: +el.dataset.x, y: +el.dataset.y, h: +el.dataset.h }));
  const pins = [...document.querySelectorAll(".pinx")].map(el => ({ el, i: el.dataset.s, x: +el.dataset.x, y: +el.dataset.y }));
  const place = () => {
    for (const p of pins) put(p.el, proj(p.i, p.x, p.y));
    for (const b of blabels) {
      const o = (CUES[b.i].blocks[b.j] || {}).o, p = o ? o.p : 0;
      b.el.style.opacity = p > 0.15 ? 1 : 0;
      put(b.el, proj(b.i, b.x, b.y, b.h * p));
    }
  };
  tl.eventCallback("onUpdate", place);
  tl.to("#s" + (CUES.length - 1), { opacity: 0, duration: 0.45, ease: "power1.in" }, DUR - 0.45);
  tl.to({}, { duration: 0.01 }, DUR - 0.01);
  window.__timelines = window.__timelines || {};
  window.__timelines["main"] = tl;
  place();
}
document.fonts.load('800 100px Inter').then(() => document.fonts.load('italic 70px Serif')).then(() => document.fonts.ready).then(build);
