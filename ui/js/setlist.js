/* The setlist: every track and every cut, to check and fix before the sleeve. */
function counts(tracks) {
  const n = { song: 0, banter: 0, crowd: 0, other: 0 };
  tracks.forEach((t) => n[t.type]++);
  const words = [["song", "song", "songs"], ["banter", "speech", "speech"], ["crowd", "audience", "audience"], ["other", "other", "other"]]
    .filter(([k]) => n[k]).map(([k, one, many]) => `${n[k]} ${n[k] === 1 ? one : many}`);
  return words.join(", ");
}

async function edit(button, change, said) {
  const out = await act(button, () => api("/api/edit", change), said);
  if (out) { const y = window.scrollY; render(out); window.scrollTo(0, y); }
}

function cutRow(job, i) {
  const t = job.tracks[i];
  const move = (delta, words) => {
    const b = el("button", { class: "ring small", type: "button", title: `Move this cut ${words}` },
      delta < 0 ? `◀ ${Math.abs(delta)}s` : `${delta}s ▶`);
    b.addEventListener("click", () => {
      LA.focusCut = i;
      edit(b, { do: "move", index: i, seconds: t.start + delta },
        (out) => `Cut ${i} moved ${Math.abs(delta)} s ${delta < 0 ? "earlier" : "later"}, to ${clock(out.tracks[i].start, true)}`);
    });
    return b;
  };
  const hear = el("button", { class: "ring small hear-cut", type: "button", title: "Plays 4 s either side, in a box that shows it" },
    icon("play", "fill"), `Hear where ${short(job.tracks[i - 1])} ends and ${short(t)} starts`);
  hear.addEventListener("click", () => { LA.focusCut = i; redrawWave(); Listen.open({ kind: "cut", i }); });
  const look = el("button", { class: "ring small", type: "button", title: "Scroll up to the strip, zoomed in on this cut" }, icon("zoom"), "See in timeline");
  look.addEventListener("click", () => {
    flash(look);
    LA.focusCut = i;
    seeInTimeline(job, t.start - 4, t.start + 4, null, `Cut ${i}, 4 s either side`);
  });
  // Joining lives on the tracks ("Join onto ..."), which say which name stays: one way to join, not two.
  return el("div", { class: "cut" },
    el("span", {}),
    el("span", { class: "where" }, icon("cut"), el("span", { class: "mono" }, clock(t.start, true))),
    el("div", { class: "nudges" }, move(-1, "1 second earlier"), move(-0.1, "a tenth earlier"),
      move(0.1, "a tenth later"), move(1, "1 second later"), hear, look));
}

