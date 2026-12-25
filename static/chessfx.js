/* Chess effects shared by the player site and the lab: switches, sounds, full-screen rain, board fire and dust.
   Sound files and credits: /static/sfx/ (see CREDITS.txt). */
// ---- chess effects: switches, sounds, full-screen rain, board fire and dust
const FX = (() => { const d = {bar: true, anim: true, sound: true}; try { return Object.assign(d, JSON.parse(localStorage.getItem('chess.fx'))); } catch (e) { return d; } })();
function saveFx() { try { localStorage.setItem('chess.fx', JSON.stringify(FX)); } catch (e) { /* ignore */ } }
const SFX = {ac: null, buf: {}, loading: null, master: null};
const SFX_NAMES = ['slide', 'land', 'step', 'capture', 'dust', 'castle', 'grow', 'sparkle', 'check', 'thunder', 'draw', 'confetti', 'applause', 'lose', 'start', 'lowtime'];
function sfxCtx() {
  if (!SFX.ac) {
    try { SFX.ac = new (window.AudioContext || window.webkitAudioContext)(); } catch (e) { return null; }
    SFX.master = SFX.ac.createGain(); SFX.master.gain.value = 0.8; SFX.master.connect(SFX.ac.destination);
  }
  if (SFX.ac.state === 'suspended') SFX.ac.resume().catch(() => {});
  return SFX.ac;
}
function sfxLoad() {
  if (SFX.loading) return SFX.loading;
  const a = sfxCtx(); if (!a) return Promise.resolve();
  SFX.loading = Promise.all(SFX_NAMES.map(n => fetch('/static/sfx/' + n + '.mp3').then(r => r.arrayBuffer())
    .then(b => new Promise((ok, no) => a.decodeAudioData(b, ok, no))).then(d => { SFX.buf[n] = d; }).catch(() => {})));
  return SFX.loading;
}
document.addEventListener('pointerdown', () => { if (FX.sound) sfxLoad(); }, {passive: true});
function sfx(name, delay = 0, vol = 1) {
  if (!FX.sound) return;
  const a = sfxCtx(); if (!a) return;
  if (SYNTH[name]) return SYNTH[name](a.currentTime + delay, vol);
  const b = SFX.buf[name]; if (!b) { sfxLoad(); return; }
  const s = a.createBufferSource(), g = a.createGain();
  s.buffer = b; g.gain.value = vol; s.connect(g).connect(SFX.master); s.start(a.currentTime + delay);
}
function sNoise(t0, dur, vol, type, f, q, f2) {
  const a = SFX.ac, n = a.createBuffer(1, Math.ceil(a.sampleRate * dur), a.sampleRate), d = n.getChannelData(0);
  for (let i = 0; i < d.length; i++) d[i] = Math.random() * 2 - 1;
  const s = a.createBufferSource(), b = a.createBiquadFilter(), g = a.createGain();
  s.buffer = n; b.type = type; b.frequency.setValueAtTime(f, t0); if (f2) b.frequency.exponentialRampToValueAtTime(f2, t0 + dur); b.Q.value = q || 1;
  g.gain.setValueAtTime(vol, t0); g.gain.exponentialRampToValueAtTime(0.001, t0 + dur);
  s.connect(b).connect(g).connect(SFX.master); s.start(t0); s.stop(t0 + dur);
}
function sTone(t0, f, dur, vol, type, f2) {
  const a = SFX.ac, o = a.createOscillator(), g = a.createGain();
  o.type = type || 'sine'; o.frequency.setValueAtTime(f, t0); if (f2) o.frequency.exponentialRampToValueAtTime(f2, t0 + dur);
  g.gain.setValueAtTime(vol, t0); g.gain.exponentialRampToValueAtTime(0.001, t0 + dur);
  o.connect(g).connect(SFX.master); o.start(t0); o.stop(t0 + dur + .02);
}
function sCrackles(t0, dur, rate, vol) { let t = t0; while (t < t0 + dur) { sNoise(t, .02 + Math.random() * .05, vol * (.4 + Math.random()), 'bandpass', 1500 + Math.random() * 4000, 4); t += Math.random() * rate; } }
// a crackling fire that keeps going while a king is in check
let fireLoopOn = null;
function fireLoop(on) {
  if (!on || !FX.sound) { if (fireLoopOn) { fireLoopOn.stop(); fireLoopOn = null; } return; }
  if (fireLoopOn) return;
  const a = sfxCtx(); if (!a) return;
  const len = a.sampleRate * 2, buf = a.createBuffer(1, len, a.sampleRate), d = buf.getChannelData(0);
  for (let i = 0; i < len; i++) d[i] = Math.random() * 2 - 1;
  const src = a.createBufferSource(), lp = a.createBiquadFilter(), g = a.createGain();
  src.buffer = buf; src.loop = true; lp.type = 'lowpass'; lp.frequency.value = 420; lp.Q.value = .7;
  g.gain.setValueAtTime(0.0001, a.currentTime); g.gain.exponentialRampToValueAtTime(.2, a.currentTime + .8);
  src.connect(lp).connect(g).connect(SFX.master); src.start(a.currentTime + .1);
  let next = a.currentTime + .1;
  const tick = setInterval(() => { while (next < a.currentTime + .5) { sCrackles(next, .4, .09, .3); next += .4; } }, 250);
  fireLoopOn = {stop() { clearInterval(tick); const t = a.currentTime; g.gain.cancelScheduledValues(t); g.gain.setValueAtTime(g.gain.value, t); g.gain.exponentialRampToValueAtTime(.0001, t + .6); src.stop(t + .7); }};
}
const SYNTH = {   // sounds made in the browser
  hop: (t, v) => { sTone(t, 300, .18, .25 * v, 'sine', 700); sTone(t + .22, 160, .12, .5 * v, 'triangle', 90); sNoise(t + .22, .05, .3 * v, 'bandpass', 1800, 2); },
  ignite: (t, v) => { sNoise(t, .7, .4 * v, 'bandpass', 300, .8, 2600); sTone(t, 90, .7, .3 * v, 'sine', 50); sNoise(t + .6, 2.6, .14 * v, 'lowpass', 450, .7); sCrackles(t + .6, 2.6, .08, .35 * v); },
  roar: (t, v) => { sNoise(t, 4.5, .35 * v, 'lowpass', 380, .8); sNoise(t, 4.5, .12 * v, 'bandpass', 900, .6); sCrackles(t, 4.5, .05, .4 * v); },
};

