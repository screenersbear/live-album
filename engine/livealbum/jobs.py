"""One album at a time, worked in the background so the window never freezes.

Stages: fetch (link) or copy (file) → listen → cuts → setlist (waits for him) → press → tags → check → done.
"""
import json
import shutil
import threading
import time
import traceback
from pathlib import Path

from . import album, analyze, cover, edits, export, fetch, quality, settings, tags, thermal, verify

STAGE_WORDS = {
    "fetch": "Pulling the sound from the link",
    "copy": "Making a working copy of every sample",
    "listen": "Listening for songs, talk and crowd",
    "cuts": "Placing each cut between songs",
    "covers": "Taking cover shots from the video",
    "setlist": "Ready for you",
    "press": "Pressing the files",
    "tags": "Writing titles, tags and cover",
    "check": "Checking every file against the source",
    "done": "Done",
    "failed": "Stopped with a problem",
    "stopped": "Stopped",
    "cool": "Paused while the Mac cools down",
}


class Job:
    def __init__(self, source, home, brain=None):
        self.source = str(source).strip()
        self.id = time.strftime("%Y%m%d-%H%M%S")
        self.work = Path(home) / "work" / self.id
        self.brain = brain
        self.stage, self.fraction, self.message = "fetch", None, ""
        self.data, self.meta, self.album, self.covers = None, {}, {}, []
        self.suggested, self.result = None, None
        self.cover_pick, self.started = None, time.time()
        self._stop = threading.Event()
        self.lock = threading.RLock()

    # Running ---------------------------------------------------------------
    def stop(self):
        self._stop.set()

    def stopped(self):
        return self._stop.is_set()

    def _report(self, stage, fraction=None):
        self.stage, self.fraction = stage, fraction

    def _cool(self):
        if thermal.heavy():
            was = self.stage
            self.stage = "cool"
            thermal.wait_until_cool(say=lambda _: None)
            self.stage = was

    def start(self):
        threading.Thread(target=self._prepare, daemon=True).start()
        return self

    def _prepare(self):
        try:
            self.work.mkdir(parents=True, exist_ok=True)
            if fetch.looks_like_link(self.source):
                url = self.source if "://" in self.source else "https://" + self.source
                self._report("fetch", None)
                path, self.meta = fetch.download_audio(url, self.work / "download",
                                                       lambda f, _=None: self._report("fetch", f), self.stopped)
            else:
                path = Path(self.source).expanduser()
                if not path.is_file():
                    raise RuntimeError("That file can't be found.")
                self.meta = fetch.file_meta(path)
            self.album = album.guess(self.meta)
            self.data = analyze.analyze(path, self.meta, self.work, settings.load(), self._report, self.stopped,
                                        self._cool)
            self.suggested = quality.suggest(self.data["info"])
            self._report("covers", None)
            video = self.meta.get("frames_url") or (str(path) if self.data["info"]["has_video"] else None)
            self.covers = cover.candidates(self.work, self.data["tracks"], video, self.meta.get("thumbnail_file"))
            self.cover_pick = self.covers[0]["id"] if self.covers else None
            self._report("setlist", 1.0)
        except (fetch.Cancelled, InterruptedError):
            self._report("stopped")
        except Exception as error:  # shown to him in plain words, full detail kept in the log
            self._fail(error)

    def _fail(self, error):
        self.message = str(error) or error.__class__.__name__
        (self.work / "problem.txt").parent.mkdir(parents=True, exist_ok=True)
        (self.work / "problem.txt").write_text(traceback.format_exc())
        self._report("failed")

    # Edits on the setlist screen ------------------------------------------
    def edit(self, change):
        if self.stage != "setlist":
            raise ValueError("The setlist isn't ready yet.")
        with self.lock:
            what = change.get("do")
            if what == "move":
                edits.move_cut(self.data, int(change["index"]), float(change["seconds"]), self.brain)
            elif what == "add":
                edits.add_cut(self.data, float(change["seconds"]), self.brain)
            elif what == "join":
                edits.join(self.data, int(change["index"]), self.brain)
            elif what == "type":
                edits.set_type(self.data, change["id"], change["type"], change.get("label", ""), self.brain)
            elif what == "title":
                edits.set_title(self.data, change["id"], change.get("title", ""))
            elif what == "keep":
                edits.set_keep(self.data, change["id"], change.get("keep", True))
            else:
                raise ValueError("Unknown change.")

    def add_cover(self, picture):
        made = cover.own(self.work, picture)
        if not made:
            raise ValueError("That picture can't be opened.")
        self.covers += made
        self.cover_pick = made[0]["id"]
        return made[0]

    # Pressing -------------------------------------------------------------
    def make(self, details, formats, cover_id):
        if self.stage != "setlist":
            raise ValueError("The setlist isn't ready yet.")
        self.album = {**self.album, **{k: str(v).strip()[:200] for k, v in details.items() if k in self.album}}
        self.cover_pick = cover_id if any(c["id"] == cover_id for c in self.covers) else None
        chosen = _merge_formats(self.suggested, formats)
        if not any(chosen[f]["on"] for f in ("flac", "mp3", "original")):
            raise ValueError("Pick at least one format.")
        self._report("press", 0.0)
        threading.Thread(target=self._press, args=(chosen,), daemon=True).start()

    def _press(self, chosen):
        try:
            keep_extras = settings.load()["keep_banter"]
            for t in self.data["tracks"]:
                if not keep_extras and t["type"] in ("banter", "crowd"):
                    t["keep"] = False
            folder = _free_folder(export.album_folder(settings.load()["output"], self.album))
            files, pressed = export.press(self.data, self.album, chosen, folder,
                                          lambda f: self._report("press", f), self.stopped)
            self._report("tags", None)
            art = next((c["file"] for c in self.covers if c["id"] == self.cover_pick), None)
            tags.tag_all(files, pressed, self.album, art)
            if art:
                shutil.copyfile(art, folder / "cover.jpg")
            self._report("check", None)
            checks = verify.check_album(files, pressed, self.data)
            self.result = {"folder": str(folder), "files": {k: [Path(p).name for p in v] for k, v in files.items()},
                           "tracks": len(pressed), "checks": checks, "all_ok": all(c["ok"] for c in checks),
                           "seconds": round(time.time() - self.started),
                           "gain_db": self.data.get("gain_db", 0.0), "formats": _format_words(chosen)}
            (folder / "Quality check.txt").write_text(_check_text(self.result, self.data))
            self._tell_brain(chosen, pressed)
            self._report("done", 1.0)
        except InterruptedError:
            self._report("stopped")
        except Exception as error:
            self._fail(error)

    def _tell_brain(self, chosen, pressed):
        if not self.brain:
            return
        for fmt, change in quality.changes(self.suggested, chosen):
            self.brain.record("quality", "change", f"{fmt} {change}")
        for t in pressed:
            if t["type"] == "song" and t.get("title_from") in ("page", "typed"):
                self.brain.record("names", "pick", t["title"],
                                  {"field": "title", "from": t.get("title_from") or "typed"})
        if self.album.get("genre"):
            self.brain.record("names", "pick", self.album["genre"], {"field": "genre"})
        pick = (self.cover_pick or "")
        if pick:
            self.brain.record("covers", "pick", "thumb" if pick == "thumb" else "own" if pick.startswith("own")
                              else "shot")

    # Showing --------------------------------------------------------------
    def view(self):
        out = {"id": self.id, "source": self.source, "stage": self.stage, "fraction": self.fraction,
               "words": STAGE_WORDS.get(self.stage, ""), "message": self.message, "album": self.album,
               "page_title": self.meta.get("title", ""), "result": self.result,
               "covers": [{"id": c["id"], "from": c["from"]} for c in self.covers], "cover": self.cover_pick}
        if self.data:
            d = self.data
            out.update({"about": d["about"], "duration": d["duration"], "listener": d["listener"],
                        "titles_from_page": d["titles_from_page"], "listed": d["listed"], "peaks": d["peaks"],
                        "scores": d["scores"], "suggested": self.suggested, "mp3_choices": quality.MP3_CHOICES,
                        "genres": tags.GENRES,
                        "tracks": [_public(t) for t in d["tracks"]]})
        return out


