"""His setlist, pasted in: song titles in order onto the song tracks, and the artist, venue and date when
the setlist has them. Two ways in:

- the setlist as text, one song per line. Numbering, times, bullets and "Encore" or "Set 2" lines are tidied away.
- a setlist.fm link. The public page is read as any browser would, with no account or key.

Only titles and details change. No cut is ever moved: when the counts differ, what lines up is applied
and the rest is said plainly, for him to fix.
"""
import html
import re
import urllib.request
from datetime import datetime
from urllib.parse import urlsplit

from .analyze import has_music, name_tracks, no_music_kind
from .problems import Plain

NUMBER = re.compile(r"^\s*(?:#|no\.?\s*)?\d{1,3}\s*(?:[.):\]\-–—]+|\s)\s*", re.I)
BULLET = re.compile(r"^\s*[\-–—•*·>|]+\s*")
TIME = re.compile(r"[\[(]?\b(?:\d{1,2}:)?\d{1,2}:\d{2}\b[\])]?")
HEADER = re.compile(r"^\s*(?:encore(?:\s*\d+|\s+break)?|set\s*(?:\d+|one|two|three|list)|setlist|main\s+set|"
                    r"intermission|interval|break|tape|intro tape)\s*[:.\-–—]?\s*$", re.I)
LEAD_HEADER = re.compile(r"^\s*(?:encore(?:\s*\d+)?|e\d+|set\s*\d+)\s*[:\-–—]\s*", re.I)
# A line that only says there was talking, crowd or quiet here is not a song, so it takes no song's place.
NOT_A_SONG = re.compile(r"^\s*(?:speech|banter|talk(?:ing)?|crowd|audience|applause|silence|tuning|"
                        r"crowd noise|stage talk)\s*\d*\s*$", re.I)
TAIL_JUNK = re.compile(r"\s*(?:play video|\(\s*\))\s*$", re.I)


def _tidy(line):
    line = html.unescape(line).replace(" ", " ").strip()
    if not line or HEADER.match(line) or NOT_A_SONG.match(line):
        return ""
    line = BULLET.sub("", line)
    line = NUMBER.sub("", line)
    line = LEAD_HEADER.sub("", line)
    line = TIME.sub("", line)
    line = TAIL_JUNK.sub("", line)
    line = re.sub(r"\s{2,}", " ", line).strip(" \t-–—:|.\"“”")
    return "" if HEADER.match(line) or NOT_A_SONG.match(line) else line[:120]


def from_text(text):
    """{"songs": [...]} from pasted text."""
    songs = [t for t in (_tidy(line) for line in (text or "").splitlines()) if t]
    if not songs:
        raise Plain("No songs found in that. Paste one song per line, or a setlist.fm link.")
    return {"songs": songs}


def is_setlistfm(text):
    text = (text or "").strip()
    if "\n" in text or " " in text:
        return False
    host = urlsplit(text if "://" in text else "https://" + text).netloc.lower()
    return host == "setlist.fm" or host.endswith(".setlist.fm")


def _get(url):
    """The public page, as a browser asks for it. No account, no key, nothing about him is sent."""
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Macintosh) LiveAlbum/1.0",
                                                   "Accept-Language": "en"})
    try:
        with urllib.request.urlopen(request, timeout=20) as reply:
            return reply.read(3_000_000).decode("utf-8", "replace")
    except Exception:
        raise Plain("setlist.fm couldn't be reached. Check the internet connection, or paste the songs as text.")