// full-screen rain: lots of confetti for a win, grey falling chess pieces and ash for a loss
function rainScreen(kind) {
  if (!FX.anim) return;
  const old = document.querySelector('canvas.rain'); if (old) old.remove();
  const cv = document.createElement('canvas'); cv.className = 'rain ' + kind; cv.setAttribute('aria-hidden', 'true');
  document.body.append(cv);
  const dpr = Math.min(2, devicePixelRatio || 1), ctx = cv.getContext('2d');
  let W = 0, H = 0;
  const size = () => { W = innerWidth; H = innerHeight; cv.width = W * dpr; cv.height = H * dpr; ctx.setTransform(dpr, 0, 0, dpr, 0, 0); };
  size(); addEventListener('resize', size);
  const P = [], start = performance.now(), DUR = kind === 'win' ? 7500 : 7000;
  const COLS = ['#ff3b5c', '#ffb703', '#3fd57a', '#4fb3ff', '#b06bff', '#ff7a2f', '#fff3a0', '#ff6ec7', '#2ee6d6'];
  const GLY = ['♟', '♞', '♝', '♜', '♛', '♚'];
  const add = (x, y, vx, vy) => P.push(kind === 'win'
    ? {x, y, vx, vy, r: Math.random() * 6.3, vr: (Math.random() - .5) * .3, w: 6 + Math.random() * 7, h: 9 + Math.random() * 10, c: COLS[Math.random() * COLS.length | 0], f: Math.random() * 6, vf: .08 + Math.random() * .15, round: Math.random() < .25}
    : Math.random() < .55 ? {x, y, vx, vy, r: Math.random() * 6.3, vr: (Math.random() - .5) * .06, g: GLY[Math.random() * GLY.length | 0], s: 18 + Math.random() * 30, c: Math.random() < .5 ? '#8d8d94' : '#55555d'}
      : {x, y, vx, vy, r: 0, vr: 0, ash: 1.5 + Math.random() * 3, c: Math.random() < .2 ? '#ff8a3d' : '#9a9aa2'});
  if (kind === 'win') {
    for (const side of [0, 1]) for (let i = 0; i < 160; i++) {
      const a = 0.7 + Math.random() * 0.6, sp = 12 + Math.random() * 14;
      add(side ? W + 10 : -10, H * .9, (side ? -1 : 1) * Math.cos(a) * sp, -Math.sin(a) * sp);
    }
    for (let i = 0; i < 160; i++) add(Math.random() * W, -20 - Math.random() * H * .6, (Math.random() - .5) * 2, 2 + Math.random() * 3);
  }
  let last = start, spawn = 0;
  const step = now => {
    const dt = Math.min(2.5, (now - last) / 16.7), age = now - start; last = now;
    if (age < DUR - 2200) {           // keep it coming
      spawn += dt * (kind === 'win' ? 9 : 4.5);
      while (spawn >= 1) { spawn--; add(Math.random() * W, -30, (Math.random() - .5) * (kind === 'win' ? 3 : 1), kind === 'win' ? 2 + Math.random() * 3 : 1.4 + Math.random() * 2.2); }
      if (kind === 'win' && Math.random() < .03 * dt) { const x = W * (.15 + Math.random() * .7), y = H * (.2 + Math.random() * .4); for (let i = 0; i < 70; i++) { const a = Math.random() * 6.3, sp = 3 + Math.random() * 9; add(x, y, Math.cos(a) * sp, Math.sin(a) * sp - 3); } }
    }
    ctx.clearRect(0, 0, W, H);
    if (kind === 'lose') { ctx.fillStyle = `rgba(18,18,26,${Math.min(.38, age / 2500) * (age > DUR - 1500 ? Math.max(0, (DUR - age) / 1500) : 1)})`; ctx.fillRect(0, 0, W, H); }
    const fade = age > DUR - 1500 ? Math.max(0, (DUR - age) / 1500) : 1;
    ctx.globalAlpha = fade;
    for (let i = P.length - 1; i >= 0; i--) {
      const p = P[i];
      if (kind === 'win') { p.vy += .32 * dt; p.vx *= Math.pow(.985, dt); p.vy = Math.min(p.vy, 4.5 + p.w * .1); p.x += (p.vx + Math.sin(p.f) * .8) * dt; }
      else { p.vy = Math.min(p.vy + .05 * dt, p.ash ? 2.2 : 3.6); p.x += (p.vx + Math.sin((now / 700) + p.r) * .4) * dt; }
      p.y += p.vy * dt; p.r += p.vr * dt; p.f = (p.f || 0) + (p.vf || 0) * dt;
      if (p.y > H + 60) { P.splice(i, 1); continue; }
      ctx.save(); ctx.translate(p.x, p.y); ctx.rotate(p.r);
      if (kind === 'win') { ctx.scale(1, Math.cos(p.f)); ctx.fillStyle = p.c; if (p.round) { ctx.beginPath(); ctx.arc(0, 0, p.w / 2, 0, 6.3); ctx.fill(); } else ctx.fillRect(-p.w / 2, -p.h / 2, p.w, p.h); }
      else if (p.g) { ctx.font = `${p.s}px "Segoe UI Symbol","Noto Sans Symbols 2",serif`; ctx.fillStyle = p.c; ctx.textAlign = 'center'; ctx.textBaseline = 'middle'; ctx.shadowColor = '#0008'; ctx.shadowBlur = 6; ctx.fillText(p.g, 0, 0); }
      else { ctx.fillStyle = p.c; ctx.beginPath(); ctx.arc(0, 0, p.ash, 0, 6.3); ctx.fill(); }
      ctx.restore();
    }
    ctx.globalAlpha = 1;
    if (age < DUR && cv.isConnected) requestAnimationFrame(step);
    else { cv.remove(); removeEventListener('resize', size); }
  };
  requestAnimationFrame(step);
}

