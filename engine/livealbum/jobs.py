"""One album at a time, worked in the background so the window never freezes.

Stages: read (a link: is it a playlist?) → choose (a playlist: one album or one per video, waits for him) →
fetch (links) → join (several parts) or copy (one) → listen → cuts → covers → setlist (waits for him) →
press → tags → check → done.
"""
import copy
import os
import json
import shutil
import sys
import threading
import time
import traceback
from pathlib import Path

from .problems import Plain, words_for
from . import reflow, setlist_import
from . import album, analyze, cover, edits, export, fades, fetch, habits, projects, joins, level, probe, quality, settings, setlist, tags, thermal, verify

MACHINE = "PC" if os.name == "nt" else "Mac"
STAGE_WORDS = {
    "read": "Reading the link",
    "choose": "One album, or one per video?",
    "fetch": "Pulling the sound from the link",
    "join": "Joining the parts end to end",
    "copy": "Making a working copy of every sample",
    "listen": "Listening for songs, talk and crowd",
    "cuts": "Placing each cut between songs",
    "words": f"Writing down what's said between songs, on this {MACHINE}",
    "covers": "Taking cover shots from the video",
    "setlist": "Ready for you",
    "press": "Pressing the files",
    "tags": "Writing titles, tags and cover",
    "check": "Checking every file against the source",
    "done": "Done",
    "failed": "Stopped with a problem",
    "stopped": "Stopped",
    "cool": f"Paused while the {MACHINE} cools down",
}


MOST_PARTS = 20


