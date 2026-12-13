"""The app's engine room: a small web server only this computer can reach.

The Mac window (mac/LiveAlbum.swift) starts this, reads the first line it prints and shows the page. On Windows the
app's own window (winapp.py) runs it in the same program, and hands it the PC's own pickers (SHELL).
Every request carries the secret token from that line, so no other app or website can use it.
"""
import json
import os
import platform
import re
import secrets
import subprocess
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from . import brain as brain_mod
from . import extract, fetch, habits, jobs, projects, settings, waveform, words

UI = os.environ.get("LIVEALBUM_UI") or os.path.join(os.path.dirname(__file__), "..", "..", "ui")
TYPES = {".html": "text/html; charset=utf-8", ".css": "text/css", ".js": "text/javascript", ".svg": "image/svg+xml",
         ".png": "image/png", ".ttf": "font/ttf", ".woff2": "font/woff2", ".jpg": "image/jpeg", ".wav": "audio/wav"}
TOKEN = os.environ.get("LIVEALBUM_TOKEN") or secrets.token_urlsafe(24)
STATE = {"job": None, "closing": False, "picking": 0}   # closing: restarting into an update, so no show starts;
#                                                       picking: Open panels up right now
# What the window that runs the engine can do for it: "choose" (kind -> paths or None), "show" (place -> None).
SHELL = {}
LOCK = threading.Lock()
RESTARTING = "Live Album is restarting into its new version. Try again in a moment."
BRAIN = None


def brain():
    global BRAIN
    if BRAIN is None:
        BRAIN = brain_mod.Brain(settings.support())
    return BRAIN


def job():
    current = STATE["job"]
    if not current:
        raise ValueError("Start with a link or a file.")
    return current


def _choose(kind):
    """The computer's own Open panel, so he never types a path."""
    if SHELL.get("choose"):
        with LOCK:
            STATE["picking"] += 1        # the update restart waits for an open panel
        try:
            return SHELL["choose"](kind)
        finally:
            with LOCK:
                STATE["picking"] -= 1
    if platform.system() != "Darwin":
        return None
    prompts = {
        "video": 'set picked to choose file with prompt "Pick a concert video or recording, or several parts of one '
                 'show" with multiple selections allowed\nset out to ""\nrepeat with f in picked\n'
                 'set out to out & POSIX path of f & linefeed\nend repeat\nreturn out',
        "picture": 'POSIX path of (choose file with prompt "Pick a cover picture" of type {"public.image"})',
        "folder": 'POSIX path of (choose folder with prompt "Pick where albums go")',
    }
    result = subprocess.run(["osascript", "-e", prompts[kind]], capture_output=True, text=True)
    lines = [line.strip() for line in result.stdout.splitlines() if line.strip()]
    if kind == "video":
        # Several parts come back in name order, counting numbers as numbers: part 2 before part 10.
        return sorted(lines, key=lambda p: [int(x) if x.isdigit() else x.lower() for x in re.split(r"(\d+)", p)]) or None
    return lines[0] if lines else None


def _reveal():
    """Show the finished album in Finder (File Explorer on Windows). Only the album this app just made."""
    result = job().result
    if not result or not os.path.isdir(result["folder"]):
        return False
    if platform.system() == "Darwin":
        subprocess.run(["open", result["folder"]])
    elif os.name == "nt":
        os.startfile(result["folder"])  # noqa: S606 - his own album folder, made by this app
    return True


