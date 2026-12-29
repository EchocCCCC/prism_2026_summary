/* Carefree · Kevin MacLeod (incompetech.com) · CC BY 4.0
   https://creativecommons.org/licenses/by/4.0/ · live loop crossfade */
(() => {
  'use strict';
  const Context = window.AudioContext || window.webkitAudioContext;
  let ctx, master, sleep, onError;
  let wanted = false, lastBell = -Infinity;

  // At 96 BPM the closing chord lands at 200 s. Give it one full bar,
  // then let its tail ring under the next downbeat. Decoders differ in
  // how much MP3 padding they keep, so fix the period, not the overlap.
  function startScore(buffer) {
    const rate = buffer.sampleRate;
    const period = Math.round(202.5 * rate);
    const overlap = buffer.length - period;
    if (overlap <= 0 || overlap >= period) throw new Error('Unexpected score length');
    const attack = Math.round(.012 * rate);
    for (let channel = 0; channel < buffer.numberOfChannels; channel++) {
      const pcm = buffer.getChannelData(channel);
      for (let i = 0; i < overlap; i++) {
        const tail = 1 - i / overlap;
        pcm[period + i] = pcm[period + i] * tail * tail + pcm[i] * Math.min(1, i / attack);
      }
    }
    const source = ctx.createBufferSource();
    source.buffer = buffer;
    source.loop = true;
    source.loopStart = overlap / rate;
    source.loopEnd = buffer.duration;
    source.connect(master);
    source.start();
  }

  function failed(context) {
    if (!context || context !== ctx) return;
    clearTimeout(sleep);
    ctx = master = null;
    context.close().catch(() => {});
    const notify = wanted;
    wanted = false;
    if (notify) onError?.();
  }

  function scoreBytes() {
    const track = document.getElementById('voyage-score').textContent;
    if (Uint8Array.fromBase64) return Uint8Array.fromBase64(track);
    const data = atob(track), bytes = new Uint8Array(data.length);
    for (let i = 0; i < data.length; i++) bytes[i] = data.charCodeAt(i);
    return bytes;
  }

  function init() {
    const context = ctx = new Context();
    master = ctx.createGain();
    master.gain.value = 0;
    master.connect(ctx.destination);
    lastBell = -Infinity;
    context.decodeAudioData(scoreBytes().buffer).then(buffer => {
      if (context === ctx) startScore(buffer);
    }).catch(() => failed(context));
  }

  function sync() {
    if (!ctx) return;
    const play = wanted && !document.hidden;
    const context = ctx;
    clearTimeout(sleep);
    master.gain.cancelScheduledValues(ctx.currentTime);
    master.gain.setTargetAtTime(play ? .34 : 0, ctx.currentTime, play ? .08 : .016);
    if (play) {
      context.resume().catch(() => failed(context));
    } else {
      // Finish the fade, then freeze the whole graph at its current position.
      sleep = setTimeout(() => context.suspend().catch(() => {}), 120);
    }
  }

  function set(on, errorHandler) {
    if (on && !ctx) {
      if (!Context) return false;
      try { init(); } catch (_) { failed(ctx); return false; }
    }
    onError = errorHandler;
    wanted = !!on;
    sync();
    return wanted;
  }

  // Keep the brief navigation cue and the Enter key on the same mute switch.
  function chime(index = 0) {
    if (!wanted || document.hidden || ctx.currentTime - lastBell < .42) return;
    lastBell = ctx.currentTime;
    const note = [77, 81, 84, 79, 86][Math.abs(Math.floor(index)) % 5];
    for (const [pitch, delay] of [[note, 0], [note + 7, .16]]) {
      const oscillator = ctx.createOscillator(), gain = ctx.createGain();
      const t = lastBell + delay;
      oscillator.frequency.value = 440 * Math.pow(2, (pitch - 69) / 12);
      gain.gain.setValueAtTime(0, t);
      gain.gain.linearRampToValueAtTime(.018, t + .012);
      gain.gain.exponentialRampToValueAtTime(.0001, t + .6);
      oscillator.connect(gain).connect(master);
      oscillator.start(t);
      oscillator.stop(t + .61);
    }
  }

  document.addEventListener('visibilitychange', sync);
  window.VoyageSound = { set, chime, keyTap(){ if(wanted && !document.hidden) helmKeyTap(ctx,master) } };
})();