class Job:
    def __init__(self, sources, home, brain=None, queue=None, queue_info=None, setlist_first=""):
        sources = [sources] if isinstance(sources, str) else list(sources or [])
        sources = [str(s).strip() for s in sources if str(s).strip()]
        self.sources, seen, repeats = [], {}, []
        for s in sources:                 # the same video twice is one part
            key = fetch.part_key(s)
            if key in seen:
                repeats.append((len(self.sources) + len(repeats) + 1, seen[key]))
                continue
            seen[key] = len(self.sources) + 1
            self.sources.append(s)
        self.sources = self.sources[:MOST_PARTS]
        if not self.sources:
            raise ValueError("Paste a link or drop a file.")
        self.source = self.sources[0]
        self.playlist, self.choice, self._chosen = None, None, threading.Event()
        self.queue, self.queue_info = list(queue or []), dict(queue_info or {})
        self.part_at, self.joins = None, []
        self.id = time.strftime("%Y%m%d-%H%M%S")
        self.work = Path(home) / "work" / self.id
        self.brain = brain
        self.stage, self.fraction, self.message = "fetch", None, ""
        self.setlist_note = ""
        self.undo, self.redo, self.undo_note = [], [], ""   # every fix on the setlist screen can be taken back
        self.note = " ".join(f"Part {n} was the same video as part {m}, so it was left out." for n, m in repeats)
        self.data, self.meta, self.album, self.covers = None, {}, {}, []
        self.suggested, self.result = None, None
        self.cover_pick, self.started = None, time.time()
        self._stop = threading.Event()
        self.lock = threading.RLock()
        self._measuring = threading.Lock()
        self.restore, self.sleeve, self.last_result, self.replace = None, None, None, True   # projects
        self.setlist_first = setlist_first or ""   # his setlist, typed before it listens

    @classmethod
    def reopen(cls, project_id, home, brain=None):
        """A kept show, opened on the setlist as he left it. Its sound is pulled again if the copy is gone."""
        state = projects.load(home, project_id)
        job = cls(state["sources"], home, brain)
        job.id, job.work = state["id"], projects.folder_of(home, project_id)
        master = (state.get("data") or {}).get("master")
        if master and Path(master).exists():
            projects.restore(job, state)
            job.stage, job.fraction = "setlist", 1.0
            job._measure_soon()
        else:
            job.restore = state
            job.start()
        return job

    # Running ---------------------------------------------------------------
    def stop(self):
        self._stop.set()
        self._chosen.set()

    def choose(self, how, keep=None):
        """His answer for a playlist: "one" album from all of it, "each" video its own album, or "single".
        `keep` lists the videos (by position) he left ticked; all of them when not given."""
        if self.stage != "choose" or how not in ("one", "each", "single"):
            raise ValueError("There's nothing to choose right now.")
        if how == "single" and not self.playlist.get("single"):
            raise ValueError("This link is only a playlist.")
        entries = self.playlist["entries"]
        if keep is not None:
            wanted = sorted({int(i) for i in keep if 0 <= int(i) < len(entries)})
            if how != "single" and not wanted:
                raise ValueError("Tick at least one video.")
            self.playlist["entries"] = [entries[i] for i in wanted] or entries
        self.choice = how
        self._chosen.set()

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
            if len(self.sources) == 1 and fetch.looks_like_link(self.source):
                self._read_playlist()
            parts = self._pull_all()
            joined = None
            if len(parts) == 1:
                path, self.meta = parts[0]
            else:
                self._report("join", 0.0)
                infos = [probe.probe(p) for p, _ in parts]
                joined = joins.combine([(p, i) for (p, _), i in zip(parts, infos)], self.work,
                                       lambda f: self._report("join", f))
                self.joins = joined[2]
                left = joined[1].get("left_out") or []
                if left:
                    self.note = " ".join(filter(None, [self.note, _left_out_words(left)]))
                    kept = [k for k in range(len(parts)) if k + 1 not in left]
                    parts, infos = [parts[k] for k in kept], [infos[k] for k in kept]
                self.meta = _joined_meta([m for _, m in parts], self.joins, self.playlist if self.choice == "one" else None)
                path = parts[0][0]
            self.album = album.guess(self.meta)
            chosen = {**settings.load(), **habits.settings_for()}   # with what it learned from his fixes
            typed = self._typed_setlist()
            if typed:
                self.meta = {**self.meta, "setlist_songs": list(typed["songs"])}
            self.data = analyze.analyze(path, self.meta, self.work, chosen, self._report, self.stopped,
                                        self._cool, joined)
            learned = "" if self.restore else habits.apply(self.data)
            if typed:                                 # titles in order, as if pasted on the setlist screen
                reflow.remember_first(self.data)
                said = setlist_import.apply(self.data, self.album, typed)
                self.data["setlist_titles"] = list(typed["songs"])
                self.setlist_note = " ".join(filter(None, [self.data.get("fit_note"), said]))
            elif self.data.get("fit_note"):           # what it worked out on its own (talk over the band…)
                self.setlist_note = self.data["fit_note"]
            if learned:
                self.setlist_note = " ".join(filter(None, [self.setlist_note, learned]))
            if chosen["cut_talk"]:                    # his choice before it listened; the box is still there to untick
                edits.cut_talk(self.data, True)
            fades.start(self.data, chosen)            # the album fades in and out when it's more than one song
            self.data["level_start"] = chosen["level"]
            if self.restore:                          # a kept show pulled again: his cuts and titles go back on
                self.note = projects.put_back(self.data, self.restore)
                self.album = self.restore.get("album") or self.album
                self.setlist_note, self.sleeve = self.restore.get("setlist_note", ""), self.restore.get("sleeve")
                self.last_result = self.restore.get("result")
            self.suggested = quality.suggest(self.data["info"])
            self._report("covers", None)
            if joined:
                video = _video_pieces(parts, infos, self.joins, self.data["duration"])
            else:
                video = self.meta.get("frames_url") or (str(path) if self.data["info"]["has_video"] else None)
            self.covers = cover.candidates(self.work, self.data["tracks"], video, self.meta.get("thumbnail_file"))
            self.cover_pick = self.covers[0]["id"] if self.covers else None
            self._report("setlist", 1.0)
            projects.save(self)
            self._measure_soon()
            return
        except (fetch.Cancelled, InterruptedError):
            pass
        except Exception as error:  # shown to him in plain words, full detail kept in the log
            self._fail(error)
            return
        # Out here, not in the except: until it ends, the error holds the mapped listen.wav open, and Windows
        # won't delete an open file.
        if not self.restore:
            self._let_go(self.work)
        self._report("stopped")

    def _typed_setlist(self):
        """His setlist from before it listened, read as the setlist box reads it. If it can't be read, the show
        goes on without it and says why."""
        if not self.setlist_first or self.restore:
            return None
        self._report("read", None)
        try:
            return setlist_import.read(self.setlist_first)
        except Exception as error:   # a bad paste or setlist.fm out of reach never stops the show
            self.note = " ".join(filter(None, [self.note, f"The setlist couldn't be used: {words_for(error, 'read')}"]))
            return None

    def _read_playlist(self):
        """A playlist link waits for his answer: one album from all of it (the default), or one per video."""
        url = self.source if "://" in self.source else "https://" + self.source
        if fetch.is_mix(url):          # an endless YouTube Mix: only the video itself is pulled
            self.source = self.sources[0] = fetch.video_only(url)
            self.note = "That link is a YouTube Mix, so only the video itself is pulled."
            return
        self._report("read", None)
        try:
            found = fetch.playlist(url)
        except Exception:      # not readable as a playlist: treat it as one video
            found = None
        if not found:
            return
        self.playlist = found
        self._report("choose", None)
        self._chosen.wait()
        if self.stopped():
            raise InterruptedError()
        entries = found["entries"]
        if self.choice == "one":
            self.sources = [e["url"] for e in entries][:MOST_PARTS]
            self.queue_info = {"title": found["title"], "total": 1, "at": 1}
        elif self.choice == "each":
            self.sources = [entries[0]["url"]]
            self.queue = entries[1:]
            self.queue_info = {"title": found["title"], "total": len(entries), "at": 1}
        else:
            self.sources = [found["single"]]
        self.source = self.sources[0]

    def _pull_all(self):
        """Every part, pulled or found, in order: [(path, meta)]."""
        parts, n = [], len(self.sources)
        for k, source in enumerate(self.sources):
            self.part_at = (k + 1, n)
            if self.stopped():
                raise InterruptedError()
            if fetch.looks_like_link(source):
                url = source if "://" in source else "https://" + source
                self._report("fetch", k / n)
                folder = self.work / ("download" if n == 1 else f"download{k + 1}")
                parts.append(fetch.download_audio(
                    url, folder, lambda f, _=None, k=k: self._report("fetch", (k + (f or 0)) / n), self.stopped))
            else:
                path = Path(source).expanduser()
                if not path.is_file():
                    raise Plain(f"{path.name or 'That file'} can't be found." if n > 1 else
                                       "That file can't be found.")
                parts.append((path, fetch.file_meta(path)))
        return parts

    def _fail(self, error):
        """He sees one plain sentence. The full detail goes to problem.txt and the engine log."""
        detail = traceback.format_exc()
        self.message = words_for(error, self.stage)
        print(f"job {self.id} failed while {self.stage}:\n{detail}", file=sys.stderr)
        (self.work / "problem.txt").parent.mkdir(parents=True, exist_ok=True)
        (self.work / "problem.txt").write_text(detail)
        self._report("failed")

    # Edits on the setlist screen ------------------------------------------
    def edit(self, change):
        if self.stage != "setlist":
            raise ValueError("The setlist isn't ready yet.")
        with self.lock:
            what = change.get("do")
            reflow.remember_first(self.data)
            words = self._words(change)
            before, songs = self._snapshot(), reflow.song_ids(self.data)
            if what == "move":
                edits.move_cut(self.data, int(change["index"]), float(change["seconds"]), self.brain)
            elif what == "add":
                edits.add_cut(self.data, float(change["seconds"]), self.brain)
            elif what == "join":
                edits.join(self.data, int(change["index"]), self.brain)
            elif what == "attach":
                edits.attach(self.data, change["id"], change.get("onto", "before"), self.brain)
            elif what == "move_talk":
                edits.move_talk(self.data, change["id"], self.brain)
            elif what == "split_talk":
                edits.split_talk(self.data, change["id"], change.get("where", "end"), self.brain)
            elif what == "type":
                edits.set_type(self.data, change["id"], change["type"], change.get("label", ""), self.brain)
            elif what == "title":
                edits.set_title(self.data, change["id"], change.get("title", ""))
            elif what == "keep":
                edits.set_keep(self.data, change["id"], change.get("keep", True))
            elif what == "talk":
                edits.cut_talk(self.data, bool(change.get("on")), self.brain)
            elif what == "split_back":
                reflow.split_back(self.data, change["id"])
            elif what == "reset":
                reflow.reset_all(self.data)
            elif what == "fade":
                fades.set_track(self.data, change["id"], change)
            elif what == "fades":
                fades.set_show(self.data, change)
            else:
                raise ValueError("Unknown change.")
            edits.tidy(self.data)
            if what != "keep":
                edits.talk_stays_off(self.data)       # a track made Speech while the box is ticked stays off too
            if reflow.song_ids(self.data) != songs or what in ("split_back", "reset"):
                self.setlist_note = reflow.place_titles(self.data) or self.setlist_note   # titles move along
            try:
                habits.record(self.data, change, before["tracks"])     # learning never gets in the way of a fix
            except Exception as error:
                print(f"habits: {error}", file=sys.stderr)
            self._done(before, words)

    # Undo and redo ---------------------------------------------------------
    UNDO_MOST = 200

    def _snapshot(self):
        return copy.deepcopy({"tracks": self.data["tracks"], "cut_talk": self.data.get("cut_talk", False),
                              "fades": self.data.get("fades"),
                              "album": self.album, "setlist_note": self.setlist_note,
                              "setlist_titles": self.data.get("setlist_titles")})

    def _restore(self, snap):
        snap = copy.deepcopy(snap)
        self.data["tracks"], self.data["cut_talk"] = snap["tracks"], snap["cut_talk"]
        self.data["fades"] = snap.get("fades")
        self.album, self.setlist_note = snap["album"], snap["setlist_note"]
        self.data["setlist_titles"] = snap.get("setlist_titles")

    def _done(self, before, words):
        if self._snapshot() == before:
            return                                   # nothing changed (a title typed the same, say)
        self.undo.append((before, words))
        del self.undo[:-self.UNDO_MOST]
        self.redo.clear()
        self.undo_note = ""
        projects.save(self)

    def _words(self, change):
        """What a fix was, in a few words, for the Undo button and its note."""
        tracks = self.data["tracks"] if self.data else []
        by_id = {t["id"]: t for t in tracks}
        t = by_id.get(change.get("id"))
        n = f"track {t['number']}" if t else "a track"
        what = change.get("do")
        if what == "move":
            return f"moving cut {change.get('index')}"
        if what == "add":
            return "the new cut"
        if what == "join":
            i = int(change.get("index", 0))
            return f"joining tracks {i} and {i + 1}"
        if what == "attach":
            return f"joining {n} onto the track {'before' if change.get('onto') != 'after' else 'after'}"
        if what == "move_talk":
            return f"moving the talking on {n}"
        if what == "split_talk":
            return f"lifting the talking out of {n}"
        if what == "type":
            return f"the type of {n}"
        if what == "title":
            return f"the title of {n}"
        if what == "keep":
            return f"the Keep tick on {n}"
        if what == "talk":
            return "Cut out the talking"
        if what == "split_back":
            return f"splitting {n} back"
        if what == "reset":
            return "resetting the cuts"
        if what == "fade":
            return f"the fades on {n}"
        if what == "fades":
            return "the album's fades"
        return "the last fix"

    def step_back(self, forward=False):
        """Undo (or redo, `forward`) the last fix on the setlist screen."""
        if self.stage != "setlist":
            raise ValueError("The setlist isn't ready yet.")
        with self.lock:
            take, give = (self.redo, self.undo) if forward else (self.undo, self.redo)
            if not take:
                raise ValueError("Nothing to redo." if forward else "Nothing to undo.")
            snap, words = take.pop()
            give.append((self._snapshot(), words))
            self._restore(snap)
            self.undo_note = f"{'Redid' if forward else 'Undid'} {words}."
            projects.save(self)
            return words

    def problem(self):
        """The full detail of a failure, for the Details button (and to send on when asking for help)."""
        path = self.work / "problem.txt"
        return path.read_text()[-20000:] if self.stage == "failed" and path.exists() else ""

    def import_setlist(self, text):
        """His setlist, pasted as text or a setlist.fm link: titles onto the songs, nothing re-cut."""
        if self.stage != "setlist":
            raise ValueError("The setlist isn't ready yet.")
        imported = setlist_import.read(text)
        with self.lock:
            reflow.remember_first(self.data)
            before = self._snapshot()
            self.setlist_note = setlist_import.apply(self.data, self.album, imported)
            self.data["setlist_titles"] = list(imported["songs"])
            self._done(before, "the setlist")
        if self.brain:
            self.brain.record("setlist", "import", "setlist.fm" if setlist_import.is_setlistfm(text) else "text")

    def add_cover(self, picture):
        made = cover.own(self.work, picture)
        if not made:
            raise ValueError("That picture can't be opened.")
        self.covers += made
        self.cover_pick = made[0]["id"]
        projects.save(self)
        return made[0]

    # Pressing -------------------------------------------------------------
    def crop_cover(self, cover_id, zoom, x, y):
        base = next((c for c in self.covers if c["id"] == cover_id), None)
        if not base:
            raise ValueError("That cover isn't here any more.")
        made = cover.crop(self.work, base, zoom, x, y)
        self.covers.append(made)
        self.cover_pick = made["id"]
        projects.save(self)
        return made

    def make(self, details, formats, cover_id, loudness="off", replace=True):
        if self.stage != "setlist":
            raise ValueError("The setlist isn't ready yet.")
        self.level = loudness if loudness in level.CHOICES else "off"
        self.album = {**self.album, **{k: str(v).strip()[:200] for k, v in details.items() if k in self.album}}
        self.cover_pick = cover_id if any(c["id"] == cover_id for c in self.covers) else None
        chosen = _merge_formats(self.suggested, formats)
        if not any(chosen[f]["on"] for f in ("flac", "mp3", "original")):
            raise ValueError("Pick at least one format.")
        self.replace = bool(replace)
        self.sleeve = {"formats": formats, "level": self.level, "cover": self.cover_pick}
        self._report("press", 0.0)
        threading.Thread(target=self._press, args=(chosen,), daemon=True).start()

    def _press(self, chosen):
        try:
            keep_extras = settings.load()["keep_banter"]
            for t in self.data["tracks"]:
                if not keep_extras and t["type"] in ("banter", "crowd"):
                    t["keep"] = False
            before = (self.last_result or {}).get("folder") if self.replace else None
            if before and Path(before).is_dir():
                _clear_album(Path(before))            # pressed again: this show's earlier album makes way
            folder = self._pressing_into = _free_folder(export.album_folder(settings.load()["output"], self.album))
            run, plan = self._level()
            files, pressed = export.press(run, self.album, chosen, folder,
                                          lambda f: self._report("press", f), self.stopped, plan["gain_db"])
            self._report("tags", None)
            art = next((c["file"] for c in self.covers if c["id"] == self.cover_pick), None)
            tags.tag_all(files, pressed, self.album, art and cover.for_tags(art, Path(self.work) / "tag-art.jpg"))
            if art:
                shutil.copyfile(art, folder / "cover.jpg")
            self._report("check", None)
            checks = verify.check_album(files, pressed, run) + verify.check_tags(files, bool(art))
            said = None
            if plan["choice"] != "off":
                after = plan.get("after")
                said = level.note(plan, after)
                top = after[1] if after else plan.get("true_peak", -70) + plan["gain_db"]
                checks.append({"file": "Album level", "format": "level", "ok": plan.get("already") or top <= level.CEILING + 0.05,
                               "says": said.removeprefix("Level: ")})
                if plan["limiter"]:
                    Path(run["master"]).unlink(missing_ok=True)
            self.result = {"folder": str(folder), "files": {k: [Path(p).name for p in v] for k, v in files.items()},
                           "tracks": len(pressed), "checks": checks, "all_ok": all(c["ok"] for c in checks),
                           "seconds": round(time.time() - self.started),
                           "gain_db": run.get("gain_db", 0.0), "level_note": said, "formats": _format_words(chosen)}
            (folder / "Quality check.txt").write_text(_check_text(self.result, self.data))
            self._tell_brain(chosen, pressed)
            self._report("done", 1.0)
            projects.save(self)
        except InterruptedError:
            self._let_go(getattr(self, "_pressing_into", None))   # the half-made album folder this run made
            self._report("stopped")                                  # the show itself stays kept, to open again
        except Exception as error:
            self._fail(error)

    def _level(self):
        """The show to press from, and the level plan. Off: the master as it is (lowered only if it goes over)."""
        headroom = export.headroom(self.data.get("peak"))
        choice = getattr(self, "level", "off")
        if choice == "off":
            return self.data, {"choice": "off", "gain_db": headroom, "limiter": False}
        loudness, true_peak = self.data.get("measured") or level.measure(self.data["master"])
        plan = level.plan(choice, loudness, true_peak, headroom)
        if not plan["limiter"]:
            return self.data, plan
        if self.stopped():
            raise InterruptedError()
        levelled, after = level.limited_master(self.data["master"], plan["gain_db"], self.work)
        return ({**self.data, "master": str(levelled), "levelled": True},
                {**plan, "gain_db": 0.0, "raised": plan["gain_db"], "after": after})

    @staticmethod
    def _let_go(folder):
        """Stopped means nothing is kept: remove a folder this run made itself."""
        if folder and Path(folder).exists():
            shutil.rmtree(folder, ignore_errors=True)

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

    def back_to_edit(self):
        """After pressing: back to the setlist to rename or recut, then press again over the same album."""
        if self.stage != "done":
            raise ValueError("There's no pressed album to go back from.")
        self.last_result, self.result = self.result, None
        self._report("setlist", 1.0)
        projects.save(self)

    def _measure_soon(self):
        threading.Thread(target=self._quietly_measure, daemon=True).start()

    def _quietly_measure(self):
        try:
            self.level_advice()
        except Exception:  # the sleeve asks again and says so if it can't
            pass

    def level_advice(self):
        """How loud the show is, measured once, and whether each level choice is advised for it."""
        with self._measuring:
            if not self.data.get("measured"):
                self.data["measured"] = list(level.measure(self.data["master"]))
        return level.advice(*self.data["measured"], export.headroom(self.data.get("peak")))

    # Showing --------------------------------------------------------------
    def view(self):
        words = STAGE_WORDS.get(self.stage, "")
        if self.stage == "fetch" and self.part_at and self.part_at[1] > 1:
            words = f"Pulling the sound from part {self.part_at[0]} of {self.part_at[1]}"
        out = {"id": self.id, "source": self.source, "sources": self.sources, "stage": self.stage,
               "fraction": self.fraction, "words": words, "message": self.message, "note": self.note, "setlist_note": self.setlist_note, "album": self.album,
               "playlist": _public_playlist(self.playlist), "choice": self.choice,
               "queue": self.queue, "queue_info": self.queue_info, "joins": self.joins,
               "page_title": self.meta.get("title", ""), "result": self.result,
               "covers": [{"id": c["id"], "from": c["from"], "crop": c.get("crop")} for c in self.covers], "cover": self.cover_pick}
        if self.data:
            d = self.data
            if self.stage == "setlist":
                reflow.remember_first(d)
            out.update({"about": d["about"], "duration": d["duration"], "listener": d["listener"],
                        "titles_from_page": d["titles_from_page"], "listed": d["listed"], "peaks": d["peaks"],
                        "scores": d["scores"], "suggested": self.suggested, "mp3_choices": quality.MP3_CHOICES,
                        "genres": tags.GENRES, "cut_talk": bool(d.get("cut_talk")),
                        "talk_in_songs": sum(1 for t in d["tracks"]
                                             if edits.talk_end(t) is not None or edits.talk_start(t) is not None),
                        "undo": self.undo[-1][1] if self.undo else "", "redo": self.redo[-1][1] if self.redo else "",
                        "undo_note": self.undo_note,
                        "fades": fades.of(d), "fade_at": fades.effective(d),
                        "level_start": d.get("level_start", "off"), "sleeve": self.sleeve,
                        "made_before": (self.last_result or {}).get("folder", ""),
                        "tracks": [_public(t, d) for t in d["tracks"]]})
        return out


