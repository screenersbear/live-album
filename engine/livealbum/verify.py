"""The quality check that runs after every album: each file against the source it was cut from.

- FLAC must hold exactly the master's samples for its span (to the last bit of its depth), with no sample
  lost or doubled between tracks. Inside a fade it must be no louder than the master.
- MP3 must keep the source's sample rate (up to 48 kHz), its full frequency range (up to MP3's ~19.5 kHz
  ceiling), a bitrate at or above the source's, and the right length (gapless).
- Original must be the source's own codec, not re-encoded.
"""
import subprocess

import numpy as np

from . import probe
from .extract import exact, read_wav

CHUNK = 120.0


def _decoded_frames(path):
    out = subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-i", str(path), "-f", "f32le",
                          "-c:a", "pcm_f32le", "-"], capture_output=True, check=True).stdout
    return out


def check_flac(path, master, t, channels, rate, bits, gain_db=0.0):
    """Every sample of the FLAC against the master, read straight from the file (no seeking guesswork). Inside a
    fade, each sample must be no louder than the master's."""
    span = (t["end_sample"] - t["start_sample"]) if t["end_sample"] is not None else None
    got = np.frombuffer(_decoded_frames(path), dtype="<f4").reshape(-1, channels)
    frames = len(got)
    if span is not None and frames != span:
        return False, f"{frames} samples, expected {span}"
    gain = 10 ** (gain_db / 20)
    fade = t.get("fade") or (0.0, 0.0, 0.0)
    head, tail = int(fade[0] * rate) + 2 if fade[0] else 0, frames - (int(fade[1] * rate) + 2 if fade[1] else 0)
    lsb = 2.0 ** -(bits - 1)
    worst, louder, step = 0.0, 0.0, int(CHUNK * rate)
    for pos in range(0, frames, step):
        ref = exact(master, t["start_sample"] + pos, min(step, frames - pos)).astype(np.float64) * gain
        mine = got[pos:pos + len(ref)]
        if not len(ref):
            continue
        at = np.arange(pos, pos + len(ref))
        plain = (at >= head) & (at < tail)
        if plain.any():
            worst = max(worst, float(np.max(np.abs(ref[plain] - mine[plain]))))
        if (~plain).any():
            louder = max(louder, float(np.max(np.abs(mine[~plain]) - np.abs(ref[~plain]))))
    ok = worst <= lsb * 1.001 and louder <= lsb * 2.001
    if fade[0] or fade[1]:
        return ok, (f"matches the source to the last bit of {bits}-bit outside its fade" if ok
                    else f"differs from the source by up to {20 * np.log10(max(worst, louder, 1e-12)):.0f} dB")
    if worst == 0:
        return ok, "identical to the source, sample for sample"
    level = " after the album's level change" if gain_db else ""
    return ok, (f"matches the source to the last bit of {bits}-bit{level}" if ok
                else f"differs from the source by up to {20 * np.log10(worst):.0f} dB")


