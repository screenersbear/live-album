/* The show as one strip: the shape of the sound, coloured by what each track is, with every cut marked.
   The strip can zoom in on any stretch, down to a couple of seconds, so a cut can be placed by eye. */
const WAVE_COLORS = { song: "#13803F", banter: "#B87A00", crowd: "#313D45", other: "rgba(49,61,69,.3)" };
const WAVE_SHORTEST = 2;        // seconds across the strip at the closest zoom
const WAVE_STEP = 3;            // each zoom button press shows a third (or three times) as much

/* What part of the show the strip shows now: { start, end } in seconds. */
function waveView(job) {
  const dur = job.duration || 1;
  const v = LA.waveView;
  if (!v || v.end - v.start >= dur) return { start: 0, end: dur, whole: true };
  const span = Math.max(WAVE_SHORTEST, v.end - v.start);
  const start = Math.max(0, Math.min(dur - span, v.start));
  return { start, end: start + span, whole: false };
}

function setWaveView(job, start, span) {
  const dur = job.duration || 1;
  span = Math.max(WAVE_SHORTEST, Math.min(dur, span));
  LA.waveView = span >= dur ? null : { start: Math.max(0, Math.min(dur - span, start)), end: 0 };
  if (LA.waveView) LA.waveView.end = LA.waveView.start + span;
  redrawWave();
}

/* Zoom by a factor, keeping the moment `at` still at the same place across the strip (frac, 0 to 1). */
function zoomWave(job, factor, at, frac) {
  const v = waveView(job);
  const span = (v.end - v.start) / factor;
  if (at == null) {
    at = LA.playhead != null && LA.playhead >= v.start && LA.playhead <= v.end ? LA.playhead : (v.start + v.end) / 2;
    frac = 0.5;
  }
  setWaveView(job, at - span * frac, span);
}

/* The finer shape of the stretch on screen, asked of the engine once the strip settles. */
let fineTimer = null;
function wantFine(canvas, job, v) {
  const span = v.end - v.start;
  const f = LA.fine;
  const width = Math.max(200, canvas.clientWidth);
  const good = f && f.key === job.duration && f.from <= v.start + 1e-6 && f.to >= v.end - 1e-6 &&
    (f.to - f.from) / f.peaks.length <= (span / width) * 1.5;
  if (v.whole || good) return;
  clearTimeout(fineTimer);
  fineTimer = setTimeout(async () => {
    const from = Math.max(0, v.start - span / 2), to = Math.min(job.duration, v.end + span / 2);
    try {
      const out = await api(`/api/peaks?from=${from.toFixed(3)}&to=${to.toFixed(3)}&bars=${Math.round(width * (to - from) / span)}`);
      LA.fine = { ...out, key: job.duration };
      redrawWave();
    } catch (err) { /* the coarse shape stays; nothing else depends on this */ }
  }, 120);
}

function marksEvery(span) {
  for (const s of [0.1, 0.25, 0.5, 1, 2, 5, 10, 15, 30, 60, 120, 300, 600, 900, 1800, 3600]) if (span / s <= 9) return s;
  return 3600;
}