def _public_playlist(found):
    if not found:
        return None
    return {"title": found["title"], "uploader": found["uploader"], "hidden": found["hidden"],
            "single": bool(found.get("single")),
            "entries": [{"title": e["title"], "duration": e["duration"]} for e in found["entries"]]}


def _joined_meta(metas, joins_at, found=None):
    """One page's worth of details for a show joined from parts. Setlists from each part move to where
    that part starts in the joined show. A playlist's own title names the album when there is one."""
    first = metas[0]
    starts = [0.0] + [j["at"] for j in joins_at]
    listed = []
    for meta, start in zip(metas, starts):
        listed += [(t + start if t is not None else None, title) for t, title in setlist.from_page(meta)]
    if listed and any(t is None for t, _ in listed) and any(t is not None for t, _ in listed):
        listed = [(t, title) for t, title in listed if t is not None]
    out = {**first, "chapters": [], "listed": listed, "frames_url": None, "parts": len(metas)}
    if found and found.get("title"):
        out["title"] = found["title"]
        out["uploader"] = found.get("uploader") or first.get("uploader", "")
    out["date"] = next((m["date"] for m in metas if m.get("date")), "")
    return out


def _left_out_words(numbers):
    names = [f"part {n}" for n in numbers]
    said = names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]
    verb = "was" if len(names) == 1 else "were"
    return f"{said[0].upper() + said[1:]} {verb} already in the part before, so {'it was' if len(names) == 1 else 'they were'} left out."


