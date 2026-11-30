/* Hearing a cut in a box that shows it: the end of one track running into the start of the next, the cut marked,
   and a line that runs across as it plays. The moves sit in the box, so the cut can be placed while watching and
   listening; it plays again after each move. Talking on a song stays in its row in the list.
   His asks, Nov 30: "a popup that shows the wave of that clip and what's playing", then "so you can see maybe an
   overlap to the next clip and THERE you can nudge it to be more or less". */
const Listen = { at: null, clip: null, shape: null, box: null, play: null, from: 0, raf: 0 };
const LISTEN_MARK = { mango: "#FFD100", ink: "#313D45", soft: "rgba(49,61,69,.62)" };

function listenTrack(job, at) {
  const i = at.id ? job.tracks.findIndex((t) => t.id === at.id) : at.i;
  return i >= 0 && job.tracks[i] ? i : -1;
}

/* What a spot is: the stretch to show and play, what to mark, and the words. null when it's gone (moved or joined). */
function clipFor(job, at) {
  const dur = job.duration || 1, i = listenTrack(job, at);
  if (i < 0) return null;
  const t = job.tracks[i];
  const within = (a, b) => ({ from: Math.max(0, a), to: Math.min(dur, b) });
  if (at.kind === "cut") {
    if (i < 1) return null;
    const prev = job.tracks[i - 1];
    return { ...within(t.start - 4, t.start + 4), cut: t.start, cutName: `Cut ${i}`, ends: prev.id, starts: t.id,
      caps: `Cut ${i} · ${clock(t.start, true)}`, head: `Where ${named(prev)} ends and ${named(t)} starts`,
      sub: "4 seconds either side of the cut. Move it and it plays again." };
  }
  return null;
}

/* The moves for this cut, in the box. Each one redraws the box and plays it again. */
function listenTools(job, at) {
  const i = listenTrack(job, at), t = job.tracks[i];
  const fix = (button, change, said) => button.addEventListener("click", async () => {
    const out = await act(button, () => api("/api/edit", change), said);
    if (!out) return;
    const y = window.scrollY; render(out); window.scrollTo(0, y);
    Listen.show(true);
  });
  if (at.kind === "cut") {
    const move = (delta) => {
      const b = el("button", { class: "ring small", type: "button", title: `Move the cut ${Math.abs(delta)} s ${delta < 0 ? "earlier" : "later"}` },
        delta < 0 ? `◀ ${Math.abs(delta)}s` : `${delta}s ▶`);
      fix(b, { do: "move", index: i, seconds: t.start + delta },
        (out) => `Cut ${i} moved to ${clock(out.tracks[i].start, true)}`);
      return b;
    };
    return [el("span", { class: "soft" }, "Move the cut"), move(-1), move(-0.1), move(0.1), move(1)];
  }
  return [];
}

function listenBox() {
  if (Listen.box) return Listen.box;
  const box = el("dialog", { class: "listen-box", "aria-labelledby": "listen-head" });
  box.addEventListener("close", () => { Player.stop(); cancelAnimationFrame(Listen.raf); Listen.at = null; });
  box.addEventListener("click", (e) => { if (e.target === box) Listen.close(); });   // a click outside the card
  document.body.append(box);
  Listen.box = box;
  return box;
}

/* Open the box on a spot and play it. */
Listen.open = function (at) {
  Listen.at = at;
  Listen.show(true);
};

/* Build the box for the spot as the show is now. With `play`, play the spot from its start. */
Listen.show = async function (play) {
  const job = LA.job, clip = job && Listen.at && clipFor(job, Listen.at);
  if (!clip) { Listen.close(); return; }
  Listen.clip = clip;
  const box = listenBox();
  const canvas = el("canvas", { class: "listen-wave", "aria-label": `${clip.head}. Click to play from a spot.` });
  canvas.addEventListener("click", (e) => {
    const r = canvas.getBoundingClientRect();
    Listen.start(clip.from + (e.clientX - r.left) / r.width * (clip.to - clip.from));
  });
  Listen.play = el("button", { class: "ring small go-small", type: "button" }, icon("play", "fill"), el("span", {}, "Play"));
  Listen.play.addEventListener("click", () => {
    if (Player.playing === Listen.play) { Player.stop(); listenTick(); } else Listen.start(clip.from);
  });
  const close = el("button", { class: "ring small", type: "button" }, "Close");
  close.addEventListener("click", () => Listen.close());
  const tools = listenTools(job, Listen.at);
  box.replaceChildren(
    el("div", { class: "listen-head" },
      el("div", {}, el("p", { class: "caps" }, clip.caps), el("h2", { id: "listen-head" }, clip.head)), close),
    el("div", { class: "listen-strip" }, canvas),
    el("div", { class: "listen-play" }, Listen.play,
      el("span", { class: "mono soft", id: "listen-now" }, `${clock(clip.from, true)} to ${clock(clip.to, true)}`),
      el("span", { class: "soft listen-sub" }, clip.sub)),
    tools.length ? el("div", { class: "btn-row listen-tools" }, tools) : null);
  if (!box.open) box.showModal();
  Listen.shape = null;
  listenDraw();
  if (play) Listen.start(clip.from);
  try {
    const bars = Math.max(200, Math.round(canvas.clientWidth));
    const shape = await api(`/api/peaks?from=${clip.from.toFixed(3)}&to=${clip.to.toFixed(3)}&bars=${bars}`);
    if (Listen.clip === clip) { Listen.shape = shape; listenDraw(); }
  } catch (err) { /* the whole-show shape, stretched, stays */ }
};

Listen.start = function (from) {
  const clip = Listen.clip;
  Player.stop();
  Listen.from = from;
  Player.play(Listen.play, from, Math.min(30, Math.max(0.5, clip.to - from)), `Playing ${clip.head.toLowerCase()}`);
  cancelAnimationFrame(Listen.raf);
  Listen.raf = requestAnimationFrame(listenTick);
};

Listen.close = function () {
  if (Listen.box && Listen.box.open) Listen.box.close();
};

/* Keep the running line and the time beside Play up to date while it plays. */
function listenTick() {
  const playing = Listen.play && Player.playing === Listen.play;
  const audio = document.getElementById("player");
  const now = playing ? Listen.from + (audio.currentTime || 0) : null;
  audio.volume = playing ? fadeGainAt(LA.job, now) : 1;              // plays with the fades
  const said = document.getElementById("listen-now");
  if (said && Listen.clip) said.textContent = playing ? `Playing ${clock(now, true)}`
    : `${clock(Listen.clip.from, true)} to ${clock(Listen.clip.to, true)}`;
  if (Listen.play) Listen.play.querySelector("span").textContent = playing ? "Stop" : "Play again";
  listenDraw(now);
  if (playing) Listen.raf = requestAnimationFrame(listenTick);
}
