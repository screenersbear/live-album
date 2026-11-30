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
  const hear = el("button", { class: "ring small", type: "button" }, icon("play", "fill"), "Listen to the cut");
  hear.addEventListener("click", () => { LA.focusCut = i; Player.play(hear, t.start - 4, 8, `Playing 4 s either side of cut ${i}`); });
  const look = el("button", { class: "ring small", type: "button", title: "Zoom the strip in on this cut" }, icon("zoom"), "Zoom here");
  look.addEventListener("click", () => {
    flash(look);
    LA.focusCut = i;
    LA.playhead = t.start;
    setWaveView(job, t.start - 4, 8);
    document.querySelector(".wave")?.scrollIntoView({ block: "center", behavior: "smooth" });
    stamp(`Zoomed in on cut ${i}, 4 s either side`);
  });
  const join = el("button", { class: "ring small", type: "button", title: "Make these one track" }, icon("join"), "Join");
  join.addEventListener("click", () => edit(join, { do: "join", index: i }, `Joined tracks ${i} and ${i + 1}`));
  return el("div", { class: "cut" },
    el("span", {}),
    el("span", { class: "where" }, icon("cut"), el("span", { class: "mono" }, clock(t.start, true))),
    el("div", { class: "nudges" }, move(-1, "1 second earlier"), move(-0.1, "a tenth earlier"),
      move(0.1, "a tenth later"), move(1, "1 second later"), hear, look),
    el("span", {}),
    join);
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
  const from = { page: "Title from the video's page", typed: "Your title", setlist: "From your setlist", default: "" }[t.title_from] || "";
  const play = el("button", { class: "ring small icon-only", type: "button", "aria-label": `Play the start of track ${t.number}` },
    icon("play", "fill"));
  play.addEventListener("click", () => Player.play(play, t.start, Math.min(10, t.end - t.start), `Playing the start of track ${t.number}`));
  const keep = el("input", { type: "checkbox", checked: t.keep !== false });
  keep.addEventListener("change", () => edit(null, { do: "keep", id: t.id, keep: keep.checked },
    keep.checked ? `Track ${t.number} will be pressed` : `Track ${t.number} left off the album`));
  const row = el("div", { class: "track" + (t.keep === false ? " off" : "") },
    el("span", { class: "num" }, String(t.number).padStart(2, "0")),
    el("label", { class: "kind" }, icon(TYPE_ICONS[t.type]), select),
    el("div", {}, title, from ? el("span", { class: "from" }, from) : null),
    el("span", { class: "times mono" }, `${clock(t.start)}–${clock(t.end)}`),
    play,
    el("label", { class: "keep" }, keep, "Keep"));
  if (t.check) row.append(el("p", { class: "look" }, icon("look"), el("span", {}, t.check)));
  if (t.talk_until != null) row.append(talkLine(job, i, "start"));
  if (t.talk_at != null) row.append(talkLine(job, i, "end"));
  if (t.type !== "song") row.append(attachLine(job, i));
  return row;
}

function short(t) {
  const name = t.title || `track ${t.number}`;
  return name.length > 22 ? name.slice(0, 21) + "…" : name;
}

/* Talking that rides on a song: where it is, a listen, and one tap to move it to the neighbouring track
   or lift it out into its own Speech track. */
function talkLine(job, i, where) {
  const t = job.tracks[i];
  const [from, to] = where === "end" ? [t.talk_at, t.end] : [t.start, t.talk_until];
  const said = where === "end"
    ? `${clock(to - from)} of talking on the end, from ${clock(from)}`
    : `${clock(to - from)} of talking at the start, up to ${clock(to)}`;
  const hear = el("button", { class: "ring small", type: "button" }, icon("play", "fill"), "Listen");
  hear.addEventListener("click", () => Player.play(hear, from, Math.min(12, to - from), `Playing the talking on track ${t.number}`));
  const look = el("button", { class: "ring small icon-only", type: "button", "aria-label": "Show it on the strip", title: "Show it on the strip" }, icon("zoom"));
  look.addEventListener("click", () => {
    flash(look); LA.playhead = from; setWaveView(job, from - 3, to - from + 6);
    document.querySelector(".wave")?.scrollIntoView({ block: "center", behavior: "smooth" });
    stamp(`Showing the talking on track ${t.number}`);
  });
  const other = job.tracks[where === "end" ? i + 1 : i - 1];
  const buttons = [hear, look];
  if (other) {
    const move = el("button", { class: "ring small talk-move", type: "button" },
      where === "end" ? null : icon("back"), `Move onto ${short(other)}`, where === "end" ? icon("next") : null);
    move.addEventListener("click", () => edit(move, { do: "move_talk", id: t.id },
      `Talking moved from track ${t.number} onto ${where === "end" ? "the start" : "the end"} of ${short(other)}`));
    buttons.push(move);
  }
  const split = el("button", { class: "ring small", type: "button" }, icon("cut"), "Its own track");
  split.addEventListener("click", () => edit(split, { do: "split_talk", id: t.id, where },
    `The talking is its own Speech track now`));
  buttons.push(split);
  return el("div", { class: "talk-line" }, el("span", { class: "talk-said" }, icon("talk"), el("span", {}, said)),
    el("div", { class: "btn-row" }, buttons));
}

