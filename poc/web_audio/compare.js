const get = id => document.getElementById(id);
const catalog = JSON.parse(get("preview-data").textContent).tracks;
let context, buffers, generation = 0, sources = [];
function stop() {
  generation++;
  for (const source of sources) {
    source.onended = null;
    source.stop();
    source.disconnect();
  }
  sources = [];
  get("ab-stop").disabled = true;
  get("ab-status").textContent = "비교 정지";
}
async function audition(mode) {
  if (!get("stop").disabled) get("stop").click();
  stop();
  const ticket = generation;
  try {
    context ??= new AudioContext();
    await context.resume();
    if (ticket !== generation) return;
    get("ab-stop").disabled = false;
    get("ab-status").textContent = "비교 구간 준비 중…";
    buffers ??= Promise.all(comparison.pair.map(async id => {
      const response = await fetch(catalog[id].url);
      if (!response.ok) throw new Error("음원 로딩 실패");
      return context.decodeAudioData(await response.arrayBuffer());
    })).catch(error => { buffers = null; throw error; });
    const [left, right] = await buffers;
    if (ticket !== generation) return;
    const fade = comparison[mode];
    if (fade >= Math.min(left.duration, right.duration)) throw new Error("음원보다 전환 길이가 깁니다.");
    const span = Math.max(comparison.fixed ?? 0, comparison.recommended, comparison.adjusted ?? 0) + 3;
    const leftClip = Math.min(span, left.duration), rightClip = Math.min(span, right.duration);
    const start = context.currentTime + 0.04, end = start + leftClip, join = end - fade;
    for (const [i, buffer] of [left, right].entries()) {
      const source = context.createBufferSource(), gain = context.createGain();
      source.buffer = buffer;
      source.connect(gain).connect(context.destination);
      gain.gain.setValueAtTime(i ? 0 : 1, join);
      gain.gain.linearRampToValueAtTime(i ? 1 : 0, end);
      source.start(i ? join : start, i ? 0 : left.duration - leftClip, i ? rightClip : leftClip);
      sources.push(source);
      if (i) source.onended = () => { stop(); get("ab-status").textContent = "비교 재생 완료"; };
    }
    const labels = comparison.labels ?? ["A · 고정", "B · 추천"];
    const label = mode === "adjusted" ? "C · 직접 조정" : labels[mode === "fixed" ? 0 : 1];
    get("ab-status").textContent = label + " " + fade + "초 재생 중";
  } catch (error) {
    if (ticket === generation) { stop(); get("ab-status").textContent = error.message; }
  }
}
get("ab-a").onclick = () => audition("fixed");
get("ab-b").onclick = () => audition("recommended");
if (get("ab-c")) get("ab-c").onclick = () => audition("adjusted");
get("ab-stop").onclick = stop;
get("controls").addEventListener("submit", stop, true);
window.addEventListener("pagehide", () => { stop(); context?.close(); }, {once: true});
