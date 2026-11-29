/* The sleeve: cover, album details and the formats to press, each with the best setting already picked. */
function sleeveDraft(job) {
  const d = LA.draft;
  if (!d.album) {
    d.album = { ...job.album };
    // Album artist only needs filling in when it differs (a various-artists night, a band backing someone).
    if (d.album.album_artist === d.album.artist) d.album.album_artist = "";
  }
  if (!d.formats) {
    const s = job.suggested;
    d.formats = { flac: { on: s.flac.on, bits: s.flac.bits }, mp3: { on: s.mp3.on, mode: s.mp3.mode, custom: "" },
      original: { on: false } };
  }
  if (d.cover === undefined) d.cover = job.cover;
  return d;
}

/* Framing the cover: zoom, drag, and zoom out past the picture for white around it. What shows in the square is
   what the engine renders, using the same numbers (see cover.layout). */
const CROP_LEAST = 0.25, CROP_MOST = 8;

function cropEditor(job, d, chosen) {
  const c = LA.crop;
  const frame = el("div", { class: "crop-frame", "aria-label": "Drag to move the picture. Pinch or scroll to zoom." });
  const img = el("img", { src: media("/media/cover", { id: chosen.id, size: "full" }), alt: "", draggable: "false" });
  frame.append(img);
  const place = () => {
    if (!img.naturalWidth) return;
    const short = Math.min(img.naturalWidth, img.naturalHeight);
    const w = img.naturalWidth * c.zoom / short, h = img.naturalHeight * c.zoom / short;
    Object.assign(img.style, { width: `${w * 100}%`, height: `${h * 100}%`,
      left: `${(0.5 + c.x - w / 2) * 100}%`, top: `${(0.5 + c.y - h / 2) * 100}%` });
    slider.value = Math.round(Math.log(c.zoom) * 1000);
    level.textContent = `${Math.round(c.zoom * 100)}%`;
  };
  img.addEventListener("load", place);
  const setZoom = (z) => { c.zoom = Math.max(CROP_LEAST, Math.min(CROP_MOST, z)); place(); };
  const slider = el("input", { type: "range", class: "crop-zoom", min: Math.round(Math.log(CROP_LEAST) * 1000),
    max: Math.round(Math.log(CROP_MOST) * 1000), step: 1, "aria-label": "Zoom" });
  slider.addEventListener("input", () => setZoom(Math.exp(slider.value / 1000)));
  slider.addEventListener("change", () => stamp(`Zoom ${Math.round(c.zoom * 100)}%`));
  const level = el("span", { class: "mono soft crop-level" });
  const out = el("button", { class: "ring small icon-only", type: "button", "aria-label": "Zoom out" }, icon("minus"));
  out.addEventListener("click", () => { flash(out); setZoom(c.zoom / 1.25); stamp(`Zoom ${Math.round(c.zoom * 100)}%`); });
  const into = el("button", { class: "ring small icon-only", type: "button", "aria-label": "Zoom in" }, icon("plus"));
  into.addEventListener("click", () => { flash(into); setZoom(c.zoom * 1.25); stamp(`Zoom ${Math.round(c.zoom * 100)}%`); });

  let drag = null;
  frame.addEventListener("pointerdown", (e) => {
    drag = { x: e.clientX, y: e.clientY, cx: c.x, cy: c.y };
    frame.setPointerCapture(e.pointerId); frame.classList.add("dragging");
  });
  frame.addEventListener("pointermove", (e) => {
    if (!drag) return;
    c.x = drag.cx + (e.clientX - drag.x) / frame.clientWidth;
    c.y = drag.cy + (e.clientY - drag.y) / frame.clientHeight;
    place();
  });
  const drop = () => { if (drag) { drag = null; frame.classList.remove("dragging"); stamp("Picture moved"); } };
  frame.addEventListener("pointerup", drop);
  frame.addEventListener("pointercancel", drop);
  frame.addEventListener("wheel", (e) => { e.preventDefault(); setZoom(c.zoom * Math.exp(-e.deltaY * 0.002)); },
    { passive: false });

  const reset = el("button", { class: "ring small", type: "button" }, "Reset");
  reset.addEventListener("click", () => { flash(reset); Object.assign(c, { zoom: 1, x: 0, y: 0 }); place(); stamp("Back to the centre square"); });
  const fit = el("button", { class: "ring small", type: "button", title: "The whole picture, white around it" }, "Whole picture");
  fit.addEventListener("click", () => {
    flash(fit);
    const n = img.naturalWidth && Math.min(img.naturalWidth, img.naturalHeight) / Math.max(img.naturalWidth, img.naturalHeight);
    Object.assign(c, { zoom: Math.max(CROP_LEAST, n || 1), x: 0, y: 0 }); place();
    stamp("The whole picture fits, white around it");
  });
  const cancel = el("button", { class: "ring small", type: "button" }, "Cancel");
  cancel.addEventListener("click", () => { flash(cancel); LA.crop = null; render(job); stamp("Crop left as it was"); });
  const use = el("button", { class: "ring go small", type: "button" }, icon("check"), "Use this crop");
  use.addEventListener("click", async () => {
    const made = await act(use, () => api("/api/cover/crop", { id: chosen.id, zoom: c.zoom, x: c.x, y: c.y }),
      "Your crop is the cover");
    if (made) { d.cover = made.picked; LA.crop = null; render(made); }
  });
  requestAnimationFrame(place);
  return el("div", { class: "cropper" }, frame,
    el("div", { class: "crop-tools" }, out, slider, into, level),
    el("div", { class: "crop-actions" }, fit, reset, el("span", {}), cancel, use));
}