function trackRow(job, i) {
  const t = job.tracks[i];
  const select = el("select", { "aria-label": `Track ${t.number} is a` },
    Object.entries(TYPE_WORDS).map(([k, w]) => el("option", { value: k, selected: k === t.type }, w)));
  select.addEventListener("change", () => edit(select,
    { do: "type", id: t.id, type: select.value, label: select.value === "other" ? t.title : "" },
    `Track ${t.number} is now ${TYPE_WORDS[select.value].toLowerCase()}`));
  const title = el("input", { class: "title-in", value: t.title, "aria-label": `Track ${t.number} title` });
  const save = () => {
    if (title.value.trim() && title.value.trim() !== t.title) {
      edit(null, { do: "title", id: t.id, title: title.value }, `Track ${t.number} named ${title.value.trim()}`);
    }
  };
  title.addEventListener("change", save);
  title.addEventListener("keydown", (e) => { if (e.key === "Enter") title.blur(); });
  const titleFrom = { page: "Title from the video's page", typed: "Your title", setlist: "From your setlist", default: "" }[t.title_from] || "";
  const boxOff = job.cut_talk && t.keep === false && (t.talk_off || t.talk_split);   // left off by "Cut out the talking"
  const from = [titleFrom, boxOff ? "Left off: Cut out the talking is ticked" : ""].filter(Boolean).join(" · ");
  const play = playButton(`track:${t.id}`, "", { class: "icon-only", "aria-label": `Play track ${t.number}, start to end`,
    title: `Play track ${t.number}, start to end. Press again or Space to stop.` });
  play.addEventListener("click", () => ShowPlay.toggleFor(`track:${t.id}`, t.start, t.end, `Playing ${named(t)}. Space stops it.`));
  const keep = el("input", { type: "checkbox", checked: t.keep !== false });
  keep.addEventListener("change", () => edit(null, { do: "keep", id: t.id, keep: keep.checked },
    keep.checked ? `Track ${t.number} will be pressed` : `Track ${t.number} left off the album`));
  const row = el("div", { class: "track" + (t.keep === false ? " off" : "") },
    el("span", { class: "num" }, String(t.number).padStart(2, "0")),
    el("label", { class: "kind" }, icon(TYPE_ICONS[t.type]), select),
    el("div", {}, title, el("span", { class: "from" }, from ? from + " · " : "", seeLink(job, t.start, t.end, `track ${t.number}`))),
    el("span", { class: "times mono" }, `${clock(t.start)}–${clock(t.end)}`),
    play,
    el("label", { class: "keep" }, keep, "Keep"));
  if (t.check) row.append(el("p", { class: "look" }, icon("look"), el("span", {}, t.check)));
  if (t.talky) row.append(talkyLine(job, i));
  if (t.talk_until != null) row.append(talkLine(job, i, "start"));
  if (t.talk_at != null) row.append(talkLine(job, i, "end"));
  row.append(joinLine(job, i));
  return row;
}

/* Undo and redo: every fix on this screen can be taken back, with the buttons or Command-Z and Shift-Command-Z. */
let lastStep = 0;
async function stepBack(redo, button) {
  const job = LA.job;
  if (!job || LA.screen !== "setlist" || LA.view === "sleeve") return;
  if (Date.now() - lastStep < 300) return;        // the key and the Mac's Edit menu can both answer one press
  lastStep = Date.now();
  if (!(redo ? job.redo : job.undo)) { flash(button); stamp(redo ? "Nothing to redo." : "Nothing to undo.", true); return; }
  const out = await act(button, () => api("/api/undo", { redo: !!redo }), (o) => o.undo_note);
  if (!out) return;
  if (LA.draft && LA.draft.album && /setlist/.test(out.undo_note)) {     // the setlist's details go back too
    for (const k of ["artist", "album_artist", "album", "venue", "date"]) LA.draft.album[k] = out.album[k] || "";
  }
  const y = window.scrollY; render(out); window.scrollTo(0, y);
}

function undoPart(job) {
  const undo = el("button", { class: "ring small", type: "button", id: "undo", disabled: !job.undo,
    title: job.undo ? `Undo ${job.undo} (${byMachine("⌘Z", "Ctrl+Z")})` : "Nothing to undo yet" }, icon("undo"), "Undo");
  undo.addEventListener("click", () => stepBack(false, undo));
  const redo = el("button", { class: "ring small", type: "button", id: "redo", disabled: !job.redo,
    title: job.redo ? `Redo ${job.redo} (${byMachine("⇧⌘Z", "Ctrl+Y")})` : "Nothing to redo" }, icon("redo"), "Redo");
  redo.addEventListener("click", () => stepBack(true, redo));
  const said = job.undo_note || (job.undo ? `Undo takes back ${job.undo}.` : `Every fix here can be undone, with this button or ${byMachine("⌘Z", "Ctrl+Z")}.`);
  const reset = el("button", { class: "ring small", type: "button", id: "reset-cuts",
    title: "Put every cut back where it was first found. Undo takes it back." }, icon("cut"), "Reset all cuts");
  reset.addEventListener("click", () => edit(reset, { do: "reset" }, "Every cut is back where it was first found. Undo takes it back."));
  return el("div", { class: "btn-row undo-row" }, undo, redo, reset, el("span", { class: "soft", id: "undo-said" }, said));
}

