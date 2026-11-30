/* Your shows: every show is kept, with its cuts, titles, setlist, covers and fades, to open again later. His ask,
   Nov 30: "can it be made to save links and projects in case something like the audio goes wrong or you need to
   change an edit? after pressing a project there should also be the option to go back and rename/recut things". */
function showsPanel(view) {
  const items = view.projects || [];
  if (!items.length) {
    return el("p", { class: "soft" }, "No shows yet. Each show is kept here once it's been listened to, with its cuts " +
      "and titles, so you can open it again.");
  }
  const list = el("ul", { class: "shows" }, items.map((p) => {
    const open = el("button", { class: "ring small go", type: "button", disabled: p.id === view.open },
      p.id === view.open ? "Open now" : "Open");
    open.addEventListener("click", () => openShow(open, p));
    const remove = el("button", { class: "ring small", type: "button", disabled: p.id === view.open,
      title: "Forget this show and free its space. The album it made stays where it is." }, "Remove");
    remove.addEventListener("click", async () => {
      if (!remove.dataset.sure || Date.now() - Number(remove.dataset.sure) > 4000) {
        remove.dataset.sure = String(Date.now());
        remove.textContent = "Press again to remove";
        stamp(`Press again to remove ${p.album}. The album it made stays where it is.`);
        return;
      }
      const out = await act(remove, () => api("/api/project/remove", { id: p.id }), `Removed ${p.album}`);
      if (out) document.getElementById("panel-body").replaceChildren(showsPanel({ ...out, open: view.open }));
    });
    const when = new Date(p.saved * 1000).toLocaleString([], { day: "numeric", month: "short", hour: "numeric", minute: "2-digit" });
    const size = p.size_mb >= 1000 ? `${(p.size_mb / 1000).toFixed(1)} GB` : `${p.size_mb} MB`;
    return el("li", {},
      el("div", {},
        el("b", {}, p.album),
        el("p", {}, [p.artist, p.date].filter(Boolean).join(" · ") || p.about),
        el("p", { class: "soft" }, `${p.tracks} tracks · ${p.pressed ? "Pressed" : "Not pressed yet"} · ${when} · ${size}`),
        p.sound ? null : el("p", { class: "soft" }, "Its sound copy is gone, so opening it pulls the show again and puts " +
          "your cuts back.")),
      el("div", { class: "btn-row" }, open, remove));
  }));
  return el("div", {},
    el("p", {}, "Open a show to recut, rename or press it again. Everything you did is kept."),
    list,
    el("p", { class: "note" }, "Each show keeps a full-quality copy of its sound so it opens straight away. Remove " +
      "one to free that space."));
}

async function openShow(button, p) {
  const busy = LA.job && !["setlist", "done", "failed", "stopped"].includes(LA.job.stage);
  if (busy && !confirmStartOver()) return;
  const out = await act(button, () => api("/api/project/open", { id: p.id }), `Opened ${p.album}`);
  if (!out) return;
  if (typeof ShowPlay !== "undefined") ShowPlay.stop();
  Player.stop();
  LA.draft = {}; LA.view = null; LA.playhead = null; LA.waveView = null; LA.fine = null; LA.highlight = null;
  closePanel();
  render(out);
}

/* On the finished album: back into the show to rename or recut, then press again over the same album. */
function fixButton(job) {
  const fix = el("button", { class: "ring", type: "button", id: "fix-show" }, icon("back"), "Fix something");
  fix.addEventListener("click", async () => {
    const out = await act(fix, () => api("/api/fix", {}), "Back on the setlist. Press it again to replace the album.");
    if (out) { LA.view = "setlist"; LA.draft = {}; render(out); }
  });
  return fix;
}

/* On the sleeve, when this show was pressed before: press over that album, or keep it and make another. */
function replacePart(job, d) {
  if (!job.made_before) return null;
  if (d.replace === undefined) d.replace = true;
  const box = el("input", { type: "checkbox", id: "replace-album", checked: d.replace });
  box.addEventListener("change", () => { d.replace = box.checked;
    stamp(box.checked ? "Pressing again replaces the album made before" : "Pressing again makes a second copy"); });
  const name = job.made_before.split("/").pop();
  return el("label", { class: "check-row replace-row" }, box,
    el("span", {}, el("b", {}, "Replace the album made before"),
      el("span", { class: "soft" }, ` "${name}" is pressed again with your fixes. Untick to keep it and make a second copy.`)));
}

/* Under each way up on the sleeve: whether it's advised for this show, from a measurement of its sound. His ask,
   Nov 30: "for the volume boost, can it say when it's not recommended?" */
async function levelAdvice() {
  let said;
  try { said = await api("/api/level"); }
  catch (err) { said = null; }
  document.querySelectorAll("[data-advice]").forEach((node) => {
    const a = said && said[node.dataset.advice];
    if (node.dataset.advice === "off") { node.textContent = a ? a.says : ""; return; }
    node.textContent = a ? a.says : "Couldn't measure this show, so there's no advice.";
    node.classList.toggle("no", !!a && !a.ok);
    node.classList.toggle("yes", !!a && a.ok);
    node.classList.toggle("soft", !a);
  });
}
