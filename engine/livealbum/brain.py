"""For the brain: Live Album's notes for shakusky's mother, in the shared lesson format
(screenersbear/shakusky-brain docs/lesson-format.md).

- Only short plain words and small values: a direction and seconds, a track type, a title, a setting.
  Never audio, never a link.
- Written to the brain's connected folder on this Mac, only if the brain is installed there. Nothing waits on it.
- Every kind can be switched off in the For the brain view. A switched-off kind writes nothing.
"""
import json
import os
from datetime import datetime, timezone
from pathlib import Path

APP_ID = "live-album"
KINDS = [
    {"id": "cuts", "name": "Cut points you move",
     "says": "When you move a cut: which way, by how many seconds, and what sits on each side of it."},
    {"id": "types", "name": "Song or speech fixes",
     "says": "When you change a track between song, speech, audience or other, add a cut, or join two tracks."},
    {"id": "names", "name": "Titles and tags you pick",
     "says": "The song titles you set, whether they came from the video's page, and the album's artist and genre."},
    {"id": "quality", "name": "Quality settings you change",
     "says": "When you turn a format on or off, or pick a setting other than the one suggested."},
    {"id": "covers", "name": "Cover choices",
     "says": "Whether your cover was a shot from the video, the page's picture or your own."},
]
ACTIONS = {"keep", "cut", "pick", "rate", "change", "move", "add", "remove", "accept", "send", "open", "other"}


def connected_dir():
    if os.environ.get("BRAIN_CONNECTED_DIR"):
        return Path(os.environ["BRAIN_CONNECTED_DIR"])
    if os.name == "nt":
        return Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData/Local") / "shakusky-brain/connected"
    return Path.home() / "Library/Application Support/shakusky-brain/connected"


def now():
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


class Brain:
    def __init__(self, own_folder):
        self.own = Path(own_folder)
        self.own.mkdir(parents=True, exist_ok=True)
        self.switch_file = self.own / "brain-switches.json"
        self.tally_file = self.own / "brain-tally.json"

    # Switches -------------------------------------------------------------
    def switches(self):
        try:
            saved = json.loads(self.switch_file.read_text())
        except (OSError, ValueError):
            saved = {}
        return {k["id"]: bool(saved.get(k["id"], True)) for k in KINDS}   # every kind starts on

    def set_switch(self, kind, on):
        state = self.switches()
        if kind in state:
            state[kind] = bool(on)
            self.switch_file.write_text(json.dumps(state))
            self._write_app_json(state)
        return state

    # Where the brain reads -------------------------------------------------
    def folder(self):
        root = connected_dir()
        if not root.is_dir():
            return None                       # the brain is not on this Mac: write nothing
        here = root / APP_ID
        try:
            here.mkdir(exist_ok=True)
        except OSError:
            return None
        return here

    def _write_app_json(self, state=None):
        here = self.folder()
        if not here:
            return
        state = state or self.switches()
        about = {"id": APP_ID, "name": "Live Album", "popups": "own",
                 "blurb": "Turns concert videos into albums. Notes how you fix its cuts, titles and settings.",
                 "kinds": [{**k, "on": state[k["id"]]} for k in KINDS]}
        try:
            (here / "app.json").write_text(json.dumps(about, indent=1))
        except OSError:
            pass

    def _append(self, name, line):
        here = self.folder()
        if not here:
            return False
        try:
            if not (here / "app.json").exists():
                self._write_app_json()
            with open(here / name, "a", encoding="utf-8") as handle:
                handle.write(json.dumps(line, ensure_ascii=False) + "\n")
            return True
        except OSError:
            return False

    # Recording -------------------------------------------------------------
    def record(self, kind, action, item, context=None):
        """One organic action. Returns True if it was written."""
        if not self.switches().get(kind) or action not in ACTIONS:
            return False
        line = {"v": 1, "at": now(), "app": APP_ID, "kind": kind, "action": action, "item": _short(item, 80)}
        flat = {k: (_short(v, 80) if isinstance(v, str) else v) for k, v in (context or {}).items()
                if isinstance(v, (str, int, float, bool))}
        while flat and len(json.dumps(flat)) > 400:
            flat.pop(next(reversed(flat)))
        if flat:
            line["context"] = flat
        written = self._append("actions.jsonl", line)
        self._remember(line)
        self._log(line)
        return written

    def lesson(self, kind, note_id, text, about=""):
        if not self.switches().get(kind):
            return False
        note = {"v": 1, "at": now(), "kind": "lesson", "id": note_id[:80], "text": _short(text, 240), "topic": kind}
        if about:
            note["about"] = _short(about, 80)
        return self._append("notes.jsonl", note)

    def _log(self, line):
        log = self.own / "brain-recent.jsonl"
        try:
            lines = log.read_text().splitlines()[-49:] if log.exists() else []
            log.write_text("\n".join(lines + [json.dumps(line)]) + "\n")
        except OSError:
            pass

    def recent(self, count=12):
        log = self.own / "brain-recent.jsonl"
        try:
            return [json.loads(l) for l in log.read_text().splitlines()[-count:]][::-1]
        except (OSError, ValueError):
            return []

    def _remember(self, line):
        from . import lessons
        try:
            tally = json.loads(self.tally_file.read_text())
        except (OSError, ValueError):
            tally = {}
        for kind, note_id, text in lessons.update(tally, line):
            self.lesson(kind, note_id, text)
        self.tally_file.write_text(json.dumps(tally))

    def view(self):
        state = self.switches()
        return {"installed": connected_dir().is_dir(), "where": str(connected_dir() / APP_ID),
                "kinds": [{**k, "on": state[k["id"]]} for k in KINDS], "recent": self.recent()}


def _short(text, most):
    text = " ".join(str(text).split())
    return text if len(text) <= most else text[: most - 1] + "…"
