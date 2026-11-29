"""Cover art: shots from the video itself, the page's thumbnail, or his own picture, cropped square.

Pictures are only cropped and scaled, never tinted or filtered. Nothing is ever upscaled.
"""
from pathlib import Path

from .extract import ffmpeg

LARGEST = 3000


def square(source, out, seek=None):
    """Centre-crop to a square at the picture's own size (up to 3000 px), as a high quality JPEG."""
    args = ["-ss", f"{seek:.2f}"] if seek is not None else []
    vf = f"crop='min(iw,ih)':'min(iw,ih)',scale='min({LARGEST},iw)':-2:flags=lanczos"
    ffmpeg([*args, "-i", str(source), "-frames:v", "1", "-vf", vf, "-q:v", "2", "-update", "1", str(out)])
    return out


def small(big, out):
    ffmpeg(["-i", str(big), "-vf", "scale=360:-2:flags=lanczos", "-q:v", "4", "-update", "1", str(out)])
    return out


def shot_times(tracks, count=8):
    """Moments to take shots from: the middle of the songs, spread across the show."""
    songs = [t for t in tracks if t["type"] == "song"] or tracks
    if not songs:
        return []
    picks = [songs[round(i * (len(songs) - 1) / max(1, count - 1))] for i in range(min(count, len(songs)))]
    times = [(t["start"] + t["end"]) / 2 for t in picks]
    if len(times) < count:  # fewer songs than shots: add quarter points too
        times += [t["start"] + (t["end"] - t["start"]) * 0.25 for t in songs][: count - len(times)]
    return sorted(set(round(x, 1) for x in times))


def candidates(work, tracks, video=None, thumbnail=None):
    """Make the cover choices. Returns [{id, file, small, from}]. Shots that fail are skipped."""
    folder = Path(work) / "covers"
    folder.mkdir(parents=True, exist_ok=True)
    out = []
    if thumbnail and Path(thumbnail).exists():
        out += _add(folder, "thumb", thumbnail, None, "The page's picture")
    if video:
        # One video, or a show joined from parts: [(from_seconds, to_seconds, video or None)].
        pieces = video if isinstance(video, list) else [(0.0, float("inf"), video)]
        for i, t in enumerate(shot_times(tracks)):
            for start, end, source in pieces:
                if source and start <= t < end:
                    out += _add(folder, f"shot{i + 1}", source, t - start, "A shot from the video")
                    break
    return out


def own(work, picture):
    """His own picture, dropped or chosen."""
    folder = Path(work) / "covers"
    folder.mkdir(parents=True, exist_ok=True)
    count = len(list(folder.glob("own*.jpg"))) // 2 + 1
    return _add(folder, f"own{count}", picture, None, "Your picture")


def _add(folder, name, source, seek, label):
    big, little = folder / f"{name}.jpg", folder / f"{name}_small.jpg"
    try:
        square(source, big, seek)
        small(big, little)
    except RuntimeError:
        return []
    return [{"id": name, "file": str(big), "small": str(little), "from": label}]
