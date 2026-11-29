/* The first two screens: drop a show (a link or a file), then listen while it works. */
function sleeveArt(caps, words, spin) {
  return el("div", { class: "sleeve-art" + (spin ? " spin" : "") },
    el("div", { class: "record", "aria-hidden": "true" }),
    el("div", { class: "sleeve" },
      el("p", { class: "caps" }, caps),
      el("h2", { class: "display" }, words)));
}

async function startWith(source, button) {
  source = (source || "").trim();
  if (!source) { stamp("Paste a link or pick a file first.", true); return; }
  const out = await act(button, () => api("/api/start", { source }), "Got it. Starting.");
  if (out) { LA.draft = {}; render(out); }
}

function dropScreen() {
  const input = el("input", { class: "field", id: "link", type: "url", autocomplete: "off", spellcheck: "false",
    placeholder: "A link to a concert video or stream", "aria-label": "Link" });
  const pull = el("button", { class: "ring go", type: "button" }, "Pull it");
  pull.addEventListener("click", () => startWith(input.value, pull));
  input.addEventListener("keydown", (e) => { if (e.key === "Enter") startWith(input.value, pull); });
  const pick = el("button", { class: "ring", type: "button" }, icon("folder"), "Pick a file");
  pick.addEventListener("click", async () => {
    const out = await act(pick, () => api("/api/choose", { kind: "video" }));
    if (out && out.picked) startWith(out.picked, pick);
    else if (out) stamp("No file picked.");
  });
  const stage = el("section", { class: "stage", id: "drop-zone" },
    sleeveArt("Live Album · side A", "Drop a show"),
    el("div", { class: "side" },
      el("h1", {}, "Paste a link or drop a file"),
      el("p", {}, "A concert video, a stream or a recording. You get one track per song, the talking in between " +
        "on its own tracks, then titles, tags and a cover before it's pressed."),
      el("div", { class: "link-row" }, input, pull),
      el("div", { class: "or-row" }, el("span", { class: "soft" }, "or"), pick)));
  setTimeout(() => input.focus(), 50);
  return stage;
}

/* Drops: the Mac window hands over the file's path. A dragged link works anywhere. */
window.liveAlbumDrop = (path) => {
  if (LA.screen === "drop" || LA.screen === "done" || LA.screen === "failed") startWith(path);
  else stamp("Finish or start over before dropping another show.", true);
};
document.addEventListener("dragover", (e) => {
  e.preventDefault();
  const zone = document.getElementById("drop-zone");
  if (zone) zone.classList.add("over");
});
document.addEventListener("dragleave", () => {
  const zone = document.getElementById("drop-zone");
  if (zone) zone.classList.remove("over");
});
document.addEventListener("drop", (e) => {
  e.preventDefault();
  const zone = document.getElementById("drop-zone");
  if (zone) zone.classList.remove("over");
  const link = e.dataTransfer.getData("text/uri-list") || e.dataTransfer.getData("text/plain");
  if (link && /^https?:\/\//i.test(link.trim())) { window.liveAlbumDrop(link.split("\n")[0]); return; }
  if (e.dataTransfer.files.length) stamp("Drop the file on the Live Album window, or use Pick a file.", true);
});

const STEPS = [
  ["fetch", "Pull the sound from the link"],
  ["copy", "Copy every sample, untouched"],
  ["listen", "Listen for songs, talk and crowd"],
  ["cuts", "Place each cut"],
  ["covers", "Take cover shots"],
];

function workingScreen(job) {
  const order = STEPS.map((s) => s[0]);
  const fromLink = /^(https?:\/\/|www\.)/i.test(job.source);
  const now = job.stage === "cool" ? "listen" : job.stage;
  const at = order.indexOf(now);
  const steps = el("ol", { class: "steps" }, STEPS.filter(([id]) => fromLink || id !== "fetch").map(([id, words]) => {
    const i = order.indexOf(id);
    const state = at < 0 ? "dot" : i < at ? "check" : i === at ? "half" : "dot";
    const said = state === "check" ? "Done" : state === "half" ? (job.stage === "cool" ? "Paused, Mac is hot" : "Working") : "Waiting";
    return el("li", { class: state === "half" ? "now" : "" }, icon(state), el("span", {}, words),
      el("span", { class: "state" }, said));
  }));
  const fraction = job.fraction == null ? null : Math.round(job.fraction * 100);
  const stop = el("button", { class: "ring", type: "button" }, icon("stop"), "Stop");
  stop.addEventListener("click", () => act(stop, () => api("/api/stop", {}), "Stopping"));
  return el("section", { class: "stage" },
    sleeveArt("Now listening", "Listening", true),
    el("div", { class: "side" },
      el("h1", {}, job.page_title || job.source.split("/").pop()),
      el("p", { class: "soft" }, job.words + (fraction != null && job.stage !== "setlist" ? ` · ${fraction}%` : "")),
      steps,
      el("div", { class: "bar" }, el("i", { style: `width:${fraction || 0}%` })),
      el("p", {}, ""), stop));
}

function failedScreen(job) {
  const again = el("button", { class: "ring go", type: "button" }, "Try again");
  again.addEventListener("click", () => startWith(job.source, again));
  const over = el("button", { class: "ring", type: "button" }, "Start over");
  over.addEventListener("click", () => act(over, () => api("/api/clear", {}), "Ready for a new show").then(refresh));
  const stopped = job.stage === "stopped";
  return el("section", { class: "stage" },
    sleeveArt(stopped ? "Stopped" : "Couldn't finish", stopped ? "Stopped" : "Skipped"),
    el("div", { class: "side" },
      el("h1", {}, stopped ? "Stopped" : "That one didn't work"),
      stopped ? el("p", {}, "Nothing was written.") : el("p", { class: "problem" }, job.message),
      el("div", { class: "btn-row" }, again, over)));
}
