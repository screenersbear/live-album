"""A simple listener for when the sound model can't load.

Music has steady pitch and a beat that keeps going; talk comes in short bursts with gaps; a crowd is
broad noise. These sound features give rough scores in the same shape as the model's.
"""
import numpy as np


def _features(chunk, rate):
    win = np.hanning(len(chunk))
    spec = np.abs(np.fft.rfft(chunk * win)) + 1e-9
    freqs = np.fft.rfftfreq(len(chunk), 1 / rate)
    flatness = np.exp(np.mean(np.log(spec))) / np.mean(spec)          # noise is flat
    tonal = 1 - flatness
    # Energy bursts: talk switches on and off several times a second.
    hop = rate // 50
    env = np.array([np.sqrt(np.mean(chunk[i:i + hop] ** 2)) for i in range(0, len(chunk) - hop, hop)]) + 1e-6
    db = 20 * np.log10(env)
    gaps = np.mean(db < db.max() - 18)
    low = spec[(freqs > 30) & (freqs < 250)].mean() / spec.mean()         # bass and kick
    return tonal, gaps, low


def scores(samples, count, hop, patch, rate):
    music = np.zeros(count)
    speech = np.zeros(count)
    crowd = np.zeros(count)
    silence = np.zeros(count)
    for i in range(count):
        chunk = np.asarray(samples[i * hop:i * hop + patch], dtype=np.float64)
        if len(chunk) < patch // 2 or np.sqrt(np.mean(chunk ** 2)) < 1e-4:
            silence[i] = 1.0
            continue
        tonal, gaps, low = _features(chunk, rate)
        speech[i] = float(np.clip(gaps * 2.2 * tonal, 0, 1))
        crowd[i] = float(np.clip((1 - tonal) * 1.6 - gaps, 0, 1))
        music[i] = float(np.clip(tonal * 1.3 + min(low, 3) * 0.1 - gaps * 1.5, 0, 1))
    return music, speech, crowd, silence
