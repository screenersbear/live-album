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
  const show = el("button", { class: "ring go", type: "button" }, icon("folder"), "Show in Finder");
  show.addEventListener("click", () => act(show, () => api("/api/open", {}), "Opened in Finder"));
  const another = el("button", { class: "ring", type: "button" }, icon("plus"), "Another show");
  another.addEventListener("click", async () => {
    const out = await act(another, () => api("/api/clear", {}), "Ready for the next show");
    if (out) { LA.draft = {}; LA.view = null; LA.playhead = null; render(out); }
  });
  const minutes = Math.max(1, Math.round(r.seconds / 60));
  const results = el("ul", { class: "results" }, r.checks.map((c) =>
    el("li", {}, el("span", { class: c.ok ? "pass" : "bad" }, icon(c.ok ? "check" : "look")),
      el("b", { class: c.ok ? "pass" : "bad" }, c.ok ? "Passed" : "Look at this"),
      el("span", { class: "caps" }, c.format), el("span", {}, c.file), el("span", { class: "soft" }, c.says))));
  const level = r.gain_db ? el("p", {}, `The source's own sound went over full scale, so the whole album was lowered ` +
    `by ${(-r.gain_db).toFixed(1)} dB. Nothing clips, and every track keeps the same level.`) : null;
  return el("section", {},
    el("div", { class: "page-head" },
      el("div", {}, el("p", { class: "caps" }, "Pressed"), el("h1", {}, job.album.album || "Your album"),
        el("p", {}, bad.length ? `${bad.length} file${bad.length > 1 ? "s" : ""} to look at. The rest passed.`
          : "Every file passed the quality check.")),
      el("div", { class: "btn-row" }, show, another)),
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
