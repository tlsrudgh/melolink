const queueData = JSON.parse(document.getElementById("preview-data").textContent);
const queue = queueData.plan.order.map(id => queueData.tracks[id]);
let selectedTrack = -1;
let startFraction = 0;
let scrubbing = false;
let wheelTimer;
const seekBar = document.getElementById("progress");
const timeLabel = t => Math.floor(t / 60) + ":" + String(Math.floor(t % 60)).padStart(2, "0");
function showPosition(position, duration) {
  seekBar.value = duration ? position / duration : 0;
  const time = timeLabel(position) + " / " + timeLabel(duration);
  document.getElementById("clock").textContent = time;
  seekBar.setAttribute("aria-valuetext", time);
}
function previewSeek() {
  scrubbing = true;
  const duration = queue[selectedTrack].duration;
  showPosition(Number(seekBar.value) * duration, duration);
}
function commitSeek() {
  clearTimeout(wheelTimer);
  scrubbing = false;
  const fraction = Number(seekBar.value);
  const stop = document.getElementById("stop");
  const paused = document.getElementById("pause").textContent === "계속 재생";
  const playing = !stop.disabled && !paused;
  document.getElementById("ab-stop")?.click();
  if (!stop.disabled) stop.click();
  startFraction = fraction;
  showPosition(fraction * queue[selectedTrack].duration, queue[selectedTrack].duration);
  document.getElementById("status").textContent = paused ? "일시정지" : "재생 준비";
  if (playing) document.getElementById("controls").requestSubmit();
}
seekBar.oninput = previewSeek;
seekBar.onchange = commitSeek;
seekBar.onpointerdown = () => { clearTimeout(wheelTimer); scrubbing = true; };
seekBar.onpointerup = () => { scrubbing = false; };
seekBar.onpointercancel = () => { scrubbing = false; };
function stepSeek(direction) {
  seekBar.value = Number(seekBar.value) + direction * 5 / queue[selectedTrack].duration;
  previewSeek();
}
seekBar.addEventListener("wheel", event => {
  event.preventDefault();
  stepSeek(Math.sign(event.deltaX || -event.deltaY));
  clearTimeout(wheelTimer);
  wheelTimer = setTimeout(commitSeek, 150);
}, {passive:false});
seekBar.onkeydown = event => {
  if (!["ArrowRight","ArrowLeft","ArrowUp","ArrowDown"].includes(event.key)) return;
  event.preventDefault();
  stepSeek(["ArrowRight","ArrowUp"].includes(event.key) ? 1 : -1);
  commitSeek();
};
function selectTrack(index) {
  if (selectedTrack === index) return;
  selectedTrack = index;
  clearTimeout(wheelTimer);
  scrubbing = false;
  startFraction = 0;
  const get = id => document.getElementById(id);
  const song = queue[index], art = get("art");
  art.hidden = true;
  art.onload = () => { art.hidden = false; };
  art.onerror = () => { art.hidden = true; };
  if (song.cover) art.src = song.cover;
  else art.removeAttribute("src");
  get("initial").textContent = Array.from(song.name)[0] || "♪";
  get("cover").style.setProperty("--h", (index * 103 + 155) % 360);
  get("title").textContent = song.name;
  get("next").textContent = queue[index+1] ? "다음 곡 · " + queue[index+1].name : "마지막 곡";
  get("prev-track").disabled = index === 0;
  get("next-track").disabled = index === queue.length - 1;
  get("progress").value = 0;
  const seconds = Math.floor(song.duration);
  get("clock").textContent = "0:00 / " + Math.floor(seconds/60) + ":" + String(seconds%60).padStart(2,"0");
}
function skipTrack(delta) {
  const index = selectedTrack + delta;
  if (!queue[index]) return;
  const stop = document.getElementById("stop");
  const playing = !stop.disabled && document.getElementById("pause").textContent !== "계속 재생";
  document.getElementById("ab-stop")?.click();
  if (!stop.disabled) stop.click();
  selectTrack(index);
  document.getElementById("status").textContent = "재생 준비";
  if (playing) document.getElementById("controls").requestSubmit();
}
document.getElementById("prev-track").onclick = () => skipTrack(-1);
document.getElementById("next-track").onclick = () => skipTrack(1);
selectTrack(0);
