(() => {
  'use strict';

  const canvas = document.getElementById('orb');
  const ctx = canvas.getContext('2d', { alpha: true, desynchronized: true });
  const TAU = Math.PI * 2;

  const state = {
    mode: 'INITIALISING',
    targetMode: 'INITIALISING',
    audio: 0,
    targetAudio: 0,
    muted: false,
    accent: '#a855f7',
    accent2: '#ec4899',
    assistantName: 'JARVIS',
    width: 1,
    height: 1,
    dpr: 1,
    time: 0,
    rotX: -0.16,
    rotY: 0,
    quality: 'balanced',
    points: [],
    dust: [],
    lastFrame: performance.now(),
    ready: false
  };

  const palette = {
    primary: [168, 85, 247],
    secondary: [236, 72, 153],
    cool: [96, 165, 250]
  };

  function hexRgb(hex) {
    const value = String(hex || '').replace('#', '');
    if (!/^[0-9a-fA-F]{6}$/.test(value)) return null;
    return [parseInt(value.slice(0,2),16), parseInt(value.slice(2,4),16), parseInt(value.slice(4,6),16)];
  }

  function setAccent(hex) {
    const rgb = hexRgb(hex);
    if (!rgb) return;
    state.accent = hex;
    palette.primary = rgb;
    palette.secondary = [
      Math.min(255, Math.round(rgb[0] * 1.22 + 20)),
      Math.min(255, Math.round(rgb[1] * 0.72 + 28)),
      Math.min(255, Math.round(rgb[2] * 1.02 + 12))
    ];
  }

  function pointCount() {
    if (state.quality === 'low') return 3600;
    if (state.quality === 'high') return 11500;
    return 7200;
  }

  function buildParticles() {
    state.points.length = 0;
    const count = pointCount();
    const golden = Math.PI * (3 - Math.sqrt(5));
    for (let i = 0; i < count; i++) {
      const y = 1 - (i / (count - 1)) * 2;
      const radius = Math.sqrt(Math.max(0, 1 - y * y));
      const theta = golden * i;
      const shell = 0.86 + Math.random() * 0.16;
      state.points.push({
        x: Math.cos(theta) * radius * shell,
        y: y * shell,
        z: Math.sin(theta) * radius * shell,
        seed: Math.random() * 1000,
        size: 0.55 + Math.random() * 1.35,
        band: Math.random()
      });
    }
    state.dust.length = 0;
    for (let i = 0; i < 190; i++) {
      state.dust.push({
        x: Math.random(), y: Math.random(), z: Math.random(),
        a: 0.04 + Math.random() * 0.16,
        s: 0.3 + Math.random() * 1.3
      });
    }
  }

  function resize() {
    const rect = canvas.getBoundingClientRect();
    state.dpr = Math.min(window.devicePixelRatio || 1, state.quality === 'high' ? 1.8 : 1.45);
    state.width = Math.max(1, rect.width);
    state.height = Math.max(1, rect.height);
    canvas.width = Math.round(state.width * state.dpr);
    canvas.height = Math.round(state.height * state.dpr);
    ctx.setTransform(state.dpr, 0, 0, state.dpr, 0, 0);
  }

  function modeProfile(mode) {
    switch (String(mode || '').toUpperCase()) {
      case 'LISTENING': return { speed: .24, pulse: .025, noise: .035, glow: .78, focus: .94 };
      case 'THINKING': return { speed: .63, pulse: .038, noise: .075, glow: .92, focus: 1.00 };
      case 'PROCESSING':
      case 'WORKING': return { speed: .88, pulse: .055, noise: .10, glow: 1.00, focus: 1.03 };
      case 'SPEAKING': return { speed: .48, pulse: .14, noise: .10, glow: 1.25, focus: 1.00 };
      case 'MUTED': return { speed: .06, pulse: .006, noise: .008, glow: .28, focus: .84 };
      case 'ERROR': return { speed: .32, pulse: .08, noise: .18, glow: .90, focus: .96 };
      case 'SLEEPING': return { speed: .035, pulse: .004, noise: .006, glow: .18, focus: .78 };
      case 'INITIALISING': return { speed: .40, pulse: .05, noise: .07, glow: .70, focus: .90 };
      default: return { speed: .11, pulse: .017, noise: .022, glow: .52, focus: .90 };
    }
  }

  function rotatePoint(x, y, z, ax, ay) {
    const cy = Math.cos(ay), sy = Math.sin(ay);
    const x1 = x * cy + z * sy;
    const z1 = -x * sy + z * cy;
    const cx = Math.cos(ax), sx = Math.sin(ax);
    return [x1, y * cx - z1 * sx, y * sx + z1 * cx];
  }

  function rgba(rgb, alpha) {
    return `rgba(${rgb[0]},${rgb[1]},${rgb[2]},${Math.max(0, Math.min(1, alpha))})`;
  }

  function draw(now) {
    const dt = Math.min(.04, Math.max(.001, (now - state.lastFrame) / 1000));
    state.lastFrame = now;
    state.time += dt;

    const profile = modeProfile(state.mode);
    const procedural = state.mode === 'SPEAKING'
      ? Math.max(0, Math.sin(state.time * 8.8) * .18 + Math.sin(state.time * 15.6) * .10 + .23)
      : 0;
    state.targetAudio = Math.max(state.targetAudio * .90, procedural);
    const attack = state.targetAudio > state.audio ? .30 : .075;
    state.audio += (state.targetAudio - state.audio) * attack;
    state.targetAudio *= .91;

    state.rotY += dt * profile.speed;
    state.rotX = -0.14 + Math.sin(state.time * .27) * .035;

    ctx.clearRect(0, 0, state.width, state.height);

    const cx = state.width * .50;
    const cy = state.height * .47;
    const baseR = Math.min(state.width, state.height) * .305;
    const breathing = 1 + Math.sin(state.time * 1.25) * profile.pulse;
    const audioScale = 1 + state.audio * .15;
    const radius = baseR * breathing * audioScale * profile.focus;

    // Ambient bloom behind the orb.
    const glow = ctx.createRadialGradient(cx, cy, radius * .12, cx, cy, radius * 1.55);
    glow.addColorStop(0, rgba(palette.primary, .16 * profile.glow + state.audio * .10));
    glow.addColorStop(.36, rgba(palette.secondary, .09 * profile.glow));
    glow.addColorStop(.72, rgba(palette.primary, .025 * profile.glow));
    glow.addColorStop(1, 'rgba(0,0,0,0)');
    ctx.fillStyle = glow;
    ctx.fillRect(cx - radius * 1.7, cy - radius * 1.7, radius * 3.4, radius * 3.4);

    // Sparse environmental dust.
    for (const d of state.dust) {
      const driftX = ((d.x * state.width + state.time * 5 * d.z) % state.width);
      const driftY = d.y * state.height + Math.sin(state.time * .22 + d.z * 8) * 5;
      ctx.fillStyle = rgba(palette.primary, d.a * profile.glow);
      ctx.fillRect(driftX, driftY, d.s, d.s);
    }

    const projected = [];
    const errorMode = state.mode === 'ERROR';
    const thinking = state.mode === 'THINKING' || state.mode === 'PROCESSING' || state.mode === 'WORKING';

    for (let i = 0; i < state.points.length; i++) {
      const p = state.points[i];
      const wave = Math.sin(p.seed + state.time * (thinking ? 2.4 : 1.15) + p.y * 8.5);
      const surface = 1 + wave * profile.noise + state.audio * (.04 + .08 * Math.abs(wave));
      const err = errorMode ? Math.sin(state.time * 24 + p.seed) * .08 : 0;
      const twist = thinking ? Math.sin(state.time * .75 + p.y * 3.5) * .11 : 0;
      const r = rotatePoint(
        p.x * surface + err,
        p.y * surface,
        p.z * surface,
        state.rotX + twist * .18,
        state.rotY + twist
      );
      const depth = 2.55 + r[2];
      const perspective = 1.34 / depth;
      const px = cx + r[0] * radius * perspective;
      const py = cy + r[1] * radius * perspective;
      const front = Math.max(0, Math.min(1, (r[2] + 1.05) / 2.1));
      projected.push({ px, py, z: r[2], front, size: p.size, band: p.band });
    }

    projected.sort((a, b) => a.z - b.z);
    ctx.globalCompositeOperation = 'lighter';
    for (const p of projected) {
      const frontBoost = .16 + p.front * .84;
      const alpha = (.055 + frontBoost * .60) * profile.glow;
      const mix = p.band > .84 || (state.audio > .35 && p.band > .64);
      const color = mix ? palette.secondary : palette.primary;
      const size = p.size * (.55 + p.front * 1.18) * (1 + state.audio * .35);
      ctx.fillStyle = rgba(color, alpha);
      ctx.beginPath();
      ctx.arc(p.px, p.py, Math.max(.35, size), 0, TAU);
      ctx.fill();
    }
    ctx.globalCompositeOperation = 'source-over';

    // Fine energy rim.
    ctx.strokeStyle = rgba(palette.primary, .16 * profile.glow + state.audio * .14);
    ctx.lineWidth = 1;
    ctx.beginPath();
    ctx.arc(cx, cy, radius * .55, 0, TAU);
    ctx.stroke();

    requestAnimationFrame(draw);
  }

  window.markLUI = {
    setState(mode) {
      state.targetMode = String(mode || 'IDLE').toUpperCase();
      state.mode = state.targetMode;
      state.muted = state.mode === 'MUTED';
    },
    setAudioLevel(level) {
      const n = Number(level);
      if (Number.isFinite(n)) state.targetAudio = Math.max(0, Math.min(1, n));
    },
    setMuted(value) {
      state.muted = Boolean(value);
      if (state.muted) state.mode = 'MUTED';
    },
    setAccent,
    setAssistantName(name) { state.assistantName = String(name || 'JARVIS'); },
    setQuality(value) {
      const q = String(value || 'balanced').toLowerCase();
      state.quality = ['low','balanced','high'].includes(q) ? q : 'balanced';
      buildParticles();
      resize();
    },
    ping() { return true; }
  };

  try {
    buildParticles();
    resize();
    window.addEventListener('resize', resize, { passive: true });
    requestAnimationFrame(draw);
    state.ready = true;
  } catch (error) {
    console.error(error);
    document.getElementById('fallback').style.display = 'grid';
  }
})();
