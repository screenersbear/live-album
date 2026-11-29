"""Pull the sound from a link (a video page or a stream) with yt-dlp, without converting it.

The best audio stream is saved exactly as the site serves it, so nothing is lost before the cut.
The page's title, uploader, date, chapters and description come back too: they often hold the setlist.
"""
import os
import re
import sys
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from . import probe
from .problems import LINK_NO_SOUND, NoSound, Plain, from_downloader


class Cancelled(Exception):
    pass


def looks_like_link(text):
    text = (text or "").strip().lower()
    return text.startswith(("http://", "https://", "www."))


def _youtube(url):
    host = urlsplit(url if "://" in url else "https://" + url).netloc.lower()
    return host.endswith(("youtube.com", "youtu.be", "youtube-nocookie.com"))


def is_mix(url):
    """A YouTube Mix (list=RD...): an endless radio YouTube builds around one video, not a real playlist.
    YouTube Music's own album and curated lists (RDCLAK...) are real lists and stay playlists."""
    if not _youtube(url):
        return False
    lst = dict(parse_qsl(urlsplit(url if "://" in url else "https://" + url).query)).get("list", "")
    return lst.startswith("RD") and not lst.startswith("RDCLAK")


_YT_ID = re.compile(r"(?:youtube\.com/(?:watch\?(?:[^#]*&)?v=|live/|shorts/|embed/)|youtu\.be/)([\w-]{6,})", re.I)


def part_key(source):
    """What makes two parts the same: a YouTube video's id in any link form, otherwise the link or path."""
    source = (source or "").strip()
    found = _YT_ID.search(source)
    if found:
        return "yt:" + found.group(1)
    return re.sub(r"^https?://(www\.)?", "", source, flags=re.I).rstrip("/").lower()


def video_only(url):
    """The same YouTube video with every playlist, radio and start-time part taken off."""
    if not _youtube(url):
        return url
    full = url if "://" in url else "https://" + url
    parts = urlsplit(full)
    query = [(k, v) for k, v in parse_qsl(parts.query) if k == "v"]
    return urlunsplit((parts.scheme, parts.netloc, parts.path, urlencode(query), ""))


def _ydl(options):
    import yt_dlp  # imported here so the rest of the app runs without it
    return yt_dlp.YoutubeDL(options)


def read_page(url):
    """What the page says about itself, without downloading anything."""
    with _ydl({"quiet": True, "no_warnings": True, "skip_download": True, "noplaylist": True}) as ydl:
        info = ydl.extract_info(url, download=False)
    return _meta(info)


HIDDEN = ("[private video]", "[deleted video]", "[unavailable video]")


def playlist(url):
    """When a link is a playlist, its title and videos in order; otherwise None.
    Private and deleted videos are left out and counted, since they can't be pulled."""
    options = {"quiet": True, "no_warnings": True, "skip_download": True, "noplaylist": False,
               "extract_flat": "in_playlist"}
    with _ydl(options) as ydl:
        info = ydl.extract_info(url, download=False)
    if info.get("_type") not in ("playlist", "multi_video"):
        return None
    entries, hidden = [], 0
    for e in info.get("entries") or []:
        title = (e.get("title") or "").strip()
        link = e.get("url") or e.get("webpage_url")
        if not link or title.lower() in HIDDEN:
            hidden += 1
            continue
        if not link.startswith("http") and e.get("ie_key") == "Youtube":
            link = "https://www.youtube.com/watch?v=" + link
        entries.append({"url": link, "title": title or f"Video {len(entries) + 1}",
                        "duration": float(e.get("duration") or 0)})
    if len(entries) < 2:
        return None
    single = url if ("v=" in url or "youtu.be/" in url) else None
    return {"title": info.get("title") or "", "uploader": info.get("uploader") or info.get("channel") or "",
            "entries": entries, "hidden": hidden, "single": single}


def download_audio(url, folder, progress=None, should_stop=None):
    """Save the best audio stream into `folder`. Returns (path, meta)."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    if is_mix(url) or ("v=" in url and _youtube(url)):
        url = video_only(url)      # one part is always one video, whatever list the link carries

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
    # The best audio first. When the site hands back a file with no sound in it, ask once more for a
    # different kind of file (an m4a, or the whole video) before giving up.
    for attempt, fmt in enumerate(("bestaudio/best", "bestaudio[ext=m4a]/best[acodec!=none]/best")):
        for old in folder.glob("source.*"):
            if attempt:
                old.unlink()
        try:
            with _ydl({**options, "format": fmt}) as ydl:
                info = ydl.extract_info(url, download=True)
        except Cancelled:
            raise
        except Exception as error:      # the downloader's own words go to the log only
            if isinstance(error.__cause__ or error.__context__, Cancelled) or (should_stop and should_stop()):
                raise Cancelled() from None
            print(f"downloader: {error}", file=sys.stderr)
            raise Plain(from_downloader(str(error))) from error
        try:
            path = _saved(folder)
            probe.probe(path)
            break
        except NoSound:
            print(f"downloader: no sound in {fmt} for this link", file=sys.stderr)
        except Plain:
            print(f"downloader: unreadable file from {fmt} for this link", file=sys.stderr)
    else:
        raise Plain(LINK_NO_SOUND)
    meta = _meta(info)
    meta["thumbnail_file"] = _thumbnail(folder)
    meta["frames_url"] = _video_url(info)
    return path, meta


def _saved(folder):
    skip = {".jpg", ".jpeg", ".png", ".webp", ".part", ".ytdl", ".json"}
    files = [p for p in Path(folder).glob("source.*") if p.suffix.lower() not in skip]
    if not files:
        raise Plain(LINK_NO_SOUND)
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