// particles over the board: flames (glowing), dust and ash (solid), sparkles. Units: 1 = one square.
function makeBoardFx(stage, boardEl) {
  const M = 1;                         // room around the board for flames on the frame
  const cv = document.createElement('canvas'); cv.className = 'fxc'; cv.setAttribute('aria-hidden', 'true');
  stage.append(cv);
  const ctx = cv.getContext('2d');
  const P = [], E = new Map();         // particles, emitters by name
  let raf = 0, S = 60, last = 0;
  function size() {
    const w = boardEl.clientWidth; if (!w) return;
    const dpr = Math.min(2, devicePixelRatio || 1);
    S = w / 8;
    const px = Math.round((8 + 2 * M) * S);
    cv.style.width = cv.style.height = px + 'px'; cv.style.left = cv.style.top = -M * S + 'px';
    if (cv.width !== Math.round(px * dpr)) { cv.width = cv.height = Math.round(px * dpr); }
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  }
  const flame = (x, y, k = 1, rise = 1) => P.push({t: 'f', x, y, vx: (Math.random() - .5) * .01, vy: -(.03 + Math.random() * .04) * rise, life: 0, max: 30 + Math.random() * 34, s: (.32 + Math.random() * .34) * k, w: Math.random() * 6});
  // flame sprites: a tall soft teardrop in four heat colours, drawn once and stamped with 'lighter' blending
  const SPR = [[255, 248, 210], [255, 196, 70], [255, 110, 20], [200, 40, 10]].map(([r, g, b]) => {
    const c = document.createElement('canvas'); c.width = 64; c.height = 128; const x = c.getContext('2d');
    const gr = x.createRadialGradient(32, 88, 2, 32, 80, 40);
    gr.addColorStop(0, `rgba(${r},${g},${b},1)`); gr.addColorStop(.45, `rgba(${r},${g},${b},.55)`); gr.addColorStop(1, `rgba(${r},${g},${b},0)`);
    x.fillStyle = gr; x.beginPath(); x.moveTo(32, 2); x.bezierCurveTo(52, 50, 64, 80, 58, 100); x.bezierCurveTo(52, 124, 12, 124, 6, 100); x.bezierCurveTo(0, 80, 12, 50, 32, 2); x.fill();
    return c;
  });
  function bit(t, x, y, vx, vy, c, s, max) { P.push({t, x, y, vx, vy, c, s, life: 0, max}); }
  function emit(dt) {
    for (const [, e] of E) {
      const n = e.rate * dt * (e.fade ? Math.max(0, 1 - (performance.now() - e.fade) / 1500) : 1);
      let k = Math.floor(n) + (Math.random() < n % 1 ? 1 : 0);
      while (k-- > 0) {
        if (e.kind === 'half') { const base = e.top ? 4 : 8; flame(Math.random() * 8, base + .1 - Math.pow(Math.random(), 2.2) * 3.4, e.k, 1 + Math.random() * .6); }
        else if (e.kind === 'king') flame(e.x + (Math.random() - .5) * .75, e.y + .45 - Math.random() * .35, e.k, .8);
        else if (e.kind === 'grid') {    // small flames along the lines between squares on one half
          const y0 = e.top ? 0 : 4;
          if (Math.random() < .55) { const j = e.top ? 1 + (Math.random() * 4 | 0) : 4 + (Math.random() * 4 | 0); flame(Math.random() * 8, j + .02, e.k, .5); }
          else { const i = 1 + (Math.random() * 7 | 0); flame(i + (Math.random() - .5) * .02, y0 + Math.random() * 4, e.k * .85, .5); }
          const q = P[P.length - 1]; q.max = 14 + Math.random() * 14; q.vy *= .3; q.vx = 0; q.solid = 1;
        }
        else if (e.kind === 'frame') {   // flames along the frame on one side only, kept off the squares
          const r = Math.random(), u = Math.random() * 4;
          if (r < .5) { flame(-.4 + Math.random() * 8.8, e.top ? -.22 : 8.36, e.k, .7); if (!e.top) P[P.length - 1].max = 10 + Math.random() * 9; }
          else flame(r < .75 ? -.24 : 8.24, e.top ? u - .1 : 4 + u + .2, e.k * .9, .8);
        }
        else if (e.kind === 'edge') { const side = Math.random() * 4 | 0, u = Math.random() * 8.4 - .2; const [x, y] = side === 0 ? [u, -.05] : side === 1 ? [u, 8.05] : side === 2 ? [-.05, u] : [8.05, u]; flame(x, y, e.k); }
        else if (e.kind === 'ember') { bit('e', e.x0 + Math.random() * e.w, e.y0 + Math.random() * e.h, (Math.random() - .5) * .005, -.004 - Math.random() * .006, null, .03 + Math.random() * .03, 60 + Math.random() * 60); }
      }
    }
  }
  function frame(now) {
    raf = 0;
    const dt = last ? Math.min(3, (now - last) / 16.7) : 1; last = now;
    emit(dt);
    for (const [k, e] of E) if (e.fade && now - e.fade > 1500) E.delete(k);
    ctx.clearRect(0, 0, cv.width, cv.height);
    const X = x => (x + M) * S;
    for (const [, e] of E) if (e.kind === 'grid') {    // the burning grid lines: a glow that ripples along each line
      const base = (e.fade ? Math.max(0, 1 - (now - e.fade) / 1500) : Math.min(1, (now - (e.t0 || (e.t0 = now))) / 400));
      const y0 = e.top ? 0 : 4, segs = [];
      for (let i = 1; i < 8; i++) for (let k = 0; k < 8; k++) segs.push([i, y0 + k / 2, i, y0 + (k + 1) / 2, i * 1.3 + k * .9]);
      for (let j = (e.top ? 1 : 4); j <= (e.top ? 4 : 7); j++) for (let k = 0; k < 16; k++) segs.push([k / 2, j, (k + 1) / 2, j, j * 2.1 + k * .8]);
      ctx.save(); ctx.globalCompositeOperation = 'lighter'; ctx.lineCap = 'round';
      for (const [w, rgb, al] of [[S * .16, '255,60,0', .22], [S * .07, '255,120,20', .55], [Math.max(1.5, S * .028), '255,225,140', .95]]) {
        ctx.lineWidth = w;
        for (const [x1, y1, x2, y2, ph] of segs) {
          const f = .55 + .45 * Math.sin(now / 160 - ph) * Math.sin(now / 260 + ph * .7);
          ctx.strokeStyle = `rgba(${rgb},${base * al * Math.max(.2, f)})`;
          ctx.beginPath(); ctx.moveTo(X(x1), X(y1)); ctx.lineTo(X(x2), X(y2)); ctx.stroke();
        }
      }
      ctx.restore();
      // sparks that run along the lines
      if (!e.fade && Math.random() < .25) {
        const v = Math.random() < .5, dir = Math.random() < .5 ? 1 : -1;
        const p = v ? {x: 1 + (Math.random() * 7 | 0), y: dir > 0 ? y0 : y0 + 4} : {x: dir > 0 ? 0 : 8, y: (e.top ? 1 : 4) + (Math.random() * 4 | 0)};
        P.push({t: 'r', x: p.x, y: p.y, vx: v ? 0 : dir * .07, vy: v ? dir * .07 : 0, life: 0, max: (v ? 4 : 8) / .07, s: .06});
      }
    }
    // solid bits first (dust, ash), then glowing ones on top
    for (const pass of [0, 1]) {
      ctx.globalCompositeOperation = pass ? 'lighter' : 'source-over';
      for (let i = P.length - 1; i >= 0; i--) {
        const p = P[i], glow = p.t === 'f' || p.t === 'e' || p.t === 's' || p.t === 'r';
        if (glow !== !!pass) continue;
        p.life += dt;
        if (p.life >= p.max) { P.splice(i, 1); continue; }
        const f = p.life / p.max;
        if (p.t === 'f') { p.x += p.solid ? 0 : p.vx * dt + Math.sin((now / 140) + p.w + p.y * 2) * .006 * dt; p.y += p.vy * dt; p.vy *= Math.pow(1.006, dt);
          const w = p.s * S * (1 - f * .55), h = w * 2.1, spr = SPR[f < .07 ? 0 : f < .35 ? 1 : f < .65 ? 2 : 3];
          ctx.globalAlpha = Math.min(1, (1 - f) * 1.6) * (p.solid ? .95 : .5) * (f < .08 ? f / .08 : 1);
          if (p.solid) ctx.globalCompositeOperation = 'source-over';
          ctx.drawImage(spr, X(p.x) - w / 2, X(p.y) - h * .75, w, h); ctx.globalAlpha = 1;
          if (p.solid) ctx.globalCompositeOperation = 'lighter'; }
        else if (p.t === 'r') { p.x += p.vx * dt; p.y += p.vy * dt;
          for (let k = 0; k < 6; k++) { const tx = p.x - p.vx * k * 2.2, ty = p.y - p.vy * k * 2.2, r = p.s * S * (1 - k / 7) * 1.6;
            const g = ctx.createRadialGradient(X(tx), X(ty), 0, X(tx), X(ty), r); g.addColorStop(0, `rgba(255,240,190,${.9 - k * .13})`); g.addColorStop(1, 'rgba(255,90,0,0)');
            ctx.fillStyle = g; ctx.beginPath(); ctx.arc(X(tx), X(ty), r, 0, 6.3); ctx.fill(); }
          if (Math.random() < .5 * dt) flame(p.x, p.y, .28, .6), P[P.length - 1].max = 10 + Math.random() * 8; }
        else if (p.t === 'e') { p.x += p.vx * dt; p.y += p.vy * dt; ctx.fillStyle = `rgba(255,${120 + Math.random() * 80 | 0},40,${(1 - f) * .9})`; ctx.beginPath(); ctx.arc(X(p.x), X(p.y), p.s * S, 0, 6.3); ctx.fill(); }
        else if (p.t === 's') { p.x += p.vx * dt; p.y += p.vy * dt; p.vy += .0015 * dt; const r = p.s * S * (1 - f); ctx.fillStyle = `rgba(255,230,120,${1 - f})`;
          ctx.save(); ctx.translate(X(p.x), X(p.y)); ctx.rotate(f * 3); ctx.beginPath(); for (let j = 0; j < 8; j++) { const rr = j % 2 ? r * .35 : r; ctx.lineTo(Math.cos(j * Math.PI / 4) * rr, Math.sin(j * Math.PI / 4) * rr); } ctx.fill(); ctx.restore(); }
        else {   // dust ('d') and ash ('a'): drift, fall, settle, fade
          p.vy += (p.t === 'a' && p.life < p.max * .35 ? -.0006 : .0016) * dt; p.vx *= Math.pow(.97, dt);
          p.x += p.vx * dt; p.y += p.vy * dt;
          if (p.floor != null && p.y > p.floor) { p.y = p.floor; p.vy = 0; p.vx *= .6; }
          ctx.globalAlpha = f > .7 ? (1 - f) / .3 : 1; ctx.fillStyle = p.c;
          ctx.beginPath(); ctx.arc(X(p.x), X(p.y), p.s * S, 0, 6.3); ctx.fill(); ctx.globalAlpha = 1;
        }
      }
    }
    ctx.globalCompositeOperation = 'source-over';
    if (P.length || E.size) raf = requestAnimationFrame(frame); else last = 0;
  }
  const run = () => { size(); if (!raf) raf = requestAnimationFrame(frame); };
  return {
    size, S: () => S,
    on(name, e) { E.set(name, e); run(); },
    off(name) { const e = E.get(name); if (e && !e.fade) e.fade = performance.now(); },
    kill(name) { E.delete(name); },
    has: name => E.has(name) && !E.get(name).fade,
    dust(x, y, light, n = 46, ash = false) {     // a piece crumbling at square (x, y) = its top-left corner
      const cols = ash ? ['#2b2522', '#4a4440', '#6f6a66', '#9b9590', '#1a1512'] : light ? ['#f3ead8', '#d9ccb2', '#bfae8e', '#fff8ea'] : ['#3a3430', '#56504a', '#241f1c', '#6c655e'];
      for (let i = 0; i < n; i++) {
        const px = x + .2 + Math.random() * .6, py = y + .15 + Math.random() * .75;
        P.push({t: ash ? 'a' : 'd', x: px, y: py, vx: (Math.random() - .5) * .03, vy: (ash ? -.01 : -.012) - Math.random() * .02, c: cols[Math.random() * cols.length | 0], s: .012 + Math.random() * .03, life: 0, max: (ash ? 110 : 70) + Math.random() * 50, floor: y + .9 + Math.random() * .08});
        if (ash && Math.random() < .25) bit('e', px, py, (Math.random() - .5) * .01, -.01 - Math.random() * .015, null, .02, 50 + Math.random() * 40);
      }
      run();
    },
    sparkle(x, y, n = 26) { for (let i = 0; i < n; i++) { const a = Math.random() * 6.3, sp = .01 + Math.random() * .035; bit('s', x + .5, y + .5, Math.cos(a) * sp, Math.sin(a) * sp - .01, null, .06 + Math.random() * .07, 35 + Math.random() * 30); } run(); },
    clear() { P.length = 0; E.clear(); ctx.clearRect(0, 0, cv.width, cv.height); },
  };
}
const winChance = cp => 50 + 50 * (2 / (1 + Math.exp(-0.00368208 * cp)) - 1);

