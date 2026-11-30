"""Raising the album's level, only when he asks for it. Off by default: the album sounds exactly like the source.

Two well-proven, modest choices, both for the album as a whole (one change for every track, so quiet songs
stay quieter than loud ones, as they were played):

- "raise": one volume change toward -14 LUFS (where streaming services play music), stopped early so the
  loudest peak stays at or below -1 dBTP. Nothing else changes: every FLAC still matches the source sample
  for sample, times that one gain.
- "limit": the same, but allowed up to 3 dB further, with a gentle limiter holding the few loudest peaks at
  -1.5 dB. Made once over the whole show, so cuts stay sample-exact and gapless. Never more than 3 dB of
  limiting; a recording that would need more simply stops short of -14 LUFS.

No EQ, no compression of the whole sound, no noise removal. The Original files are never changed.
"""
import re
import subprocess
from pathlib import Path

from .extract import ffmpeg

TARGET = -14.0          # LUFS, integrated, the whole show
CEILING = -1.0          # dBTP, the loudest any peak may be after the change
MOST_LIMITING = 3.0     # dB of peak reduction the limiter may do, at most
LIMIT_AT = -1.5         # dB, the limiter's ceiling (sample peaks), leaving room for peaks between samples
CHOICES = ("off", "raise", "limit")

WORDS = {
    "off": "As recorded",
    "raise": "Raise the level",
    "limit": "Louder, gentle limiter",
}


def measure(path):
    """(integrated loudness in LUFS, true peak in dBTP) of a whole file, by the EBU R128 meter in ffmpeg."""
    out = subprocess.run(["ffmpeg", "-hide_banner", "-nostdin", "-nostats", "-i", str(path), "-map", "0:a:0",
                          "-af", "ebur128=peak=true:framelog=verbose", "-f", "null", "-"],
                         capture_output=True, text=True)
    summary = out.stderr[out.stderr.rfind("Summary:"):]
    loud = re.search(r"I:\s+(-?[\d.]+|-inf) LUFS", summary)
    peak = re.search(r"True peak:\s+Peak:\s+(-?[\d.]+|-inf) dBFS", summary)
    if not loud or not peak:
        raise RuntimeError(f"Couldn't measure the level.\nffmpeg said:\n{out.stderr[-3000:]}")
    as_number = lambda s: -70.0 if s == "-inf" else float(s)   # noqa: E731
    return as_number(loud.group(1)), as_number(peak.group(1))


def plan(choice, loudness, true_peak, headroom_db=0.0):
    """How much to change: {choice, gain_db, limiter, loudness, true_peak}. Never lowers a show that's already
    loud (beyond the headroom a lossy source over full scale needs anyway)."""
    if choice not in ("raise", "limit") or loudness <= -69:
        return {"choice": "off", "gain_db": headroom_db, "limiter": False}
    room = CEILING - true_peak
    if choice == "limit":
        room += MOST_LIMITING
    gain = round(min(TARGET - loudness, room) * 10) / 10
    if gain <= 0:
        return {"choice": choice, "gain_db": headroom_db, "limiter": False, "loudness": loudness,
                "true_peak": true_peak, "already": True}
    limiter = choice == "limit" and true_peak + gain > LIMIT_AT
    return {"choice": choice, "gain_db": gain, "limiter": limiter, "loudness": loudness, "true_peak": true_peak}


