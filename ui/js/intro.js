/* The first time the app opens: how it works in five steps, ending with where pressed albums go. */
const INTRO_STEPS = [
  ["Drop a show in", `A concert video or recording from this ${MACHINE}, or a link (YouTube and most video sites). ` +
    "A show split across several videos? Add each part and they're joined."],
  ["It listens", "Live Album pulls the sound out without converting it and finds every song. Talking between " +
    "songs and long crowd noise get their own tracks. Each cut lands after a song's last note."],
  ["You check the setlist", "Listen at any cut, zoom in on the strip, nudge a cut by a tenth of a second, " +
    "name the songs or import a setlist."],
  ["The sleeve", "Album, artist, date and genre, a cover from the video or your own picture (crop and zoom it), " +
    "the formats, and the level if you want it louder."],
  ["Press it", "FLAC and MP3 at the best setting for the source, with titles and cover inside, then every file " +
    "is checked against the source."],
];

function introScreen(s) {
  const steps = el("ol", { class: "intro-steps" }, INTRO_STEPS.map(([name, words], i) =>
    el("li", {}, el("span", { class: "intro-num mono" }, String(i + 1).padStart(2, "0")),
      el("div", {}, el("h3", {}, name), el("p", { class: "soft" }, words)))));
  const where = el("span", { class: "mono intro-where", id: "intro-where" }, folderName(s.output));
  const pick = el("button", { class: "ring", type: "button", id: "intro-pick", disabled: !s.can_pick }, icon("folder"), "Choose a folder");
  pick.addEventListener("click", async () => {
    const out = await act(pick, () => api("/api/choose", { kind: "folder" }));
    if (out && out.picked) {
      const saved = await act(null, () => api("/api/settings", { output: out.picked }), "Albums will go there");
      if (saved) { LA.settings = { ...LA.settings, ...saved }; where.textContent = folderName(saved.output); }
    } else if (out) stamp("Kept the same folder.");
  });
  const start = el("button", { class: "ring go", type: "button", id: "intro-start" }, "Start");
  start.addEventListener("click", async () => {
    const saved = await act(start, () => api("/api/settings", { seen_intro: true }), `Albums go to ${where.textContent}`);
    if (saved) { LA.settings = { ...LA.settings, ...saved }; render(LA.job); }
  });
  return el("section", { class: "intro" },
    el("div", { class: "page-head" },
      el("div", {}, el("p", { class: "caps" }, "Welcome"), el("h1", {}, "How Live Album works"),
        el("p", {}, "A concert in, an album out. Five steps, and you can fix anything along the way."))),
    steps,
    el("div", { class: "intro-last" },
      el("h3", {}, "Last thing: where should pressed albums go?"),
      el("p", { class: "soft" }, "Each album gets its own folder inside, by artist. You can change this any time in Settings."),
      el("div", { class: "intro-row" }, where, pick, start)));
}
