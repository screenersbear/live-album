"""Write titles, album details and cover art into every file, with mutagen (free, pure Python)."""
from pathlib import Path

from mutagen.flac import FLAC, Picture
from mutagen.id3 import APIC, COMM, ID3, TALB, TCON, TDRC, TIT2, TPE1, TPE2, TPOS, TRCK, TXXX
from mutagen.mp4 import MP4, MP4Cover
from mutagen.oggopus import OggOpus
from mutagen.oggvorbis import OggVorbis

GENRES = ["Rock", "Pop", "Hip-Hop", "R&B", "Jazz", "Electronic", "Folk", "Indie", "Metal", "Punk", "Soul",
          "Blues", "Country", "Classical", "Latin", "Reggae", "Other"]


def fields(meta, track, total):
    title = track["title"]
    return {
        "title": title, "artist": track.get("artist") or meta.get("artist", ""),
        "album": meta.get("album", ""), "album_artist": meta.get("album_artist") or meta.get("artist", ""),
        "date": meta.get("date", ""), "genre": meta.get("genre", ""), "comment": meta.get("comment", ""),
        "track": track["disc_number"], "total": total, "venue": meta.get("venue", ""),
    }


def tag_file(path, f, cover=None):
    suffix = Path(path).suffix.lower()
    if suffix == ".flac":
        _vorbis(FLAC(path), f, cover, flac=True)
    elif suffix == ".mp3":
        _id3(path, f, cover)
    elif suffix == ".m4a":
        _mp4(path, f, cover)
    elif suffix == ".opus":
        _vorbis(OggOpus(path), f, cover)
    elif suffix == ".ogg":
        _vorbis(OggVorbis(path), f, cover)


def _picture(cover):
    pic = Picture()
    pic.type, pic.mime, pic.desc = 3, "image/jpeg", "Front cover"
    pic.data = Path(cover).read_bytes()
    return pic


def _vorbis(audio, f, cover, flac=False):
    audio.delete()
    pairs = {"TITLE": f["title"], "ARTIST": f["artist"], "ALBUM": f["album"], "ALBUMARTIST": f["album_artist"],
             "DATE": f["date"], "GENRE": f["genre"], "COMMENT": f["comment"], "TRACKNUMBER": str(f["track"]),
             "TRACKTOTAL": str(f["total"]), "LOCATION": f["venue"]}
    for key, value in pairs.items():
        if value:
            audio[key] = value
    if cover:
        if flac:
            audio.clear_pictures()
            audio.add_picture(_picture(cover))
        else:
            import base64
            audio["METADATA_BLOCK_PICTURE"] = base64.b64encode(_picture(cover).write()).decode("ascii")
    audio.save()


def _id3(path, f, cover):
    tags = ID3()
    tags.add(TIT2(encoding=3, text=f["title"]))
    tags.add(TRCK(encoding=3, text=f"{f['track']}/{f['total']}"))
    tags.add(TPOS(encoding=3, text="1/1"))
    for frame, key in ((TPE1, "artist"), (TALB, "album"), (TPE2, "album_artist"), (TDRC, "date"), (TCON, "genre")):
        if f[key]:
            tags.add(frame(encoding=3, text=f[key]))
    if f["comment"]:
        tags.add(COMM(encoding=3, lang="eng", desc="", text=f["comment"]))
    if f["venue"]:
        tags.add(TXXX(encoding=3, desc="VENUE", text=f["venue"]))
    if cover:
        # Written the way iTunes writes it: Latin-1, no description, front cover.
        tags.add(APIC(encoding=0, mime="image/jpeg", type=3, desc="", data=Path(cover).read_bytes()))
    # ID3v2.3, not 2.4: Apple Music shows art from 2.3 tags reliably and has skipped it in some 2.4 tags.
    tags.update_to_v23()
    tags.save(path, v2_version=3)


def _mp4(path, f, cover):
    audio = MP4(path)
    audio.delete()
    pairs = {"\xa9nam": f["title"], "\xa9ART": f["artist"], "\xa9alb": f["album"], "aART": f["album_artist"],
             "\xa9day": f["date"], "\xa9gen": f["genre"], "\xa9cmt": f["comment"]}
    for key, value in pairs.items():
        if value:
            audio[key] = [value]
    audio["trkn"] = [(f["track"], f["total"])]
    if cover:
        audio["covr"] = [MP4Cover(Path(cover).read_bytes(), imageformat=MP4Cover.FORMAT_JPEG)]
    audio.save()


def tag_all(files, tracks, meta, cover):
    total = len(tracks)
    for paths in files.values():
        for path, track in zip(paths, tracks):
            tag_file(path, fields(meta, track, total), cover)