def advice(loudness, true_peak, headroom_db=0.0):
    """Whether each way up is advised for this show, measured: {choice: {"ok": bool, "says": plain words}}.
    His ask, Nov 30: "for the volume boost, can it say when it's not recommended?"
    - Already at streaming level or louder: neither way up would do anything worth having.
    - Peaks already at the top: "raise" can barely move; "limit" may still help a quiet recording.
    - The limiter would have to press the loudest moments down by more than 2.5 dB: drums and crowd lose their
      punch, so it isn't advised (it never goes past 3 dB in any case)."""
    out = {"off": {"ok": True, "says": f"It plays at about {loudness:.0f} LUFS as recorded."},
           "measured": {"loudness": round(loudness, 1), "true_peak": round(true_peak, 1)}}
    loud = loudness >= TARGET - 0.5
    up = plan("raise", loudness, true_peak, headroom_db)
    gain = up["gain_db"] if not up.get("already") and up["choice"] != "off" else 0.0
    if loud:
        out["raise"] = {"ok": False, "says": f"Not advised: it's already at streaming level ({loudness:.0f} LUFS), "
                                             "so this would change nothing."}
    elif gain < 1.0:
        out["raise"] = {"ok": False, "says": "Not advised: its loudest moments already reach the top, so it can "
                                             + (f"only rise {gain:.1f} dB." if gain >= 0.1 else "hardly rise at all.")}
    else:
        out["raise"] = {"ok": True, "says": f"Raises it {gain:.1f} dB, to about {loudness + gain:.0f} LUFS. Nothing is squashed."}
    lim = plan("limit", loudness, true_peak, headroom_db)
    lgain = lim["gain_db"] if not lim.get("already") and lim["choice"] != "off" else 0.0
    squash = max(0.0, true_peak + lgain - CEILING) if lim.get("limiter") else 0.0
    if loud:
        out["limit"] = {"ok": False, "says": f"Not advised: it's already at streaming level ({loudness:.0f} LUFS), "
                                             "and a limiter would only flatten it."}
    elif lgain < 1.0:
        out["limit"] = {"ok": False, "says": "Not advised: it can hardly get louder without squashing it."}
    elif squash > 2.5:
        out["limit"] = {"ok": False, "says": f"Not advised: to get {lgain:.1f} dB louder the limiter would press its "
                                             f"loudest moments down by about {squash:.1f} dB, which flattens the drums "
                                             "and the crowd."}
    else:
        out["limit"] = {"ok": True, "says": f"Raises it {lgain:.1f} dB" + (
            f", trimming the loudest moments by up to {squash:.1f} dB." if squash >= 0.1 else ", with nothing to trim.")}
    return out


def limited_master(master, gain_db, folder):
    """The levelled show, checked: if a peak between samples still rises above the -1 dBTP ceiling, the limiter's
    ceiling is lowered by that much and it's made again (at most three tries). Returns (path, (LUFS, dBTP))."""
    limit_at = LIMIT_AT
    for _ in range(3):
        out = _limited(master, gain_db, folder, limit_at)
        after = measure(out)
        if after[1] <= CEILING:
            break
        limit_at -= after[1] - CEILING + 0.2
    return out, after


def _limited(master, gain_db, folder, limit_at=LIMIT_AT):
    """The whole show with the gain and the gentle limiter, as 32-bit float, so the album is cut from it exactly
    as it would be from the master. latency=1 keeps every sample where it was."""
    out = Path(folder) / "levelled.wav"
    limit = 10 ** (limit_at / 20)
    ffmpeg(["-i", str(master), "-af", f"volume={gain_db}dB:precision=double,"
            f"alimiter=limit={limit:.5f}:attack=5:release=80:asc=0:level=0:latency=1",
            "-c:a", "pcm_f32le", "-rf64", "auto", str(out)])
    return out


def note(p, after=None):
    """One plain line for the quality check and the last screen."""
    if p["choice"] == "off":
        return None
    if p.get("already"):
        if p["gain_db"] < 0:
            return (f"Level: not raised. The show is already at {p['loudness']:.1f} LUFS and its peaks go over full "
                    f"scale, so it was lowered {-p['gain_db']:.1f} dB instead to keep every peak.")
        return (f"Level: left as it was. The show is already at {p['loudness']:.1f} LUFS, with peaks at "
                f"{p['true_peak']:.1f} dBTP.")
    raised = p.get("raised", p["gain_db"])
    loud, peak = after if after else (p["loudness"] + raised, p["true_peak"] + raised)
    how = "with a gentle limiter on the loudest peaks" if p["limiter"] else "one volume change, nothing else"
    short = "" if loud >= TARGET - 0.3 else " (stopped there to keep the peaks clear)"
    return (f"Level: raised {raised:.1f} dB, {how}, to {loud:.1f} LUFS{short}. "
            f"Loudest peak {peak:.1f} dBTP.")
