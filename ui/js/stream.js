/* "Listen here" on the strip: plays on from the spot until he stops it (the button, or the space bar), with a line
   running across the strip. The show is fetched 20 s at a time and each piece is laid end to end on the sound
   card's own clock, so there's no gap between them. A track's play button plays the whole track the same way.
   His words, Nov 30: "it doesnt play long and keeps stopping after a few seconds so you can't hear the whole
   thing", and "playing a song ... also doesnt play the whole song when I want it to". */
const ShowPlay = { ctx: null, run: 0, at: null, nodes: [], t0: 0, from: 0, until: null, key: "" };
const SHOW_PIECE = 20;            // seconds per piece fetched (the engine gives at most 30 at a time)

ShowPlay.playing = () => ShowPlay.at != null;

ShowPlay.now = function () {
  if (!ShowPlay.playing()) return null;
  return Math.max(ShowPlay.from, ShowPlay.from + (ShowPlay.ctx.currentTime - ShowPlay.t0));
};

/* Play from `from` on, to `until` (the end of a track) or the end of the show. `key` names what asked for it, so
   its button shows Stop and a second press stops it. */
ShowPlay.start = async function (from, until, key, label) {
  Player.stop();                                   // also stops anything this was playing
  const job = LA.job;
  if (!job) return;
  ShowPlay.until = until != null ? Math.min(until, job.duration) : null;
  ShowPlay.key = key || "here";
  const end = ShowPlay.until != null ? ShowPlay.until : job.duration;
  const ctx = ShowPlay.ctx || (ShowPlay.ctx = new (window.AudioContext || window.webkitAudioContext)());
  await ctx.resume();
  const run = ++ShowPlay.run;
  ShowPlay.from = Math.max(0, Math.min(from, job.duration - 0.5));
  ShowPlay.gain = ctx.createGain();                // follows the fades as it plays
  ShowPlay.gain.gain.value = fadeGainAt(job, ShowPlay.from);
  ShowPlay.gain.connect(ctx.destination);
  ShowPlay.t0 = ctx.currentTime + 0.25;            // a moment for the first piece to arrive
  ShowPlay.at = ShowPlay.from;
  showButton();
  stamp(label || `Playing from ${clock(ShowPlay.from)}. Space stops it.`);
  requestAnimationFrame(showTick);
  for (let n = 0; ShowPlay.from + n * SHOW_PIECE < end; n++) {
    while (run === ShowPlay.run && ctx.currentTime < ShowPlay.t0 + (n - 2) * SHOW_PIECE) await pause(300);   // two ahead
    if (run !== ShowPlay.run) return;
    const start = ShowPlay.from + n * SHOW_PIECE, piece = Math.min(SHOW_PIECE, end - start);
    let sound;
    try {
      const res = await fetch(media("/media/listen", { from: start.toFixed(3), for: Math.max(0.5, piece).toFixed(3) }));
      if (!res.ok) throw new Error();
      sound = await ctx.decodeAudioData(await res.arrayBuffer());
    } catch (err) {
      if (run === ShowPlay.run) { stamp("Couldn't play that.", true); ShowPlay.stop(); }
      return;
    }
    if (run !== ShowPlay.run) return;
    if (n === 0 && ctx.currentTime > ShowPlay.t0) ShowPlay.t0 = ctx.currentTime + 0.05;   // a slow first piece
    const node = ctx.createBufferSource();
    node.buffer = sound;
    node.connect(ShowPlay.gain);
    node.start(ShowPlay.t0 + n * SHOW_PIECE);
    ShowPlay.nodes.push(node);
  }
};

/* Stop, leaving the spot where it stopped, so Listen here carries on from there. */
ShowPlay.stop = function () {
  if (!ShowPlay.playing()) return;
  const at = ShowPlay.now();
  ShowPlay.run++;
  ShowPlay.nodes.forEach((n) => { try { n.stop(); } catch (err) { /* not started yet */ } });
  ShowPlay.nodes = [];
  ShowPlay.at = null;
  if (at != null && LA.job) LA.playhead = Math.min(at, LA.job.duration);
  const said = document.getElementById("spot-said");
  if (said && LA.playhead != null) said.textContent = `Spot: ${clock(LA.playhead, true)}`;
  showButton();
  redrawWave();
};

ShowPlay.toggle = function () {
  if (ShowPlay.playing()) { ShowPlay.stop(); stamp(`Stopped at ${clock(LA.playhead)}`); }
  else ShowPlay.start(LA.playhead != null ? LA.playhead : 0);
};

/* A row's play button: plays its whole stretch; pressed again (or Space) it stops. */
ShowPlay.toggleFor = function (key, from, until, label) {
  if (ShowPlay.playing() && ShowPlay.key === key) { ShowPlay.stop(); stamp("Stopped"); return; }
  ShowPlay.start(from, until, key, label);
};

const pause = (ms) => new Promise((done) => setTimeout(done, ms));

function showButton() {
  const on = ShowPlay.playing();
  document.querySelectorAll("[data-play]").forEach((b) => {
    const mine = on && b.dataset.play === ShowPlay.key;
    b.classList.toggle("pressed", mine);
    const words = b.querySelector(".play-words");
    if (words) words.textContent = mine ? "Stop" : b.dataset.words;
    const use = b.querySelector("svg use"), want = mine ? "#i-stop" : "#i-play";
    if (use && use.getAttribute("href") !== want) use.setAttribute("href", want);   // a square while it plays
    if (b.classList.contains("icon-only")) b.title = mine ? "Stop" : b.dataset.title || b.title;
  });
}

/* The running line: where it's playing now, drawn on the strip; a zoomed-in strip moves along to keep it in view. */
function showTick() {
  if (!ShowPlay.playing() || !LA.job) return;
  const now = ShowPlay.now();
  if (now >= (ShowPlay.until != null ? ShowPlay.until : LA.job.duration)) { ShowPlay.stop(); return; }
  ShowPlay.at = now;
  if (ShowPlay.gain) ShowPlay.gain.gain.setTargetAtTime(fadeGainAt(LA.job, now), ShowPlay.ctx.currentTime, 0.015);
  const v = waveView(LA.job);
  if (!v.whole && (now > v.end || now < v.start)) setWaveView(LA.job, now - (v.end - v.start) * 0.1, v.end - v.start);
  else redrawWave();
  const said = document.getElementById("spot-said");
  if (said) said.textContent = `Playing ${clock(now)}`;
  showButton();
  requestAnimationFrame(showTick);
}

/* Space plays and stops on the setlist screen, unless he's typing or the listening box is open. */
document.addEventListener("keydown", (e) => {
  if (e.code !== "Space" || e.metaKey || e.ctrlKey || e.altKey) return;
  if (LA.screen !== "setlist" || LA.view === "sleeve" || (Listen.box && Listen.box.open)) return;
  const t = e.target;
  if (t && (t.tagName === "TEXTAREA" || t.tagName === "SELECT" || t.tagName === "BUTTON" || t.isContentEditable ||
    (t.tagName === "INPUT" && !/checkbox|radio|range/.test(t.type)))) return;
  e.preventDefault();
  ShowPlay.toggle();
});
