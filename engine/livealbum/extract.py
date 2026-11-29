"""Turn the source into two working files with ffmpeg:

- master.wav: every sample of the source at its own rate, as 32-bit float (or its own integers), never resampled.
  All tracks are cut from this, sample-exact.
- listen.wav: 16 kHz mono, only for listening for songs. Never used for output.
"""
import functools
import os
import subprocess
from pathlib import Path

import numpy as np


def ffmpeg(args, progress=None, duration=0):
    """Run ffmpeg quietly. `progress(fraction)` is called while it works."""
    cmd = ["ffmpeg", "-hide_banner", "-nostdin", "-y", "-loglevel", "error"]
    if progress and duration:
        cmd += ["-progress", "pipe:1", "-nostats"]
    proc = subprocess.Popen(cmd + args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if progress and duration:
        for line in proc.stdout:
            if line.startswith("out_time_us="):
                try:
                    progress(min(1.0, int(line.split("=")[1]) / 1e6 / duration))
                except ValueError:
                    pass
    _, err = proc.communicate()
    if proc.returncode:
        # Never shown to him as is: it goes to problem.txt and the log, with the command that was run.
        raise RuntimeError(f"ffmpeg stopped.\nCommand: {' '.join(cmd + args)}\nffmpeg said:\n{err.strip()[-6000:]}")


@functools.lru_cache(maxsize=None)
def has_soxr():
    """Homebrew's ffmpeg is built without the soxr resampler, so it can't be assumed. Asked once."""
    if os.environ.get("LIVEALBUM_NO_SOXR"):
        return False
    out = subprocess.run(["ffmpeg", "-hide_banner", "-nostdin", "-loglevel", "error", "-f", "lavfi",
                          "-i", "sine=d=0.1:sample_rate=44100", "-af", "aresample=48000:resampler=soxr",
                          "-f", "null", "-"], capture_output=True)
    return out.returncode == 0


def resample(rate=None):
    """The best resampling this ffmpeg has: soxr at its highest precision, or else ffmpeg's own resampler
    set to a long Kaiser filter, which is transparent for music too."""
    head = f"aresample={rate}:" if rate else "aresample="
    if has_soxr():
        return head + "resampler=soxr:precision=28"
    return head + "resampler=swr:filter_size=256:phase_shift=14:cutoff=0.97:filter_type=kaiser:kaiser_beta=12"


def master_format(info):
    """Lossless sources keep their own integers; lossy ones decode to float so no bit is rounded away."""
    if info["lossless"] and info["bits"] and info["bits"] <= 16:
        return "pcm_s16le"
    if info["lossless"] and info["bits"] and info["bits"] <= 24:
        return "pcm_s24le"
    return "pcm_f32le"


def make_master(source, info, folder, progress=None):
    out = Path(folder) / "master.wav"
    ffmpeg(["-i", str(source), "-map", f"0:{info['stream']}", "-vn", "-sn", "-dn",
            "-c:a", master_format(info), "-rf64", "auto", str(out)], progress, info["duration"])
    return out


def make_listen(master, folder):
    out = Path(folder) / "listen.wav"
    ffmpeg(["-i", str(master), "-ac", "1", "-ar", "16000", "-af", resample(),
            "-c:a", "pcm_f32le", str(out)])
    return out


def read_wav(path, start=0.0, seconds=None, rate=None):
    """Float samples from one of our WAVs (interleaved when stereo), read through ffmpeg so RF64 works."""
    args = ["-ss", f"{start:.6f}"] if start else []
    if seconds is not None:
        args += ["-t", f"{seconds:.6f}"]
    cmd = ["ffmpeg", "-hide_banner", "-nostdin", "-loglevel", "error", *args, "-i", str(path)]
    if rate:
        cmd += ["-ar", str(rate)]
    cmd += ["-f", "f32le", "-c:a", "pcm_f32le", "-"]
    raw = subprocess.run(cmd, capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype="<f4")


def wav_info(path):
    """(sample_rate, channels, frames) of one of our WAVs, from ffprobe so RF64 works too."""
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a:0", "-count_packets",
                          "-show_entries", "stream=sample_rate,channels,duration_ts",
                          "-of", "csv=p=0", str(path)], capture_output=True, text=True, check=True).stdout
    rate, channels, frames = out.strip().split(",")[:3]
    return int(rate), int(channels), int(frames)


def preview(master, start, seconds, out):
    """A short 16-bit WAV to listen around a cut."""
    ffmpeg(["-ss", f"{max(0.0, start):.3f}", "-t", f"{seconds:.3f}", "-i", str(master),
            "-c:a", "pcm_s16le", str(out)])
    return out


def _layout(path):
    """(data offset, numpy dtype or 's24', channels, bytes per frame) of a WAV or RF64 file we wrote."""
    import struct
    with open(path, "rb") as handle:
        head = handle.read(65536)
    pos, fmt = 12, None
    while pos < len(head) - 8:
        kind, size = head[pos:pos + 4], struct.unpack("<I", head[pos + 4:pos + 8])[0]
        if kind == b"fmt ":
            code, channels, _, _, align, bits = struct.unpack("<HHIIHH", head[pos + 8:pos + 24])
            if code == 0xFFFE:  # extensible: the real format code is the first two bytes of the sub-format
                code = struct.unpack("<H", head[pos + 32:pos + 34])[0]
            fmt = (code, channels, align, bits)
        if kind == b"data" and fmt:
            code, channels, align, bits = fmt
            kind_ = "<f4" if code == 3 and bits == 32 else "<i2" if bits == 16 else "s24" if bits == 24 else None
            if not kind_:
                break
            return pos + 8, kind_, channels, align
        pos += 8 + size + (size & 1)
    raise ValueError("Not a WAV file this app made.")


def frame_count(path):
    offset, _, _, align = _layout(path)
    return (Path(path).stat().st_size - offset) // align


def exact(path, start_sample, count):
    """Exactly `count` frames from `start_sample`, as float32 (frames, channels), read straight from the file."""
    offset, kind, channels, align = _layout(path)
    count = max(0, min(count, frame_count(path) - start_sample))
    with open(path, "rb") as handle:
        handle.seek(offset + start_sample * align)
        raw = handle.read(count * align)
    if kind == "<f4":
        data = np.frombuffer(raw, dtype="<f4")
    elif kind == "<i2":
        data = np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768.0
    else:
        b = np.frombuffer(raw, dtype=np.uint8).reshape(-1, 3).astype(np.int32)
        value = b[:, 0] | (b[:, 1] << 8) | (b[:, 2] << 16)
        data = (np.where(value >= 1 << 23, value - (1 << 24), value) / float(1 << 23)).astype(np.float32)
    return data.reshape(-1, channels)


def peak(path, chunk=2_000_000):
    """The loudest sample in the master (above 1.0 means the source's own decode goes over full scale)."""
    total, top, pos = frame_count(path), 0.0, 0
    while pos < total:
        block = exact(path, pos, chunk)
        if len(block):
            top = max(top, float(np.max(np.abs(block))))
        pos += chunk
    return top
