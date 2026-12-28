/* PRISM · 夜航 — a quiet, original 6/8 score. Everything is synthesized locally. */
(() => {
  'use strict';
  const Context = window.AudioContext || window.webkitAudioContext;
  const eighth = 0.318;
  // Bass, open fifth or tenth, upper strings, then six melody slots per bar.
  const score = [
    [38, 45, 54, 61, [66, 0, 69, 73, 0, 0]],
    [37, 45, 52, 59, [71, 0, 0, 69, 0, 64]],
    [35, 42, 50, 57, [66, 0, 0, 62, 0, 0]],
    [31, 43, 50, 59, [ 0, 0, 62, 64, 0, 0]],
    [40, 47, 55, 62, [67, 0, 71, 76, 0, 0]],
    [42, 49, 57, 62, [74, 0, 0, 69, 0, 66]],
    [31, 43, 54, 59, [69, 0, 0, 71, 0, 0]],
    [33, 45, 52, 62, [ 0, 0, 69, 64, 0, 0]],
    [35, 42, 50, 57, [66, 0, 69, 74, 0, 0]],
    [31, 43, 54, 59, [71, 0, 0, 69, 0, 66]],
    [38, 45, 54, 61, [64, 0, 66, 69, 0, 0]],
    [37, 45, 52, 59, [ 0, 0, 0, 64, 0, 0]],
    [35, 47, 54, 62, [62, 0, 66, 71, 0, 73]],
    [31, 43, 50, 59, [74, 0, 0, 71, 0, 69]],
    [33, 45, 52, 62, [64, 0, 0, 66, 0, 64]],
    [38, 45, 54, 59, [62, 0, 0,  0, 0, 0]]
  ];
  let ctx, master, strings, running = false, wanted = false;
  let tick = 0, next = 0, lastBell = -Infinity, clock, sleep;

  function init() {
    ctx = new Context();
    master = ctx.createGain();
    master.gain.value = 0;
    master.connect(ctx.destination);
    strings = ctx.createGain();
    strings.connect(master);
    // Single, muted reflection after a dotted beat.
    const echo = ctx.createDelay(1), wet = ctx.createGain();
    echo.delayTime.value = eighth * 3;
    wet.gain.value = 0.135;
    strings.connect(echo).connect(wet).connect(master);

    // Low, slowly breathing surf. Only these two sources run continuously.
    const buf = ctx.createBuffer(1, Math.ceil(ctx.sampleRate * 6.7), ctx.sampleRate);
    const samples = buf.getChannelData(0);
    for (let i = 0; i < samples.length; i++) samples[i] = Math.random() * 2 - 1;
    const sea = ctx.createBufferSource(), band = ctx.createBiquadFilter();
    const swell = ctx.createGain(), tide = ctx.createOscillator(), depth = ctx.createGain();
    sea.buffer = buf;
    sea.loop = true;
    band.type = 'bandpass';
    band.frequency.value = 560;
    band.Q.value = 0.72;
    swell.gain.value = 0.068;
    tide.frequency.value = 0.122;
    depth.gain.value = 0.043;
    tide.connect(depth).connect(swell.gain);
    sea.connect(band).connect(swell).connect(master);
    sea.start();
    tide.start();
  }

  function tone(note, time, level, attack, length, type = 'sine') {
    const o = ctx.createOscillator(), g = ctx.createGain();
    o.type = type;
    o.frequency.value = 440 * Math.pow(2, (note - 69) / 12);
    g.gain.setValueAtTime(0, time);
    g.gain.linearRampToValueAtTime(level, time + attack);
    g.gain.exponentialRampToValueAtTime(0.0001, time + length);
    o.connect(g).connect(strings);
    o.start(time);
    o.stop(time + length + 0.03);
  }

  function pluck(note, t, volume) {
    tone(note, t, volume, 0.012, 2.15);
    tone(note + 12.04, t, volume * 0.24, 0.005, 0.62);
    tone(note + 24.19, t, volume * 0.085, 0.004, 0.16);
  }

  function schedule() {
    if (!running) return;
    const now = ctx.currentTime;
    if (next < now) next = now + 0.025;
    while (next < now + 0.25) {
      const bar = Math.floor(tick / 6) % score.length;
      const [root, fifth, mid, top, melody] = score[bar];
      const k = tick % 6, t = next;
      if (k === 0) {
        tone(root, t, 0.115, 0.095, 3.28);
        tone(mid, t, 0.047, 0.28, 2.85, 'triangle');
        tone(top, t, 0.04, 0.445, 2.78);
      }
      if (k === 3) tone(fifth, t, 0.063, 0.08, 1.94);
      if (k === 1 || k === 4) tone(k === 1 ? mid : top, t, 0.034, 0.01, 1.48, 'triangle');
      if (melody[k]) pluck(melody[k], t, k % 3 === 0 ? 0.119 : 0.082);
      next += eighth;
      tick = (tick + 1) % (score.length * 6);
    }
  }

  function sync() {
    if (!ctx) return;
    const play = wanted && !document.hidden;
    if (play && ctx.state !== 'running') ctx.resume().catch(() => {});
    if (play === running) return;
    running = play;
    clearTimeout(sleep);
    clearInterval(clock);
    master.gain.cancelScheduledValues(ctx.currentTime);
    master.gain.setTargetAtTime(play ? 0.61 : 0, ctx.currentTime, play ? 0.08 : 0.016);
    if (play) {
      schedule();
      clock = setInterval(schedule, 110);
    } else {
      sleep = setTimeout(() => {
        if (!running) ctx.suspend().catch(() => {});
      }, 120);
    }
  }

  function set(on) {
    if (on && !Context) return false;
    if (on && !ctx) {
      try { init(); } catch (_) { return false; }
    }
    wanted = !!on;
    sync();
    return wanted;
  }

  function chime(index = 0) {
    if (!running || ctx.currentTime - lastBell < 0.42) return;
    lastBell = ctx.currentTime;
    const n = [74, 78, 81, 76, 83][Math.abs(Math.floor(index)) % 5];
    pluck(n, lastBell + 0.018, 0.068);
    pluck(n + 7, lastBell + 0.182, 0.04);
  }

  document.addEventListener('visibilitychange', sync);
  window.VoyageSound = { set, chime, keyTap(){ if(running)helmKeyTap(ctx,master) } };
})();