function drawWave(canvas, job, playhead, focusCut) {
  const ratio = window.devicePixelRatio || 1;
  const width = canvas.clientWidth, height = canvas.clientHeight;
  canvas.width = Math.round(width * ratio);
  canvas.height = Math.round(height * ratio);
  const g = canvas.getContext("2d");
  g.setTransform(ratio, 0, 0, ratio, 0, 0);
  g.clearRect(0, 0, width, height);
  const dur = job.duration || 1;
  const v = waveView(job);
  const span = v.end - v.start;
  const xOf = (t) => (t - v.start) / span * width;
  const mid = height / 2 - 6;
  const typeAt = (t) => {
    for (const tr of job.tracks) if (t >= tr.start && t < tr.end) return tr;
    return job.tracks[job.tracks.length - 1];
  };
  if (LA.highlight) {                       // "See in timeline": the stretch shaded mango behind the shape
    const [a, b] = LA.highlight;
    g.fillStyle = "rgba(255, 209, 0, .42)";
    g.fillRect(Math.max(0, xOf(a)), 0, Math.min(width, xOf(b)) - Math.max(0, xOf(a)), height - 14);
  }
  // The finer shape when it covers the view, else the whole-show shape stretched.
  const f = LA.fine;
  const fine = !v.whole && f && f.key === dur && f.from <= v.start + 1e-6 && f.to >= v.end - 1e-6;
  const peaks = fine ? f.peaks : (job.peaks || []);
  const p0 = fine ? f.from : 0, pSpan = fine ? f.to - f.from : dur;
  const per = pSpan / Math.max(1, peaks.length);
  const first = Math.max(0, Math.floor((v.start - p0) / per)), last = Math.min(peaks.length, Math.ceil((v.end - p0) / per));
  for (let i = first; i < last; i++) {
    const t0 = p0 + i * per, x0 = xOf(t0), x1 = xOf(t0 + per);
    const tr = typeAt(t0 + per / 2);
    const h = Math.max(1, peaks[i] * (mid - 4));
    g.globalAlpha = tr && tr.keep === false ? 0.25 : 1;
    const mid0 = t0 + per / 2;
    const talking = tr && tr.type === "song" &&
      ((tr.talk_at != null && mid0 >= tr.talk_at) || (tr.talk_until != null && mid0 < tr.talk_until));
    g.fillStyle = talking ? WAVE_COLORS.banter : WAVE_COLORS[tr ? tr.type : "other"];
    if (tr && tr.type === "crowd" && i % 2) g.globalAlpha *= 0.35;   // crowd shows hatched: shape, not only colour
    g.fillRect(x0, mid - h, Math.max(1, x1 - x0 - (x1 - x0 > 3 ? 0.4 : 0)), h * 2);
  }
  g.globalAlpha = 1;
  drawFades(g, job, xOf, width, 4, height - 16);          // fade ramps over the shape
  // Talking riding on a song: a green bracket under it, so it reads as part of that song (shape, not only colour).
  job.tracks.forEach((tr) => {
    if (tr.type !== "song") return;
    const spans = [];
    if (tr.talk_until != null) spans.push([tr.start, tr.talk_until]);
    if (tr.talk_at != null) spans.push([tr.talk_at, tr.end]);
    spans.forEach(([a, b]) => {
      if (b < v.start || a > v.end) return;
      const x0 = Math.max(0, xOf(a)), x1 = Math.min(width, xOf(b)), y = height - 19;
      g.strokeStyle = WAVE_COLORS.song; g.lineWidth = 2;
      g.beginPath(); g.moveTo(x0 + 1, y - 4); g.lineTo(x0 + 1, y); g.lineTo(x1 - 1, y); g.lineTo(x1 - 1, y - 4); g.stroke();
      if (!v.whole && x1 - x0 > 40) { g.fillStyle = WAVE_COLORS.song; g.fillText("Talk", x0 + 5, y - 6); }
    });
  });
  const seen = (t) => t >= v.start && t <= v.end;
  // Cuts, numbered like the list below.
  g.font = "500 10px 'Plex Mono', monospace";
  job.tracks.forEach((tr, i) => {
    const dragged = LA.dragCut && LA.dragCut.i === i, at = dragged ? LA.dragCut.t : tr.start;
    if (i === 0 || !seen(at)) return;
    const x = Math.round(xOf(at)) + 0.5;
    g.strokeStyle = i === focusCut || dragged ? "#13803F" : "#313D45";
    g.lineWidth = i === focusCut || dragged ? 2 : 1;
    g.beginPath(); g.moveTo(x, 0); g.lineTo(x, height - 14); g.stroke();
    g.fillStyle = g.strokeStyle;
    g.beginPath(); g.moveTo(x - 6, 0); g.lineTo(x + 6, 0); g.lineTo(x, 9); g.fill();     // the handle: drag it
    if (dragged) { tag(g, `Cut ${i} · ${clock(at, true)}`, x, 12, width); g.font = "500 10px 'Plex Mono', monospace"; }
    else if (!v.whole) g.fillText(`Cut ${i}`, Math.min(x + 8, width - 40), 10);
  });
  // Where one part of a joined show ends and the next begins.
  (job.joins || []).forEach((j) => {
    if (!seen(j.at)) return;
    const x = Math.round(xOf(j.at)) + 0.5;
    g.strokeStyle = "#313D45"; g.lineWidth = 1; g.setLineDash([1, 3]);
    g.beginPath(); g.moveTo(x, 10); g.lineTo(x, height - 14); g.stroke();
    g.setLineDash([]);
    g.fillStyle = "#313D45";
    g.fillText(`Part ${j.part}`, Math.min(x + 4, width - 44), 22);
  });
  // Time marks along the bottom, finer as the strip zooms in.
  g.fillStyle = "rgba(49,61,69,.62)";
  const every = marksEvery(span);
  for (let s = Math.ceil(v.start / every) * every; s <= v.end + 1e-9; s += every) {
    const x = xOf(s);
    g.fillRect(Math.round(x), height - 14, 1, 3);
    g.fillText(clock(s, every < 1), Math.min(x + 2, width - (every < 1 ? 52 : 34)), height - 2);
  }
  if (playhead != null && seen(playhead)) {
    const x = Math.round(xOf(playhead)) + 0.5;
    g.strokeStyle = "#13803F"; g.lineWidth = 1.5; g.setLineDash([3, 3]);
    g.beginPath(); g.moveTo(x, 0); g.lineTo(x, height - 14); g.stroke();
    g.setLineDash([]);
  }
  const now = typeof ShowPlay !== "undefined" ? ShowPlay.now() : null;   // "Listen here" playing: a solid running line
  if (now != null && seen(now)) {
    const x = Math.round(xOf(now)) + 0.5;
    g.strokeStyle = g.fillStyle = "#13803F"; g.lineWidth = 2;
    g.beginPath(); g.moveTo(x, 6); g.lineTo(x, height - 14); g.stroke();
    g.beginPath(); g.moveTo(x - 5, 0); g.lineTo(x + 5, 0); g.lineTo(x, 7); g.fill();
  }
  wantFine(canvas, job, v);
}

