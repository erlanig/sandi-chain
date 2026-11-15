// Pustaka adegan v2: satu jam (window.seek), panggung 3D, lapisan cahaya, sapuan, rack focus, kartu bab, letterbox.
// Tidak ada setTimeout, animasi CSS, atau Math.random di jalur render. Tidak ada subtitel (narasi direkam tim).
(function () {
  const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
  const lerp = (a, b, k) => a + (b - a) * k;
  const prog = (t, a, d) => (d <= 0 ? (t >= a ? 1 : 0) : clamp((t - a) / d));
  const E = {
    lin: (p) => p,
    oc: (p) => 1 - Math.pow(1 - p, 3),
    ioc: (p) => (p < 0.5 ? 4 * p * p * p : 1 - Math.pow(-2 * p + 2, 3) / 2),
    oq: (p) => 1 - Math.pow(1 - p, 5),
    sine: (p) => -(Math.cos(Math.PI * p) - 1) / 2, // gerak kamera
    // massa: overshoot 3-4% lalu diam (bukan pantulan)
    spring: (p) => (p >= 1 ? 1 : 1 - Math.exp(-9 * p) * Math.cos(9 * p)),
  };
  const FR = 1 / 30;

  function el(tag, cls, parent, html) {
    const e = document.createElement(tag);
    if (cls) e.className = cls;
    if (html != null) e.innerHTML = html;
    if (parent) parent.appendChild(e);
    return e;
  }
  function svg(tag, attrs, parent) {
    const e = document.createElementNS('http://www.w3.org/2000/svg', tag);
    for (const k in attrs || {}) e.setAttribute(k, attrs[k]);
    if (parent) parent.appendChild(e);
    return e;
  }
  function css(e, o) { for (const k in o) e.style[k] = o[k]; return e; }
  const px = (v) => (typeof v === 'number' ? v + 'px' : v);
  function box(e, x, y, w, h) { css(e, { left: px(x), top: px(y) }); if (w != null) e.style.width = px(w); if (h != null) e.style.height = px(h); return e; }

  // teks kata demi kata, mask naik
  function words(target, text) {
    target.textContent = '';
    const out = [];
    text.split(/(\s+)/).forEach((w) => {
      if (/^\s+$/.test(w)) { target.appendChild(document.createTextNode(' ')); return; }
      if (!w) return;
      const m = el('span', 'wm', target);
      out.push(el('span', '', m, w.replace(/&/g, '&amp;').replace(/</g, '&lt;')));
    });
    return out;
  }
  function reveal(spans, t, t0, { stagger = 4 * FR, dur = 0.5, dy = 16, out = null } = {}) {
    spans.forEach((s, i) => {
      const k = E.oc(prog(t, t0 + i * stagger, dur));
      let o = k, y = (1 - k) * dy;
      if (out != null && t >= out) { o = 0; y = 0; } // keluar dengan cut, bukan fade
      s.style.transform = Math.abs(y) < 1e-6 ? 'none' : `translateY(${y.toFixed(3)}px)`;
      s.style.opacity = o >= 1 ? '' : o.toFixed(4);
    });
  }
  function show(e, t, t0, { dur = 0.5, dy = 0, dx = 0, out = null, ease = E.oc, scale = 0 } = {}) {
    const k = ease(prog(t, t0, dur));
    let o = clamp(k * 1.4);
    if (out != null && t >= out) o = 0;
    e.style.opacity = o >= 1 ? '' : o.toFixed(4);
    e.style.transform = k >= 1 ? 'none' : `translate(${((1 - k) * dx).toFixed(3)}px, ${((1 - k) * dy).toFixed(3)}px)` + (scale ? ` scale(${lerp(1 - scale, 1, k).toFixed(5)})` : '');
    return k;
  }
  // terlihat hanya di rentang [a, b): potongan keras antar shot
  function during(e, t, a, b = 1e9) { e.style.visibility = t >= a && t < b ? 'visible' : 'hidden'; return t >= a && t < b; }
  function draw(path, t, t0, dur, ease = E.ioc) {
    if (!path.__len) { path.__len = path.getTotalLength(); path.style.strokeDasharray = path.__len + ' ' + path.__len; }
    const k = ease(prog(t, t0, dur));
    path.style.strokeDashoffset = (path.__len * (1 - k)).toFixed(3);
    path.style.opacity = k > 0 ? 1 : 0;
    return k;
  }
  // cap jatuh: dari besar, overshoot kecil, bayangan menegang 6 bingkai
  function stamp(e, t, t0, rot = -4) {
    if (t < t0) { e.style.opacity = 0; return 0; }
    const k = prog(t, t0, 0.42);
    const s = lerp(1.9, 1, E.spring(k));
    const press = prog(t, t0 + 0.28, 6 * FR);
    const sh = press < 1 ? 18 * (1 - press) : 0;
    e.style.opacity = clamp(k * 3).toFixed(4);
    e.style.transform = `rotate(${rot}deg) scale(${s.toFixed(5)})`;
    e.style.filter = sh > 0 ? `drop-shadow(0 ${sh.toFixed(2)}px ${(sh * 1.4).toFixed(2)}px rgba(0,0,0,${(0.35 * (1 - press)).toFixed(3)}))` : '';
    return k;
  }
  const blink = (t, rate = 1.06) => (Math.floor(t / (rate / 2)) % 2 === 0 ? 1 : 0);
  const rng = (seed) => () => ((seed = (seed * 16807) % 2147483647) / 2147483647);
  const blur = (e, v) => { e.style.filter = v > 0.05 ? `blur(${v.toFixed(2)}px)` : ''; };

  const F = { clamp, lerp, prog, E, FR, el, svg, css, box, words, reveal, show, during, draw, stamp, blink, rng, blur, cues: [] };
  // cue efek suara: x = posisi layar (0..1920) untuk pan stereo
  F.cue = (type, t, x = 960, gain = 0) => F.cues.push({ type, t: +t.toFixed(3), pan: +clamp((x - 960) / 960, -1, 1).toFixed(2), gain });

  F.boot = async function (n, build) {
    const q = new URLSearchParams(location.search);
    const render = q.has('render');
    const [tl, facts, rects] = await Promise.all(['../timeline.json', '../facts.json', '../assets/ui/rects.json'].map((u) => fetch(u).then((r) => r.json())));
    const sc = tl.scenes.find((s) => s.scene === n);
    F.scene = sc; F.facts = facts; F.rects = rects; F.D = sc.duration;
    const sent = (id) => sc.sentences.find((s) => s.id === id);
    F.S = (id) => sent(id).rel;                       // awal slot
    F.Se = (id) => sent(id).rel + sent(id).slot;      // akhir slot
    // perkiraan waktu sebuah kata di dalam slot (posisi karakter x durasi bicara); menyesuaikan diri saat slot dihitung ulang
    F.W = (id, sub) => { const s = sent(id); const i = s.text.indexOf(sub); if (i < 0) throw new Error(`"${sub}" tidak ada di ${id}`); return s.rel + (i / s.text.length) * (s.slot - 0.35); };

    const stage = el('div', '', document.body); stage.id = 'stage';
    // panggung 3D: persp > world (kamera) > benda
    const persp = el('div', 'persp', stage);
    const world = el('div', 'world', persp);
    F.stage = stage; F.world = world;
    F.cam = ({ x = 0, y = 0, z = 0, rx = 0, ry = 0, rz = 0, s = 1 } = {}) => {
      world.style.transform = `translate3d(${x.toFixed(3)}px, ${y.toFixed(3)}px, ${z.toFixed(3)}px) rotateX(${rx.toFixed(4)}deg) rotateY(${ry.toFixed(4)}deg) rotateZ(${rz.toFixed(4)}deg) scale(${s.toFixed(5)})`;
    };
    F.plane = (cls, parent = world) => el('div', 'abs ' + (cls || ''), parent);
    // key light: vinyet terarah, gelap 0 -> 70% di tepi; pusat cahaya bisa digeser
    const light = el('div', 'light', stage);
    F.light = (x, y, r = 900, dark = 0.7) => {
      light.style.background = `radial-gradient(ellipse ${r.toFixed(1)}px ${(r * 0.72).toFixed(1)}px at ${x.toFixed(1)}px ${y.toFixed(1)}px, rgba(4,8,5,0) 0%, rgba(4,8,5,${(dark * 0.35).toFixed(3)}) 55%, rgba(4,8,5,${dark.toFixed(3)}) 100%)`;
    };
    F.light(960, 540, 1100, 0.7);
    // sapuan cahaya: pita lembut yang melintas SEKALI di atas benda (benda harus overflow hidden)
    F.sweep = (obj, { gold = false, a = 0.12, w = 0.42 } = {}) => {
      const s = el('div', 'sweep', obj);
      const c = gold ? '241,207,106' : '255,255,255';
      s.style.background = `linear-gradient(100deg, rgba(${c},0) 0%, rgba(${c},${a}) 50%, rgba(${c},0) 100%)`;
      s.style.width = w * 100 + '%';
      return (t, t0, dur = 2.0) => {
        const k = prog(t, t0, dur);
        s.style.opacity = k > 0 && k < 1 ? 1 : 0;
        s.style.transform = `translateX(${lerp(-140, 340, E.sine(k)).toFixed(3)}%) skewX(-18deg)`;
      };
    };
    // lapisan di atas dunia (super, label) dan bilah letterbox
    const over = el('div', 'over', stage); F.over = over;
    const barT = el('div', 'bar-t', stage), barB = el('div', 'bar-b', stage);
    const ctx = el('div', 'ctx mono', barT, n === 10 ? '' : 'KARTIKA CYBER HACKATHON 2026');
    F.letterbox = (k) => { const h = (138 * E.sine(clamp(k))).toFixed(2) + 'px'; barT.style.height = h; barB.style.height = h; ctx.style.opacity = k >= 1 ? '' : clamp(k * 2 - 1).toFixed(3); };
    F.letterbox(0);
    F.sim = () => { const s = el('div', '', over, 'DATA SIMULASI'); s.id = 'simlabel'; return s; };
    // super: judul pendek (maks. 4 kata)
    F.super = (text, { x = 120, y = 800, size = 96, color = '', align = 'left', parent = over } = {}) => {
      const e = el('div', 'abs title super', parent);
      css(e, { left: px(x), top: px(y), fontSize: px(size), color, textAlign: align });
      if (align !== 'left') e.style.width = px(1920 - 2 * x);
      e.w = words(e, text);
      return e;
    };

    // kartu bab: hitam 8 bingkai, nomor emas + garis 1 px, kata 220 px naik dari mask, tahan 1,6 s, cut
    let card = null;
    if (sc.card) {
      const lead = sc.sentences[0].rel;
      const c = el('div', 'card', stage);
      const no = el('div', 'no title', c, sc.card.no);
      const ln = el('div', 'ln', c), run = el('div', 'run', c);
      const wd = el('div', 'wd title', c); const ww = words(wd, sc.card.word);
      F.cardEnd = lead + 0.5 + 1.6;
      F.cue('sub', lead, 960);
      card = (t) => {
        c.style.visibility = t < F.cardEnd ? 'visible' : 'hidden';
        show(no, t, 8 * FR, { dur: 0.3, dy: 10 });
        ln.style.transform = `scaleX(${E.ioc(prog(t, 8 * FR + 0.08, lead - 8 * FR)).toFixed(5)})`;
        reveal(ww, t, lead, { dy: 230, dur: 0.5 });
        // detail hidup selama hold: kilau tipis berjalan di garis emas
        const r = prog(t, lead + 0.5, 1.6);
        run.style.opacity = r > 0 && r < 1 ? 1 : 0;
        run.style.transform = `translateX(${lerp(0, 1340, r).toFixed(2)}px)`;
      };
    } else F.cardEnd = 0;

    const update = await build(stage, F);
    const imgs = [...stage.querySelectorAll('img')];
    await Promise.all(imgs.map((i) => (i.complete ? i.decode().catch(() => {}) : new Promise((ok) => { i.onload = i.onerror = ok; }))));
    await Promise.all(['700 40px "Barlow Condensed"', '400 40px "Plus Jakarta Sans"', '500 40px "Plus Jakarta Sans"', '600 40px "Plus Jakarta Sans"', '700 40px "Plus Jakarta Sans"', '400 40px "IBM Plex Mono"', '500 40px "IBM Plex Mono"'].map((f) => document.fonts.load(f)));
    await document.fonts.ready;
    window.__duration = sc.duration;
    window.__cues = F.cues;
    window.__errs = [];
    window.seek = (t) => {
      t = Math.max(0, Math.min(sc.duration, t));
      try { update(t); if (card) card(t); } catch (e) { window.__errs.push(String(e && e.stack || e)); }
      if (render) {
        // Raster deterministik: lapisan 3D (composited) bisa memakai ulang tile dari skala seek sebelumnya.
        // Buang semua lapisan lalu bangun lagi, supaya tiap bingkai dirasterisasi dari nol pada skala saat ini.
        stage.style.display = 'none'; void stage.offsetHeight; stage.style.display = '';
      }
      return true;
    };
    window.seek(q.has('t') ? +q.get('t') : 0);
    window.__ready = true;
    if (!render) {
      const fit = () => { const s = Math.min(innerWidth / 1920, innerHeight / 1080); stage.style.transform = `scale(${s})`; };
      fit(); addEventListener('resize', fit);
      const t0 = performance.now() - (q.has('t') ? +q.get('t') * 1000 : 0);
      const loop = () => { window.seek(((performance.now() - t0) / 1000) % sc.duration); requestAnimationFrame(loop); };
      requestAnimationFrame(loop);
    }
  };
  // galat saat membangun adegan dicatat supaya alat render/QA bisa melaporkannya
  const boot0 = F.boot;
  F.boot = (n, build) => boot0(n, build).catch((e) => { window.__bootErr = String((e && e.stack) || e); throw e; });
  window.F = F;
})();
