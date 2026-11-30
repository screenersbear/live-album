/* Hearing a spot in the show in a box that shows it: the shape of that stretch, what each part of it is, the cut or
   the talking marked, and a line that runs across as it plays. The fixes for that spot sit in the box too, so a cut
   can be moved while watching and listening; it plays again after each move.
   His ask, Nov 30: "I can't really see where it is ... a popup that shows the wave of that clip and what's playing". */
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
    return { ...within(t.start - 4, t.start + 4), cut: t.start, cutName: `Cut ${i}`,
      caps: `Cut ${i} · ${clock(t.start, true)}`, head: `Where ${named(prev)} ends and ${named(t)} starts`,
      sub: "4 seconds either side of the cut. Move it and it plays again." };
  }
  if (at.kind === "talk") {
    const end = at.where === "end", a = end ? t.talk_at : t.start, b = end ? t.end : t.talk_until;
    if (a == null || b == null) return null;
    const other = job.tracks[end ? i + 1 : i - 1];
    return { ...within(a - (end ? 3 : 1.5), b + (end ? 1.5 : 3)), span: [a, b], spanName: `Talking ${clock(b - a)}`,
      caps: `Talking on ${named(t)}`,
      head: `${clock(b - a)} of talking ${end ? "on the end" : "at the start"} of ${short(t)}`,
      sub: `It plays as part of ${short(t)} now.` + (other ? ` Move it onto ${short(other)}, or make it its own track.`
        : " Make it its own track if it shouldn't be." ) };
  }
  if (at.kind === "talky") {
    return { ...within(t.start, Math.min(t.end, t.start + 30)), span: [t.start, t.end], spanName: named(t),
      caps: `Track ${t.number}`, head: `Does ${named(t)} sound like talking?`,
      sub: (t.end - t.start > 30 ? "Its first 30 seconds. " : "") +
        (t.title_from === "setlist" ? "Make it Speech and its title moves on to the next song." : "Make it Speech if it's talking.") };
  }
  const len = Math.min(15, t.end - t.start);
  return { ...within(t.start - (i ? 2 : 0), t.start + len), cut: i ? t.start : null, cutName: `Cut ${i}`,
    caps: `Track ${t.number}`, head: `The start of ${named(t)}`, sub: `Its first ${Math.round(len)} seconds.` };
}

/* The fixes for this spot, in the box. A fix that changes the spot plays it again; one that takes it away closes. */
function listenTools(job, at) {
  const i = listenTrack(job, at), t = job.tracks[i];
  const fix = (button, change, said, stay) => button.addEventListener("click", async () => {
    const out = await act(button, () => api("/api/edit", change), said);
    if (!out) return;
    const y = window.scrollY; render(out); window.scrollTo(0, y);
    if (stay) Listen.show(true); else Listen.close();
  });
  if (at.kind === "cut") {
    const move = (delta) => {
      const b = el("button", { class: "ring small", type: "button", title: `Move the cut ${Math.abs(delta)} s ${delta < 0 ? "earlier" : "later"}` },
        delta < 0 ? `◀ ${Math.abs(delta)}s` : `${delta}s ▶`);
      fix(b, { do: "move", index: i, seconds: t.start + delta },
        (out) => `Cut ${i} moved to ${clock(out.tracks[i].start, true)}`, true);
      return b;
    };
    return [el("span", { class: "soft" }, "Move the cut"), move(-1), move(-0.1), move(0.1), move(1)];
  }
  if (at.kind === "talk") {
    const other = job.tracks[at.where === "end" ? i + 1 : i - 1];
    const tools = [];
    if (other) {
      const b = el("button", { class: "ring small", type: "button" }, `Move onto ${short(other)}`);
      fix(b, { do: "move_talk", id: t.id }, `The talking is on ${short(other)} now`);
      tools.push(b);
    }
    const own = el("button", { class: "ring small", type: "button" }, icon("cut"), "Its own track");
    fix(own, { do: "split_talk", id: t.id, where: at.where }, "The talking is its own Speech track now");
    return [...tools, own];
  }
  if (at.kind === "talky") {
    const b = el("button", { class: "ring small", type: "button" }, icon("talk"), "Make it Speech");
    fix(b, { do: "type", id: t.id, type: "banter", label: "" }, `Track ${t.number} is Speech now`);
    return [b];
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
  const said = document.getElementById("listen-now");
  if (said && Listen.clip) said.textContent = playing ? `Playing ${clock(now, true)}`
    : `${clock(Listen.clip.from, true)} to ${clock(Listen.clip.to, true)}`;
  if (Listen.play) Listen.play.querySelector("span").textContent = playing ? "Stop" : "Play again";
  listenDraw(now);
  if (playing) Listen.raf = requestAnimationFrame(listenTick);
}
