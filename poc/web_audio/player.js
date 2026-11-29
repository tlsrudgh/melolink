const byId = id => document.getElementById(id);
const statusText = byId("status");
let active;
let timer;
let controller;
const decoded = new Map();

const pause = byId("pause");
if (pause) pause.onclick = async () => {
  const context = active;
  if (!context) return;
  pause.disabled = true;
  try {
    if (context.state === "running") await context.suspend();
    else await context.resume();
  } finally {
    if (active === context) {
      pause.textContent = context.state === "running" ? "일시정지" : "계속 재생";
      pause.disabled = false;
    }
  }
};
function finish(message) {
  clearInterval(timer);
  controller?.abort();
  const context = active;
  active = null;
  if (context) context.close();
  byId("settings").disabled = byId("play").disabled = false;
  byId("stop").disabled = true;
  if (pause) {
    pause.disabled = true;
    pause.textContent = "일시정지";
  }
  statusText.textContent = message;
}
byId("stop").onclick = () => finish("재생을 정지했습니다.");
byId("controls").onsubmit = async event => {
  event.preventDefault();
  if (active) return;
  let context;
  try {
    context = new AudioContext();
    active = context;
    controller = new AbortController();
    byId("settings").disabled = byId("play").disabled = true;
    byId("stop").disabled = false;
    statusText.textContent = "음원을 읽는 중…";
    await context.resume();
    if (active !== context) return;
    const offset = selectedTrack;
    const { plan, tracks } = queueData;
    const slots = plan.order.slice(offset);
    const fades = plan.transitions.slice(offset).map(edge => edge.seconds);
    const names = slots.map(id => tracks[id].name);
    const fraction = startFraction;
    startFraction = 0;
    const starts = [];
    const ends = [];
    let mix;
    let nextIndex = 0;
    let loading = false;
    let failed = false;

    // Only prepare the successor once its predecessor has begun playing.
    async function prepareNext() {
      const i = nextIndex;
      loading = true;
      try {
        const id = slots[i];
        let buffer = decoded.get(id);
        if (!buffer) {
          const audio = await fetch(tracks[id].url, { signal: controller.signal });
          if (!audio.ok) throw new Error("음원을 불러올 수 없습니다.");
          const bytes = await audio.arrayBuffer();
          if (active !== context) return;
          buffer = await context.decodeAudioData(bytes);
          if (active !== context) return;
          decoded.set(id, buffer);
          if (decoded.size > 2) decoded.delete(decoded.keys().next().value);
        }
        if ([fades[i - 1], fades[i]].some(seconds => seconds >= buffer.duration)) {
          throw new Error("페이드 길이를 각 음원의 재생 시간보다 짧게 설정하세요.");
        }
        const source = context.createBufferSource();
        source.buffer = buffer;
        const now = context.currentTime;
        const start = i ? Math.max(now, ends[i - 1] - fades[i - 1]) : now;
        const bus = context.createGain();
        bus.connect(context.destination);
        if (mix) {
          const previous = mix;
          previous.disconnect();
          const overlap = ends[i - 1] - start;
          if (overlap > 0) {
            const gain = context.createGain();
            previous.connect(gain).connect(bus);
            gain.gain.setValueAtTime(1, start);
            gain.gain.linearRampToValueAtTime(0, ends[i - 1]);
            const incoming = context.createGain();
            source.connect(incoming).connect(bus);
            incoming.gain.setValueAtTime(0, start);
            incoming.gain.linearRampToValueAtTime(1, ends[i - 1]);
          } else {
            source.connect(bus);
          }
        } else {
          source.connect(bus);
        }
        source.onended = () => {
          source.disconnect();
          bus.disconnect();
          if (i === slots.length - 1 && active === context) finish("재생 완료");
        };
        mix = bus;
        const seek = i === 0 ? Math.min(buffer.duration - 1 / buffer.sampleRate, buffer.duration * fraction) : 0;
        starts.push(start - seek);
        ends.push(start - seek + buffer.duration);
        source.start(start, seek);
        nextIndex++;
      } catch (error) {
        failed = true;
        if (active === context) finish("재생 실패 · " + names[i] + " · " + error.message);
      } finally {
        loading = false;
      }
    }

    function tick() {
      if (active !== context || failed) return;
      const now = context.currentTime;
      const i = Math.max(0, starts.findLastIndex(start => start <= now));
      const duration = ends[i] - starts[i];
      const elapsed = Math.min(duration, Math.max(0, now - starts[i]));
      selectTrack(offset + i);
      if (!scrubbing) showPosition(elapsed, duration);
      if (context.state === "suspended") {
        statusText.textContent = "일시정지";
        return;
      }
      if (nextIndex < slots.length && !loading && i === nextIndex - 1) void prepareNext();
      statusText.textContent = now >= ends[i] && nextIndex < slots.length
        ? names[nextIndex] + " 버퍼링 중…"
        : i > 0 && now < ends[i - 1]
          ? names[i - 1] + " → " + names[i] + " 크로스페이드 중"
          : names[i] + " 재생 중";
    }
    await prepareNext();
    if (active !== context) return;
    if (pause) pause.disabled = false;
    tick();
    timer = setInterval(tick, 50);
  } catch (error) {
    if (active === context) finish("재생 실패 · " + error.message);
  }
};
