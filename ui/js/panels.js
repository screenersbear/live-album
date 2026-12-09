/* Side panels: Settings, and For the brain (what Live Album tells shakusky's brain, each kind with its own switch). */
async function openPanel(kind) {
  const panel = document.getElementById("panel");
  if (!panel.hidden && LA.panel === kind) { closePanel(); stamp("Closed"); return; }
  LA.panel = kind;
  document.getElementById("open-settings").classList.toggle("on", kind === "settings");
  document.getElementById("open-brain").classList.toggle("on", kind === "brain");
  document.getElementById("open-shows").classList.toggle("on", kind === "shows");
  document.getElementById("panel-title").textContent = { brain: "For the brain", shows: "Your shows" }[kind] || "Settings";
  const body = document.getElementById("panel-body");
  body.replaceChildren(el("p", { class: "soft" }, "Loading"));
  panel.hidden = false;
  document.body.classList.add("with-panel");
  try {
    body.replaceChildren(kind === "brain" ? brainPanel(await api("/api/brain"))
      : kind === "shows" ? showsPanel(await api("/api/projects")) : settingsPanel(await api("/api/settings")));
  } catch (err) { body.replaceChildren(el("p", { class: "problem" }, err.message)); }
}

function closePanel() {
  document.getElementById("panel").hidden = true;
  document.body.classList.remove("with-panel");
  document.querySelectorAll(".top-links .text-link").forEach((b) => b.classList.remove("on"));
  LA.panel = null;
}

function brainPanel(view) {
  const kinds = el("ul", { class: "kinds" }, view.kinds.map((k) => {
    const t = el("button", { class: "toggle" + (k.on ? " on" : ""), type: "button", "aria-pressed": String(k.on) },
      k.on ? icon("check") : null, k.on ? "On" : "Off");
    t.addEventListener("click", async () => {
      const out = await act(t, () => api("/api/brain", { kind: k.id, on: !k.on }),
        `${k.name}: ${k.on ? "off, nothing of this kind is sent" : "on"}`);
      if (out) document.getElementById("panel-body").replaceChildren(brainPanel(out));
    });
    return el("li", {}, el("div", {}, el("b", {}, k.name), el("p", {}, k.says)), t);
  }));
  const recent = view.recent.length
    ? el("ul", { class: "recent" }, view.recent.map((r) => el("li", {}, el("span", { class: "mono soft" },
      r.at.slice(5, 16).replace("T", " ")), " ", `${r.kind}: ${r.action} ${r.item}`)))
    : el("p", { class: "note" }, "Nothing sent yet.");
  return el("div", {},
    el("p", {}, "Live Album notes how you fix its work, so shakusky's brain learns your taste. Short words only: " +
      "never sound, never links."),
    el("p", { class: "note" }, view.installed ? `The brain is on this ${MACHINE}. Notes go to ${view.where}.`
      : `The brain isn't on this ${MACHINE}, so nothing is written. The switches are kept for when it is.`),
    kinds, el("p", { class: "caps" }, "Last sent"), recent);
}