def from_setlistfm(url, get=_get):
    """{"songs", "artist", "venue", "date"} from a setlist.fm setlist page."""
    url = url.strip()
    if "://" not in url:
        url = "https://" + url
    if not url.startswith("https://") or "/setlist/" not in urlsplit(url).path:
        raise Plain("That isn't a setlist.fm setlist link. Open the show's setlist on setlist.fm and copy its link.")
    page = get(url)
    songs = [_tidy(re.sub(r"<[^>]+>", "", m)) for m in
             re.findall(r'<a[^>]*class="[^"]*\bsongLabel\b[^"]*"[^>]*>(.*?)</a>', page, re.S)]
    songs = [s for s in songs if s]
    if not songs:
        raise Plain("That setlist.fm page has no songs listed yet.")
    out = {"songs": songs}
    title = re.search(r'<meta[^>]+property="og:title"[^>]+content="([^"]+)"', page) or \
        re.search(r"<title>(.*?)</title>", page, re.S)
    if title:
        head = html.unescape(title.group(1)).split("|")[0].strip()
        found = re.match(r"(.+?)\s+(?:Concert\s+)?Setlist\s+at\s+(.+?)\s+on\s+([A-Z][a-z]+ \d{1,2}, \d{4})", head)
        if found:
            out["artist"], out["venue"] = found.group(1).strip(), found.group(2).strip()
            try:
                out["date"] = datetime.strptime(found.group(3), "%B %d, %Y").strftime("%Y-%m-%d")
            except ValueError:
                pass
    return out


def read(text, get=_get):
    """Whatever he pasted: a setlist.fm link, or the songs as text."""
    return from_setlistfm(text, get) if is_setlistfm(text) else from_text(text)


def apply(data, album, imported):
    """Titles in order onto the kept song tracks. Parts with no music (silence, talking, crowd) are skipped:
    they get no song title, keep their Speech / Audience / Silence names, and can still be named by hand.
    Returns one plain line."""
    for t in data["tracks"]:
        if t.get("setlist_gap"):
            t["check"], t["setlist_gap"] = "", False
    skipped = []
    for t in data["tracks"]:
        # A track marked a song that the strip shows has no music in it (a cut that split off silence, say)
        # is not a song. He can always type it back to a song, and then it counts.
        if t["type"] == "song" and t.get("keep", True) is not False and not t.get("type_from") \
                and not has_music(data, t):
            t["type"], t["label"] = no_music_kind(data, t), ""
            if t.get("title_from") in ("default", "setlist", "", None):
                t["title"], t["title_from"] = "", ""
            skipped.append(t)
    name_tracks(data["tracks"], data)
    songs = [t for t in data["tracks"] if t["type"] == "song" and t.get("keep", True) is not False]
    titles = imported["songs"]
    for track, title in zip(songs, titles):
        track["title"], track["title_from"] = title, "setlist"
    for track in songs[len(titles):]:
        if not track.get("check"):
            track["check"] = "The setlist ran out before this song. Type its title, or join it to the song before."
            track["setlist_gap"] = True
    for key in ("artist", "venue", "date"):
        if imported.get(key):
            album[key] = imported[key]
    if imported.get("artist"):
        album["album_artist"] = imported["artist"]
    if imported.get("venue") and (not album.get("album") or album["album"] == "Live" or album["album"].startswith("Live at ")):
        album["album"] = f"Live at {imported['venue']}"[:120]
    placed = min(len(songs), len(titles))
    said = f"{placed} title{'s' if placed != 1 else ''} placed from the setlist."
    if len(titles) > len(songs):
        extra = titles[len(songs):]
        names = ", ".join(extra[:3]) + (f" and {len(extra) - 3} more" if len(extra) > 3 else "")
        said = (f"Setlist has {len(titles)} songs, the show has {len(songs)}. {placed} placed in order; "
                f"not placed: {names}. A song may be two tracks joined, or cut short.")
    elif len(titles) < len(songs):
        said = (f"Setlist has {len(titles)} songs, the show has {len(songs)}. {placed} placed in order; "
                f"the last {len(songs) - placed} are marked for you to name.")
    quiet = [t for t in data["tracks"] if t["type"] in ("banter", "crowd")]
    if quiet:
        said += f" {len(quiet)} part{'s' if len(quiet) != 1 else ''} with no music skipped."
    if skipped:
        nums = ", ".join(str(t["number"]) for t in skipped)
        said += (f" Track{'s' if len(skipped) != 1 else ''} {nums} had no music in "
                 f"{'them' if len(skipped) != 1 else 'it'}, so {'they are' if len(skipped) != 1 else 'it is'} "
                 f"no longer counted as a song.")
    return said
