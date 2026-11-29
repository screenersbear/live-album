"""Pull the sound from a link (a video page or a stream) with yt-dlp, without converting it.

The best audio stream is saved exactly as the site serves it, so nothing is lost before the cut.
The page's title, uploader, date, chapters and description come back too: they often hold the setlist.
"""
import os
from pathlib import Path


class Cancelled(Exception):
    pass


def looks_like_link(text):
    text = (text or "").strip().lower()
    return text.startswith(("http://", "https://", "www."))


def _ydl(options):
    import yt_dlp  # imported here so the rest of the app runs without it
    return yt_dlp.YoutubeDL(options)


def read_page(url):
    """What the page says about itself, without downloading anything."""
    with _ydl({"quiet": True, "no_warnings": True, "skip_download": True, "noplaylist": True}) as ydl:
        info = ydl.extract_info(url, download=False)
    return _meta(info)


def download_audio(url, folder, progress=None, should_stop=None):
    """Save the best audio stream into `folder`. Returns (path, meta)."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)

    def hook(state):
        if should_stop and should_stop():
            raise Cancelled()
        if progress and state.get("status") == "downloading":
            total = state.get("total_bytes") or state.get("total_bytes_estimate") or 0
            done = state.get("downloaded_bytes") or 0
            progress(done / total if total else None, state.get("elapsed"))

    options = {
        "quiet": True, "no_warnings": True, "noplaylist": True,
        # Best audio only, as served: no -x, no converting. Fall back to the best file with sound in it.
        "format": "bestaudio/best",
        "outtmpl": str(folder / "source.%(ext)s"),
        "progress_hooks": [hook],
        "writethumbnail": True,
        "live_from_start": True,   # a stream that is live now is recorded from its start
        "wait_for_video": (5, 60),
        "retries": 10, "fragment_retries": 10,
    }
    with _ydl(options) as ydl:
        info = ydl.extract_info(url, download=True)
    path = _saved(folder)
    meta = _meta(info)
    meta["thumbnail_file"] = _thumbnail(folder)
    meta["frames_url"] = _video_url(info)
    return path, meta


def _saved(folder):
    skip = {".jpg", ".jpeg", ".png", ".webp", ".part", ".ytdl", ".json"}
    files = [p for p in Path(folder).glob("source.*") if p.suffix.lower() not in skip]
    if not files:
        raise RuntimeError("The link did not give any sound.")
    return max(files, key=lambda p: p.stat().st_size)


def _thumbnail(folder):
    for ext in (".jpg", ".jpeg", ".png", ".webp"):
        p = Path(folder) / f"source{ext}"
        if p.exists():
            return str(p)
    return None


def _video_url(info):
    """A direct address for the best video up to 1080p, so cover shots can be taken without downloading it all."""
    formats = [f for f in info.get("formats") or [] if f.get("vcodec") not in (None, "none") and f.get("url")]
    formats = [f for f in formats if (f.get("height") or 0) <= 1080 and f.get("protocol", "https").startswith("http")]
    if not formats:
        return None
    best = max(formats, key=lambda f: ((f.get("height") or 0), f.get("tbr") or 0))
    return best["url"]


def _meta(info):
    date = info.get("release_date") or info.get("upload_date") or ""
    chapters = [{"start": float(c.get("start_time") or 0), "title": c.get("title") or ""}
                for c in (info.get("chapters") or [])]
    return {
        "title": info.get("title") or "",
        "uploader": info.get("uploader") or info.get("channel") or "",
        "artist": info.get("artist") or info.get("creator") or "",
        "date": f"{date[:4]}-{date[4:6]}-{date[6:8]}" if len(date) == 8 else "",
        "description": (info.get("description") or "")[:20000],
        "chapters": chapters,
        "is_live": bool(info.get("is_live") or info.get("was_live")),
        "duration": float(info.get("duration") or 0),
        "site": info.get("extractor_key") or "",
        "webpage": info.get("webpage_url") or "",
    }


def file_meta(path):
    """The same shape of meta for a file he dropped, from its name."""
    name = Path(path).stem
    return {"title": name.replace("_", " "), "uploader": "", "artist": "", "date": "", "description": "",
            "chapters": [], "is_live": False, "duration": 0, "site": "file", "webpage": "",
            "thumbnail_file": None, "frames_url": None, "source_file": os.path.abspath(path)}