/* The cut whose arrowhead is under the pointer (the top strip of the canvas, a few pixels either side), or -1. */
function cutHandleAt(canvas, event, job) {
  const box = canvas.getBoundingClientRect(), v = waveView(job);
  if (event.clientY - box.top > 16) return -1;
  let best = -1, near = 9;
  job.tracks.forEach((tr, i) => {
    const d = Math.abs(box.left + (tr.start - v.start) / (v.end - v.start) * box.width - event.clientX);
    if (i > 0 && d < near) { best = i; near = d; }
  });
  return best;
}

function waveTime(canvas, event, job) {
  const box = canvas.getBoundingClientRect();
  const v = waveView(job);
  return v.start + Math.max(0, Math.min(1, (event.clientX - box.left) / box.width)) * (v.end - v.start);
}

/* Redraw the strip and bring its zoom controls up to date, without rebuilding the page. */
function redrawWave() {
  const canvas = document.querySelector(".wave");
  const job = LA.job;
  if (!canvas || !job) return;
  drawWave(canvas, job, LA.playhead, LA.focusCut);
  const v = waveView(job), span = v.end - v.start;
  const said = document.getElementById("wave-showing");
  if (said) said.textContent = v.whole ? "Showing the whole show"
    : `Showing ${clock(v.start, span < 60)} to ${clock(v.end, span < 60)}`;
  const bar = document.getElementById("wave-scroll");
  if (bar) {
    bar.style.visibility = v.whole ? "hidden" : "visible";
    bar.value = v.whole ? 0 : Math.round(v.start / Math.max(1e-6, job.duration - span) * 1000);
  }
  const zin = document.getElementById("zoom-in"), zout = document.getElementById("zoom-out"),
    whole = document.getElementById("zoom-whole");
  if (zin) zin.disabled = span <= WAVE_SHORTEST + 1e-6;
  if (zout) zout.disabled = v.whole;
  if (whole) whole.disabled = v.whole;
}

