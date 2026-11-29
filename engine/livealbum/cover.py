"""Cover art: shots from the video itself, the page's thumbnail, or his own picture, cropped square.

Pictures are only cropped and scaled, never tinted or filtered. Nothing is ever upscaled.
"""
import json
import subprocess
from pathlib import Path

from .extract import ffmpeg

LARGEST = 3000


def square(source, out, seek=None):
    """Centre-crop to a square at the picture's own size (up to 3000 px), as a high quality JPEG."""
    args = ["-ss", f"{seek:.2f}"] if seek is not None else []
    vf = f"crop='min(iw,ih)':'min(iw,ih)',scale='min({LARGEST},iw)':-2:flags=lanczos"
    ffmpeg([*args, "-i", str(source), "-frames:v", "1", "-vf", vf, "-pix_fmt", "yuvj420p", "-q:v", "2", "-update", "1",
            str(out)])
    return out


def whole(source, out, seek=None):
    """The picture uncropped (up to 4000 px a side), so a crop can be made from all of it later."""
    args = ["-ss", f"{seek:.2f}"] if seek is not None else []
    vf = "scale='min(4000,iw)':'min(4000,ih)':force_original_aspect_ratio=decrease:flags=lanczos"
    ffmpeg([*args, "-i", str(source), "-frames:v", "1", "-vf", vf, "-pix_fmt", "yuvj420p", "-q:v", "2", "-update", "1",
            str(out)])
    return out


def size(path):
    """(width, height) of a picture."""
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height",
                          "-of", "json", str(path)], capture_output=True, text=True)
    s = json.loads(out.stdout or "{}").get("streams") or [{}]
    if not s[0].get("width"):
        raise RuntimeError("Couldn't read that picture.")
    return int(s[0]["width"]), int(s[0]["height"])


def layout(width, height, zoom, x, y):
    """Where the picture sits on the square cover.

    zoom 1 means the short side just fills the square (the plain centre crop). Above 1 is closer in, below 1 shows
    the whole picture with white around it. x and y move the picture's centre, in widths of the square.
    Returns (side, picture width, picture height, left, top) in cover pixels. Nothing is upscaled unless the
    crop is smaller than 300 px.
    """
    zoom = max(0.1, min(10.0, float(zoom)))
    short = min(width, height)
    side = int(min(LARGEST, max(300, round(short / max(zoom, 1.0)))))
    scale = side * zoom / short
    w, h = max(1, round(width * scale)), max(1, round(height * scale))
    left = round(side / 2 + float(x) * side - w / 2)
    top = round(side / 2 + float(y) * side - h / 2)
    return side, w, h, left, top


def crop(work, base, zoom, x, y):
    """His own framing of a cover choice: zoomed, moved, white where the picture doesn't reach."""
    folder = Path(work) / "covers"
    count = len(list(folder.glob("crop*_small.jpg"))) + 1
    name = f"crop{count}"
    source = base.get("full") or base["file"]
    side, w, h, left, top = layout(*size(source), zoom, x, y)
    big, little = folder / f"{name}.jpg", folder / f"{name}_small.jpg"
    ffmpeg(["-f", "lavfi", "-i", f"color=c=white:s={side}x{side}:d=1", "-i", str(source),
            "-filter_complex", f"[1:v]scale={w}:{h}:flags=lanczos[p];[0:v][p]overlay={left}:{top}:format=auto",
            "-frames:v", "1", "-pix_fmt", "yuvj420p", "-q:v", "2", "-update", "1", str(big)])
    small(big, little)
    return {"id": name, "file": str(big), "small": str(little), "full": source, "from": "Your crop",
            "crop": {"zoom": float(zoom), "x": float(x), "y": float(y)}}


def small(big, out):
    ffmpeg(["-i", str(big), "-vf", "scale=360:-2:flags=lanczos", "-pix_fmt", "yuvj420p", "-q:v", "4", "-update", "1",
            str(out)])
    return out


TAG_SIZE = 1600


def for_tags(cover, out):
    """The art that goes inside each song file: a plain baseline JPEG, 4:2:0, at most 1600 px.
    Apple Music and phones read this form reliably; the full-size picture stays beside the songs as cover.jpg."""
    ffmpeg(["-i", str(cover), "-vf", f"scale='min({TAG_SIZE},iw)':-2:flags=lanczos", "-pix_fmt", "yuvj420p",
            "-q:v", "2", "-update", "1", str(out)])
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
    count = len(list(folder.glob("own*_small.jpg"))) + 1
    return _add(folder, f"own{count}", picture, None, "Your picture")


def _add(folder, name, source, seek, label):
    big, little, uncut = folder / f"{name}.jpg", folder / f"{name}_small.jpg", folder / f"{name}_full.jpg"
    try:
        square(source, big, seek)
        small(big, little)
    except RuntimeError:
        return []
    try:
        whole(source, uncut, seek)
    except RuntimeError:
        uncut = big
    return [{"id": name, "file": str(big), "small": str(little), "full": str(uncut), "from": label}]
