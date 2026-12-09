"""Press the album: one file per kept track, in each chosen format, cut sample-exact from the master."""
import math
import re
from pathlib import Path

from . import fades as fading
from . import quality
from . import extract
from .extract import ffmpeg


# Names Windows keeps for itself: a file called "CON" or "aux.flac" can't be made there.
RESERVED = {"con", "prn", "aux", "nul", *(f"com{n}" for n in range(1, 10)), *(f"lpt{n}" for n in range(1, 10))}


def safe(name, fallback="Untitled", most=120):
    """A file or folder name that macOS, Windows and every player accept, so albums copy between them."""
    name = re.sub(r'[\\/:*?"<>|\x00-\x1f]', " ", name or "")
    name = re.sub(r"\s{2,}", " ", name)[:most].strip(" .")
    if name.split(".")[0].strip().lower() in RESERVED:
        name = f"{name} (live)"
    return name or fallback


def album_folder(root, meta):
    # Shorter folder names keep a whole path inside Windows' 260-character limit.
    artist = safe(meta.get("album_artist") or meta.get("artist"), "Unknown artist", most=60)
    album = safe(meta.get("album"), "Live", most=70)
    year = (meta.get("date") or "")[:4]
    return Path(root).expanduser() / artist / (f"{album} ({year})" if year and year not in album else album)


def kept(tracks):
    """The tracks to press, numbered 1..n, with their exact sample spans."""
    out = []
    for i, t in enumerate(tracks):
        end = tracks[i + 1]["start_sample"] if i + 1 < len(tracks) else None
        if t.get("keep", True):
            out.append({**t, "end_sample": end})
    for n, t in enumerate(out, start=1):
        t["disc_number"] = n
    return out


def headroom(peak):
    """Lossy sources often decode a little over full scale (their peaks were rebuilt above 0 dB).
    FLAC and MP3 would clip those peaks, so the whole album is lowered by just enough, the same for every track.
    Returns the change in dB (0 or negative)."""
    if not peak or peak <= 1.0:
        return 0.0
    return -math.ceil((20 * math.log10(peak) + 0.01) * 10) / 10


def trim(t, gain_db=0.0):
    end = f":end_sample={t['end_sample']}" if t["end_sample"] is not None else ""
    chain = f"atrim=start_sample={t['start_sample']}{end},asetpts=PTS-STARTPTS"
    if gain_db:
        chain += f",volume={gain_db}dB:precision=double"
    return chain + fading.chain(t.get("fade"))


def flac(master, t, out, choice, gain_db=0.0):
    bits = int(choice.get("bits", 24))
    fmt = ["-sample_fmt", "s16"] if bits == 16 else ["-sample_fmt", "s32", "-bits_per_raw_sample", "24"]
    ffmpeg(["-i", str(master), "-af", trim(t, gain_db), "-map_metadata", "-1", "-c:a", "flac",
            "-compression_level", str(choice.get("level", 8)), *fmt, str(out)])


def mp3(master, t, out, choice, source_rate, gain_db=0.0):
    rate = quality.mp3_rate(source_rate)
    chain = trim(t, gain_db)
    if rate != source_rate:
        chain += "," + extract.resample(rate)
    ffmpeg(["-i", str(master), "-af", chain, "-map_metadata", "-1", "-c:a", "libmp3lame",
            *quality.mp3_args(choice), "-write_xing", "1", "-id3v2_version", "0", str(out)])


def original(source, stream, t, out, rate):
    start = t["start_sample"] / rate
    args = ["-ss", f"{start:.6f}"]
    if t["end_sample"] is not None:
        args += ["-to", f"{t['end_sample'] / rate:.6f}"]
    extra = ["-movflags", "+faststart"] if str(out).endswith(".m4a") else []
    # Times start at zero: a copied Opus cut otherwise begins at a negative time, which players refuse.
    ffmpeg([*args, "-i", str(source), "-map", f"0:{stream}", "-map_metadata", "-1", "-vn", "-c:a", "copy",
            "-avoid_negative_ts", "make_zero", *extra, str(out)])


def press(job, meta, formats, folder, progress=None, should_stop=None, gain=None):
    """Write every file. Returns {format: [paths in track order]}."""
    tracks = kept(job["tracks"])
    folder = Path(folder)
    plan = [f for f in ("flac", "mp3", "original") if formats.get(f, {}).get("on")]
    if "original" in plan and not formats["original"].get("ext"):
        plan.remove("original")
    out = {f: [] for f in plan}
    total, done = max(1, len(tracks) * len(plan)), 0
    gain = headroom(job.get("peak")) if gain is None else gain
    job["gain_db"] = gain
    fades = fading.effective(job)
    for t in tracks:                                  # (in, out, length): the Original copies stay unfaded
        a, b = fades.get(t["id"], (0.0, 0.0))
        end = t["end_sample"] / job["rate"] if t["end_sample"] is not None else t["end"]
        t["fade"] = (a, b, end - t["start_sample"] / job["rate"]) if a or b else None
    for fmt in plan:
        sub = folder / {"flac": "FLAC", "mp3": "MP3", "original": "Original"}[fmt]
        sub.mkdir(parents=True, exist_ok=True)
        for t in tracks:
            if should_stop and should_stop():
                raise InterruptedError()
            ext = {"flac": "flac", "mp3": "mp3"}.get(fmt) or formats["original"]["ext"]
            path = sub / f"{t['disc_number']:02d} {safe(t['title'], most=80)}.{ext}"
            if fmt == "flac":
                flac(job["master"], t, path, formats["flac"], gain)
            elif fmt == "mp3":
                mp3(job["master"], t, path, formats["mp3"], job["rate"], gain)
            else:
                original(job["source"], job["info"]["stream"], t, path, job["rate"])
            out[fmt].append(str(path))
            done += 1
            if progress:
                progress(done / total)
    return out, tracks
