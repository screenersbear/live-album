/* The first two screens: drop a show (a link or a file), then listen while it works. */
function sleeveArt(caps, words, spin) {
  return el("div", { class: "sleeve-art" + (spin ? " spin" : "") },
    el("div", { class: "record", "aria-hidden": "true" }),
    el("div", { class: "sleeve" },
      el("p", { class: "caps" }, caps),
      el("h2", { class: "display" }, words)));
}

async function startWith(source, button) {
  const sources = (Array.isArray(source) ? source : [source]).map((x) => (x || "").trim()).filter(Boolean);
  if (!sources.length) { stamp("Paste a link or pick a file first.", true); return; }
  const said = sources.length > 1 ? `Got it. Joining ${sources.length} parts.` : "Got it. Starting.";
  const setlist = (LA.startSetlist || "").trim();
  const out = await act(button, () => api("/api/start", { sources, setlist }), said);
  if (out) { LA.draft = {}; LA.parts = []; LA.startSetlist = ""; render(out); }
}

/* Several links or files can be one show: a concert split across a few videos, joined in this order. */
LA.parts = LA.parts || [];
// The Windows app asks this before it restarts into an update, so parts, a link or a setlist typed here aren't lost.
window.liveAlbumHasDraft = () => Boolean(LA.parts.length || (LA.startSetlist || "").trim()
  || ((document.getElementById("link") || {}).value || "").trim());
const partName = (p) => /^(https?:\/\/|www\.)/i.test(p) ? p.replace(/^https?:\/\/(www\.)?/i, "") : p.split("/").pop();

/* The same video twice is one part: a YouTube video by its id (any link form, Mix or playlist links too),
   anything else by its link or path. */