def _public(t):
    keys = ("id", "number", "type", "start", "end", "title", "title_from", "check", "keep", "segue", "label")
    return {k: t.get(k) for k in keys}


def _merge_formats(suggested, asked):
    out = json.loads(json.dumps(suggested))
    for fmt in ("flac", "mp3", "original"):
        for key, value in (asked or {}).get(fmt, {}).items():
            if key in ("on", "bits", "mode", "custom"):
                out[fmt][key] = value
    out["flac"]["bits"] = 16 if int(out["flac"]["bits"]) == 16 else 24
    if not out["original"].get("available"):
        out["original"]["on"] = False
    return out


def _format_words(chosen):
    out = []
    if chosen["flac"]["on"]:
        out.append(f"FLAC {chosen['flac']['bits']}-bit, {chosen['flac']['rate'] / 1000:g} kHz")
    if chosen["mp3"]["on"]:
        mode = chosen["mp3"]["mode"]
        name = chosen["mp3"].get("custom") if mode == "other" else next(
            c["name"] for c in quality.MP3_CHOICES if c["id"] == mode)
        out.append(f"MP3 {name}")
    if chosen["original"]["on"]:
        out.append(f"Original ({chosen['original']['ext']})")
    return out


def _free_folder(folder):
    """Never write over an album that is already there: add (2), (3)…"""
    candidate, n = folder, 2
    while candidate.exists() and any(candidate.iterdir()):
        candidate = folder.with_name(f"{folder.name} ({n})")
        n += 1
    candidate.mkdir(parents=True, exist_ok=True)
    return candidate


def _check_text(result, data):
    lines = [f"Quality check for {Path(result['folder']).name}", f"Source: {data['about']}",
             "Made: " + ", ".join(result["formats"])]
    if result["gain_db"]:
        lines.append(f"The source's sound went over full scale, so the album was lowered by "
                     f"{-result['gain_db']:.1f} dB to keep every peak.")
    lines.append("")
    for c in result["checks"]:
        lines.append(f"{'PASS' if c['ok'] else 'LOOK'}  {c['format'].upper():8} {c['file']}: {c['says']}")
    return "\n".join(lines) + "\n"
