"""One show from several parts: a performance split across a few videos or files, joined end to end.

- Every part is decoded at one shared rate (the highest among them) so nothing is made worse.
- When a part repeats the last few seconds of the part before it (common when a show is uploaded in pieces),
  the repeat is found by matching the sound itself and trimmed, so no moment appears twice.
- Where each join falls is kept. A song that runs across a join is marked for a listen; it is never cut there
  just because a video ended.
"""
import json
from pathlib import Path

import numpy as np

from . import extract

LISTEN_RATE = 16000
TEMPLATE = 1.5          # seconds from the end of one part looked for at the start of the next (shorter repeats are left)
GUARD = 0.1             # seconds at the end of a part let go when the next part has them too
SEARCH = 90.0           # how far into the next part to look
MATCH = 0.9             # how alike the sound must be to count as the same moment
LEAST_NEW = 1.0         # a part that adds less new sound than this (seconds) is a repeat and is left out


def target_format(infos):
    """The shared master: the highest rate and most channels of any part, float unless every part is lossless."""
    rate = max(i["sample_rate"] for i in infos)
    channels = max(i["channels"] for i in infos)
    if all(i["lossless"] for i in infos):
        bits = max(i["bits"] or 16 for i in infos)
        codec = "pcm_s16le" if bits <= 16 else "pcm_s24le"
    else:
        codec = "pcm_f32le"
    return rate, channels, codec


def part_master(source, info, folder, k, rate, channels, codec):
    """One part as a WAV in the shared format. Resampled only when its rate is lower, with the best resampler this ffmpeg has."""
    out = Path(folder) / f"part{k + 1}.wav"
    args = ["-i", str(source), "-map", f"0:{info['stream']}", "-vn", "-sn", "-dn"]
    chain = []
    if info["sample_rate"] != rate:
        chain.append(extract.resample(rate))
    if info["channels"] != channels:
        chain.append(f"aformat=channel_layouts={'stereo' if channels == 2 else f'{channels}c'}")
    if chain:
        args += ["-af", ",".join(chain)]
    extract.ffmpeg(args + ["-c:a", codec, "-rf64", "auto", str(out)])
    return out


def _mono(path, start, seconds, rate):
    """Mono samples at `rate`, for matching only."""
    import subprocess
    cmd = ["ffmpeg", "-hide_banner", "-nostdin", "-loglevel", "error", "-ss", f"{max(0.0, start):.6f}",
           "-t", f"{seconds:.6f}", "-i", str(path), "-ac", "1", "-ar", str(rate), "-f", "f32le", "-"]
    return np.frombuffer(subprocess.run(cmd, capture_output=True, check=True).stdout, dtype="<f4")


def _match(template, search):
    """Best offset and how alike it is (Pearson correlation, -1 to 1)."""
    m = len(template)
    if m == 0 or len(search) < m:
        return None, 0.0
    t = template - template.mean()
    size = 1 << int(np.ceil(np.log2(len(search) + m)))
    dots = np.fft.irfft(np.fft.rfft(search, size) * np.conj(np.fft.rfft(t, size)), size)[: len(search) - m + 1]
    csum = np.concatenate([[0.0], np.cumsum(search, dtype=np.float64)])
    csq = np.concatenate([[0.0], np.cumsum(search.astype(np.float64) ** 2)])
    sums = csum[m:] - csum[:-m]
    spread = np.sqrt(np.maximum((csq[m:] - csq[:-m]) - sums ** 2 / m, 0)) * np.sqrt(np.sum(t ** 2))
    score = np.where(spread > 1e-9, dots / np.maximum(spread, 1e-9), 0.0)
    best = int(np.argmax(score))
    return best, float(score[best])


def overlap(a_path, b_path, rate, channels):
    """Where part B repeats the end of part A. Returns (samples to drop from A's end, first sample of B to keep),
    or (0, 0) when they don't overlap.

    The last moments of a file can hold the encoder's padding instead of the show, so A's last GUARD seconds
    are let go and B, which has those moments for real, carries on from the matching sample.
    Found coarsely at 16 kHz, then to the exact sample at the master rate."""
    a_frames = extract.frame_count(a_path)
    a_seconds, b_seconds = a_frames / rate, extract.frame_count(b_path) / rate
    if a_seconds < TEMPLATE * 2 + GUARD or b_seconds < TEMPLATE * 2:
        return 0, 0
    end = a_seconds - GUARD
    tail = _mono(a_path, end - TEMPLATE, TEMPLATE, LISTEN_RATE)
    if np.sqrt(np.mean(tail ** 2)) < 1e-4:          # near silence matches anything: don't guess
        return 0, 0
    head = _mono(b_path, 0.0, min(SEARCH, b_seconds), LISTEN_RATE)
    where, score = _match(tail.astype(np.float64), head.astype(np.float64))
    if where is None or score < MATCH:
        return 0, 0
    # Refine at the master rate, mono mix, within a few milliseconds of the coarse spot.
    a_end = a_frames - int(round(GUARD * rate))
    span = int(0.5 * rate)
    a_piece = extract.exact(a_path, a_end - span, span).mean(axis=1).astype(np.float64)
    rough = int(round(where * rate / LISTEN_RATE)) + int(TEMPLATE * rate)    # where A's kept end falls in B
    lo = max(0, rough - span - 64)
    b_piece = extract.exact(b_path, lo, span + 128).mean(axis=1).astype(np.float64)
    fine, fine_score = _match(a_piece, b_piece)
    if fine is None or fine_score < MATCH:
        return 0, 0
    return a_frames - a_end, lo + fine + span