function coverPart(job, d) {
  const chosen = job.covers.find((c) => c.id === d.cover);
  if (LA.crop && chosen && LA.crop.id === chosen.id) return el("div", {}, cropEditor(job, d, chosen),
    el("p", { class: "cover-from soft" }, "Drag to move. Pinch, scroll or use the slider to zoom. Past the edges is white."));
  LA.crop = null;
  const big = el("div", { class: "cover-big" }, chosen
    ? el("img", { src: media("/media/cover", { id: chosen.id }), alt: "Chosen cover" })
    : el("p", { class: "caps" }, "No cover"));
  const adjust = el("button", { class: "ring small", type: "button", disabled: !chosen, id: "adjust-crop" },
    icon("zoom"), "Crop and zoom");
  adjust.addEventListener("click", () => {
    flash(adjust);
    LA.crop = { id: chosen.id, ...(chosen.crop || { zoom: 1, x: 0, y: 0 }) };
    render(job); stamp("Drag the picture, zoom with the slider");
  });
  const thumbs = el("div", { class: "covers" }, job.covers.map((c) => {
    const b = el("button", { class: "cover" + (c.id === d.cover ? " on" : ""), type: "button", "aria-label": c.from },
      el("img", { src: media("/media/cover", { id: c.id, size: "small" }), alt: "" }));
    b.addEventListener("click", () => { d.cover = c.id; render(job); stamp(`Cover picked: ${c.from.toLowerCase()}`); });
    return b;
  }));
  const none = el("button", { class: "ring small", type: "button" }, "No cover");
  none.addEventListener("click", () => { d.cover = null; render(job); stamp("No cover on this album"); });
  const own = el("button", { class: "ring small", type: "button" }, icon("plus"), "Use your own picture");
  own.addEventListener("click", async () => {
    const out = await act(own, () => api("/api/cover", {}));
    if (out && out.picked) { d.cover = out.picked; render(out); stamp("Your picture is the cover"); }
    else if (out) stamp("No picture picked.");
  });
  return el("div", {}, big, thumbs,
    el("p", { class: "cover-from soft" }, chosen ? chosen.from : "The album will have no cover art."),
    el("div", { class: "cover-actions" }, adjust, own, none));
}

function textField(d, key, label, wide, hint) {
  const input = el("input", { class: "field", value: d.album[key] || "", "aria-label": label, placeholder: hint || false });
  input.addEventListener("change", () => { d.album[key] = input.value.trim(); stamp(`${label} set`); });
  return el("label", { class: wide ? "wide" : "" }, label, input);
}

