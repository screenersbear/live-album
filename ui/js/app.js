/* Which screen to show, and keeping it current while the engine works. */
const WORKING = ["read", "fetch", "join", "copy", "listen", "cuts", "words", "covers", "cool"];
const PRESSING = ["press", "tags", "check"];
let pollTimer = null;

function screenFor(job) {
  if (!job || job.stage === "idle") return "drop";
  if (job.stage === "choose") return "choose";
  if (WORKING.includes(job.stage)) return "working";
  if (PRESSING.includes(job.stage)) return "pressing";
  if (job.stage === "setlist") return LA.view === "sleeve" ? "sleeve" : "setlist";
  if (job.stage === "done") return "done";
  if (job.stage === "stopped") return "stopped";
  return "failed";
}

function render(job) {
  LA.job = job && job.stage !== "idle" ? job : null;
  let screen = screenFor(job);
  if (screen === "drop" && LA.settings && !LA.settings.seen_intro) screen = "intro";
  if (screen !== LA.screen) window.scrollTo(0, 0);
  LA.screen = screen;
  const main = document.getElementById("screen");
  const build = { drop: dropScreen, working: workingScreen, pressing: pressingScreen, setlist: setlistScreen,
    sleeve: sleeveScreen, done: doneScreen, failed: failedScreen, choose: chooseScreen, stopped: stoppedScreen,
    intro: () => introScreen(LA.settings) }[screen];
  main.replaceChildren(build(job));
  clearTimeout(pollTimer);
  if (screen === "working" || screen === "pressing") pollTimer = setTimeout(refresh, 700);
}

async function refresh() {
  try { render(await api("/api/job")); }
  catch (err) { stamp(err.message, true); pollTimer = setTimeout(refresh, 2000); }
}

document.getElementById("home").addEventListener("click", async (e) => {
  const busy = LA.job && LA.job.stage !== "done";
  if (busy && !confirmStartOver()) return;
  const out = await act(e.currentTarget, () => api("/api/clear", {}), "Ready for a new show");
  if (out) { LA.draft = {}; LA.view = null; LA.playhead = null; LA.waveView = null; LA.fine = null; Player.stop(); render(out); }
});

/* Starting over drops the setlist, so it asks first, in the page itself (no pop-up box). */
function confirmStartOver() {
  if (LA.sure && Date.now() - LA.sure < 4000) { LA.sure = 0; return true; }
  LA.sure = Date.now();
  stamp("Press Live Album again to drop this show and start over.");
  return false;
}

document.getElementById("open-shows").addEventListener("click", (e) => { flash(e.currentTarget); openPanel("shows"); });
document.getElementById("open-settings").addEventListener("click", (e) => { flash(e.currentTarget); openPanel("settings"); });
document.getElementById("open-brain").addEventListener("click", (e) => { flash(e.currentTarget); openPanel("brain"); });
document.getElementById("panel-close").addEventListener("click", (e) => { flash(e.currentTarget); closePanel(); stamp("Closed"); });
// A livealbum:// link (App Hub's GO TO APP; mac/window/Link.swift) opens a side panel, and leaves it open if it is.
window.liveAlbumOpenAt = (kind) => {
  if (!["brain", "settings", "shows"].includes(kind)) return;
  if (document.getElementById("panel").hidden || LA.panel !== kind) openPanel(kind);
};
if (/^#(brain|settings|shows)$/.test(location.hash)) window.liveAlbumOpenAt(location.hash.slice(1));   // a link that started the app
window.liveAlbumMenu = (kind) => {   // the Mac menu bar's items call this
  if (kind === "undo" || kind === "redo") {
    const t = document.activeElement;
    const typing = t && (t.tagName === "TEXTAREA" || t.isContentEditable || (t.tagName === "INPUT" && !/checkbox|radio|range/.test(t.type)));
    if (typing) document.execCommand(kind);          // inside a text box: the box's own undo
    else if (typeof stepBack === "function") stepBack(kind === "redo");
    return;
  }
  openPanel(kind);
};

// Settings first, so the first-run overview shows before the drop screen.
api("/api/settings").then((s) => { LA.settings = s; }).catch(() => { LA.settings = null; }).finally(refresh);
