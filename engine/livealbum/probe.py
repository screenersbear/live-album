"""What is inside a source file: its audio codec, sample rate, bit depth and bitrate.

Everything downstream reads this so nothing is ever made at a lower quality than what came in.
"""
import json
import subprocess

from .problems import NoSound, Plain

LOSSLESS = {"flac", "alac", "wavpack", "ape", "tta", "truehd", "mlp"}
FLOAT_FORMATS = {"flt", "fltp", "dbl", "dblp"}
# Plain names for the codecs he will see most.
NAMES = {"opus": "Opus", "aac": "AAC", "mp3": "MP3", "vorbis": "Vorbis", "flac": "FLAC", "alac": "ALAC",
         "ac3": "Dolby Digital", "eac3": "Dolby Digital Plus", "truehd": "Dolby TrueHD", "dts": "DTS"}


def run_json(args):
    out = subprocess.run(args, capture_output=True, text=True, check=True).stdout
    return json.loads(out or "{}")


def _decodes(path, index, seconds=5):
    """True when the stream gives real samples. A stream can be listed yet hold no packets
    (a half-finished download, or a site serving an empty track), and ffmpeg then stops with nothing written."""
    try:
        out = subprocess.run(["ffmpeg", "-hide_banner", "-nostdin", "-loglevel", "error", "-i", str(path),
                              "-map", f"0:{index}", "-t", str(seconds), "-ac", "1", "-ar", "8000",
                              "-f", "s16le", "-"], capture_output=True, timeout=120)
    except subprocess.TimeoutExpired:
        return False
    return out.returncode == 0 and len(out.stdout) > 0


def probe(path):
    """Return a dict describing the best audio stream in `path` (and whether the file has video)."""
    try:
        data = run_json(["ffprobe", "-v", "error", "-print_format", "json", "-show_format", "-show_streams",
                         str(path)])
    except (subprocess.CalledProcessError, json.JSONDecodeError):
        raise Plain("That file can't be read. It may be broken or only partly downloaded.") from None
    streams = data.get("streams", [])
    audio = [s for s in streams if s.get("codec_type") == "audio"]
    if not audio:
        raise NoSound("There is no sound in this file.")
    # The best audio stream that really gives sound: most channels, then highest rate, then highest bitrate.
    audio.sort(key=lambda s: (int(s.get("channels", 0)), int(s.get("sample_rate", 0)), int(s.get("bit_rate", 0) or 0)),
               reverse=True)
    best = next((s for s in audio if _decodes(path, s.get("index", 0))), None)
    if best is None:
        raise NoSound("This file has a sound track with nothing in it. It may be only partly downloaded.")
    codec = best.get("codec_name", "unknown")
    fmt = data.get("format", {})
    duration = float(best.get("duration") or fmt.get("duration") or 0)
    has_video = any(s.get("codec_type") == "video" and s.get("disposition", {}).get("attached_pic", 0) == 0
                    for s in streams)
    return {
        "codec": codec,
        "codec_name": NAMES.get(codec, codec.upper()),
        "stream": int(best.get("index", 0)),
        "sample_rate": int(best.get("sample_rate", 0)),
        "channels": int(best.get("channels", 2)),
        "bits": _bits(best),
        "bitrate": _bitrate(best, fmt, len(audio), has_video),
        "lossless": codec in LOSSLESS or codec.startswith("pcm_"),
        "duration": duration,
        "has_video": has_video,
    }


def _bits(stream):
    raw = stream.get("bits_per_raw_sample") or stream.get("bits_per_sample")
    if raw and int(raw) > 0:
        return int(raw)
    fmt = stream.get("sample_fmt", "")
    if fmt.startswith("s16"):
        return 16
    if fmt.startswith("s32"):
        return 24 if stream.get("codec_name") in LOSSLESS else 32
    if fmt in FLOAT_FORMATS:
        return 0  # a lossy codec: no fixed bit depth
    return 16


def _bitrate(stream, fmt, audio_count, has_video):
    """Audio bitrate in kb/s. Falls back to the whole file's bitrate when it is audio only."""
    rate = int(stream.get("bit_rate") or 0)
    if not rate:
        rate = int((stream.get("tags") or {}).get("BPS", 0) or 0)
    if not rate and audio_count == 1 and not has_video:
        rate = int(fmt.get("bit_rate") or 0)
    return round(rate / 1000) if rate else 0


def describe(info):
    """One plain line about the source, like "Opus, 48 kHz, about 160 kb/s"."""
    parts = [info["codec_name"], f"{info['sample_rate'] / 1000:g} kHz"]
    if info.get("parts", 1) > 1:
        parts.insert(0, f"{info['parts']} parts joined")
    if info["lossless"] and info["bits"]:
        parts.append(f"{info['bits']}-bit")
    if info["bitrate"] and not info["lossless"]:
        parts.append(f"about {info['bitrate']} kb/s")
    parts.append("stereo" if info["channels"] == 2 else ("mono" if info["channels"] == 1 else f"{info['channels']} channels"))
    return ", ".join(parts)
