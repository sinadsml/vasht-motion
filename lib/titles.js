// Timing helpers for a film's titles/index.html.
//
// Titles follow the same rule as the 3D shots: every frame is a pure function of time. Call Titles.onFrame(draw)
// and set styles inside draw(t). Don't use CSS transitions or animations, timers or Date, because frames are
// captured out of order.
(() => {
  const { fps, size, shots, voice = {} } = window.TIMELINE;
  const start = {};
  let frames = 0;
  for (const [shot, count] of shots) { start[shot] = frames / fps; frames += count; }

  const clamp = (v, low = 0, high = 1) => Math.min(Math.max(v, low), high);
  const ease = {
    smooth: t => t * t * (3 - 2 * t),
    in: t => t ** 3,
    out: t => 1 - (1 - t) ** 3,
    inOut: t => (t < 0.5 ? 4 * t ** 3 : 1 - (-2 * t + 2) ** 3 / 2),
    expo: t => (t >= 1 ? 1 : 1 - 2 ** (-10 * t)),
    back: (t, s = 1.4) => 1 + (s + 1) * (t - 1) ** 3 + s * (t - 1) ** 2,
  };

  let draw = () => {};
  const waits = [];

  window.Titles = {
    fps, start, ease, clamp,
    width: size[0],
    height: size[1],
    length: frames / fps,
    mix: (a, b, t) => a + (b - a) * t,
    span: (t, a, b) => clamp((t - a) / (b - a)),
    // Film time of a moment inside a shot.
    at: (shot, t = 0) => start[shot] + t,
    // Film time of a moment in the voice recording.
    say: (line, t) => {
      const [shot, offset, from] = voice.lines[line];
      return start[shot] + offset + t - from;
    },
    // Wraps each word in a span. Persian and Arabic letters must stay joined, so never split words into letters.
    words: (element, text) => text.split('\n').flatMap((row, i) => {
      if (i) element.append(document.createElement('br'));
      return row.split(' ').filter(Boolean).map(word => {
        const span = document.createElement('span');
        span.style.display = 'inline-block';
        span.textContent = word;
        element.append(span, ' ');
        return span;
      });
    }),
    onFrame: callback => { draw = callback; },
    // Delays the capture until a promise resolves, such as an image decoding.
    wait: promise => { waits.push(promise); },
  };

  window.__titlesReady = async () => {
    await Promise.all([...document.fonts].map(face => face.load()));
    await document.fonts.ready;
    await Promise.all([...document.images].map(image => image.decode()));
    await Promise.all(waits);
  };
  window.__titlesFrame = t => draw(t);

  // Opened directly in a browser, the titles play on a loop over a grey page.
  if (!new URLSearchParams(location.search).has('capture')) {
    addEventListener('load', async () => {
      await window.__titlesReady();
      document.documentElement.style.background = '#444';
      const began = performance.now();
      const play = () => {
        draw(((performance.now() - began) / 1000) % window.Titles.length);
        requestAnimationFrame(play);
      };
      play();
    });
  }
})();
