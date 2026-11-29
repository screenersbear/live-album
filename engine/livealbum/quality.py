"""The best setting for each output format, for this source, and every choice he can switch to.

Rule: never make a file worse than what came in.
- FLAC keeps the source's own sample rate. Bit depth: the source's own if it was lossless, 24-bit if it was
  lossy (a lossy decode carries more than 16 bits, so 24 keeps every one).
- MP3 is LAME VBR V0: its best variable bitrate, about 245 kb/s, always above what video sites stream.
  MP3 tops out at 48 kHz, so higher rates are resampled once with the best resampler ffmpeg has (soxr when it's there).
- Original: when the source is lossy, the exact stream it came in, cut without re-encoding at all.
"""

MP3_CHOICES = [
    {"id": "v0", "name": "VBR V0", "args": ["-q:a", "0"], "kbps": 245, "says": "LAME's best variable bitrate. About 245 kb/s."},
    {"id": "v1", "name": "VBR V1", "args": ["-q:a", "1"], "kbps": 225, "says": "Variable, about 225 kb/s."},
    {"id": "v2", "name": "VBR V2", "args": ["-q:a", "2"], "kbps": 190, "says": "Variable, about 190 kb/s. Smaller files."},
    {"id": "320", "name": "CBR 320", "args": ["-b:a", "320k"], "kbps": 320, "says": "Constant 320 kb/s. Largest MP3."},
    {"id": "256", "name": "CBR 256", "args": ["-b:a", "256k"], "kbps": 256, "says": "Constant 256 kb/s."},
    {"id": "other", "name": "Other", "args": [], "kbps": 0, "says": "Type your own: a VBR level (V0 to V9) or a bitrate like 224."},
]
FLAC_DEPTHS = [16, 24]
ORIGINAL_EXT = {"opus": "opus", "aac": "m4a", "mp3": "mp3", "vorbis": "ogg", "ac3": "ac3", "eac3": "eac3"}


def mp3_rate(source_rate):
    if source_rate in (32000, 44100, 48000):
        return source_rate
    return 48000 if source_rate > 48000 else 44100


def suggest(info):
    """Suggested settings for each format, with the reason in plain words."""
    lossy = not info["lossless"]
    depth = info["bits"] if (info["lossless"] and info["bits"] in (16, 24)) else 24
    if info["lossless"] and info["bits"] and info["bits"] > 24:
        depth = 24
    rate = info["sample_rate"]
    source_kbps = info["bitrate"] or 0
    flac_why = (f"Keeps the source's {rate / 1000:g} kHz and every bit of its {depth}-bit sound."
                if not lossy else f"Keeps the source's {rate / 1000:g} kHz. 24-bit holds every bit of the decoded sound.")
    mp3_why = "LAME's best VBR."
    if source_kbps:
        mp3_why += f" Averages about 245 kb/s, above this source's {source_kbps} kb/s."
    if mp3_rate(rate) != rate:
        mp3_why += f" MP3 can't go above 48 kHz, so it is resampled once to {mp3_rate(rate) / 1000:g} kHz."
    return {
        "flac": {"on": True, "bits": depth, "rate": rate, "level": 8, "why": flac_why},
        "mp3": {"on": True, "mode": "v0", "custom": "", "rate": mp3_rate(rate), "why": mp3_why},
        "original": {"on": False, "available": lossy and info["codec"] in ORIGINAL_EXT,
                     "ext": ORIGINAL_EXT.get(info["codec"], ""),
                     "why": (f"Only for a show from one source. This one is joined from {info['parts']} parts."
                             if info.get("parts", 1) > 1 else
                             f"The {info['codec_name']} sound exactly as it came, not re-encoded. Cut to within 20 ms.")},
    }


def mp3_args(choice):
    """ffmpeg arguments for an MP3 choice, including a custom one ("V3", "224", "224k")."""
    mode = choice.get("mode", "v0")
    for c in MP3_CHOICES:
        if c["id"] == mode and c["args"]:
            return c["args"]
    custom = str(choice.get("custom", "")).strip().lower().rstrip("kbps/ ").rstrip("k")
    if custom.startswith("v") and custom[1:].isdigit() and 0 <= int(custom[1:]) <= 9:
        return ["-q:a", custom[1:]]
    if custom.isdigit() and 32 <= int(custom) <= 320:
        return ["-b:a", f"{int(custom)}k"]
    return ["-q:a", "0"]


def changes(suggested, chosen):
    """What he changed from the suggestion, as short plain words, for the brain."""
    out = []
    for fmt in ("flac", "mp3", "original"):
        a, b = suggested.get(fmt, {}), chosen.get(fmt, {})
        if bool(a.get("on")) != bool(b.get("on")):
            out.append((fmt, "on" if b.get("on") else "off"))
    if chosen.get("mp3", {}).get("on") and chosen["mp3"].get("mode") != suggested["mp3"]["mode"]:
        mode = chosen["mp3"]["mode"]
        out.append(("mp3", chosen["mp3"].get("custom") or mode if mode == "other" else mode))
    if chosen.get("flac", {}).get("on") and int(chosen["flac"].get("bits", 0)) != suggested["flac"]["bits"]:
        out.append(("flac", f"{chosen['flac']['bits']}-bit"))
    return out