/* The zoom row under the strip, and the mouse and trackpad ways in. */
function waveZoom(canvas, job, onSpot) {
  const zin = el("button", { class: "ring small", type: "button", id: "zoom-in", title: "Show less of the show, closer" },
    icon("plus"), "Zoom in");
  zin.addEventListener("click", () => { flash(zin); zoomWave(job, WAVE_STEP); stamp(said()); });
  const zout = el("button", { class: "ring small", type: "button", id: "zoom-out", title: "Show more of the show" },
    icon("minus"), "Zoom out");
  zout.addEventListener("click", () => { flash(zout); zoomWave(job, 1 / WAVE_STEP); stamp(said()); });
  const whole = el("button", { class: "ring small", type: "button", id: "zoom-whole" }, "Whole show");
  whole.addEventListener("click", () => { flash(whole); setWaveView(job, 0, job.duration); stamp("Showing the whole show"); });
  const showing = el("span", { class: "mono soft", id: "wave-showing" });
  const bar = el("input", { type: "range", class: "wave-scroll", id: "wave-scroll", min: 0, max: 1000, step: 1,
    "aria-label": "Move along the show" });
  bar.addEventListener("input", () => {
    const v = waveView(job), span = v.end - v.start;
    setWaveView(job, bar.value / 1000 * (job.duration - span), span);
  });
  bar.addEventListener("change", () => stamp(said()));
  const said = () => document.getElementById("wave-showing")?.textContent || "";

  // Pinch or Ctrl+scroll zooms where the pointer is. A sideways swipe, or Shift+scroll, moves along.
  canvas.addEventListener("wheel", (e) => {
    const v = waveView(job), span = v.end - v.start;
    const box = canvas.getBoundingClientRect();
    const frac = Math.max(0, Math.min(1, (e.clientX - box.left) / box.width));
    if (e.ctrlKey || e.metaKey) {
      e.preventDefault();
      zoomWave(job, Math.exp(-e.deltaY * 0.01), v.start + frac * span, frac);
    } else if (!v.whole && (Math.abs(e.deltaX) > Math.abs(e.deltaY) || e.shiftKey)) {
      e.preventDefault();
      const d = Math.abs(e.deltaX) > Math.abs(e.deltaY) ? e.deltaX : e.deltaY;
      setWaveView(job, v.start + d / box.width * span, span);
    }
  }, { passive: false });

  // A cut's arrowhead at the top is a handle: drag it to move the cut, or click it to hear the cut in the box.
  // Anywhere else, drag to move along when zoomed in; a plain click still picks the spot.
  let drag = null;
  canvas.addEventListener("pointerdown", (e) => {
    const v = waveView(job), cut = cutHandleAt(canvas, e, job);
    if (cut > 0) { drag = { cut, x: e.clientX, moved: false }; canvas.setPointerCapture(e.pointerId); return; }
    drag = { x: e.clientX, start: v.start, span: v.end - v.start, moved: false, whole: v.whole };
  });
  canvas.addEventListener("pointermove", (e) => {
    if (!drag) canvas.style.cursor = cutHandleAt(canvas, e, job) > 0 ? "ew-resize" : "";
    if (drag && drag.cut) {
      if (Math.abs(e.clientX - drag.x) > 3) drag.moved = true;
      if (!drag.moved) return;
      const i = drag.cut, tracks = job.tracks;
      const lo = tracks[i - 1].start + 0.5, hi = (tracks[i + 1] ? tracks[i + 1].start : job.duration) - 0.5;
      LA.dragCut = { i, t: Math.max(lo, Math.min(hi, waveTime(canvas, e, job))) };
      redrawWave();
      return;
    }
    if (!drag || drag.whole || !(e.buttons & 1)) return;
    if (Math.abs(e.clientX - drag.x) > 4) { drag.moved = true; canvas.classList.add("dragging"); }
    if (drag.moved) setWaveView(job, drag.start - (e.clientX - drag.x) / canvas.clientWidth * drag.span, drag.span);
  });
  const done = (e) => {
    if (!drag) return;
    const was = drag; drag = null;
    if (was.cut) {
      const i = was.cut, moved = was.moved && LA.dragCut;
      LA.dragCut = null;
      LA.focusCut = i;
      if (moved && e.type === "pointerup") {
        edit(null, { do: "move", index: i, seconds: moved.t }, (out) => `Cut ${i} moved to ${clock(out.tracks[i].start, true)}`);
      } else if (e.type === "pointerup") Listen.open({ kind: "cut", i });
      redrawWave();
      return;
    }
    canvas.classList.remove("dragging");
    if (was.moved) stamp(said());
    else if (e.type === "pointerup") onSpot(e);
  };
  canvas.addEventListener("pointerup", done);
  canvas.addEventListener("pointercancel", done);
  canvas.addEventListener("pointerleave", () => { if (drag && drag.cut) return; if (drag && drag.moved) { canvas.classList.remove("dragging"); stamp(said()); } drag = null; });

  return el("div", { class: "wave-zoom" }, zout, zin, whole, showing, bar);
}
