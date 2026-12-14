// paper-story-film motion, measured frame by frame on the reference style (30 fps):
//  - scene change = torn-paper wipe, 0.33 s: the old page is pulled UP with a torn edge (trans "up"),
//    or the new page sweeps in from the RIGHT with a torn left edge (trans "left"); a white paper rim + soft shadow on the edge
//  - big word: fades in from blur, light grey to navy, 0.4 s, no scale, no bounce
//  - slips and tags: short fade, a few px of travel
//  - photos: "rise" (up from below, 0.45 s), "grow" (revealed from the bottom up, 0.9 s), "fade", "slide" (from the side),
//    "fly" (crosses the frame for the whole scene), then a slow drift
//  - bars grow from the baseline, the value label rides the top of the bar and counts as it grows
//  - camera push 3% per scene, clouds drift
// Reads CUES, DUR, AC (written by build.py). Seek-safe: every change is a GSAP tween or set on one paused timeline.
function fmt(v, like) {
  if (/[KM]$/.test(like)) {
    if (v >= 999500) return (Math.round(v / 1e5) / 10).toString().replace(/\.0$/, "") + "M";
    if (v >= 1000) return Math.round(v / 1000) + "K";
    return Math.round(v).toString();
  }
  const dec = like.includes(".") ? like.split(".")[1].replace(/[^0-9]/g, "").length : 0;
  let s = v.toFixed(dec);
  if (like.includes(",")) s = Number(s).toLocaleString("en-US", { minimumFractionDigits: dec, maximumFractionDigits: dec });
  return s + (like.endsWith("%") ? "%" : "");
}
function fit() {
  document.querySelectorAll(".big").forEach(el => {
    const w = el.scrollWidth;
    if (w > 940) el.style.fontSize = Math.floor(250 * 940 / w) + "px";
  });
}
const TR = 0.33;
const RIM_UP = "drop-shadow(0 6px 0 #FBF8F1) drop-shadow(0 12px 14px rgba(60,40,20,.32))";
const RIM_LEFT = "drop-shadow(-6px 0 0 #FBF8F1) drop-shadow(-14px 0 16px rgba(60,40,20,.32))";
function build() {
  fit();
  const tl = gsap.timeline({ paused: true });
  CUES.forEach(c => tl.set("#s" + c.i, { opacity: 0, zIndex: 1 }, 0));
  for (const c of CUES) {
    const i = c.i, s = "#s" + i;
    const T = c.t0;
    // ---- scene in
    if (i === 0) {
      tl.fromTo(s, { opacity: 0 }, { opacity: 1, duration: 0.45, ease: "power1.out", immediateRender: false }, 0);
    } else {
      const prev = "#s" + (i - 1);
      tl.set(s, { opacity: 1 }, T);
      if (c.trans === "left") {
        tl.set(prev, { zIndex: 2 }, T); tl.set(s, { zIndex: 3, filter: RIM_LEFT }, T);
        tl.fromTo("#ca" + i, { "--q": 104 }, { "--q": -4, duration: TR, ease: "power2.inOut", immediateRender: false }, T);
        tl.set(s, { filter: "none" }, T + TR);
      } else {
        tl.set(prev, { zIndex: 3, filter: RIM_UP }, T); tl.set(s, { zIndex: 2 }, T);
        tl.fromTo("#cb" + (i - 1), { "--p": 104 }, { "--p": -4, duration: TR, ease: "power2.in", immediateRender: false }, T);
      }
      tl.set(prev, { opacity: 0 }, T + TR + 0.02);
    }
    const t1 = (CUES[i + 1] ? CUES[i + 1].t0 + TR : DUR);
    const ready = i === 0 ? 0.15 : T + 0.12;
    tl.fromTo("#cam" + i, { scale: 1 }, { scale: 1.03, duration: t1 - T, ease: "none", immediateRender: false }, T);
    // ---- type
    tl.fromTo("#sl" + i, { opacity: 0, y: -6 }, { opacity: 1, y: 0, duration: 0.25, ease: "power2.out", immediateRender: false }, ready);
    const big = document.getElementById("bg" + i);
    const shownAt = c.from ? ready + 0.05 : Math.max(ready, c.at - 0.3);
    tl.fromTo(big, { opacity: 0, filter: "blur(12px)", color: "#AEB6C6" }, { opacity: 1, filter: "blur(0px)", color: AC, duration: 0.4, ease: "power2.out", immediateRender: false }, shownAt);
    if (c.count !== null && c.count !== undefined) {
      const o = { v: c.from };
      big.textContent = fmt(c.from, c.big);
      tl.fromTo(o, { v: c.from }, { v: c.count, duration: 0.9, ease: "power2.out", immediateRender: false,
        onUpdate: () => { big.textContent = fmt(o.v, c.big); } }, Math.max(ready, c.at - 0.3));
    }
    tl.fromTo("#sb" + i, { opacity: 0, x: 8 }, { opacity: 1, x: 0, duration: 0.25, ease: "power2.out", immediateRender: false }, Math.max(ready, c.at + 0.25));
    ["a", "b"].forEach((q, k) => { const el = document.getElementById("cw" + i + q);
      if (el) tl.fromTo(el, { x: k ? 30 : -30 }, { x: k ? -50 : 50, duration: t1 - T, ease: "none", immediateRender: false }, T); });
    // ---- built-in pieces
    if (c.kind === "people") {
      for (let j = 0; j < c.n; j++) tl.fromTo("#f" + i + "_" + j, { opacity: 0, y: 14 }, { opacity: 1, y: 0, duration: 0.2, ease: "power2.out", immediateRender: false }, c.at + 0.1 + j * 0.02);
    } else if (c.kind === "paper") {
      tl.fromTo("#nw" + i, { opacity: 0, y: 120 }, { opacity: 1, y: 0, duration: 0.45, ease: "power3.out", immediateRender: false }, ready + 0.05);
      if (document.getElementById("st" + i)) tl.fromTo("#st" + i, { opacity: 0, scale: 1.8 }, { opacity: .9, scale: 1, duration: 0.14, ease: "power4.in", immediateRender: false }, Math.min(c.at + 0.35, t1 - 0.6));
    } else if (c.kind === "count") {
      const span = Math.min(1.3, (t1 - c.at) * 0.7);
      for (let j = 0; j < c.n; j++) tl.set("#q" + i + "_" + j, { backgroundColor: AC }, c.at - 0.25 + span * j / c.n);
    } else if (c.kind === "bars") {
      const ts = c.bars.length ? c.bars : [ready + 0.2, c.at];
      ts.forEach((tb, j) => {
        const lab = document.getElementById("bl" + i + "_" + j), like = c.btext[j], o = { v: 0 };
        tl.fromTo("#b" + i + "_" + j, { scaleY: 0 }, { scaleY: 1, duration: 0.9, ease: "power2.out", immediateRender: false }, tb - 0.1);
        tl.fromTo(lab, { opacity: 0, y: c.bh[j] }, { opacity: 1, y: 0, duration: 0.9, ease: "power2.out", immediateRender: false }, tb - 0.1);
        tl.fromTo(o, { v: 0 }, { v: c.bv[j], duration: 0.9, ease: "power2.out", immediateRender: false,
          onUpdate: () => { lab.textContent = fmt(o.v, like); } }, tb - 0.1);
      });
      tl.fromTo("#ax" + i, { scaleY: 0 }, { scaleY: 1, duration: 0.35, ease: "power2.out", immediateRender: false }, ready);
      tl.to("#pn" + i + " path", { strokeDashoffset: 0, duration: 0.45, ease: "power1.inOut" }, ts[ts.length - 1] + 0.9);
    }
    // ---- photos, tags, stamp
    (c.photos || []).forEach((p, j) => {
      const id = "#p" + i + "_" + j, t = Math.max(ready, p.t - 0.1);
      let d = 0.45;
      if (i > 0 && t <= T + TR + 0.05 && p.in !== "fly") {     // already on the page when the old one tears away
        tl.set(id, { opacity: 1 }, T);
        tl.to(id, { x: p.drift[0], y: p.drift[1], duration: Math.max(0.3, t1 - T), ease: "none" }, T);
        return;
      }
      if (p.in === "fly") {
        tl.fromTo(id, { opacity: 1, x: -1100 }, { x: 1100, duration: t1 - T, ease: "none", immediateRender: false }, T);
        return;
      } else if (p.in === "grow") {
        d = 0.9;
        tl.fromTo(id, { opacity: 1, clipPath: "inset(100% 0% 0% 0%)" }, { clipPath: "inset(0% 0% 0% 0%)", duration: d, ease: "power2.inOut", immediateRender: false }, t);
      } else if (p.in === "fade") {
        d = 0.4;
        tl.fromTo(id, { opacity: 0, filter: "blur(8px)" }, { opacity: 1, filter: "blur(0px)", duration: d, ease: "power2.out", immediateRender: false }, t);
      } else if (p.in === "slide") {
        d = 0.5;
        tl.fromTo(id, { opacity: 1, x: 700 }, { x: 0, duration: d, ease: "power3.out", immediateRender: false }, t);
      } else {   // rise
        tl.fromTo(id, { opacity: 1, y: 260 }, { y: 0, duration: d, ease: "power3.out", immediateRender: false }, t);
      }
      tl.to(id, { x: p.drift[0], y: p.drift[1], duration: Math.max(0.3, t1 - t - d), ease: "none" }, t + d);
    });
    (c.tags || []).forEach((tt, j) => tl.fromTo("#tg" + i + "_" + j, { opacity: 0, y: 6 }, { opacity: 1, y: 0, duration: 0.25, ease: "power2.out", immediateRender: false }, Math.max(ready, tt)));
    if (c.stamp !== null && c.stamp !== undefined && c.kind !== "paper")
      tl.fromTo("#st" + i, { opacity: 0, scale: 1.8 }, { opacity: .9, scale: 1, duration: 0.14, ease: "power4.in", immediateRender: false }, c.stamp);
  }
  tl.to({}, { duration: 0.01 }, DUR - 0.01);
  window.__timelines["main"] = tl;
}
document.fonts.load('800 100px Play').then(() => document.fonts.load('700 26px Inter')).then(() => document.fonts.ready).then(build);
