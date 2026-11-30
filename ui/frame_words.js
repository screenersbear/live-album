/* What the window's frame says (frame.js; windowed mode, docs/DESIGN.md "The window"), worked out from the job the
   engine reports (/api/job). Plain functions, so tests/test_frame_window.py can check them in a browser.
   - barWords(job): the caption at the right of the green bar: "7 songs · 3 talks" once there is a setlist, what the
     engine is doing while it works, else nothing.
   - smallWords(job): the small form's caption, how far the record is out (0 to 1) and the bar under the name
     (a fraction that never starts empty, or null for no bar). Work is said as what's left: "Splitting · 3 to go". */
(() => {
  // The engine's steps in order, in two runs: up to the setlist (where he names things), then the pressing.
  const RUNS = [
    [["read", "Reading"], ["fetch", "Pulling"], ["join", "Joining"], ["copy", "Copying"], ["listen", "Listening"],
     ["cuts", "Splitting"], ["covers", "Cover shots"]],
    [["press", "Pressing"], ["tags", "Tagging"], ["check", "Checking"]],
  ];
  const STILL = {
    choose: "One album or one per video?",
    setlist: "Ready for you",
    done: "Pressed",
    failed: "Stopped with a problem",
    stopped: "Stopped",
    cool: "Paused while the Mac cools",
  };
  const IDLE = "Drop a show or paste a link";

  const plural = (n, one, many) => `${n} ${n === 1 ? one : many}`;
  const left = (n) => (n === 1 ? "last one" : `${n} to go`);

  function counts(job) {
    const tracks = (job && job.tracks) || [];
    if (!tracks.length) return "";
    const songs = tracks.filter((t) => t.type === "song").length;
    const talks = tracks.filter((t) => t.type === "banter").length;
    return talks ? `${plural(songs, "song", "songs")} · ${plural(talks, "talk", "talks")}` : plural(songs, "song", "songs");
  }

  function where(stage) {
    for (const run of RUNS) {
      const at = run.findIndex(([name]) => name === stage);
      if (at >= 0) return { run, at };
    }
    return null;
  }

  function barWords(job) {
    const stage = job && job.stage;
    if (!stage || stage === "idle") return "";
    if (stage === "setlist" || stage === "done") return counts(job);
    const step = where(stage);
    if (step) return step.run[step.at][1];
    return STILL[stage] || "";
  }

  function smallWords(job) {
    const stage = job && job.stage;
    if (!stage || stage === "idle") return { caption: IDLE, out: 0.15, fill: null };
    const step = where(stage);
    if (step) {
      const { run, at } = step;
      const part = Number.isFinite(job.fraction) ? Math.min(Math.max(job.fraction, 0), 1) : 0;
      // One share to start with, so the bar is never empty; the last share is the step after the run.
      const fill = (at + 1 + part) / (run.length + 1);
      const first = run === RUNS[0];
      return { caption: `${run[at][1]} · ${left(run.length - at)}`, out: first ? 0.15 + 0.6 * fill : 1, fill };
    }
    if (stage === "setlist" || stage === "done") {
      // Songs only: the sleeve has room for one short line.
      const songs = ((job && job.tracks) || []).filter((t) => t.type === "song").length;
      return { caption: songs ? `${STILL[stage]} · ${plural(songs, "song", "songs")}` : STILL[stage], out: 1, fill: stage === "done" ? 1 : null };
    }
    return { caption: STILL[stage] || IDLE, out: 0.15, fill: null };
  }

  window.LiveAlbumFrameWords = { barWords, smallWords, IDLE };
})();
