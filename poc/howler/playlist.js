const { plan, tracks } = JSON.parse(document.getElementById("preview-data").textContent);
const songs = plan.order.map(id => tracks[id]);
const el = id => document.getElementById(id);
let run;
const clock = t => Math.floor(t / 60) + ":" + String(Math.floor(t % 60)).padStart(2, "0");

function display(i) {
  selectTrack(i);
  el("title").textContent = songs[i].name;
  el("next").textContent = songs[i + 1] ? "다음 곡 · " + songs[i + 1].name : "마지막 곡";
}
display(0);
function finish(message) {
  const old = run;
  run = null;
  if (old) {
    clearInterval(old.timer);
    old.sounds.forEach(sound => sound.unload());
  }
  el("play").disabled = false;
  el("stop").disabled = el("pause").disabled = true;
  el("pause").textContent = "일시정지";
  el("status").textContent = message;
}
el("stop").onclick = () => finish("정지");
el("pause").onclick = () => {
  if (!run) return;
  run.paused = !run.paused;
  if (run.paused) {
    run.resume = run.sounds.filter(sound => sound.playing());
    run.resume.forEach(sound => sound.pause());
  } else run.resume.forEach(sound => sound.play());
  el("pause").textContent = run.paused ? "계속 재생" : "일시정지";
  if (run.paused) el("status").textContent = "일시정지";
};
el("controls").onsubmit = event => {
  event.preventDefault();
  if (run) return;
  const state = run = {sounds: [], i: selectedTrack, pending: true};
  const fraction = startFraction;
  startFraction = 0;
  el("play").disabled = true;
  el("stop").disabled = false;
  el("status").textContent = "준비 중";
  function load(i) {
    function fail() { if (run === state) finish(songs[i].name + " 재생 실패"); }
    const sound = new Howl({src: [songs[i].url], html5: true, volume: i === state.i ? 1 : 0,
      onloaderror: fail, onplayerror: fail});
    state.sounds[i] = sound;
    return sound;
  }
  function start(i) {
    state.pending = true;
    el("pause").disabled = true;
    const sound = state.sounds[i];
    sound.once("play", () => {
      if (run !== state) return;
      if (i === selectedTrack && state.pending && !state.started && fraction)
        sound.seek(Math.min(sound.duration() - 0.001, sound.duration() * fraction));
      state.started = true;
      state.i = i;
      state.pending = false;
      el("pause").disabled = false;
      const previous = state.sounds[i - 1];
      state.overlap = previous?.playing() ? Math.max(0, previous.duration() - previous.seek()) : 0;
      if (!state.overlap) sound.volume(1);
      display(i);
      if (songs[i + 1]) load(i + 1);
      else sound.once("end", () => { if (run === state) finish("재생 완료"); });
    });
    sound.play();
  }
  load(state.i);
  start(state.i);
  state.timer = setInterval(() => {
    if (state.pending || state.paused) return;
    const i = state.i, current = state.sounds[i], previous = state.sounds[i - 1];
    const pos = Number(current.seek()), duration = current.duration();
    if (state.overlap) {
      const gain = previous.playing() ? Math.min(1, pos / state.overlap) : 1;
      current.volume(gain);
      previous.volume(1 - gain);
      if (gain === 1) state.overlap = 0;
    }
    if (!scrubbing) showPosition(pos, duration);
    el("status").textContent = state.overlap ? "크로스페이드 중" : current.playing() ? "재생 중" : "다음 곡 준비 중";
    const next = state.sounds[i + 1];
    if (!state.overlap && next?.state() === "loaded" &&
        (!current.playing() || duration - pos <= plan.transitions[i].seconds)) start(i + 1);
  }, 25);
};