def adds_nothing(a_path, b_path, rate):
    """True when part B is already wholly inside part A (the same video twice, or a clip of A's ending),
    so joining it would only play the same sound again. Two moments of B must both be found in A,
    a few seconds in and near its end, the same distance apart, so a repeated chorus doesn't count."""
    a_seconds, b_seconds = extract.frame_count(a_path) / rate, extract.frame_count(b_path) / rate
    if b_seconds < TEMPLATE * 4 or b_seconds > a_seconds + LEAST_NEW:
        return False
    look = min(a_seconds, b_seconds + 10.0, 1800.0)       # B could only sit in A's last stretch
    region_start = a_seconds - look
    region = _mono(a_path, region_start, look, LISTEN_RATE).astype(np.float64)
    spots = []
    for at in (min(5.0, b_seconds / 4), b_seconds - TEMPLATE * 2):
        tpl = _mono(b_path, at, TEMPLATE, LISTEN_RATE).astype(np.float64)
        if np.sqrt(np.mean(tpl ** 2)) < 1e-4:
            return False
        where, score = _match(tpl, region)
        if where is None or score < MATCH:
            return False
        spots.append(region_start + where / LISTEN_RATE - at)    # where B would start inside A
    return abs(spots[0] - spots[1]) < 0.05 and spots[0] + b_seconds <= a_seconds + LEAST_NEW


def concat(parts, cuts, out, codec):
    """Write the joined master: each part from its first new sample to its last kept one, end to end,
    nothing resampled again. cuts: [(first sample, samples dropped from the end)]."""
    args = []
    for p in parts:
        args += ["-i", str(p)]
    chains = []
    for k, (p, (first, drop)) in enumerate(zip(parts, cuts)):
        last = f":end_sample={extract.frame_count(p) - drop}" if drop else ""
        chains.append(f"[{k}:a]atrim=start_sample={first}{last},asetpts=PTS-STARTPTS[a{k}]")
    joined = "".join(f"[a{k}]" for k in range(len(parts))) + f"concat=n={len(parts)}:v=0:a=1[out]"
    extract.ffmpeg(args + ["-filter_complex", ";".join(chains + [joined]), "-map", "[out]", "-c:a", codec,
                           "-rf64", "auto", str(out)])
    return out


def combine(parts, folder, progress=None):
    """parts: [(source path, probe info)]. Returns (master path, info for the whole show, joins)."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    infos = [info for _, info in parts]
    rate, channels, codec = target_format(infos)
    wavs = []
    for k, (source, info) in enumerate(parts):
        wavs.append(part_master(source, info, folder, k, rate, channels, codec))
        if progress:
            progress((k + 1) / (len(parts) + 1))
    # Each part is matched against the last part kept. A part with (almost) nothing new is left out
    # whole, so ffmpeg is never handed an empty piece and nothing plays twice.
    least = int(LEAST_NEW * rate)
    frames = [extract.frame_count(w) for w in wavs]
    kept, firsts, drops, left_out = [], {}, {}, []
    for k, wav in enumerate(wavs):
        if not kept:
            if frames[k] < least and k < len(wavs) - 1:
                left_out.append(k + 1)
                continue
            kept.append(k)
            firsts[k], drops[k] = 0, 0
            continue
        if adds_nothing(wavs[kept[-1]], wav, rate):
            left_out.append(k + 1)
            continue
        a_drop, b_first = overlap(wavs[kept[-1]], wav, rate, channels)
        if frames[k] - b_first < least:
            left_out.append(k + 1)
            continue
        drops[kept[-1]] = a_drop
        kept.append(k)
        firsts[k], drops[k] = b_first, 0
    master = concat([wavs[k] for k in kept], [(firsts[k], drops[k]) for k in kept], folder / "master.wav", codec)
    joins, at = [], 0
    for n, k in enumerate(kept):
        if n:
            joins.append({"sample": at, "at": at / rate, "part": k + 1, "after": kept[n - 1] + 1,
                          "part_from": firsts[k] / rate,     # where in this part's own video the joined show picks up
                          "repeat_trimmed": round((firsts[k] + drops[kept[n - 1]]) / rate, 3)})
        at += frames[k] - firsts[k] - drops[k]
    for wav in wavs:
        wav.unlink()
    infos = [infos[k] for k in kept]
    lossless = all(i["lossless"] for i in infos)
    rates = sorted({i["bitrate"] for i in infos if i["bitrate"]})
    names = sorted({i["codec_name"] for i in infos})
    info = {"codec": "joined", "codec_name": " + ".join(names), "stream": 0, "sample_rate": rate,
            "channels": channels, "bits": {"pcm_s16le": 16, "pcm_s24le": 24}.get(codec, 0),
            "bitrate": rates[0] if rates else 0, "lossless": lossless, "duration": at / rate,
            "has_video": any(i["has_video"] for i in infos), "parts": len(kept),
            "left_out": left_out}
    (folder / "joins.json").write_text(json.dumps(joins, indent=1))
    if progress:
        progress(1.0)
    return master, info, joins


def mark(tracks, joins, near=3.0):
    """Mark tracks for a listen where a join touches them. Never moves a cut."""
    for j in joins:
        for t in tracks:
            if t["type"] == "song" and t["start"] + near < j["at"] < t["end"] - near:
                t["check"] = (f"This song runs from part {j.get('after', j['part'] - 1)} into part {j['part']}. "
                              f"Listen at the join, {_clock(j['at'])}.")
                t["join_at"] = j["at"]
            elif abs(t["start"] - j["at"]) <= near and t is not tracks[0]:
                t["check"] = (f"Part {j['part']} starts here. Listen: the song before may carry on into this one.")
                t["join_at"] = j["at"]
    return tracks


def _clock(seconds):
    s = int(seconds)
    return f"{s // 3600}:{s // 60 % 60:02d}:{s % 60:02d}" if s >= 3600 else f"{s // 60}:{s % 60:02d}"