def _post(route, body):
    if route == "/api/start":
        sources = body.get("sources") or [body.get("source", "")]
        sources = [str(s).strip() for s in sources if str(s).strip()] if isinstance(sources, list) else []
        if not sources:
            raise ValueError("Paste a link or drop a file.")
        queue = [{"url": str(e.get("url", "")), "title": str(e.get("title", ""))[:200],
                  "duration": float(e.get("duration") or 0)} for e in (body.get("queue") or [])
                 if isinstance(e, dict) and fetch.looks_like_link(str(e.get("url", "")))]
        info = body.get("queue_info") if isinstance(body.get("queue_info"), dict) else {}
        with LOCK:
            if STATE["closing"]:
                raise ValueError(RESTARTING)
            if STATE["job"] and STATE["job"].stage not in ("setlist", "done", "failed", "stopped"):
                STATE["job"].stop()
            typed = str(body.get("setlist") or "")[:20000].strip()
            STATE["job"] = jobs.Job(sources, settings.support(), brain(), queue, info, typed).start()
        return job().view()
    if route == "/api/playlist":
        keep = body.get("keep")
        job().choose(str(body.get("how", "one")), keep if isinstance(keep, list) else None)
        return job().view()
    if route == "/api/stop":
        job().stop()
        return {"ok": True}
    if route == "/api/clear":
        with LOCK:
            if STATE["job"]:
                STATE["job"].stop()
            STATE["job"] = None
        return {"stage": "idle"}
    if route == "/api/edit":
        job().edit(body)
        return job().view()
    if route == "/api/undo":
        job().step_back(forward=bool(body.get("redo")))
        return job().view()
    if route == "/api/setlist":
        job().import_setlist(body.get("text", ""))
        return job().view()
    if route == "/api/cover":
        picked = body.get("path") or _choose("picture")
        if not picked:
            return {"picked": None}
        made = job().add_cover(picked)
        return {"picked": made["id"], **job().view()}
    if route == "/api/cover/crop":
        made = job().crop_cover(body.get("id", ""), body.get("zoom", 1), body.get("x", 0), body.get("y", 0))
        return {"picked": made["id"], **job().view()}
    if route == "/api/make":
        job().make(body.get("album", {}), body.get("formats", {}), body.get("cover"), body.get("level", "off"),
                   body.get("replace", True))
        return job().view()
    if route == "/api/fix":
        job().back_to_edit()
        return job().view()
    if route == "/api/project/open":
        with LOCK:
            if STATE["closing"]:
                raise ValueError(RESTARTING)
            if STATE["job"] and STATE["job"].stage not in ("setlist", "done", "failed", "stopped"):
                STATE["job"].stop()
            STATE["job"] = jobs.Job.reopen(str(body.get("id", "")), settings.support(), brain())
        return job().view()
    if route == "/api/project/remove":
        current = STATE["job"].work if STATE["job"] else None
        projects.remove(settings.support(), str(body.get("id", "")), current)
        return {"projects": projects.listing(settings.support())}
    if route == "/api/show":          # Live Album opened again on Windows (start.pyw): bring this window up
        if SHELL.get("show"):
            SHELL["show"](body.get("place"))
        return {"ok": bool(SHELL.get("show"))}
    if route == "/api/choose":
        return {"picked": _choose(body.get("kind", "video"))}
    if route == "/api/open":
        return {"ok": _reveal()}
    if route == "/api/settings":
        return {**settings.save(body), "habits": habits.lines()}
    if route == "/api/habits":                       # "Forget what it learned"
        if body.get("forget"):
            habits.forget()
        return {"habits": habits.lines()}
    if route == "/api/brain":
        brain().set_switch(body.get("kind", ""), bool(body.get("on")))
        return brain().view()
    return None


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def _send(self, code, data, kind="application/json"):
        body = data if isinstance(data, bytes) else json.dumps(data).encode()
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _allowed(self, query):
        given = self.headers.get("X-Token") or (query.get("t") or [""])[0]
        return secrets.compare_digest(given, TOKEN)

    def do_GET(self):
        url = urlparse(self.path)
        query = parse_qs(url.query)
        if url.path.startswith("/api/") or url.path.startswith("/media/"):
            if not self._allowed(query):
                return self._send(403, {"error": "Not allowed"})
            try:
                return self._get(url.path, query)
            except ValueError as err:
                return self._send(400, {"error": str(err)})
        name = "index.html" if url.path in ("/", "") else url.path.lstrip("/")
        full = os.path.realpath(os.path.join(UI, name))
        if not full.startswith(os.path.realpath(UI)) or not os.path.isfile(full):
            return self._send(404, b"Not found", "text/plain")
        with open(full, "rb") as handle:
            self._send(200, handle.read(), TYPES.get(os.path.splitext(full)[1], "application/octet-stream"))

    def _get(self, path, query):
        if path == "/api/job":
            return self._send(200, STATE["job"].view() if STATE["job"] else {"stage": "idle"})
        if path == "/api/problem":
            return self._send(200, {"text": STATE["job"].problem() if STATE["job"] else ""})
        if path == "/api/settings":
            return self._send(200, {**settings.load(), "mac": platform.system() == "Darwin",
                                    "os": "windows" if os.name == "nt" else "mac" if platform.system() == "Darwin" else "other",
                                    "can_pick": platform.system() == "Darwin" or bool(SHELL.get("choose")), "habits": habits.lines(),
                                    "words_ready": words.available()})
        if path == "/api/brain":
            return self._send(200, brain().view())
        if path == "/api/projects":
            return self._send(200, {"projects": projects.listing(settings.support()),
                                    "open": STATE["job"].id if STATE["job"] else None})
        if path == "/api/level":
            if not job().data:
                raise ValueError("Not ready yet.")
            return self._send(200, job().level_advice())
        if path == "/api/peaks":
            data = job().data
            if not data:
                raise ValueError("Not ready yet.")
            start, end = float(query.get("from", ["0"])[0]), float(query.get("to", ["0"])[0])
            bars = int(float(query.get("bars", ["1200"])[0]))
            return self._send(200, waveform.window_peaks(data["listen"], start, min(end, data["duration"]), bars))
        if path == "/media/listen":
            data = job().data
            if not data:
                raise ValueError("Not ready yet.")
            start = max(0.0, float(query.get("from", ["0"])[0]))
            seconds = min(30.0, max(0.5, float(query.get("for", ["6"])[0])))
            with tempfile.TemporaryDirectory() as folder:
                out = extract.preview(data["master"], start, seconds, os.path.join(folder, "listen.wav"))
                with open(out, "rb") as handle:
                    return self._send(200, handle.read(), "audio/wav")
        if path == "/media/cover":
            wanted = query.get("id", [""])[0]
            size = {"small": "small", "full": "full"}.get(query.get("size", [""])[0], "file")
            for c in job().covers:
                if c["id"] == wanted:
                    with open(c.get(size) or c["file"], "rb") as handle:
                        return self._send(200, handle.read(), "image/jpeg")
            return self._send(404, {"error": "No such cover"})
        return self._send(404, {"error": "Not found"})

    def do_POST(self):
        url = urlparse(self.path)
        if not self._allowed(parse_qs(url.query)):
            return self._send(403, {"error": "Not allowed"})
        try:
            length = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(length) or b"{}")
            result = _post(url.path, body)
        except (ValueError, KeyError) as err:
            return self._send(400, {"error": str(err) or "That didn't work."})
        except Exception as err:
            return self._send(500, {"error": str(err) or err.__class__.__name__})
        if result is None:
            return self._send(404, {"error": "Not found"})
        self._send(200, result)


def make(port=0):
    """The server and the address its page opens at (token included)."""
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    return server, f"http://127.0.0.1:{server.server_address[1]}/?t={TOKEN}"


def serve(port=0):
    server, url = make(port)
    print(f"READY {url}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    serve(int(sys.argv[1]) if len(sys.argv) > 1 else 0)
