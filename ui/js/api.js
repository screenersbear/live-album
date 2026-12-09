/* Talking to the engine, and the small helpers every screen shares. */
const TOKEN = new URLSearchParams(location.search).get("t") || "";
const LA = { job: null, screen: "", draft: {} };
/* Mac or PC: the Windows window opens this page with host=windows, so words and keys match the computer. */
const ON_PC = new URLSearchParams(location.search).get("host") === "windows";
const MACHINE = ON_PC ? "PC" : "Mac";
const byMachine = (mac, pc) => (ON_PC ? pc : mac);
/* A folder as this computer writes it: on a PC, "~/Music/Live Album" reads "Music\\Live Album" (in his own folder). */
const folderName = (path) => (ON_PC && path ? path.replace(/^~[\\/]/, "").replace(/\//g, "\\") : path);

async function api(path, body) {
  const options = { headers: { "X-Token": TOKEN } };
  if (body !== undefined) {
    options.method = "POST";
    options.headers["Content-Type"] = "application/json";
    options.body = JSON.stringify(body);
  }
  const res = await fetch(path, options);
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.error || "That didn't work.");
  return data;
}

function media(path, params) {
  const q = new URLSearchParams({ ...params, t: TOKEN });
  return `${path}?${q}`;
}

/* Every click gets an answer: a word in the stamp slot, and a flash on the button pressed. */
let stampTimer = null;
function stamp(text, bad) {
  const s = document.getElementById("stamp");
  s.textContent = text;
  s.classList.toggle("bad", !!bad);
  s.classList.add("on");
  clearTimeout(stampTimer);
  stampTimer = setTimeout(() => s.classList.remove("on"), bad ? 6000 : 2600);
}

function flash(button) {
  if (!button || !button.classList) return;
  button.classList.add("pressed");
  setTimeout(() => button.classList.remove("pressed"), 380);
}

/* Run an action from a click: flash, call, then say what happened (or what went wrong). */
async function act(button, work, said) {
  flash(button);
  if (button) button.disabled = true;
  try {
    const out = await work();
    if (said) stamp(typeof said === "function" ? said(out) : said);
    return out;
  } catch (err) {
    stamp(err.message, true);
    return null;
  } finally {
    if (button) button.disabled = false;
  }
}

function el(tag, attrs, ...kids) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v === false || v === null || v === undefined) continue;
    if (k === "class") node.className = v;
    else if (k.startsWith("on")) node.addEventListener(k.slice(2), v);
    else if (k === "html") node.innerHTML = v;
    else node.setAttribute(k, v === true ? "" : v);
  }
  for (const kid of kids.flat()) {
    if (kid === null || kid === undefined || kid === false) continue;
    node.append(kid.nodeType ? kid : document.createTextNode(kid));
  }
  return node;
}

function icon(name, extra) {
  const ns = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(ns, "svg");
  svg.setAttribute("class", "icon" + (extra ? " " + extra : ""));
  svg.setAttribute("aria-hidden", "true");
  const use = document.createElementNS(ns, "use");
  use.setAttribute("href", "#i-" + name);
  svg.append(use);
  return svg;
}

function clock(seconds, fine) {
  const s = Math.max(0, seconds || 0);
  const h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60), sec = s % 60;
  const rest = fine ? sec.toFixed(2).padStart(5, "0") : String(Math.floor(sec)).padStart(2, "0");
  return (h ? `${h}:${String(m).padStart(2, "0")}` : `${m}`) + ":" + rest;
}

/* Listening: play a stretch of the master. A second press stops it. */
const Player = {
  playing: null,
  play(button, from, seconds, label) {
    const audio = document.getElementById("player");
    if (this.playing === button) { this.stop(); stamp("Stopped"); return; }
    this.stop();
    audio.src = media("/media/listen", { from: Math.max(0, from).toFixed(3), for: seconds.toFixed(2) });
    audio.play().then(() => stamp(label || "Playing")).catch(() => stamp("Couldn't play that.", true));
    this.playing = button;
    if (button) button.classList.add("pressed");
    audio.onended = () => this.stop();
  },
  stop() {
    if (typeof ShowPlay !== "undefined") ShowPlay.stop();     // one thing plays at a time
    const audio = document.getElementById("player");
    audio.pause();
    if (this.playing) this.playing.classList.remove("pressed");
    this.playing = null;
  },
};

const TYPE_WORDS = { song: "Song", banter: "Speech", crowd: "Audience", other: "Other" };
const TYPE_ICONS = { song: "disc", banter: "talk", crowd: "crowd", other: "other" };
