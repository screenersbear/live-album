/* Before it listens: how the talking between songs is cut. Kept for the next show, changeable on the setlist and
   in Settings. His ask, Nov 30: "some options ... right when you click to press it before it does all it's analyzing". */
function talkChoices() {
  const s = LA.settings;
  if (!s) return null;
  const save = async (node, change, said) => {
    const out = await act(node, () => api("/api/settings", change), said);
    if (out) LA.settings = { ...LA.settings, ...out };
  };
  const box = el("input", { type: "checkbox", id: "start-cut-talk", checked: !!s.cut_talk });
  box.addEventListener("change", () => save(null, { cut_talk: box.checked },
    box.checked ? "Talking will be cut out, every Speech track left off" : "Talking will stay in"));
  const secs = el("input", { class: "field mono", type: "number", id: "start-talk-min", min: 5, max: 600, value: s.talk_min,
    "aria-label": "Seconds of talking before it gets its own track" });
  secs.addEventListener("change", () => save(null, { talk_min: secs.value }, `Talk under ${secs.value} s stays on the song before`));
  const level = el("select", { id: "start-level", "aria-label": "Level" },
    [["off", "As recorded"], ["raise", "Raise the level"], ["limit", "Louder, gentle limiter"]].map(([id, words]) =>
      el("option", { value: id, selected: (s.level || "off") === id }, words)));
  level.addEventListener("change", () => save(null, { level: level.value },
    `Level: ${level.options[level.selectedIndex].text.toLowerCase()}`));
  return el("div", { class: "talk-choices" },
    el("p", { class: "caps" }, "Before it listens"),
    setlistFirst(),
    el("label", { class: "choose-row" }, secs,
      el("span", {}, el("b", {}, "seconds of talking or more gets its own track"),
        el("span", { class: "soft" }, "Shorter talk stays on the end of the song before."))),
    el("label", { class: "choose-row" }, el("span", { class: "box-cell" }, box),
      el("span", {}, el("b", {}, "Cut out the talking"),
        el("span", { class: "soft" }, "Lift talk off the songs and leave every Speech track off the album."))),
    el("label", { class: "choose-row wide" },
      el("span", {}, el("span", { class: "level-start" }, el("b", {}, "Level"), level),
        el("span", { class: "soft" }, "Once it has listened, the sleeve says whether a boost is advised for this show."))),
    el("p", { class: "soft hint" }, "The talk and level are kept for next time; the setlist is for this show only."));
}

/* His setlist, before it listens: it aims for that many songs and names them in order. The setlist box on the
   waveform screen stays for later. His words, Nov 30: "adding the set list up to is great also, should be one of
   the options before it does its work." */
function setlistFirst() {
  const text = el("textarea", { class: "field", id: "start-setlist", rows: 4, spellcheck: "false",
    placeholder: "One song per line, or a setlist.fm link", "aria-label": "Setlist for this show" });
  text.value = LA.startSetlist || "";
  text.addEventListener("input", () => { LA.startSetlist = text.value; });
  return el("label", { class: "setlist-first" },
    el("span", {}, el("b", {}, "Setlist"), el("span", { class: "soft" }, " (if you have it)")),
    text,
    el("span", { class: "soft" }, "It looks for that many songs, then names them in order."));
}