function genreField(job, d) {
  const known = job.genres.includes(d.album.genre);
  const select = el("select", { "aria-label": "Genre" }, el("option", { value: "" }, "None"),
    job.genres.map((g) => el("option", { value: g, selected: g === d.album.genre || (g === "Other" && !!d.album.genre && !known) }, g)));
  const other = el("input", { class: "field", placeholder: "Type the genre", value: known ? "" : d.album.genre || "",
    hidden: !(select.value === "Other") });
  select.addEventListener("change", () => {
    other.hidden = select.value !== "Other";
    d.album.genre = select.value === "Other" ? other.value.trim() : select.value;
    if (select.value === "Other") other.focus();
    stamp(select.value ? `Genre: ${select.value}` : "No genre");
  });
  other.addEventListener("change", () => { d.album.genre = other.value.trim() || "Other"; stamp(`Genre: ${d.album.genre}`); });
  return el("label", {}, "Genre", select, other);
}

function suggestedMark(on) {
  return on ? el("span", { class: "suggested" }, icon("check"), "Suggested") : el("span", { class: "suggested slot" }, "Suggested");
}

function formatBox(name, f, on, why, picker, mark, available = true) {
  const box = el("article", { class: "format" + (on && available ? "" : " off") });
  const sw = el("input", { type: "checkbox", checked: on && available, disabled: !available });
  sw.addEventListener("change", () => { f.on = sw.checked; box.classList.toggle("off", !sw.checked);
    stamp(`${name} ${sw.checked ? "on" : "off"}`); });
  box.append(el("h3", {}, name, el("label", { class: "switch" }, sw, sw.checked ? "On" : "Off")),
    el("p", { class: "soft" }, why), picker, mark);
  sw.addEventListener("change", () => { sw.parentNode.lastChild.textContent = sw.checked ? "On" : "Off"; });
  return box;
}

/* Level: off unless he asks. Two modest, proven ways up; both work on the album as a whole. */
const LEVELS = [
  ["off", "As recorded", "No change. The album sounds exactly like the source."],
  ["raise", "Raise the level", "One volume change for the whole album, up toward streaming level (-14 LUFS). " +
    "It stops before any peak gets within 1 dB of clipping. Nothing else changes."],
  ["limit", "Louder, gentle limiter", "Up to -14 LUFS. A light limiter trims only the few loudest peaks, " +
    "never more than 3 dB. For quiet phone or soundboard recordings."],
];

function levelPart(job, d) {
  if (!d.level) d.level = "off";
  const options = LEVELS.map(([id, name, why]) => {
    const radio = el("input", { type: "radio", name: "level", value: id, checked: d.level === id });
    radio.addEventListener("change", () => {
      d.level = id;
      document.querySelectorAll(".level-pick .level").forEach((b) => b.classList.toggle("on", b.dataset.id === id));
      stamp(id === "off" ? "Level: as recorded" : `Level: ${name.toLowerCase()}`);
    });
    return el("label", { class: "level" + (d.level === id ? " on" : ""), "data-id": id },
      el("span", { class: "level-name" }, radio, name), el("span", { class: "soft" }, why));
  });
  return el("section", { class: "level-part" },
    el("h3", {}, "Level"),
    el("div", { class: "level-pick", role: "radiogroup", "aria-label": "Level" }, options),
    el("p", { class: "soft level-foot" }, "Every track gets the same change, so quiet songs stay quieter than loud ones. " +
      "The Original files are never changed. The quality check says what was done."));
}

