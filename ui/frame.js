/* The window's own frame (docs/DESIGN.md, "The window"). Out of full screen the Mac draws no frame of its own, so
   this page sits behind the app's page and draws the green bar on top and the edge all round. Shrunk past the set
   size (mac/window/Rules.swift) it is the small form: the sleeve with the record sliding out as the work goes
   (frame_words.js says what it shows). Swift says which form it is (wrap.form) and when a show is dragged over it
   (wrap.over); this page tells Swift what its four buttons ask for, where a press moves the window (the bar or the
   sleeve, never a button) and a link pasted on the small form. */
window.LiveAlbumFrame = (() => {
  const ICON = (path) => `<svg viewBox="0 0 15 15" class="ic" aria-hidden="true">` +
    `<circle cx="7.5" cy="7.5" r="6.5"/><path d="${path}"/></svg>`;
  // Close, hide, compact, full screen: the same four, in this order, in every app of his. Compact is an arrow
  // dropping into a small box at the bottom left (Starky picked it, 2026-11-29); full screen is corners out.
  const BUTTONS = [
    { do: "close", word: "Close", path: "M5.2 5.2l4.6 4.6M9.8 5.2l-4.6 4.6" },
    { do: "hide", word: "Hide", path: "M4.8 7.5h5.4" },
    { do: "compact", word: "Compact", small: "Expand", path: "M10.2 4.8l-3 3M7.2 5.8v2h2M4.6 8.4h2.4v2h-2.4v-2" },
    { do: "full", word: "Full screen", path: "M5 8.2V10h1.8M10 6.8V5H8.2" },
  ];
  const FORMS = ["normal", "small", "full"];
  const POLL = 1500;          // how often the frame asks the engine what it is doing, in ms
  const words = window.LiveAlbumFrameWords;
  let form = "normal";
  let timer = null;
  let api = null;
  const $ = (id) => document.getElementById(id);

  function post(message) {
    const to = window.webkit && window.webkit.messageHandlers && window.webkit.messageHandlers.wrap;
    if (to) to.postMessage(message);
  }

  function rect(el) {
    const r = el.getBoundingClientRect();
    return [r.left, r.top, r.width, r.height];
  }

  // Where a press moves the window: the bar, or the small form's sleeve, but never on a button.
  function regions() {
    if (form === "full") return post({ drag: [], keep: [] });
    const keep = [rect($("buttons"))];
    if (form === "small") keep.push(rect($("open")));
    post({ drag: [rect(form === "small" ? $("sleeve") : $("bar"))], keep });
  }

  // A button's word, while the pointer is on it or it has the focus.
  function say(word) {
    $("word").textContent = word;
    $("small-word").textContent = word;
  }

  const wordFor = (b) => (form === "small" && b.small) || b.word;

  function build() {
    const group = $("buttons");
    for (const b of BUTTONS) {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "wb";
      button.dataset.do = b.do;
      button.innerHTML = ICON(b.path);
      button.setAttribute("aria-label", b.word);
      button.addEventListener("click", () => post({ do: b.do }));
      button.addEventListener("mouseenter", () => say(wordFor(b)));
      button.addEventListener("focus", () => say(wordFor(b)));
      button.addEventListener("mouseleave", () => say(""));
      button.addEventListener("blur", () => say(""));
      group.appendChild(button);
    }
    // The line under the name opens the normal window: titles, tags and the cover are named there.
    $("open").addEventListener("click", () => post({ do: "compact" }));
    // A link pasted while the small form has the keyboard: the app's page takes it, as a drop.
    document.addEventListener("paste", (e) => {
      if (form !== "small") return;
      const text = (e.clipboardData && e.clipboardData.getData("text")) || "";
      if (/^\s*https?:\/\//m.test(text)) post({ do: "paste", text });
      e.preventDefault();
    });
  }

  function show(job) {
    $("bar-words").textContent = words.barWords(job);
    const small = words.smallWords(job);
    $("open").textContent = small.caption;
    $("track").hidden = small.fill === null;
    $("fill").style.width = `${Math.round((small.fill || 0) * 100)}%`;
    // The record, 0 (just peeking) to 1 (as far out as the sleeve lets it).
    $("record").style.setProperty("--slide", `${(16 + 18 * small.out).toFixed(1)}%`);
  }

  async function ask() {
    timer = null;
    try {
      show(await api("/api/job"));
    } catch (err) {
      // The engine is busy or not up yet: the last words stay until it answers again.
    }
    if (!timer) timer = setTimeout(ask, POLL);
  }

  function setForm(name) {
    form = FORMS.includes(name) ? name : "normal";
    document.documentElement.dataset.form = form;
    const holder = form === "small" ? $("small-buttons") : $("bar-buttons");
    const group = $("buttons");
    if (group.parentNode !== holder) holder.appendChild(group);
    for (const b of BUTTONS) group.querySelector(`[data-do="${b.do}"]`).setAttribute("aria-label", wordFor(b));
    say("");
    regions();
  }

  // A show dragged over the small form: it shows it will take it.
  function over(on) {
    $("small").dataset.over = on ? "yes" : "";
  }

  function init(options) {
    api = options.api;
    build();
    window.wrap = { form: setForm, over };
    window.addEventListener("resize", regions);
    setForm(document.documentElement.dataset.form);
    post({ do: "ready" });
    ask();
  }

  return { init, BUTTONS, POLL, show, form: () => form };
})();
