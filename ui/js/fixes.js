/* The fixes under each track on the setlist screen: talking riding on a song, a "song" that sounds like talking,
   joining a track with the one before or after, and splitting it back as first found. */
function short(t) {
  const name = t.title || `track ${t.number}`;
  return name.length > 22 ? name.slice(0, 21) + "…" : name;
}

function named(t) {
  return `${t.number}. ${short(t)}`;
}

/* Talking that rides on a song: where it is, a listen, and one tap to move it to the neighbouring track
   or lift it out into its own Speech track. */
function talkLine(job, i, where) {
  const t = job.tracks[i];
  const [from, to] = where === "end" ? [t.talk_at, t.end] : [t.start, t.talk_until];
  const said = where === "end"
    ? `${clock(to - from)} of talking on the end, from ${clock(from)}`
    : `${clock(to - from)} of talking at the start, up to ${clock(to)}`;
  const key = `talk:${t.id}:${where}`;
  const hear = playButton(key, "Hear the talk");
  hear.addEventListener("click", () => ShowPlay.toggleFor(key, from, to, `Playing the talking on ${short(t)}`));
  const look = el("button", { class: "ring small", type: "button", title: "Scroll up to the strip, zoomed in on the talking" },
    icon("zoom"), "See in timeline");
  look.addEventListener("click", () => { flash(look); seeInTimeline(job, from, to, [from, to], `The talking on ${short(t)}`); });
  const other = job.tracks[where === "end" ? i + 1 : i - 1];
  const buttons = [hear, look];
  if (other) {
    const move = el("button", { class: "ring small talk-move", type: "button" },
      where === "end" ? null : icon("back"), `Move onto ${short(other)}`, where === "end" ? icon("next") : null);
    move.addEventListener("click", () => edit(move, { do: "move_talk", id: t.id },
      `Talking moved from track ${t.number} onto ${where === "end" ? "the start" : "the end"} of ${short(other)}`));
    buttons.push(move);
  }
  const split = el("button", { class: "ring small", type: "button" }, icon("cut"), "Its own track");
  split.addEventListener("click", () => edit(split, { do: "split_talk", id: t.id, where },
    `The talking is its own Speech track now`));
  buttons.push(split);
  return el("div", { class: "talk-line" }, el("span", { class: "talk-said" }, icon("talk"), el("span", {}, said)),
    el("div", { class: "btn-row" }, buttons));
}

/* Join with the track before or after, saying which track and which name stays. A song always keeps its name
   (talk or applause rides on it); otherwise the track you join onto keeps its name. */
function joinLine(job, i) {
  const t = job.tracks[i], before = job.tracks[i - 1], after = job.tracks[i + 1];
  const button = (other, onto) => {
    const mine = t.type === "song" && other.type !== "song";
    const words = mine ? `Add ${named(other)} to this` : `Join onto ${named(other)}`;
    const b = el("button", { class: "ring small join-btn", type: "button",
      title: mine ? `${short(other)} becomes part of ${short(t)}` : `This track becomes part of ${short(other)}, which keeps its name` },
      onto === "before" ? icon("back") : null, words, onto === "after" ? icon("next") : null);
    b.addEventListener("click", () => edit(b, { do: "attach", id: t.id, onto }, mine
      ? `${short(other)} is now part of ${short(t)}`
      : `Track ${t.number} joined onto ${onto === "before" ? "the end" : "the start"} of ${short(other)}`));
    return b;
  };
  const buttons = [before ? button(before, "before") : null, after ? button(after, "after") : null];
  if (t.first_parts >= 2) {
    const back = el("button", { class: "ring small", type: "button", title: "Put back the cuts first found inside this track" },
      icon("cut"), `Split back into ${t.first_parts}`);
    back.addEventListener("click", () => edit(back, { do: "split_back", id: t.id },
      `Track ${t.number} split back into the ${t.first_parts} tracks first found`));
    buttons.push(back);
  }
  return el("div", { class: "talk-line attach" },
    el("span", { class: "talk-said soft" }, t.type === "song" ? "Join with" : "Belongs with a song?"),
    el("div", { class: "btn-row" }, buttons), trackFades(job, t));
}

/* A track the listener called a song that is mostly talking: say so, with one tap to make it Speech. With a
   setlist in, its title moves on to the next song. */
function talkyLine(job, i) {
  const t = job.tracks[i];
  const hear = playButton(`track:${t.id}`, "Hear it");
  hear.addEventListener("click", () => ShowPlay.toggleFor(`track:${t.id}`, t.start, t.end, `Playing ${named(t)}`));
  const fix = el("button", { class: "ring small", type: "button" }, icon("talk"), "Make it Speech");
  const moves = t.title_from === "setlist";
  fix.addEventListener("click", () => edit(fix, { do: "type", id: t.id, type: "banter", label: "" },
    moves ? `Track ${t.number} is Speech now, and the setlist titles moved along` : `Track ${t.number} is Speech now`));
  return el("div", { class: "talk-line talky" },
    el("span", { class: "talk-said" }, icon("talk"),
      el("span", {}, moves ? "Sounds more like talking. Make it Speech and its title moves to the next song."
        : "Sounds more like talking than a song.")),
    el("div", { class: "btn-row" }, hear, fix));
}

/* A play button that knows what it plays (`key`), so it shows Stop while that is playing, even after the list redraws. */
function playButton(key, words, attrs) {
  const extra = (attrs && attrs.class) || "";
  const mine = ShowPlay.playing() && ShowPlay.key === key;
  return el("button", { type: "button", ...attrs, class: `ring small ${extra}${mine ? " pressed" : ""}`, "data-play": key,
    "data-words": words, "data-title": (attrs && attrs.title) || "" }, icon(mine ? "stop" : "play", "fill"), words ? el("span", { class: "play-words" }, mine ? "Stop" : words) : null);
}

/* "See in timeline": up to the strip, zoomed to this stretch, with it shaded in mango until the strip is clicked.
   His ask, Nov 30: "a 'see in timeline' option ... to see where a clip lands". */
function seeInTimeline(job, a, b, shade, said) {
  const pad = Math.max(2, (b - a) * 0.08);
  LA.highlight = shade || (b - a > 9 ? [a, b] : null);
  LA.playhead = a;
  setWaveView(job, a - pad, b - a + 2 * pad);
  document.querySelector(".wave")?.scrollIntoView({ block: "center", behavior: "smooth" });
  stamp(`${said} on the strip`);
}

function seeLink(job, a, b, what) {
  const link = el("button", { class: "text-link see-link", type: "button", title: `Scroll up to the strip, zoomed in on ${what}` },
    "See in timeline");
  link.addEventListener("click", () => seeInTimeline(job, a, b, [a, b], what[0].toUpperCase() + what.slice(1)));
  return link;
}
