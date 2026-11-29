/* The show as one strip: the shape of the sound, coloured by what each track is, with every cut marked. */
const WAVE_COLORS = { song: "#13803F", banter: "#B87A00", crowd: "#313D45", other: "rgba(49,61,69,.3)" };

function drawWave(canvas, job, playhead, focusCut) {
  const ratio = window.devicePixelRatio || 1;
  const width = canvas.clientWidth, height = canvas.clientHeight;
  canvas.width = Math.round(width * ratio);
  canvas.height = Math.round(height * ratio);
  const g = canvas.getContext("2d");
  g.setTransform(ratio, 0, 0, ratio, 0, 0);
  g.clearRect(0, 0, width, height);
  const peaks = job.peaks || [];
  const dur = job.duration || 1;
  const mid = height / 2 - 6;
  const typeAt = (t) => {
    for (const tr of job.tracks) if (t >= tr.start && t < tr.end) return tr;
    return job.tracks[job.tracks.length - 1];
  };
  const step = width / Math.max(1, peaks.length);
  for (let i = 0; i < peaks.length; i++) {
    const t = (i + 0.5) / peaks.length * dur;
    const tr = typeAt(t);
    const h = Math.max(1, peaks[i] * (mid - 4));
    g.globalAlpha = tr && tr.keep === false ? 0.25 : 1;
    g.fillStyle = WAVE_COLORS[tr ? tr.type : "other"];
    if (tr && tr.type === "crowd" && i % 2) g.globalAlpha *= 0.35;   // crowd shows hatched: shape, not only colour
    g.fillRect(i * step, mid - h, Math.max(1, step - 0.4), h * 2);
  }
  g.globalAlpha = 1;
  // Cuts, numbered like the list below.
  g.font = "500 10px 'Plex Mono', monospace";
  job.tracks.forEach((tr, i) => {
    if (i === 0) return;
    const x = Math.round(tr.start / dur * width) + 0.5;
    g.strokeStyle = i === focusCut ? "#13803F" : "#313D45";
    g.lineWidth = i === focusCut ? 2 : 1;
    g.beginPath(); g.moveTo(x, 0); g.lineTo(x, height - 14); g.stroke();
    g.fillStyle = g.strokeStyle;
    g.beginPath(); g.moveTo(x - 4, 0); g.lineTo(x + 4, 0); g.lineTo(x, 6); g.fill();
  });
  // Where one part of a joined show ends and the next begins.
  (job.joins || []).forEach((j) => {
    const x = Math.round(j.at / dur * width) + 0.5;
    g.strokeStyle = "#313D45"; g.lineWidth = 1; g.setLineDash([1, 3]);
    g.beginPath(); g.moveTo(x, 10); g.lineTo(x, height - 14); g.stroke();
    g.setLineDash([]);
    g.fillStyle = "#313D45";
    g.fillText(`Part ${j.part}`, Math.min(x + 4, width - 44), 18);
  });
  // Time marks along the bottom.
  g.fillStyle = "rgba(49,61,69,.62)";
  const every = dur > 3600 ? 900 : dur > 1200 ? 300 : 60;
  for (let s = 0; s <= dur; s += every) {
    const x = s / dur * width;
    g.fillText(clock(s), Math.min(x + 2, width - 34), height - 2);
  }
  if (playhead != null) {
    const x = Math.round(playhead / dur * width) + 0.5;
    g.strokeStyle = "#13803F"; g.lineWidth = 1.5; g.setLineDash([3, 3]);
    g.beginPath(); g.moveTo(x, 0); g.lineTo(x, height - 14); g.stroke();
    g.setLineDash([]);
  }
}

function waveTime(canvas, event, job) {
  const box = canvas.getBoundingClientRect();
  return Math.max(0, Math.min(1, (event.clientX - box.left) / box.width)) * job.duration;
}