// squares the king in check can't use: next to it and covered by the opponent (nogo), and the line a long-range checker attacks along (line)
function checkSquares(game) {
  const F = 'abcdefgh', out = {nogo: [], line: []};
  if (!game.in_check()) return out;
  const me = game.turn();
  let k = null;
  for (const f of F) for (let r = 1; r <= 8; r++) { const p = game.get(f + r); if (p && p.type === 'k' && p.color === me) k = f + r; }
  if (!k) return out;
  const kf = F.indexOf(k[0]), kr = +k[1], legal = new Set(game.moves({square: k, verbose: true}).map(m => m.to));
  for (let df = -1; df <= 1; df++) for (let dr = -1; dr <= 1; dr++) {
    if (!df && !dr) continue;
    const f = kf + df, r = kr + dr; if (f < 0 || f > 7 || r < 1 || r > 8) continue;
    const sq = F[f] + r, p = game.get(sq);
    if (p && p.color === me) continue;            // its own piece: not the opponent's doing
    if (!legal.has(sq)) out.nogo.push(sq);
  }
  for (const f of F) for (let r = 1; r <= 8; r++) {   // long-range checkers: rook, bishop, queen
    const p = game.get(f + r); if (!p || p.color === me || !'rbq'.includes(p.type)) continue;
    const df = Math.sign(kf - F.indexOf(f)), dr = Math.sign(kr - r), adf = Math.abs(kf - F.indexOf(f)), adr = Math.abs(kr - r);
    if (!(adf === 0 || adr === 0 || adf === adr)) continue;
    if ((adf === 0 || adr === 0) && p.type === 'b') continue;
    if (adf === adr && p.type === 'r') continue;
    const between = []; let cf = F.indexOf(f) + df, cr = r + dr, clear = true;
    while (cf !== kf || cr !== kr) { const sq = F[cf] + cr; if (game.get(sq)) { clear = false; break; } between.push(sq); cf += df; cr += dr; }
    if (clear) out.line.push(...between);
  }
  return out;
}