document.addEventListener("keydown", (e) => {
  const key = (e.key || "").toLowerCase();
  const redoY = ON_PC && key === "y";             // Windows' own Redo key, beside Ctrl+Shift+Z
  if (!(e.metaKey || e.ctrlKey) || e.altKey || (key !== "z" && !redoY)) return;
  if (LA.screen !== "setlist" || LA.view === "sleeve") return;
  const t = e.target;
  if (t && (t.tagName === "TEXTAREA" || t.isContentEditable || (t.tagName === "INPUT" && !/checkbox|radio|range/.test(t.type)))) return;
  e.preventDefault();
  stepBack(e.shiftKey || redoY);
});

/* His setlist, pasted as text or a setlist.fm link, right where the songs are named: titles go onto the songs in
   order, parts with no music are skipped, nothing is re-cut. Artist, venue and date carry on to the sleeve. */
function setlistPart(job) {
  const open = !!LA.importOpen;     // closes once applied; what it did stays beside the button
  const toggle = el("button", { class: "ring small", type: "button", id: "import-setlist", "aria-expanded": String(open) },
    icon("plus"), "Import a setlist");
  toggle.addEventListener("click", () => { flash(toggle); LA.importOpen = !open; render(job);
    stamp(LA.importOpen ? "Paste the setlist" : "Closed"); });
  const box = el("div", { class: "import", hidden: !open });
  const text = el("textarea", { class: "field", id: "setlist-text", rows: 6, spellcheck: "false",
    "aria-label": "Setlist", placeholder: "One song per line, or a setlist.fm link" }, LA.importText || "");
  text.addEventListener("input", () => { LA.importText = text.value; });
  const apply = el("button", { class: "ring go small", type: "button", id: "apply-setlist" }, "Apply");
  apply.addEventListener("click", async () => {
    if (!text.value.trim()) { flash(apply); stamp("Paste the setlist or a setlist.fm link first.", true); return; }
    const out = await act(apply, () => api("/api/setlist", { text: text.value }), (o) => o.setlist_note);
    if (!out) return;
    const d = LA.draft;
    if (d.album) {   // the sleeve was already opened once: carry the setlist's details into what's there
      for (const k of ["artist", "album_artist", "album", "venue", "date"]) if (out.album[k]) d.album[k] = out.album[k];
      if (d.album.album_artist === d.album.artist) d.album.album_artist = "";
    }
    LA.importText = ""; LA.importOpen = false; const y = window.scrollY; render(out); window.scrollTo(0, y);
  });
  box.append(text, el("div", { class: "btn-row" }, apply,
    el("span", { class: "soft" }, "Titles go onto the songs in order. Speech, audience and silence are skipped. No cut moves.")));
  return el("div", { class: "setlist-import" },
    el("div", { class: "btn-row" }, toggle, job.setlist_note ? el("p", { class: "soft", id: "setlist-said" }, job.setlist_note) : null),
    box);
}

/* "Cut out the talking": talking under a minute rides on the end of the song before; ticked, it is lifted out
   into Speech tracks and every Speech track is left off the album. Unticked, it all goes back. */
function talkPart(job) {
  const lifted = job.tracks.filter((t) => t.talk_split).length;
  const box = el("input", { type: "checkbox", id: "cut-talk", checked: !!job.cut_talk });
  box.addEventListener("change", () => edit(box, { do: "talk", on: box.checked }, (out) => box.checked
    ? `Talking cut out: ${out.tracks.filter((t) => t.talk_split).length} bits lifted out of songs, every Speech track left off`
    : "Talking put back on the end of its songs"));
  const off = job.tracks.filter((t) => t.type === "banter" && t.keep === false).length;
  const says = job.cut_talk
    ? `${lifted} bit${lifted === 1 ? "" : "s"} of talking lifted out of songs. ${off} Speech track${off === 1 ? " is" : "s are"} ` +
      "left off the album, including any made Speech from now on. Untick to put it all back."
    : (job.talk_in_songs
      ? `Talking under a minute stays on the end of the song before: ${job.talk_in_songs} song${job.talk_in_songs === 1 ? " has" : "s have"} some. Tick to lift it out and leave every Speech track off.`
      : "Talking under a minute stays on the end of the song before. Tick to leave every Speech track off.");
  return el("div", { class: "talk-part" },
    el("label", { class: "check-row" }, box, el("b", {}, "Cut out the talking")),
    el("p", { class: "soft", id: "talk-said" }, says));
}

