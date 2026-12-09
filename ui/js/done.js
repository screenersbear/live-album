/* Pressing, then the finished album with its quality check. */
const PRESS_STEPS = [["press", "Press the files"], ["tags", "Write titles, tags and cover"], ["check", "Check every file against the source"]];

function pressingScreen(job) {
  const at = PRESS_STEPS.findIndex(([id]) => id === job.stage);
  const steps = el("ol", { class: "steps" }, PRESS_STEPS.map(([id, words], i) => {
    const state = i < at ? "check" : i === at ? "half" : "dot";
    return el("li", { class: state === "half" ? "now" : "" }, icon(state), el("span", {}, words),
      el("span", { class: "state" }, state === "check" ? "Done" : state === "half" ? "Working" : "Waiting"));
  }));
  const fraction = job.stage === "press" && job.fraction != null ? Math.round(job.fraction * 100) : null;
  const stop = el("button", { class: "ring", type: "button" }, icon("stop"), "Stop");
  stop.addEventListener("click", () => act(stop, () => api("/api/stop", {}), "Stopping"));
  return el("section", { class: "stage" },
    sleeveArt("Pressing", "Pressing", true),
    el("div", { class: "side" }, el("h1", {}, job.album.album || "Your album"),
      el("p", { class: "soft" }, job.words + (fraction != null ? ` · ${fraction}%` : "")), steps,
      el("div", { class: "bar" }, el("i", { style: `width:${fraction == null ? (at + 1) * 33 : fraction}%` })),
      el("p", {}, ""), stop));
}

function doneScreen(job) {
  const r = job.result;
  const bad = r.checks.filter((c) => !c.ok);
  const show = el("button", { class: "ring go", type: "button" }, icon("folder"), byMachine("Show in Finder", "Show in File Explorer"));
  show.addEventListener("click", () => act(show, () => api("/api/open", {}), byMachine("Opened in Finder", "Opened in File Explorer")));
  const another = el("button", { class: "ring", type: "button" }, icon("plus"), "Another show");
  another.addEventListener("click", async () => {
    const out = await act(another, () => api("/api/clear", {}), "Ready for the next show");
    if (out) { LA.draft = {}; LA.view = null; LA.playhead = null; LA.waveView = null; LA.fine = null; render(out); }
  });
  // One album per playlist video: the next one is a press away.
  const queue = job.queue || [];
  const qi = job.queue_info || {};
  let next = null;
  if (queue.length) {
    next = el("button", { class: "ring go", type: "button" }, `Next video (${(qi.at || 1) + 1} of ${qi.total || queue.length + 1})`);
    next.addEventListener("click", async () => {
      const out = await act(next, () => api("/api/start", { sources: [queue[0].url], queue: queue.slice(1),
        queue_info: { ...qi, at: (qi.at || 1) + 1 } }), `Starting ${queue[0].title}`);
      if (out) { LA.draft = {}; LA.view = null; LA.playhead = null; LA.waveView = null; LA.fine = null; render(out); }
    });
    show.classList.remove("go");
  }
  const minutes = Math.max(1, Math.round(r.seconds / 60));
  const results = el("ul", { class: "results" }, r.checks.map((c) =>
    el("li", {}, el("span", { class: c.ok ? "pass" : "bad" }, icon(c.ok ? "check" : "look")),
      el("b", { class: c.ok ? "pass" : "bad" }, c.ok ? "Passed" : "Look at this"),
      el("span", { class: "caps" }, c.format), el("span", {}, c.file), el("span", { class: "soft" }, c.says))));
  const level = r.level_note ? el("p", {}, r.level_note)
    : r.gain_db < 0 ? el("p", {}, `The source's own sound went over full scale, so the whole album was lowered ` +
    `by ${(-r.gain_db).toFixed(1)} dB. Nothing clips, and every track keeps the same level.`) : null;
  return el("section", {},
    el("div", { class: "page-head" },
      el("div", {}, el("p", { class: "caps" }, "Pressed"), el("h1", {}, job.album.album || "Your album"),
        el("p", {}, bad.length ? `${bad.length} file${bad.length > 1 ? "s" : ""} to look at. The rest passed.`
          : "Every file passed the quality check.")),
      el("div", { class: "btn-row" }, fixButton(job), show, next || another)),
    el("p", { class: "soft fix-hint" }, "Heard a mistake? Fix something takes you back to the setlist and the sleeve " +
      "to recut or rename, and pressing again replaces this album. The show is kept under Your shows too."),
    next ? el("p", { class: "next-up" }, `Next in ${qi.title || "the playlist"}: ${queue[0].title}. ` +
      `${queue.length} more to go.`) : null,
    el("div", { class: "summary" },
      el("div", {}, el("b", {}, String(r.tracks)), el("span", { class: "soft" }, "tracks")),
      el("div", {}, el("b", {}, r.formats.length ? String(r.formats.length) : "0"), el("span", { class: "soft" }, r.formats.join(" · "))),
      el("div", {}, el("b", {}, `${minutes} min`), el("span", { class: "soft" }, "from start to finish")),
      el("span", {})),
    level,
    el("p", { class: "caps" }, "Quality check"),
    results,
    el("p", { class: "soft mono" }, r.folder));
}
