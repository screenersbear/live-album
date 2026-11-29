"""A first guess at the album's details from the video page: artist, album name, date and venue.

Only a guess for him to correct on the sleeve screen. Nothing here goes to any outside service.
"""
import re

LIVE_WORDS = re.compile(r"\b(full (concert|show|set)|live (at|in|from)|concert|live|official( video)?|hd|4k|1080p)\b",
                        re.I)
DATE = re.compile(r"\b((19|20)\d\d)[-./ ](\d\d?)[-./ ](\d\d?)\b|\b(\d\d?)[-./](\d\d?)[-./]((19|20)\d\d)\b")
YEAR = re.compile(r"\b(19[5-9]\d|20[0-4]\d)\b")


PART = re.compile(r"[\[(]\s*(part|pt\.?)?\s*\d+\s*(/|of)\s*\d+\s*[\])]|\b(part|pt\.?)\s*\d+(\s*(/|of)\s*\d+)?\b",
                  re.I)


def _clean(text):
    text = re.sub(r"[\[(]\s*[\])]", " ", PART.sub(" ", text))
    text = re.sub(r"[\[(][^\])]*(full|hd|4k|1080|official|pro.?shot|audio)[^\])]*[\])]", " ", text, flags=re.I)
    return re.sub(r"\s{2,}", " ", text).strip(" -–|·:")


def guess(meta):
    title = _clean(meta.get("title", ""))
    artist = meta.get("artist", "")
    rest = title
    for sep in (" - ", " – ", " | ", ": "):
        if sep in title:
            first, second = title.split(sep, 1)
            if not artist:
                artist = first.strip()
            rest = second.strip() if artist.lower() == first.strip().lower() else title
            break
    if not artist:
        artist = re.sub(r"\s*(VEVO|Official|- Topic)$", "", meta.get("uploader", ""), flags=re.I).strip()
    venue = ""
    match = re.search(r"\blive (at|in|from) (the )?(.+?)(\s+(19|20)\d\d.*)?$", rest, re.I)
    if match:
        venue = _clean(match.group(3))
    date = meta.get("date", "")
    found = DATE.search(meta.get("title", ""))
    if found:
        if found.group(1):
            y, m, d = found.group(1), found.group(3), found.group(4)
        else:
            y, m, d = found.group(7), found.group(6), found.group(5)
        if 1 <= int(m) <= 12 and 1 <= int(d) <= 31:
            date = f"{y}-{int(m):02d}-{int(d):02d}"
    elif YEAR.search(meta.get("title", "")):
        date = YEAR.search(meta["title"]).group(1)
    rest = re.sub(r"\s{2,}", " ", DATE.sub("", rest)).strip(" -–|·:")
    album = rest if rest and rest.lower() != artist.lower() else ""
    if not album:
        album = f"Live at {venue}" if venue else "Live"
    return {"artist": artist, "album_artist": artist, "album": album[:120], "date": date, "venue": venue[:80],
            "genre": "", "comment": meta.get("webpage", "")}
