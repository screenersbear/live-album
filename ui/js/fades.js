/* Fade ins and outs: the choices on the setlist, the ramps drawn on the strip, and how loud a moment plays.
   His asks, Nov 30: "can we add an option to add fade ins and outs?", then "have an auto fadeout at the end and fade
   in at beginning of a long show where it's not just one song by default". The engine presses the same fades
   (a quarter-sine curve) into the MP3 and FLAC files. */
const FADE_LENGTHS = [0, 0.5, 1, 2, 3, 5, 8, 10];
const secs = (s) => (s ? `${s} s` : "Off");

/* How loud a moment of the show plays, 0 to 1, with the fades of the track it's in. */
function fadeGainAt(job, at) {
  const t = job && job.tracks.find((x) => at >= x.start && at < x.end);
  const f = t && job.fade_at && job.fade_at[t.id];
  if (!f) return 1;
  const curve = (x) => Math.sin(Math.max(0, Math.min(1, x)) * Math.PI / 2);
  return (f[0] > 0 ? curve((at - t.start) / f[0]) : 1) * (f[1] > 0 ? curve((t.end - at) / f[1]) : 1);
}

/* A pick of lengths. `now` is what's set; `note` names a longer fade that comes from the album's own. */
function fadePick(label, now, note, change) {
  const lengths = FADE_LENGTHS.includes(now) ? FADE_LENGTHS : [...FADE_LENGTHS, now].sort((a, b) => a - b);
  const select = el("select", { "aria-label": label },
    lengths.map((s) => el("option", { value: s, selected: s === now }, s === 0 && note ? note : secs(s))));
  select.addEventListener("change", () => change(select, Number(select.value)));
  return el("label", { class: "fade-pick" }, el("span", {}, label), select);
}

/* The album's fades, beside Cut out the talking. */
function fadesPart(job) {
  const f = job.fades || { first_in: 0, last_out: 0, every: 0 };
  const set = (key, words) => (select, s) => edit(select, { do: "fades", [key]: s }, s ? `${words}: ${s} s` : `${words}: off`);
  return el("div", { class: "fades-part" },
    el("b", {}, "Fades"),
    fadePick("Album fades in", f.first_in, null, set("first_in", "The first track fades in")),
    fadePick("Album fades out", f.last_out, null, set("last_out", "The last track fades out")),
    fadePick("Every track", f.every, null, set("every", "Every track fades in and out")),
    el("span", { class: "soft" }, "Pressed into the MP3 and FLAC. Each track can have its own too."));
}

/* A track's own fades, on its row. A fade the album already gives it shows as the "off" choice. */
function trackFades(job, t) {
  const eff = (job.fade_at && job.fade_at[t.id]) || [0, 0];
  const own = (key) => t[key] || 0;
  const from = (k, key) => (eff[k] > own(key) && !own(key) ? `${Math.round(eff[k] * 10) / 10} s (album)` : null);
  const set = (key, words) => (select, s) => edit(select, { do: "fade", id: t.id, [key]: s },
    s ? `Track ${t.number} ${words} over ${s} s` : `Track ${t.number}: its own ${words.replace("fades ", "fade ")} is off`);
  return el("div", { class: "fade-row" },
    fadePick("Fade in", own("fade_in"), from(0, "fade_in"), set("fade_in", "fades in")),
    fadePick("Fade out", own("fade_out"), from(1, "fade_out"), set("fade_out", "fades out")));
}

/* The ramps on the strip: an ink line rising over the fade in and falling over the fade out, with the sound
   above the line veiled, so it reads as quieter. */
function drawFades(g, job, xOf, width, top, bottom) {
  if (!job.fade_at) return;
  job.tracks.forEach((t) => {
    const f = job.fade_at[t.id];
    if (!f) return;
    [[t.start, t.start + f[0], true], [t.end - f[1], t.end, false]].forEach(([a, b, rising]) => {
      if (b - a <= 0 || xOf(b) < 0 || xOf(a) > width) return;
      const x0 = xOf(a), x1 = xOf(b), low = rising ? x0 : x1, high = rising ? x1 : x0;
      g.fillStyle = "rgba(250, 250, 247, .72)";
      g.beginPath(); g.moveTo(low, bottom); g.lineTo(high, top); g.lineTo(low, top); g.closePath(); g.fill();
      g.strokeStyle = "#313D45"; g.lineWidth = 1.5;
      g.beginPath(); g.moveTo(low, bottom); g.lineTo(high, top); g.stroke();
    });
  });
}
