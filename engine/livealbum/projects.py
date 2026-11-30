"""Every show kept as a project, so it can be opened again: to recut, rename or press it again, or when the sound
came out wrong. His words, Nov 30: "can it be made to save links and projects in case something like the audio
goes wrong or you need to change an edit? after pressing a project there should also be the option to go back and
rename/recut things if you listen to it right after editing and made a mistake".

A project is the show's own working folder (in ~/Library/Application Support/Live Album/work) with project.json
in it: the link or file it came from, the cuts, titles, setlist, covers, fades, the sleeve as last pressed and
where the album went. It is written after every change. The working copy of the sound stays beside it, so
opening a project is instant. If that copy is gone, the show is pulled again from its link or file and the saved
cuts go back on, as long as it comes back the same length.
"""
import json
import os
import shutil
import time
from pathlib import Path

FILE = "project.json"
SAME_LENGTH = 0.5          # seconds: a show pulled again must be this close to put the saved cuts back


def _plain(value):
    if hasattr(value, "tolist"):
        return value.tolist()            # numpy numbers and arrays
    if isinstance(value, Path):
        return str(value)
    return None


def folder_of(home, project_id):
    root = (Path(home) / "work").resolve()
    folder = (root / str(project_id)).resolve()
    if folder.parent != root or not (folder / FILE).exists():
        raise ValueError("That show isn't kept any more.")
    return folder


def save(job):
    """Write the project beside its sound. Quietly does nothing before the show has been listened to."""
    if not job.data or not job.work.exists():
        return
    state = {"version": 1, "id": job.id, "sources": job.sources, "meta": job.meta, "album": job.album,
             "joins": job.joins, "data": job.data, "covers": job.covers, "cover_pick": job.cover_pick,
             "suggested": job.suggested, "setlist_note": job.setlist_note, "sleeve": getattr(job, "sleeve", None),
             "result": job.result or getattr(job, "last_result", None), "saved": time.time()}
    path = job.work / FILE
    part = path.with_suffix(".part")
    part.write_text(json.dumps(state, default=_plain))
    os.replace(part, path)


def load(home, project_id):
    return json.loads((folder_of(home, project_id) / FILE).read_text())


def _size(folder):
    return sum(f.stat().st_size for f in Path(folder).rglob("*") if f.is_file())


def listing(home):
    """The kept shows, newest first: what each is, whether it was pressed, and whether its sound is still here."""
    out = []
    root = Path(home) / "work"
    for path in sorted(root.glob(f"*/{FILE}"), key=lambda p: p.stat().st_mtime, reverse=True):
        try:
            state = json.loads(path.read_text())
        except (OSError, ValueError):
            continue
        data, album, result = state.get("data") or {}, state.get("album") or {}, state.get("result")
        out.append({"id": path.parent.name, "album": album.get("album") or (state.get("meta") or {}).get("title") or "A show",
                    "artist": album.get("artist", ""), "date": album.get("date", ""), "about": data.get("about", ""),
                    "source": (state.get("sources") or [""])[0], "parts": len(state.get("sources") or []),
                    "tracks": sum(1 for t in data.get("tracks", []) if t.get("keep", True)),
                    "pressed": bool(result), "album_folder": result["folder"] if result else "",
                    "saved": state.get("saved") or path.stat().st_mtime,
                    "sound": bool(data.get("master")) and Path(data["master"]).exists(),
                    "size_mb": round(_size(path.parent) / 1e6)})
    return out


def remove(home, project_id, current=None):
    """Forget a show: its working folder goes. The album it made stays where it is."""
    folder = folder_of(home, project_id)
    if current is not None and Path(current).resolve() == folder:
        raise ValueError("That show is open. Start a new one first, then remove it.")
    shutil.rmtree(folder)


def restore(job, state):
    """Put a saved project onto a job: everything he did, ready on the setlist."""
    job.meta, job.album, job.joins = state.get("meta") or {}, state.get("album") or {}, state.get("joins") or []
    job.data, job.suggested = state["data"], state.get("suggested")
    job.covers = [c for c in state.get("covers") or [] if Path(c.get("file", "")).exists()]
    job.cover_pick = state.get("cover_pick") if any(c["id"] == state.get("cover_pick") for c in job.covers) else (
        job.covers[0]["id"] if job.covers else None)
    job.setlist_note, job.sleeve = state.get("setlist_note", ""), state.get("sleeve")
    job.last_result = state.get("result")


def put_back(fresh, state):
    """After pulling a show again: the saved cuts, titles and choices onto the new copy, when it's the same
    length. Returns the words to show him."""
    old = state["data"]
    if abs(fresh["duration"] - old["duration"]) > SAME_LENGTH:
        return ("The show came back a different length from before, so it was listened to again and the earlier "
                "cuts weren't put back.")
    if old.get("rate") != fresh["rate"]:          # the same show at another rate: cuts by time, not sample
        for t in old["tracks"] + old.get("first_tracks", []):
            t["start_sample"] = int(round(t["start"] * fresh["rate"]))
    for key in ("tracks", "first_tracks", "fades", "cut_talk", "setlist_titles"):
        if key in old:
            fresh[key] = old[key]
    return "Pulled the show again and put your cuts and titles back."