function setlistScreen(job) {
  const flagged = job.tracks.filter((t) => t.check).length;
  const next = el("button", { class: "ring go", type: "button" }, "Next: the sleeve");
  next.addEventListener("click", () => { flash(next); Player.stop(); LA.view = "sleeve"; render(job); stamp("On to the sleeve"); });
  const canvas = el("canvas", { class: "wave", "aria-label": "The show. Click to choose a spot; drag to move along when zoomed in." });
  const at = el("span", { class: "mono soft", id: "spot-said" },
    LA.playhead != null ? `Spot: ${clock(LA.playhead, true)}` : "Click the strip to choose a spot");
  const hear = playButton("here", "Listen here", { id: "listen-here", title: "Plays on from the spot until you stop it (space bar too)" });
  hear.addEventListener("click", () => ShowPlay.toggle());
  const add = el("button", { class: "ring small", type: "button", disabled: LA.playhead == null }, icon("plus"), "Add a cut here");
  add.addEventListener("click", () => edit(add, { do: "add", seconds: LA.playhead }, `Added a cut at ${clock(LA.playhead, true)}`));
  const zoom = waveZoom(canvas, job, (e) => {
    LA.playhead = waveTime(canvas, e, job);
    LA.highlight = null;
    redrawWave();
    at.textContent = `Spot: ${clock(LA.playhead, true)}`;
    add.disabled = false;
    if (ShowPlay.playing()) ShowPlay.start(LA.playhead);          // playing: carry on from the new spot
    else stamp(`Spot set at ${clock(LA.playhead, true)}`);
  });
  const legend = el("div", { class: "legend" }, ["song", "banter", "crowd", "other"].map((k) =>
    el("span", {}, el("i", { class: `swatch sw-${k}` }), TYPE_WORDS[k])),
    job.tracks.some((t) => t.talk_at != null || t.talk_until != null)
      ? el("span", {}, el("i", { class: "swatch sw-talk" }), "Talking on a song") : null,
    (job.joins || []).length ? el("span", {}, el("i", { class: "swatch sw-join" }), "Join") : null);
  const notes = [];
  if (job.titles_from_page) notes.push(`${job.titles_from_page} titles came from the video's page.`);
  if (job.listener === "simple") notes.push("Listened with the simple ear, so check the cuts closely.");
  const list = el("div", { class: "tracks" });
  job.tracks.forEach((_, i) => { if (i > 0) list.append(cutRow(job, i)); list.append(trackRow(job, i)); });
  const page = el("section", {},
    el("div", { class: "page-head" },
      el("div", {}, el("p", { class: "caps" }, "Setlist · " + (job.about || "")),
        el("h1", {}, job.album && job.album.album ? job.album.album : "Your show"),
        el("p", {}, `${job.tracks.length} tracks: ${counts(job.tracks)}. ` +
          (flagged ? `${flagged} marked to listen to.` : "Nothing marked to listen to.") + " " + notes.join(" "))),
      next),
    undoPart(job),
    setlistPart(job),
    talkPart(job),
    fadesPart(job),
    el("div", { class: "wave-wrap" }, canvas),
    zoom,
    el("div", { class: "wave-tools" }, hear, add, at, legend),
    list,
    el("div", { class: "foot" }, el("p", { class: "soft" }, "Every cut lands on a zero crossing between samples, so nothing clicks."), next.cloneNode(true)));
  page.querySelector(".foot .ring").addEventListener("click", () => next.click());
  requestAnimationFrame(redrawWave);
  return page;
}

window.addEventListener("resize", redrawWave);
