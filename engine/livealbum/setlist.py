"""Read a setlist from what the page says: its chapters, or timestamped lines in its description.

Many concert uploads list the songs as "12:34 Song name". Those become the titles, matched to the songs
the app hears by time. Plain numbered lists without times are used in order.
"""
import re

STAMP = re.compile(r"(?<![\d:])((?:\d{1,2}:)?\d{1,2}:\d{2})(?![\d:])")
LEAD = re.compile(r"^[\s\-–—•*·|:.)\]]+|[\s\-–—•*·|:.(\[]+$")
NUMBERED = re.compile(r"^\s*(\d{1,2})[.)]\s+(.{2,80})$")
NOT_SONGS = re.compile(r"\b(intro|outro|banter|tuning|encore break|crowd|talk|speech|applause|soundcheck|start|end)\b", re.I)


def seconds(stamp):
    total = 0
    for part in stamp.split(":"):
        total = total * 60 + int(part)
    return total


def from_text(text):
    """[(start_seconds or None, title)] from description text."""
    timed = []
    for line in (text or "").splitlines():
        match = STAMP.search(line)
        if not match:
            continue
        title = (line[:match.start()] + " " + line[match.end():]).strip()
        title = LEAD.sub("", title).strip().strip('"“”')
        title = re.sub(r"\s{2,}", " ", title)
        if 1 < len(title) <= 120:
            timed.append((seconds(match.group(1)), title))
    timed = _increasing(timed)
    if len(timed) >= 2:
        return timed
    numbered = [(None, m.group(2).strip()) for m in (NUMBERED.match(l) for l in (text or "").splitlines()) if m]
    return numbered if len(numbered) >= 2 else []


def _increasing(items):
    """Keep the longest run where times go up, so stray times in the text do not break the list."""
    out = []
    for start, title in items:
        if not out or start > out[-1][0]:
            out.append((start, title))
    return out


def from_page(meta):
    if meta.get("chapters") and len(meta["chapters"]) >= 2:
        return [(c["start"], c["title"]) for c in meta["chapters"] if c.get("title")]
    return from_text(meta.get("description", ""))


def is_song_title(title):
    return not NOT_SONGS.search(title or "")


def match_titles(tracks, listed, offset=0.0):
    """Give each song track a title from the list. Timed entries go to the song they fall inside or nearest;
    untimed entries go to songs in order. Returns how many titles were placed."""
    songs = [t for t in tracks if t["type"] == "song"]
    listed = [(s, title) for s, title in listed if is_song_title(title)]
    if not songs or not listed:
        return 0
    placed = 0
    if all(s is not None for s, _ in listed):
        taken = set()
        for start, title in listed:
            start = start - offset
            best = min(songs, key=lambda t: _distance(t, start))
            if id(best) in taken or _distance(best, start) > 90:
                continue
            taken.add(id(best))
            best["title"], best["title_from"] = title, "page"
            placed += 1
    else:
        for track, (_, title) in zip(songs, listed):
            track["title"], track["title_from"] = title, "page"
            placed += 1
    return placed


def _distance(track, t):
    """A listed time marks where a song starts, so the nearest start wins."""
    return abs(t - track["start"])