function partKey(p) {
  p = (p || "").trim();
  const yt = p.match(/(?:youtube\.com\/(?:watch\?(?:[^#]*&)?v=|live\/|shorts\/|embed\/)|youtu\.be\/)([\w-]{6,})/i);
  if (yt) return "yt:" + yt[1];
  return p.replace(/^https?:\/\/(www\.)?/i, "").replace(/\/+$/, "").toLowerCase();
}
const partNumberOf = (p, list) => { const k = partKey(p); const i = list.findIndex((x) => partKey(x) === k); return i < 0 ? 0 : i + 1; };

function addParts(list, said) {
  const fresh = [], already = [];
  for (const x of list.map((x) => (x || "").trim()).filter(Boolean)) {
    const n = partNumberOf(x, [...LA.parts, ...fresh]);
    if (n) already.push(n); else fresh.push(x);
  }
  if (!fresh.length) {
    if (already.length) stamp(`That's already part ${already[0]}.`, true);
    return false;
  }
  LA.parts.push(...fresh);
  render(LA.job);
  const skipped = already.length ? ` ${already.length === 1 ? "One was" : already.length + " were"} already in the list.` : "";
  stamp((said || (fresh.length > 1 ? `${fresh.length} parts added` : `Part ${LA.parts.length} added`)) + skipped);
  return true;
}

function partsList() {
  const rows = LA.parts.map((p, i) => {
    const up = el("button", { class: "ring small" + (i === 0 ? " slot" : ""), type: "button",
      "aria-label": `Move part ${i + 1} up` }, "Up");
    up.addEventListener("click", () => {
      flash(up); [LA.parts[i - 1], LA.parts[i]] = [LA.parts[i], LA.parts[i - 1]];
      render(LA.job); stamp(`Moved to part ${i}`);
    });
    const remove = el("button", { class: "ring small", type: "button", "aria-label": `Remove part ${i + 1}` }, "Remove");
    remove.addEventListener("click", () => { flash(remove); LA.parts.splice(i, 1); render(LA.job); stamp(`Part ${i + 1} removed`); });
    return el("li", {}, el("span", { class: "mono soft" }, String(i + 1).padStart(2, "0")),
      el("span", { class: "part-name", title: p }, partName(p)), up, remove);
  });
  return el("div", { class: "parts" },
    el("p", { class: "caps" }, "Parts of one show, joined in this order"),
    el("ol", { class: "part-rows" }, rows));
}

function dropScreen() {
  const many = LA.parts.length > 0;
  const input = el("input", { class: "field", id: "link", type: "url", autocomplete: "off", spellcheck: "false",
    placeholder: many ? "The next part's link" : "A link to a concert video, stream or playlist", "aria-label": "Link" });
  const count = () => LA.parts.length + (input.value.trim() && !partNumberOf(input.value, LA.parts) ? 1 : 0);
  const pullWords = () => count() > 1 ? `Pull ${count()} parts` : "Pull it";
  const pull = el("button", { class: "ring go", type: "button", id: "pull" }, pullWords());
  input.addEventListener("input", () => { pull.textContent = pullWords(); });
  pull.addEventListener("click", () => {
    if (!count()) { stamp("Paste a link or pick a file first.", true); return; }
    const n = input.value.trim() && LA.parts.length ? partNumberOf(input.value, LA.parts) : 0;
    if (n) { flash(pull); stamp(`That's already part ${n}. Clear the box or paste another part.`, true); return; }
    startWith([...LA.parts, input.value], pull);
  });
  input.addEventListener("keydown", (e) => { if (e.key === "Enter") pull.click(); });
  // Before pulling: a show split across videos is added one part at a time, right beside Pull it.
  const add = el("button", { class: "ring", type: "button", id: "add-part" }, icon("plus"), "Another part");
  add.addEventListener("click", () => {
    flash(add);
    if (!input.value.trim()) {
      stamp(many ? "Paste the next part's link, or pick or drop files." : "Paste the first part's link, then add the next.", true);
      return;
    }
    if (addParts([input.value], `Part ${LA.parts.length + 1} added. Paste the next one.`)) return;
    input.select();
  });
  const pick = el("button", { class: "ring", type: "button" }, icon("folder"), many ? "Pick files" : "Pick a file");
  pick.addEventListener("click", async () => {
    const out = await act(pick, () => api("/api/choose", { kind: "video" }));
    const picked = out && out.picked ? [].concat(out.picked) : [];
    if (!picked.length) { if (out) stamp("No file picked."); return; }
    if (!many && picked.length === 1) startWith(picked[0], pick);
    else addParts(picked, `${picked.length} file${picked.length > 1 ? "s" : ""} added as parts. Check the order, then pull.`);
  });
  const shows = el("button", { class: "ring", type: "button", id: "drop-shows" }, "Open a show from before");
  shows.addEventListener("click", () => { flash(shows); openPanel("shows"); });
  const help = many
    ? "Each part is pulled in turn and joined end to end. If one part repeats the end of the one before, " +
      "the repeat is found and left out, and any song that runs across a join is marked for a listen."
    : "A concert video, a stream, a playlist or a recording. You get one track per song, the talking in between " +
      "on its own tracks, then titles, tags and a cover before it's pressed.";
  const stage = el("section", { class: "stage", id: "drop-zone" },
    sleeveArt("Live Album · side A", many ? "In parts" : "Drop a show"),
    el("div", { class: "side" },
      el("h1", {}, many ? "Add the parts in order" : "Paste a link or drop a file"),
      el("p", {}, help),
      many ? partsList() : null,
      el("div", { class: "link-row" }, input, add, pull),
      el("p", { class: "hint soft" }, many ? "Add as many parts as the show has, then pull them together."
        : "A show split across videos? Add each part."),
      el("div", { class: "or-row" }, el("span", { class: "soft" }, "or"), pick, el("span", { class: "soft" }, "or"), shows),
      talkChoices()));
  setTimeout(() => input.focus(), 50);
  return stage;
}

/* A playlist link: one album from all of it (the suggestion), one album per video, or just the one video. */
function chooseScreen(job) {
  const pl = job.playlist;
  LA.choice = LA.choice || "one";
  LA.keep = LA.keep && LA.keep.length === pl.entries.length ? LA.keep : pl.entries.map(() => true);
  const options = [
    ["one", "One album from the whole playlist", "The videos are joined in order into one show. Best when they're parts of one concert.", true],
    ["each", "One album per video", "Each video becomes its own album, one after another. Best when they're separate shows."],
  ];
  if (pl.single) options.push(["single", "Just this video", "Only the video the link opens on."]);
  const rows = options.map(([id, name, says, suggested]) => {
    const radio = el("input", { type: "radio", name: "how", value: id, id: `how-${id}` });
    radio.checked = LA.choice === id;
    radio.addEventListener("change", () => { LA.choice = id; stamp(`${name}`); render(job); });
    return el("label", { class: "choice" + (LA.choice === id ? " on" : ""), for: `how-${id}` }, radio,
      el("span", {}, el("b", {}, name), el("span", { class: "soft" }, says)),
      suggested ? el("span", { class: "suggested" }, icon("check"), "Suggested") : el("span", { class: "suggested slot" }, "Suggested"));
  });
  const picked = LA.keep.filter(Boolean).length;
  const list = el("ol", { class: "video-rows" }, pl.entries.map((e, i) => {
    const box = el("input", { type: "checkbox", id: `v${i}`, "aria-label": `Use ${e.title}` });
    box.checked = LA.keep[i];
    box.disabled = LA.choice === "single";
    box.addEventListener("change", () => {
      LA.keep[i] = box.checked; render(job);
      stamp(box.checked ? `Video ${i + 1} back in` : `Video ${i + 1} left out`);
    });
    return el("li", {}, box, el("label", { for: `v${i}` }, e.title),
      el("span", { class: "mono soft" }, e.duration ? clock(e.duration) : ""));
  }));
  const go = el("button", { class: "ring go", type: "button" },
    LA.choice === "single" ? "Pull this video" : LA.choice === "each" ? `Make ${picked} albums` : `Join ${picked} videos`);
  go.addEventListener("click", async () => {
    if (LA.choice !== "single" && !picked) { stamp("Tick at least one video.", true); return; }
    const keep = LA.keep.map((on, i) => on ? i : -1).filter((i) => i >= 0);
    const out = await act(go, () => api("/api/playlist", { how: LA.choice, keep }), "Got it. Starting.");
    if (out) { LA.choice = null; LA.keep = null; render(out); }
  });
  const stop = el("button", { class: "ring", type: "button" }, icon("stop"), "Cancel");
  stop.addEventListener("click", () => act(stop, () => api("/api/stop", {}), "Cancelled").then(refresh));
  const hidden = pl.hidden ? ` ${pl.hidden} private or deleted video${pl.hidden > 1 ? "s" : ""} can't be pulled and ${pl.hidden > 1 ? "are" : "is"} left out.` : "";
  return el("section", { class: "choose" },
    el("div", { class: "page-head" },
      el("div", {}, el("p", { class: "caps" }, "A playlist"), el("h1", {}, pl.title || "Playlist"),
        el("p", {}, `${pl.entries.length} videos${pl.uploader ? " from " + pl.uploader : ""}.${hidden}`)),
      el("div", { class: "btn-row" }, stop, go)),
    el("div", { class: "choices" }, rows),
    el("p", { class: "caps" }, `Videos to use · ${picked} of ${pl.entries.length}`),
    list);
}

/* Drops: the Mac or Windows window hands over the file's path. A dragged link works anywhere. */
window.liveAlbumDrop = (dropped) => {
  const list = [].concat(dropped).filter(Boolean);
  if (!(LA.screen === "drop" || LA.screen === "done" || LA.screen === "failed")) {
    stamp("Finish or start over before dropping another show.", true); return;
  }
  if (LA.screen !== "drop" || (list.length === 1 && !LA.parts.length)) { startWith(list); return; }
  addParts(list, `${list.length} part${list.length > 1 ? "s" : ""} added. Check the order, then join.`);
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
  const links = (link || "").split("\n").map((x) => x.trim()).filter((x) => /^https?:\/\//i.test(x));
  if (links.length) { window.liveAlbumDrop(links); return; }
  // On Windows the window itself hands over a dropped file's path (winapp.py), right after this.
  if (e.dataTransfer.files.length && !ON_PC) stamp("Drop the file on the Live Album window, or use Pick a file.", true);
});

const STEPS = [
  ["read", "Read the link"],
  ["fetch", "Pull the sound from the link"],
  ["join", "Join the parts end to end"],
  ["copy", "Copy every sample, untouched"],
  ["listen", "Listen for songs, talk and crowd"],
  ["cuts", "Place each cut"],
  ["words", "Write down what's said between songs"],
  ["covers", "Take cover shots"],
];

function workingScreen(job) {
  const order = STEPS.map((s) => s[0]);
  const isLink = (x) => /^(https?:\/\/|www\.)/i.test(x);
  const sources = job.sources || [job.source];
  const parts = sources.length;
  const show = { read: parts === 1 && isLink(job.source), fetch: sources.some(isLink), join: parts > 1, copy: parts === 1 };
  const now = job.stage === "cool" ? "listen" : job.stage;
  const at = order.indexOf(now);
  const wording = { fetch: parts > 1 ? `Pull the sound from ${parts} links` : "Pull the sound from the link" };
  const steps = el("ol", { class: "steps" }, STEPS.filter(([id]) => show[id] !== false).map(([id, words]) => {
    words = wording[id] || words;
    const i = order.indexOf(id);
    const state = at < 0 ? "dot" : i < at ? "check" : i === at ? "half" : "dot";
    const said = state === "check" ? "Done" : state === "half" ? (job.stage === "cool" ? `Paused, ${MACHINE} is hot` : "Working") : "Waiting";
    return el("li", { class: state === "half" ? "now" : "" }, icon(state), el("span", {}, words),
      el("span", { class: "state" }, said));
  }));
  const fraction = job.fraction == null ? null : Math.round(job.fraction * 100);
  const stop = el("button", { class: "ring", type: "button" }, icon("stop"), "Stop");
  stop.addEventListener("click", () => act(stop, () => api("/api/stop", {}), "Stopping"));
  return el("section", { class: "stage" },
    sleeveArt("Now listening", "Listening", true),
    el("div", { class: "side" },
      el("h1", {}, job.page_title || (parts > 1 ? `One show from ${parts} parts` : job.source.split("/").pop())),
      el("p", { class: "soft" }, job.words + (fraction != null && job.stage !== "setlist" ? ` · ${fraction}%` : "")),
      steps,
      el("div", { class: "bar" }, el("i", { style: `width:${fraction || 0}%` })),
      el("p", { class: "hint soft", id: "job-note" }, job.note || ""), stop));
}

function stoppedScreen() {
  const ok = el("button", { class: "ring go", type: "button", id: "stopped-ok" }, "OK");
  ok.addEventListener("click", async () => {
    const out = await act(ok, () => api("/api/clear", {}), "Ready for a new show");
    if (out) { LA.draft = {}; LA.view = null; LA.parts = []; render(out); }
  });
  const note = el("div", { class: "note-scrim" },
    el("div", { class: "stop-note", role: "alertdialog", "aria-modal": "true", "aria-labelledby": "stopped-title" },
      el("p", { class: "caps" }, "Live Album"),
      el("h2", { id: "stopped-title" }, "Stopped"),
      el("p", {}, "Nothing was kept."),
      ok));
  note.addEventListener("keydown", (e) => { if (e.key === "Escape") ok.click(); });
  setTimeout(() => ok.focus(), 60);
  const behind = dropScreen();
  behind.setAttribute("aria-hidden", "true");
  behind.inert = true;
  return el("div", {}, behind, note);
}

function failedScreen(job) {
  const again = el("button", { class: "ring go", type: "button" }, "Try again");
  again.addEventListener("click", () => startWith(job.sources || [job.source], again));
  const over = el("button", { class: "ring", type: "button" }, "Start over");
  over.addEventListener("click", () => act(over, () => api("/api/clear", {}), "Ready for a new show").then(refresh));
  // The full detail stays out of sight unless he asks for it, to read or to copy when asking for help.
  const box = el("div", { class: "details", hidden: true });
  const details = el("button", { class: "ring", type: "button", id: "show-details", "aria-expanded": "false" }, "Details");
  details.addEventListener("click", async () => {
    const opening = box.hidden;
    if (opening && !box.firstChild) {
      const out = await act(details, () => api("/api/problem"));
      if (!out) return;
      const copy = el("button", { class: "ring small", type: "button" }, "Copy the details");
      copy.addEventListener("click", () => act(copy, () => navigator.clipboard.writeText(out.text), "Details copied"));
      box.append(el("pre", { class: "mono" }, out.text || "No details were kept."), copy);
    } else flash(details);
    box.hidden = !opening;
    details.setAttribute("aria-expanded", String(opening));
    details.textContent = opening ? "Hide details" : "Details";
    stamp(opening ? "Details shown" : "Details hidden");
  });
  return el("section", { class: "stage" },
    sleeveArt("Couldn't finish", "Skipped"),
    el("div", { class: "side" },
      el("h1", {}, "That one didn't work"),
      el("p", { class: "problem" }, job.message),
      el("div", { class: "btn-row" }, again, over, details),
      box));
}
