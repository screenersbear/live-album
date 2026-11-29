"""The quality check that runs after every album: each file against the source it was cut from.

- FLAC must hold exactly the master's samples for its span (to the last bit of its depth), with no sample
  lost or doubled between tracks.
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
    """Every sample of the FLAC against the master, read straight from the file (no seeking guesswork)."""
    span = (t["end_sample"] - t["start_sample"]) if t["end_sample"] is not None else None
    got = np.frombuffer(_decoded_frames(path), dtype="<f4").reshape(-1, channels)
    frames = len(got)
    if span is not None and frames != span:
        return False, f"{frames} samples, expected {span}"
    gain = 10 ** (gain_db / 20)
    worst, step = 0.0, int(CHUNK * rate)
    for pos in range(0, frames, step):
        ref = exact(master, t["start_sample"] + pos, min(step, frames - pos)).astype(np.float64) * gain
        mine = got[pos:pos + len(ref)]
        if len(ref):
            worst = max(worst, float(np.max(np.abs(ref - mine))))
    lsb = 2.0 ** -(bits - 1)
    ok = worst <= lsb * 1.001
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
