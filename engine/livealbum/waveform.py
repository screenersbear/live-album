"""Small summaries for drawing: the shape of the sound, and where the music is."""
import numpy as np

from .listen import RATE, wav_samples

BARS = 1600


def peaks(listen_path, bars=BARS):
    """Peak level of each slice, 0 to 1, for a waveform strip."""
    samples = wav_samples(listen_path)
    size = max(1, len(samples) // bars)
    out = []
    for i in range(bars):
        chunk = np.asarray(samples[i * size:(i + 1) * size])
        out.append(float(np.abs(chunk).max()) if len(chunk) else 0.0)
    top = max(out) or 1.0
    return [round(v / top, 3) for v in out]


def score_strip(frames, bars=BARS):
    """Music and talking scores resampled to the same slices as the waveform."""
    idx = np.linspace(0, len(frames.times) - 1, bars).round().astype(int)
    return {"music": np.round(frames.music[idx], 2).tolist(), "speech": np.round(frames.speech[idx], 2).tolist()}


def seconds_per_bar(duration, bars=BARS):
    return duration / bars if bars else 0


__all__ = ["peaks", "score_strip", "seconds_per_bar", "RATE"]