def _video_pieces(parts, infos, joins_at, total):
    """Where each part sits in the joined show, and the video to take cover shots from (if it has one)."""
    starts = [0.0] + [j["at"] for j in joins_at]
    ends = starts[1:] + [total]
    pieces = []
    for (path, meta), info, a, b in zip(parts, infos, starts, ends):
        trimmed = next((j.get("part_from", 0.0) for j in joins_at if abs(j["at"] - a) < 1e-6 and a > 0), 0.0)
        video = meta.get("frames_url") or (str(path) if info["has_video"] else None)
        pieces.append((a - trimmed, b, video))
    return pieces


def _public(t, data=None):
    keys = ("id", "number", "type", "start", "end", "title", "title_from", "check", "keep", "segue", "label",
            "join_at", "talk_split", "talk_off", "fade_in", "fade_out")
    out = {k: t.get(k) for k in keys}
    out["talk_at"], out["talk_until"] = edits.talk_end(t), edits.talk_start(t)    # talking riding on a song
    out["first_parts"] = len(reflow.first_parts(data, t)) if data else 0           # can be split back into
    out["talky"] = bool(data) and reflow.sounds_like_talk(data, t)                  # a "song" that's mostly talk
    return out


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
    if result.get("level_note"):
        lines.append(result["level_note"])
    elif result["gain_db"] < 0:
        lines.append(f"The source's sound went over full scale, so the album was lowered by "
                     f"{-result['gain_db']:.1f} dB to keep every peak.")
    lines.append("")
    for c in result["checks"]:
        lines.append(f"{'PASS' if c['ok'] else 'LOOK'}  {c['format'].upper():8} {c['file']}: {c['says']}")
    return "\n".join(lines) + "\n"


def _clear_album(folder):
    """Take out what this app pressed into an album folder (its format folders, cover and check), and the
    folder itself if nothing else is left in it. Anything else he put there stays."""
    for name in ("FLAC", "MP3", "Original"):
        shutil.rmtree(folder / name, ignore_errors=True)
    for name in ("cover.jpg", "Quality check.txt"):
        (folder / name).unlink(missing_ok=True)
    if folder.is_dir() and not any(folder.iterdir()):
        folder.rmdir()