/* A track that isn't a song can go onto the track before it or the one after: that track keeps its name. */
function attachLine(job, i) {
  const t = job.tracks[i], before = job.tracks[i - 1], after = job.tracks[i + 1];
  const button = (other, onto) => {
    const b = el("button", { class: "ring small", type: "button" },
      onto === "before" ? icon("back") : null, `Join onto ${short(other)}`, onto === "after" ? icon("next") : null);
    b.addEventListener("click", () => edit(b, { do: "attach", id: t.id, onto },
      `Track ${t.number} joined onto ${onto === "before" ? "the end" : "the start"} of ${short(other)}`));
    return b;
  };
  return el("div", { class: "talk-line attach" },
    el("span", { class: "talk-said soft" }, "Belongs with a song?"),
    el("div", { class: "btn-row" }, before ? button(before, "before") : null, after ? button(after, "after") : null));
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
    title: job.undo ? `Undo ${job.undo} (⌘Z)` : "Nothing to undo yet" }, icon("undo"), "Undo");
  undo.addEventListener("click", () => stepBack(false, undo));
  const redo = el("button", { class: "ring small", type: "button", id: "redo", disabled: !job.redo,
    title: job.redo ? `Redo ${job.redo} (⇧⌘Z)` : "Nothing to redo" }, icon("redo"), "Redo");
  redo.addEventListener("click", () => stepBack(true, redo));
  const said = job.undo_note || (job.undo ? `Undo takes back ${job.undo}.` : "Every fix here can be undone, with this button or ⌘Z.");
  return el("div", { class: "btn-row undo-row" }, undo, redo, el("span", { class: "soft", id: "undo-said" }, said));
}

document.addEventListener("keydown", (e) => {
  if (!(e.metaKey || e.ctrlKey) || e.altKey || (e.key || "").toLowerCase() !== "z") return;
  if (LA.screen !== "setlist" || LA.view === "sleeve") return;
  const t = e.target;
  if (t && (t.tagName === "TEXTAREA" || t.isContentEditable || (t.tagName === "INPUT" && !/checkbox|radio|range/.test(t.type)))) return;
  e.preventDefault();
  stepBack(e.shiftKey);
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
  const says = job.cut_talk
    ? `${lifted} bit${lifted === 1 ? "" : "s"} of talking lifted out of songs. Every Speech track is left off the album. Untick to put it all back.`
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
  const at = el("span", { class: "mono soft" }, LA.playhead != null ? `Spot: ${clock(LA.playhead, true)}` : "Click the strip to choose a spot");
  const hear = el("button", { class: "ring small", type: "button", disabled: LA.playhead == null }, icon("play", "fill"), "Listen here");
  hear.addEventListener("click", () => Player.play(hear, LA.playhead, 10, `Playing from ${clock(LA.playhead)}`));
  const add = el("button", { class: "ring small", type: "button", disabled: LA.playhead == null }, icon("plus"), "Add a cut here");
  add.addEventListener("click", () => edit(add, { do: "add", seconds: LA.playhead }, `Added a cut at ${clock(LA.playhead, true)}`));
  const zoom = waveZoom(canvas, job, (e) => {
    LA.playhead = waveTime(canvas, e, job);
    redrawWave();
    at.textContent = `Spot: ${clock(LA.playhead, true)}`;
    hear.disabled = add.disabled = false;
    stamp(`Spot set at ${clock(LA.playhead, true)}`);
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
