"""Check 21: titles and cover live inside each file, in the forms Apple Music, Windows and phones read.

MP3: ID3v2.3, UTF-16 text, an iTunes-style front cover (baseline 4:2:0 JPEG, at most 1600 px).
FLAC: Vorbis comments and a front-cover picture block. Read back with mutagen and, separately, ffprobe.
"""
import json
import subprocess

from mutagen.flac import FLAC
from mutagen.id3 import ID3

from livealbum import cover, tags, verify

META = {"artist": "Sigur Rós", "album_artist": "Various Artists", "album": "Live — Ålborg", "date": "2024-05-02",
        "genre": "Rock", "venue": "Gigantium"}


def _tone(path, codec):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "sine=f=440:d=2", "-c:a", codec, str(path)],
                   check=True)
    return str(path)


def test_tags_and_cover_travel_inside_the_files(tmp_path):
    pic = tmp_path / "big.png"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=orange:s=3000x3000:d=1",
                    "-frames:v", "1", str(pic)], check=True)
    art = cover.for_tags(pic, tmp_path / "tag-art.jpg")
    data = art.read_bytes()
    assert b"\xff\xc0" in data and b"\xff\xc2" not in data          # baseline, not progressive
    assert cover.size(art) == (1600, 1600)
    files = {"mp3": [_tone(tmp_path / "01.mp3", "libmp3lame")], "flac": [_tone(tmp_path / "01.flac", "flac")]}
    track = {"title": "Hoppípolla", "disc_number": 1}
    tags.tag_all(files, [track], META, art)

    id3 = ID3(files["mp3"][0])
    assert id3.version[:2] == (2, 3)
    assert str(id3["TIT2"]) == "Hoppípolla" and id3["TIT2"].encoding == 1           # UTF-16, as v2.3 allows
    assert str(id3["TPE2"]) == "Various Artists" and str(id3["TPE1"]) == "Sigur Rós"
    apic = id3.getall("APIC")[0]
    assert apic.type == 3 and apic.mime == "image/jpeg" and apic.data == data
    flac = FLAC(files["flac"][0])
    assert flac["albumartist"] == ["Various Artists"] and flac["album"] == ["Live — Ålborg"]
    assert flac.pictures[0].type == 3

    for path in (files["mp3"][0], files["flac"][0]):   # a second reader, with no knowledge of how they were written
        probe = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_format", "-show_streams", "-of", "json",
                                           path], capture_output=True, text=True, check=True).stdout)
        found = {k.lower(): v for k, v in probe["format"].get("tags", {}).items()}
        assert found["title"] == "Hoppípolla" and found["artist"] == "Sigur Rós"
        assert found.get("album_artist", found.get("albumartist")) == "Various Artists"
        assert any(s.get("disposition", {}).get("attached_pic") for s in probe["streams"])

    checks = verify.check_tags(files, True)
    assert all(c["ok"] for c in checks), checks
    assert not list(tmp_path.glob("._*")), "no sidecar files"