// background soundscapes, quiet by default so the game's effects stay clear
const AMB_THEMES = {
  forest: {name: 'Forest', layers: [['wind-in-trees', 1], ['birds', .7], ['woodpecker', .2]]},
  rain: {name: 'Rain', layers: [['light-rain', 1], ['rain-on-leaves', .6]]},
  fire: {name: 'Fire crackling', layers: [['campfire', 1], ['crickets', .25]]},
  river: {name: 'River flowing', layers: [['river', 1], ['birds', .3]]},
  drops: {name: 'Water dropping', layers: [['droplets', 1]]},
  snow: {name: 'Snowfall', layers: [['wind', .8], ['wind-chimes', .2], ['howling-wind', .15]]},
  temple: {name: 'Early-morning temple', layers: [['temple', 1], ['singing-bowl', .55], ['birds', .3]]},
  ocean: {name: 'Ocean waves', layers: [['waves', 1]]},
  storm: {name: 'Thunderstorm', layers: [['heavy-rain', .8], ['thunder', .7]]},
  night: {name: 'Night crickets', layers: [['crickets', 1], ['owl', .25]]},
};
const MUSIC = (() => { const d = {on: true, vol: .22, chess: 'temple', jk: 'fire'}; try { return Object.assign(d, JSON.parse(localStorage.getItem('game.music'))); } catch (e) { return d; } })();
function saveMusic() { try { localStorage.setItem('game.music', JSON.stringify(MUSIC)); } catch (e) { /* ignore */ } }
const AMB = {want: null, cur: null, gain: null, nodes: [], bufs: {}, gen: 0};
function ambBuf(name) {
  if (!AMB.bufs[name]) AMB.bufs[name] = fetch('/static/ambient/' + name + '.mp3').then(r => r.arrayBuffer()).then(b => new Promise((ok, no) => SFX.ac.decodeAudioData(b, ok, no))).catch(() => null);
  return AMB.bufs[name];
}
async function ambStart() {
  const game = AMB.want, theme = game && MUSIC.on ? AMB_THEMES[MUSIC[game]] || AMB_THEMES.forest : null;
  const key = theme ? MUSIC[game] : null;
  if (key === AMB.cur) return;
  const gen = ++AMB.gen;
  ambFadeOut();
  AMB.cur = key;
  if (!theme) return;
  const a = sfxCtx(); if (!a) return;
  const bufs = await Promise.all(theme.layers.map(([n]) => ambBuf(n)));
  if (gen !== AMB.gen) return;
  const g = a.createGain(); g.gain.setValueAtTime(0.0001, a.currentTime); g.gain.exponentialRampToValueAtTime(Math.max(.0001, MUSIC.vol), a.currentTime + 2.5); g.connect(a.destination);
  AMB.gain = g; AMB.nodes = [];
  theme.layers.forEach(([, v], i) => {
    if (!bufs[i]) return;
    const s = a.createBufferSource(), lg = a.createGain(); s.buffer = bufs[i]; s.loop = true; lg.gain.value = v;
    s.connect(lg).connect(g); s.start(a.currentTime, Math.random() * bufs[i].duration); AMB.nodes.push(s);
  });
}
function ambFadeOut() {
  if (!AMB.gain || !SFX.ac) return;
  const g = AMB.gain, ns = AMB.nodes, t = SFX.ac.currentTime;
  g.gain.cancelScheduledValues(t); g.gain.setValueAtTime(Math.max(.0001, g.gain.value), t); g.gain.exponentialRampToValueAtTime(.0001, t + 1.2);
  ns.forEach(n => { try { n.stop(t + 1.3); } catch (e) { /* ignore */ } });
  AMB.gain = null; AMB.nodes = [];
}
// game: 'chess' | 'jk' | null (leaving a game). Starts after the first tap if the browser needs one.
function ambient(game) { AMB.want = game; if (!game) { AMB.gen++; ambFadeOut(); AMB.cur = null; return; } if (SFX.ac && SFX.ac.state === 'running') ambStart(); }
function ambVolume(v) { MUSIC.vol = v; saveMusic(); if (AMB.gain && SFX.ac) AMB.gain.gain.setTargetAtTime(Math.max(.0001, v), SFX.ac.currentTime, .15); }
document.addEventListener('pointerdown', () => { if (AMB.want && MUSIC.on) { sfxCtx(); ambStart(); } }, {passive: true});
// the music control: a small panel with on/off, the soundscape and its volume
function musicPanel(game, onChange) {
  const opts = Object.entries(AMB_THEMES).map(([k, t]) => `<option value="${k}" ${MUSIC[game] === k ? 'selected' : ''}>${t.name}</option>`).join('');
  const el = document.createElement('div'); el.className = 'mpanel';
  el.innerHTML = `<label class="mrow"><input type="checkbox" class="mon" ${MUSIC.on ? 'checked' : ''}> <b>Background sounds</b></label>
    <label class="mrow">Theme <select class="mtheme" aria-label="Background sound theme">${opts}</select></label>
    <label class="mrow">Volume <input type="range" class="mvol" min="0" max="0.8" step="0.02" value="${MUSIC.vol}" aria-label="Background volume"></label>
    <span class="mnote">Free nature recordings (Pixabay licence / CC0). The scene changes with the theme.</span>`;
  el.querySelector('.mon').onchange = e => { MUSIC.on = e.target.checked; saveMusic(); if (MUSIC.on) { sfxCtx(); AMB.cur = null; } ambient(AMB.want || game); if (!MUSIC.on) { AMB.gen++; ambFadeOut(); AMB.cur = null; } onChange && onChange(); };
  el.querySelector('.mtheme').onchange = e => { MUSIC[game] = e.target.value; saveMusic(); sfxCtx(); ambient(game); ambStart(); if (window.themeChanged) themeChanged(); onChange && onChange(); };
  el.querySelector('.mvol').oninput = e => ambVolume(+e.target.value);
  if (window.themePanel) el.append(themePanel(game));
  return el;
}
// a small pop-up with the music panel, placed next to the button that opened it
function musicPop(btn, game, onChange) {
  const old = document.querySelector('.mpop'); if (old) { old.remove(); if (old._btn === btn) return; }
  const pop = document.createElement('div'); pop.className = 'mpop'; pop._btn = btn; pop.setAttribute('role', 'dialog'); pop.setAttribute('aria-label', 'Background sounds');
  pop.append(musicPanel(game, onChange)); document.body.append(pop);
  const r = btn.getBoundingClientRect(), w = pop.offsetWidth, h = pop.offsetHeight;
  pop.style.left = Math.max(8, Math.min(innerWidth - w - 8, r.left + r.width / 2 - w / 2)) + 'px';
  pop.style.top = (r.bottom + 8 + h < innerHeight ? r.bottom + 8 : Math.max(8, r.top - h - 8)) + 'px';
  const close = e => { if (!pop.contains(e.target) && e.target !== btn && !btn.contains(e.target)) { pop.remove(); document.removeEventListener('pointerdown', close, true); } };
  setTimeout(() => document.addEventListener('pointerdown', close, true));
}
const MUSIC_CSS = `.mpop{position:fixed;z-index:9500;background:#2d1f15;border:1px solid #4a3626;border-radius:12px;padding:12px 14px;box-shadow:0 12px 30px #000a;width:270px;color:#f4eadd;font:14px/1.4 Inter,system-ui,sans-serif}
.mpanel{display:grid;gap:10px}.mpanel .mrow{display:grid;grid-template-columns:auto 1fr;gap:10px;align-items:center}
.mpanel select{background:#1d130c;border:1px solid #4a3626;border-radius:8px;padding:5px 6px;color:inherit}
.mpanel input[type=range]{accent-color:#ff6a3d;width:100%}.mpanel input[type=checkbox]{accent-color:#3fd57a;width:18px;height:18px}
.mpanel .mnote{font-size:12px;color:#c2ae97}`;
(() => { const st = document.createElement('style'); st.textContent = MUSIC_CSS; document.head.append(st); })();