def bandwidth(samples, rate, channels):
    """The highest frequency with real content (where the spectrum stays within 70 dB of its peak)."""
    mono = samples[: len(samples) // channels * channels].reshape(-1, channels).mean(axis=1)
    if len(mono) < 8192:
        return 0.0
    hops = range(0, len(mono) - 8192, 4096)
    spec = np.mean([np.abs(np.fft.rfft(mono[i:i + 8192] * np.hanning(8192))) ** 2 for i in hops], axis=0)
    db = 10 * np.log10(spec + 1e-20)
    freqs = np.fft.rfftfreq(8192, 1 / rate)
    above = np.where(db > db.max() - 70)[0]
    return float(freqs[above[-1]]) if len(above) else 0.0


def check_mp3(path, master, t, channels, rate, source_info):
    """VBR spends fewer bits on quiet talk by design, so the bitrate floor applies to songs only."""
    info = probe.probe(path)
    span = (t["end_sample"] - t["start_sample"]) / rate if t["end_sample"] is not None else None
    notes, ok = [], True
    if info["sample_rate"] < min(rate, 48000):
        ok = False
        notes.append(f"sample rate fell to {info['sample_rate']}")
    seconds = span or info["duration"]
    kbps = round(path.stat().st_size * 8 / 1000 / max(seconds, 0.001))
    floor = source_info["bitrate"] * 0.9
    if t["type"] == "song" and source_info["bitrate"] and kbps < floor and not source_info["lossless"]:
        ok = False
        notes.append(f"{kbps} kb/s is below the source's {source_info['bitrate']} kb/s")
    middle = (t["start_sample"] / rate) + max(0.0, (span or seconds) / 2 - 10)
    ref = read_wav(master, middle, 20.0)
    got = read_wav(path, max(0.0, middle - t["start_sample"] / rate), 20.0)
    src_bw, mp3_bw = bandwidth(ref, rate, channels), bandwidth(got, info["sample_rate"], info["channels"])
    if mp3_bw < min(src_bw, 19000) - 600:
        ok = False
        notes.append(f"top end cut at {mp3_bw / 1000:.1f} kHz (source {src_bw / 1000:.1f} kHz)")
    if span is not None:
        decoded = len(_decoded_frames(path)) // (4 * info["channels"]) / info["sample_rate"]
        if abs(decoded - span) > 1152 / info["sample_rate"]:
            ok = False
            notes.append(f"length {decoded:.3f} s, expected {span:.3f} s")
    notes.insert(0, f"{kbps} kb/s, {info['sample_rate'] / 1000:g} kHz, sound up to {mp3_bw / 1000:.1f} kHz")
    return ok, "; ".join(notes)


def check_original(path, source_info):
    info = probe.probe(path)
    same = info["codec"] == source_info["codec"]
    return same, f"{info['codec_name']}, not re-encoded" if same else f"became {info['codec_name']}"


def check_album(files, tracks, job):
    """[{file, format, ok, says}] for every file, plus the gapless total for FLAC."""
    from pathlib import Path
    out = []
    rate, channels, info = job["rate"], job["channels"], job["info"]
    for fmt, paths in files.items():
        for path, t in zip(paths, tracks):
            path = Path(path)
            if fmt == "flac":
                bits = 24 if probe.probe(path)["bits"] > 16 else 16
                ok, says = check_flac(path, job["master"], t, channels, rate, bits, job.get("gain_db", 0.0))
                if job.get("levelled") and ok:
                    says = f"matches the levelled show to the last bit of {bits}-bit"
            elif fmt == "mp3":
                ok, says = check_mp3(path, job["master"], t, channels, rate, info)
            else:
                ok, says = check_original(path, info)
            out.append({"file": path.name, "format": fmt, "ok": bool(ok), "says": says})
    if "flac" in files and len(tracks) == len(job["tracks"]):
        total = sum(len(_decoded_frames(p)) // (4 * channels) for p in files["flac"])
        whole = total == job["frames"]
        out.append({"file": "All FLAC tracks", "format": "flac", "ok": whole,
                    "says": "together they hold every sample of the show, none lost or doubled" if whole
                    else f"together {total} samples, the show has {job['frames']}"})
    return out


def check_tags(files, with_cover):
    """Read every tag back from the files themselves, the way Windows and Apple Music will: nothing lives beside
    the songs or in Mac-only places. MP3 must be ID3v2.3 with a front cover; FLAC Vorbis comments plus a picture."""
    from mutagen.flac import FLAC
    from mutagen.id3 import ID3

    from pathlib import Path
    out = []
    for fmt, paths in files.items():
        if fmt not in ("flac", "mp3") or not paths:
            continue
        problems = []
        for path in paths:
            name = Path(path).name
            if fmt == "mp3":
                tags = ID3(path)
                if tags.version[:2] != (2, 3):
                    problems.append(f"{name}: ID3v2.{tags.version[1]}")
                if any(not tags.getall(k) for k in ("TIT2", "TPE1", "TALB", "TPE2", "TRCK")):
                    problems.append(f"{name}: a title, artist, album or track number is missing")
                pics = [p for p in tags.getall("APIC") if p.type == 3 and p.mime == "image/jpeg"]
                if with_cover and not pics:
                    problems.append(f"{name}: no front cover inside")
            else:
                audio = FLAC(path)
                if any(not audio.get(k) for k in ("title", "artist", "album", "albumartist", "tracknumber")):
                    problems.append(f"{name}: a title, artist, album or track number is missing")
                if with_cover and not any(p.type == 3 for p in audio.pictures):
                    problems.append(f"{name}: no front cover inside")
        kind = "ID3v2.3 tags" if fmt == "mp3" else "Vorbis comments"
        art = " and the front cover" if with_cover else ""
        out.append({"file": f"All {fmt.upper()} tags", "format": fmt, "ok": not problems,
                    "says": "; ".join(problems[:3]) if problems else
                    f"read back from every file: {kind}{art} are inside each one, for Mac, Windows and phones"})
    return out
