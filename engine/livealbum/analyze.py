"""From a source file to a first setlist: working copies, listening, songs and gaps, exact cuts, titles."""
from pathlib import Path

from . import cutpoint, extract, joins, listen, probe, seams, segment, setlist, waveform, words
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

    def all_seams(start, end):
        return seams.ranked(listen_path, start, end, min_song)

    typed = meta.get("setlist_songs") or []            # his setlist, typed before it listens
    settings = {**(settings or {}), "target_songs": len(typed)} if typed else settings
    said = []
    tracks = segment.plan(frames, duration, settings, find_seams, all_seams, said)
    cutpoint.place(tracks, listen_path, master, rate, channels)
    heard = _hear_words(frames, tracks, listen_path, master, rate, channels, settings or {}, report, said)
    placed = setlist.match_titles(tracks, listed)
    words.name_heard(tracks)
    joins.mark(tracks, seams_at)
    data = {
        "source": str(source), "info": info, "about": probe.describe(info), "rate": rate, "channels": channels,
        "frames": frames_total, "duration": duration, "peak": top, "master": str(master), "listen": str(listen_path),
        "tracks": tracks, "joins": seams_at, "listener": frames.how, "titles_from_page": placed, "listed": len(listed),
        "fit_note": " ".join(said), "heard": heard,
        "peaks": waveform.peaks(listen_path), "scores": waveform.score_strip(frames),
    }
    name_tracks(tracks, data)
    report("words" if heard else "cuts", 1.0)
    return data


def _hear_words(frames, tracks, listen_path, master, rate, channels, settings, report, said):
    """What is said between songs, written down on this Mac, so introductions go with their song (words.py).
    Returns the sentences heard; [] when it's off or the speech model isn't there."""
    if not settings.get("listen_words", True) or not words.available():
        return []
    report("words", 0.0)
    try:
        heard = words.listen(listen_path, words.talk_spans(frames), report=report)
    except Exception:          # the words only ever help; a problem here never stops the show
        return []
    moved = words.place(tracks, heard, listen_path, master, rate, channels, settings.get("intros_next", True))
    if moved:
        said.append(f"{moved} introduction{'s' if moved > 1 else ''} (\"this next one is…\") went with the song.")
    return heard


# What a stretch with no music is called by default (his words: "speech 1, etc. or audience").
QUIET = 0.04          # a strip slice whose loudest sample stays under 4% of the show's loudest is near silence


def sound_of(data, start, end):
    """Shares of a stretch that hold music, talking and near silence, read from the waveform strip.
    None when the strip isn't there (old jobs, tests without sound)."""
    peaks, scores = (data or {}).get("peaks"), (data or {}).get("scores")
    duration = (data or {}).get("duration")
    if not peaks or not scores or not duration:
        return None
    bars = len(peaks)
    step = duration / bars
    first, last = int(start / step + 0.5), int(end / step + 0.5)
    if last <= first:                      # shorter than one slice: the slice it sits in
        first = min(bars - 1, max(0, int((start + end) / 2 / step)))
        last = first + 1
    first, last = max(0, first), min(bars, last)
    if last <= first:
        return None
    n = last - first
    return {"music": sum(v >= 0.5 for v in scores["music"][first:last]) / n,
            "speech": sum(v > 0.4 for v in scores["speech"][first:last]) / n,
            "quiet": sum(v < QUIET for v in peaks[first:last]) / n}


def has_music(data, track):
    """True unless the strip shows hardly any music in this track."""
    sound = sound_of(data, track["start"], track["end"])
    return sound is None or sound["music"] >= 0.25


def no_music_kind(data, track):
    """banter when someone talks in it, crowd otherwise (silence included)."""
    sound = sound_of(data, track["start"], track["end"])
    return "banter" if sound and sound["speech"] >= 0.2 else "crowd"


def _word(data, t):
    if t["type"] == "banter":
        return "Speech"
    sound = sound_of(data, t["start"], t["end"])
    return "Silence" if sound and sound["quiet"] >= 0.8 else "Audience"


def name_tracks(tracks, data=None):
    """Default names: Song 1, Song 2… and for the parts with no music Speech 1, Audience 1, Silence 1…
    Numbers every track. Names he typed, and names from a setlist or the video's page, are never touched;
    default names are redone each time, so they stay in order after a cut is added or two tracks are joined."""
    counts = {}
    for number, t in enumerate(tracks, start=1):
        t["number"] = number
        t.setdefault("id", f"t{number}")
        if t["type"] == "song":
            word = "Song"
        elif t["type"] == "other":
            word = None
        else:
            word = _word(data, t)
        if word:
            counts[word] = counts.get(word, 0) + 1
            default = f"{word} {counts[word]}"
        else:
            default = t.get("label") or "Other"
        if not t.get("title") or t.get("title_from") in ("default", "", None):
            t["title"], t["title_from"] = default, "default"
    return tracks