function settingsPanel(s) {
  const save = async (button, change, said) => {
    const out = await act(button, () => api("/api/settings", change), said);
    if (out) document.getElementById("panel-body").replaceChildren(settingsPanel({ ...s, ...out }));
  };
  const where = el("button", { class: "ring small", type: "button", disabled: !s.can_pick }, "Change");
  where.addEventListener("click", async () => {
    const out = await act(where, () => api("/api/choose", { kind: "folder" }));
    if (out && out.picked) save(null, { output: out.picked }, "Albums will go there");
    else if (out) stamp("Kept the same folder.");
  });
  const number = (key, label, help) => {
    const input = el("input", { class: "field mono", type: "number", min: 5, max: 600, value: s[key] });
    input.addEventListener("change", () => save(null, { [key]: input.value }, `${label}: ${input.value} s`));
    return el("label", { class: "set-row" }, el("b", {}, label), el("span", { class: "note" }, help), input);
  };
  const fade = (key, label, help) => {
    const input = el("input", { class: "field mono", type: "number", min: 0, max: 30, step: 0.5, value: s[key] });
    input.addEventListener("change", () => save(null, { [key]: input.value },
      Number(input.value) ? `${label}: ${input.value} s on new shows` : `${label}: off on new shows`));
    return el("label", { class: "set-row" }, el("b", {}, label), el("span", { class: "note" }, help), input);
  };
  const toggle = (key, off, on) => {
    const b = el("button", { class: "toggle" + (s[key] ? " on" : ""), type: "button" },
      s[key] ? icon("check") : null, s[key] ? "On" : "Off");
    b.addEventListener("click", () => save(b, { [key]: !s[key] }, s[key] ? off : on));
    return b;
  };
  const keep = toggle("keep_banter", "Speech and audience tracks will be left off", "Speech and audience tracks will be pressed");
  const cut = toggle("cut_talk", "New shows start with the talking kept", "New shows start with the talking cut out");
  const row = (label, note, control) =>
    el("div", { class: "set-row" }, el("b", {}, label), el("div", { class: "two" }, el("span", { class: "note" }, note), control));
  const ready = s.words_ready ? "" : " The speech model isn't set up yet: run the update line once.";
  return el("div", {},
    el("div", { class: "set-row" }, el("b", {}, "Albums go to"),
      el("div", { class: "two" }, el("span", { class: "mono" }, folderName(s.output)), where)),
    number("talk_min", "Talking gets its own track after", "Seconds of talking between songs. Shorter talk stays on the end of the song before."),
    el("div", { class: "set-row" }, el("b", {}, "Start with Cut out the talking"),
      el("div", { class: "two" }, el("span", { class: "note" }, "Ticked on each new show. Untick it on the setlist any time."), cut)),
    fade("album_fade_in", "Album fades in", "Seconds the first track fades in, on a show of more than one song. 0 is off."),
    fade("album_fade_out", "Album fades out", "Seconds the last track fades out, likewise. Change either on the setlist too."),
    number("banter_min", "Applause or silence gets its own track after", "Seconds of crowd or quiet between songs before it becomes a track."),
    number("min_song", "Shortest song", "Seconds of music before it counts as a song."),
    row("Listen to the words", `Writes down what's said between songs, on this ${MACHINE}, to place cuts and hear titles.` + ready,
      toggle("listen_words", "New shows won't listen to the words", "New shows will listen to the words")),
    row("Introductions go with their song", "\u201CThis next one is called\u2026\u201D starts the song it brings on. A thank-you stays on the song before.",
      toggle("intros_next", "Introductions will stay on the song before", "Introductions will go with their song")),
    el("div", { class: "set-row" }, el("b", {}, "Press speech and audience tracks"),
      el("div", { class: "two" }, el("span", { class: "note" }, "You can still untick any track on the setlist."), keep)),
    learnedRow(s));
}

/* What it learned from his fixes, used on new shows (habits.py), and a way to start again. */
function learnedRow(s) {
  const lines = s.habits || [];
  const forget = el("button", { class: "ring small", type: "button", id: "forget-habits", disabled: !lines.length },
    "Forget what it learned");
  forget.addEventListener("click", async () => {
    const out = await act(forget, () => api("/api/habits", { forget: true }), "It will learn from your fixes again");
    if (out) document.getElementById("panel-body").replaceChildren(settingsPanel({ ...s, habits: out.habits }));
  });
  return el("div", { class: "set-row learned" }, el("b", {}, "Learned from your fixes"),
    el("div", {},
      lines.length ? el("ul", { class: "note" }, lines.map((l) => el("li", {}, l)))
        : el("span", { class: "note" }, "Nothing yet. After a few fixes of the same kind, new shows start that way."),
      el("span", { class: "note" }, ` Kept on this ${MACHINE} only.`), forget));
}
