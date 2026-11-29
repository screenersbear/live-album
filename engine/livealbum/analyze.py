"""From a source file to a first setlist: working copies, listening, songs and gaps, exact cuts, titles."""
from pathlib import Path

from . import cutpoint, extract, joins, listen, probe, seams, segment, setlist, waveform
from .extract import wav_info
from .problems import NoSound


def analyze(source, meta, work, settings=None, progress=None, should_stop=None, pause=None, joined=None):
    """`joined` = (master, info, joins) when the show was put together from several parts (joins.combine)."""
    work = Path(work)
    work.mkdir(parents=True, exist_ok=True)
    report = progress or (lambda stage, fraction=None: None)
    if joined:
        master, info, seams_at = joined
    else:
        info, seams_at = probe.probe(source), []
        report("copy", 0.0)
        master = extract.make_master(source, info, work, lambda f: report("copy", f))
    rate, channels, frames_total = wav_info(master)
    if frames_total < rate:            # less than a second of sound: nothing to cut
        raise NoSound("There's no sound to work with in this show. If it came from a link, try again, "
                      "or run Setup again to update the downloader.")
    duration = frames_total / rate
    listen_path = extract.make_listen(master, work)
    top = extract.peak(master) if not info["lossless"] else 1.0
    report("listen", 0.0)
    frames = listen.listen(listen_path, lambda f: report("listen", f), should_stop, pause)
    report("cuts", 0.0)
    listed = meta.get("listed") if meta.get("listed") is not None else setlist.from_page(meta)
    hints = [t for t, title in listed if t is not None and setlist.is_song_title(title)]
    min_song = (settings or {}).get("min_song", segment.DEFAULTS["min_song"])

    def find_seams(start, end):
        inside = [h for h in hints if start + 30 < h < end - 30]
        return seams.find(listen_path, start, end, min_song, inside)

    tracks = segment.plan(frames, duration, settings, find_seams)
    cutpoint.place(tracks, listen_path, master, rate, channels)
    placed = setlist.match_titles(tracks, listed)
    joins.mark(tracks, seams_at)
    name_tracks(tracks)
    report("cuts", 1.0)
    return {
        "source": str(source), "info": info, "about": probe.describe(info), "rate": rate, "channels": channels,
        "frames": frames_total, "duration": duration, "peak": top, "master": str(master), "listen": str(listen_path),
        "tracks": tracks, "joins": seams_at, "listener": frames.how, "titles_from_page": placed, "listed": len(listed),
        "peaks": waveform.peaks(listen_path), "scores": waveform.score_strip(frames),
    }


def name_tracks(tracks):
    """Default names: Song 1, Song 2… and Banter / Crowd / Intro / Outro for the rest. Numbers every track."""
    song = 0
    for number, t in enumerate(tracks, start=1):
        t["number"] = number
        t.setdefault("id", f"t{number}")
        if t["type"] == "song":
            song += 1
            if not t["title"]:
                t["title"], t["title_from"] = f"Song {song}", "default"
        elif not t["title"]:
            t["title"] = t.get("label") or {"banter": "Banter", "crowd": "Crowd", "other": "Other"}[t["type"]]
            t["title_from"] = "default"
    return tracks