function formatsPart(job, d) {
  const s = job.suggested, f = d.formats;
  const depth = el("select", { "aria-label": "FLAC bit depth" },
    [16, 24].map((b) => el("option", { value: b, selected: b === Number(f.flac.bits) }, `${b}-bit`)));
  const flacMark = suggestedMark(Number(f.flac.bits) === s.flac.bits);
  depth.addEventListener("change", () => { f.flac.bits = Number(depth.value); render(job); stamp(`FLAC set to ${depth.value}-bit`); });
  const flac = formatBox("FLAC", f.flac, f.flac.on, s.flac.why,
    el("div", { class: "pick-row" }, depth, el("span", { class: "soft" }, `${s.flac.rate / 1000} kHz`)), flacMark);

  const mode = el("select", { "aria-label": "MP3 setting" },
    job.mp3_choices.map((c) => el("option", { value: c.id, selected: c.id === f.mp3.mode }, c.name)));
  const custom = el("input", { class: "field", placeholder: "V3 or 224", value: f.mp3.custom || "",
    hidden: f.mp3.mode !== "other", "aria-label": "Your own MP3 setting" });
  const says = job.mp3_choices.find((c) => c.id === f.mp3.mode);
  mode.addEventListener("change", () => { f.mp3.mode = mode.value; render(job);
    stamp(`MP3 set to ${job.mp3_choices.find((c) => c.id === mode.value).name}`); });
  custom.addEventListener("change", () => { f.mp3.custom = custom.value.trim(); stamp(`MP3 set to ${f.mp3.custom}`); });
  const mp3 = formatBox("MP3", f.mp3, f.mp3.on, (f.mp3.mode === s.mp3.mode ? s.mp3.why : says.says),
    el("div", { class: "pick-row" }, mode, f.mp3.mode === "other" ? custom : el("span", { class: "soft" }, `${s.mp3.rate / 1000} kHz`)),
    suggestedMark(f.mp3.mode === s.mp3.mode));

  const orig = s.original.available
    ? formatBox(`Original (${s.original.ext})`, f.original, f.original.on, s.original.why,
      el("div", { class: "pick-row" }, el("span", { class: "soft" }, "As it came"), el("span", {})),
      el("span", { class: "suggested slot" }, "Suggested"))
    : formatBox("Original", f.original, false, "The source is lossless, so the FLAC already is the original, sample for sample.",
      el("div", { class: "pick-row" }, el("span", {}), el("span", {})), el("span", { class: "suggested slot" }, "Suggested"), false);
  return el("div", { class: "formats" }, flac, mp3, orig);
}

/* His setlist, pasted as text or a setlist.fm link: titles go onto the songs in order, nothing is re-cut. */
function setlistPart(job, d) {
  const open = LA.importOpen || !!job.setlist_note;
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
    for (const k of ["artist", "album_artist", "album", "venue", "date"]) if (out.album[k]) d.album[k] = out.album[k];
    if (d.album.album_artist === d.album.artist) d.album.album_artist = "";
    LA.importText = ""; render(out);
  });
  box.append(text, el("div", { class: "btn-row" }, apply,
    el("span", { class: "soft" }, "Titles go onto the songs in order. Talk and crowd keep their names. No cut moves.")));
  return el("div", { class: "setlist-import" },
    el("div", { class: "btn-row" }, toggle, job.setlist_note ? el("p", { class: "soft", id: "setlist-said" }, job.setlist_note) : null),
    box);
}

function sleeveScreen(job) {
  const d = sleeveDraft(job);
  const back = el("button", { class: "ring", type: "button" }, icon("back"), "Back to the setlist");
  back.addEventListener("click", () => { flash(back); LA.view = "setlist"; render(job); stamp("Back to the setlist"); });
  const press = el("button", { class: "ring go", type: "button" }, "Press it");
  press.addEventListener("click", async () => {
    const out = await act(press, () => api("/api/make", { album: d.album, formats: d.formats, cover: d.cover,
      level: d.level || "off" }), "Pressing");
    if (out) render(out);
  });
  const kept = job.tracks.filter((t) => t.keep !== false).length;
  return el("section", {},
    el("div", { class: "page-head" },
      el("div", {}, el("p", { class: "caps" }, "The sleeve"), el("h1", {}, d.album.album || "Your album"),
        el("p", {}, `${kept} tracks. Source: ${job.about}.`)),
      el("div", { class: "btn-row" }, back, press)),
    el("div", { class: "sleeve-grid" }, coverPart(job, d),
      el("div", {},
        el("div", { class: "sleeve-form" }, textField(d, "album", "Album", true),
          textField(d, "album_artist", "Album artist", false, "Same as the artist"), textField(d, "artist", "Artist"),
          textField(d, "date", "Date"), genreField(job, d), textField(d, "venue", "Venue", true)),
        setlistPart(job, d),
        formatsPart(job, d),
        levelPart(job, d))));
}
