/* Drawing the stretch in the listening box: the shape of the sound coloured by what each part is (talking on a song
   in mango), each track's name on a hairline where it starts ("ends" and "starts" either side of the cut), the cut
   as an ink line with a mango tag, and the running line while it plays. What has played stays full; what's still to
   come is drawn lighter. A marked span (a mango band and ink bracket) is ready for any later use. */
function listenDraw(now) {
  const canvas = document.querySelector(".listen-wave"), clip = Listen.clip, job = LA.job;
  if (!canvas || !clip || !job) return;
  const ratio = window.devicePixelRatio || 1, width = canvas.clientWidth, height = canvas.clientHeight;
  canvas.width = Math.round(width * ratio);
  canvas.height = Math.round(height * ratio);
  const g = canvas.getContext("2d");
  g.setTransform(ratio, 0, 0, ratio, 0, 0);
  g.clearRect(0, 0, width, height);
  const span = Math.max(0.01, clip.to - clip.from);
  const xOf = (s) => (s - clip.from) / span * width;
  const top = 26, bottom = height - 40, mid = (top + bottom) / 2, reach = (bottom - top) / 2 - 2;
  const { mango, ink, soft } = LISTEN_MARK;

  // The talking: a mango band behind the shape, the whole height of it.
  if (clip.span) {
    const x0 = Math.max(0, xOf(clip.span[0])), x1 = Math.min(width, xOf(clip.span[1]));
    g.fillStyle = mango; g.globalAlpha = 0.42;
    g.fillRect(x0, top, x1 - x0, bottom - top);
    g.globalAlpha = 1;
  }

  // The shape: this stretch's own when it has come, else the whole show's, stretched.
  const s = Listen.shape || { from: 0, to: job.duration || 1, peaks: job.peaks || [] };
  const per = (s.to - s.from) / Math.max(1, s.peaks.length);
  const trackAt = (t) => job.tracks.find((tr) => t >= tr.start && t < tr.end) || job.tracks[job.tracks.length - 1];
  const first = Math.max(0, Math.floor((clip.from - s.from) / per)), last = Math.min(s.peaks.length, Math.ceil((clip.to - s.from) / per));
  for (let k = first; k < last; k++) {
    const t0 = s.from + k * per, x0 = xOf(t0), x1 = xOf(t0 + per), at = t0 + per / 2, tr = trackAt(at);
    const talking = tr && tr.type === "song" &&
      ((tr.talk_at != null && at >= tr.talk_at) || (tr.talk_until != null && at < tr.talk_until));
    const h = Math.max(1, s.peaks[k] * reach);
    g.fillStyle = talking ? WAVE_COLORS.banter : WAVE_COLORS[tr ? tr.type : "other"];
    g.globalAlpha = now != null && at > now ? 0.4 : 1;
    if (tr && tr.type === "crowd" && k % 2) g.globalAlpha *= 0.35;
    g.fillRect(x0, mid - h, Math.max(1, x1 - x0 - (x1 - x0 > 3 ? 0.5 : 0)), h * 2);
  }
  g.globalAlpha = 1;
  drawFades(g, job, xOf, width, top, bottom);

  // Each track's name on a hairline where it starts (or at the left edge for the one already playing).
  g.font = "600 12px Figtree, sans-serif";
  g.textBaseline = "alphabetic";
  job.tracks.forEach((tr) => {
    if (tr.end <= clip.from || tr.start >= clip.to) return;
    const x = Math.max(0, xOf(tr.start));
    g.fillStyle = soft;
    if (tr.start > clip.from) g.fillRect(Math.round(x), 4, 1, top - 4);
    const words = named(tr) + (tr.id === clip.ends ? " ends" : tr.id === clip.starts ? " starts" : ""), room = Math.min(width, xOf(tr.end)) - x - 12;
    if (room > 40) g.fillText(fitText(g, words, room), x + 6, 16);
  });

  // The cut: an ink line through the shape, with a mango tag naming it.
  if (clip.cut != null && clip.cut >= clip.from && clip.cut <= clip.to) {
    const x = Math.round(xOf(clip.cut)) + 0.5;
    g.strokeStyle = ink; g.lineWidth = 2;
    g.beginPath(); g.moveTo(x, top - 4); g.lineTo(x, bottom + 4); g.stroke();
    tag(g, `${clip.cutName} · ${clock(clip.cut, true)}`, x, bottom + 8, width);
  }

  // The talking: an ink bracket under the band, with a mango tag naming it.
  if (clip.span) {
    const x0 = Math.max(1, xOf(clip.span[0])), x1 = Math.min(width - 1, xOf(clip.span[1])), y = bottom + 4;
    g.strokeStyle = ink; g.lineWidth = 1.5;
    g.beginPath(); g.moveTo(x0, y - 5); g.lineTo(x0, y); g.lineTo(x1, y); g.lineTo(x1, y - 5); g.stroke();
    tag(g, clip.spanName, (x0 + x1) / 2, y + 4, width);
  }

  // Seconds along the bottom.
  g.font = "500 10px 'Plex Mono', monospace";
  g.fillStyle = soft;
  const every = marksEvery(span);
  for (let t = Math.ceil(clip.from / every) * every; t <= clip.to + 1e-9; t += every) {
    const x = xOf(t);
    g.fillRect(Math.round(x), height - 12, 1, 3);
    g.fillText(clock(t, every < 1), Math.min(x + 3, width - 50), height - 1);
  }

  // The running line: green, the full height, with a small head on top.
  if (now != null && now >= clip.from && now <= clip.to) {
    const x = Math.round(xOf(now)) + 0.5;
    g.strokeStyle = WAVE_COLORS.song; g.fillStyle = WAVE_COLORS.song; g.lineWidth = 2;
    g.beginPath(); g.moveTo(x, top - 2); g.lineTo(x, bottom + 2); g.stroke();
    g.beginPath(); g.moveTo(x - 5, top - 8); g.lineTo(x + 5, top - 8); g.lineTo(x, top - 1); g.fill();
  }
}

/* A small mango tag with ink words, centred on x, kept inside the strip. Ink on mango reads at 9:1. */
function tag(g, words, x, y, width) {
  g.font = "500 11px 'Plex Mono', monospace";
  const w = g.measureText(words).width + 14, h = 18;
  const left = Math.max(0, Math.min(width - w, x - w / 2));
  g.fillStyle = LISTEN_MARK.mango; g.fillRect(left, y, w, h);
  g.fillStyle = LISTEN_MARK.ink; g.fillText(words, left + 7, y + 13);
}

function fitText(g, words, room) {
  if (g.measureText(words).width <= room) return words;
  while (words.length > 2 && g.measureText(words + "…").width > room) words = words.slice(0, -1);
  return words + "…";
}
