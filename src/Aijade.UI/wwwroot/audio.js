// One browser playback at a time. Speech is optional. Text stays usable when
// decoding, autoplay or output fails. Only the owner may update the mouth.
let ctx = null;
let waking = false;
let currentPlay = null;

function mouth(sink, level, vowel, closure) {
  // A page can be disposed between a visual frame and its .NET callback.
  if (sink) sink.invokeMethodAsync('OnMouth', level, vowel, closure).catch(() => {});
}

function finish(token) {
  if (token.closed) return;
  token.closed = true;
  clearInterval(token.timer);
  if (token.source) {
    token.source.onended = null;
    try { token.source.stop(); } catch { /* not started, or already ended */ }
    token.source.disconnect();
  }
  token.analyser?.disconnect();
  token.cancel(false);
  if (currentPlay === token) {
    currentPlay = null;
    mouth(token.sink, 0, null, 0);
  }
}

export function stop() {
  if (currentPlay) finish(currentPlay);
}

// A browser decode or resume promise need not settle after a tab is hidden.
// Stop, timeout and cancellation must all release the speech queue.
async function bounded(token, operation, timeoutMs) {
  let timeout;
  try {
    return await Promise.race([operation, token.cancelled,
      new Promise(resolve => { timeout = setTimeout(resolve, timeoutMs, false); })]);
  } finally {
    clearTimeout(timeout);
  }
}

export async function play(bytes, sink, plan) {
  stop();
  const token = { sink, closed: false };
  token.cancelled = new Promise(resolve => { token.cancel = resolve; });
  currentPlay = token;
  try {
    if (!ctx || ctx.state === 'closed') ctx = new AudioContext();
    if (ctx.state !== 'running') {
      await bounded(token, ctx.resume().catch(() => {}), 1000);
      if (token.closed) return false;
      if (ctx.state !== 'running') {
        wakeOnNextGesture();
        return false;
      }
    }
    const data = bytes instanceof Uint8Array ? bytes : new Uint8Array(bytes);
    if (data.byteLength === 0) return false;
    const copy = data.buffer.slice(data.byteOffset, data.byteOffset + data.byteLength);
    const buffer = await bounded(token, ctx.decodeAudioData(copy), 10000);
    if (token.closed || !buffer || !Number.isFinite(buffer.duration) || buffer.duration <= 0) return false;

    const source = token.source = ctx.createBufferSource();
    source.buffer = buffer;
    const analyser = token.analyser = ctx.createAnalyser();
    analyser.fftSize = 512;
    source.connect(analyser);
    analyser.connect(ctx.destination);
    const samples = new Float32Array(analyser.fftSize);
    let started = 0, vowel = null, lips = 0, next = 0;
    if (sink) {
      token.timer = setInterval(() => {
        if (token.closed || currentPlay !== token) return;
        analyser.getFloatTimeDomainData(samples);
        let sum = 0;
        for (const v of samples) sum += v * v;
        if (plan) {
          const k = Math.floor((ctx.currentTime - started) * plan.frameHz) - 1;
          if (k >= 0 && plan.vowels?.[k]) vowel = plan.vowels[k];
          while (next < (plan.lips?.length ?? 0) && plan.lips[next].frame <= k) {
            lips = plan.lips[next++].value;
          }
        }
        mouth(sink, Math.min(1, Math.sqrt(sum / samples.length) * 6), vowel, lips);
      }, 40);
    }
    const ended = new Promise(resolve => { source.onended = () => resolve(true); });
    started = ctx.currentTime;
    source.start();
    return await bounded(token, ended, buffer.duration * 1000 + 1500);
  } catch (error) {
    if (token.closed || error instanceof DOMException) return false;
    throw error;
  } finally {
    finish(token);
  }
}

function wakeOnNextGesture() {
  if (waking) return;
  waking = true;
  const wake = () => {
    waking = false;
    document.removeEventListener('click', wake, true);
    document.removeEventListener('keydown', wake, true);
    ctx.resume().catch(() => {});
  };
  document.addEventListener('click', wake, true);
  document.addEventListener('keydown', wake, true);
}
