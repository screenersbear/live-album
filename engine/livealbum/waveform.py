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


_TOPS = {}


def _top(listen_path, samples):
    """The loudest sample of the whole show, so a close-up is drawn to the same scale as the whole strip."""
    if listen_path not in _TOPS:
        top, step = 0.0, 4_000_000
        for i in range(0, len(samples), step):
            top = max(top, float(np.abs(np.asarray(samples[i:i + step])).max()))
        _TOPS[listen_path] = top or 1.0
    return _TOPS[listen_path]


def window_peaks(listen_path, start, end, bars=1200):
    """Peaks of one stretch of the show, for a zoomed-in strip. Same 0 to 1 scale as peaks()."""
    samples = wav_samples(listen_path)
    bars = int(max(50, min(4000, bars)))
    first = int(max(0.0, start) * RATE)
    last = int(min(len(samples), max(first + 1, end * RATE)))
    edges = np.linspace(first, last, bars + 1).astype(int)
    chunk = np.abs(np.asarray(samples[first:last]))
    top = _top(listen_path, samples)
    out = []
    for a, b in zip(edges[:-1], edges[1:]):
        piece = chunk[a - first:max(b, a + 1) - first]
        out.append(round(float(piece.max()) / top, 3) if len(piece) else 0.0)
    return {"from": first / RATE, "to": last / RATE, "peaks": out}


def score_strip(frames, bars=BARS):
    """Music and talking scores resampled to the same slices as the waveform."""
    idx = np.linspace(0, len(frames.times) - 1, bars).round().astype(int)
    return {"music": np.round(frames.music[idx], 2).tolist(), "speech": np.round(frames.speech[idx], 2).tolist()}


def seconds_per_bar(duration, bars=BARS):
    return duration / bars if bars else 0


__all__ = ["peaks", "window_peaks", "score_strip", "seconds_per_bar", "RATE"]
