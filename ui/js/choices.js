/* Before it listens: how the talking between songs is cut. Kept for the next show, changeable on the setlist and
   in Settings. His ask, Nov 30: "some options ... right when you click to press it before it does all it's analyzing". */
function talkChoices() {
  const s = LA.settings;
  if (!s) return null;
  const save = async (node, change, said) => {
    const out = await act(node, () => api("/api/settings", change), said);
    if (out) LA.settings = { ...s, ...out };
  };
  const box = el("input", { type: "checkbox", id: "start-cut-talk", checked: !!s.cut_talk });
  box.addEventListener("change", () => save(null, { cut_talk: box.checked },
    box.checked ? "Talking will be cut out, every Speech track left off" : "Talking will stay in"));
  const secs = el("input", { class: "field mono", type: "number", id: "start-talk-min", min: 5, max: 600, value: s.talk_min,
    "aria-label": "Seconds of talking before it gets its own track" });
  secs.addEventListener("change", () => save(null, { talk_min: secs.value }, `Talk under ${secs.value} s stays on the song before`));
  return el("div", { class: "talk-choices" },
    el("p", { class: "caps" }, "Before it listens"),
    el("label", { class: "choose-row" }, el("span", {}, "Talking shorter than"), secs,
      el("span", {}, "seconds stays on the end of the song before. Longer gets its own Speech track.")),
    el("label", { class: "choose-row" }, box, el("span", {}, el("b", {}, "Cut out the talking"),
      el("span", { class: "soft" }, ": lift talk off the songs and leave every Speech track off the album."))),
    el("p", { class: "soft hint" }, "Kept for next time. You can change both on the setlist too."));
}
