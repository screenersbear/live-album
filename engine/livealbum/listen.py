"""Listen for what is happening every half second: music, talking, a crowd, or quiet.

Uses YAMNet (Google's free sound classifier, Apache 2.0, 4 MB, runs on this Mac only) through LiteRT.
If the model can't load, a simpler listener (fallback.py) is used and the setlist screen says so.
"""
import struct
from pathlib import Path

import numpy as np

RATE = 16000
PATCH = 15600            # YAMNet hears 0.975 s at a time
HOP = 7680               # and steps 0.48 s
MODEL = Path(__file__).parent / "model" / "yamnet.tflite"

SPEECH = [0, 1, 2, 3]
SINGING = list(range(24, 33))
CROWD = [13, 14, 15, 16, 35, 58, 61, 62, 63, 64, 65]
MUSIC = 132
MUSIC_PARTS = list(range(133, 277))
SILENCE = 494


def wav_samples(path):
    """Memory-map the float samples of a mono float WAV (our listen.wav)."""
    with open(path, "rb") as handle:
        head = handle.read(4096)
    pos = 12
    while pos < len(head) - 8:
        kind, size = head[pos:pos + 4], struct.unpack("<I", head[pos + 4:pos + 8])[0]
        if kind == b"data":
            return np.memmap(path, dtype="<f4", mode="r", offset=pos + 8)
        pos += 8 + size + (size & 1)
    raise ValueError("Not a WAV file this app made.")


class Frames:
    """Scores per 0.48 s step. Each array has one value per step."""

    def __init__(self, times, music, speech, crowd, silence, loud, how, singing=None):
        self.times, self.music, self.speech, self.crowd = times, music, speech, crowd
        self.silence, self.loud, self.how = silence, loud, how
        self.singing = singing          # the model's singing score (None from the simple listener)

    @property
    def step(self):
        return HOP / RATE

    def to_dict(self):
        return {k: np.round(getattr(self, k), 3).tolist() for k in ("times", "music", "speech", "crowd", "loud")}


def loudness(samples, count):
    """RMS level in dB for each step."""
    out = np.full(count, -100.0)
    for i in range(count):
        chunk = np.asarray(samples[i * HOP:i * HOP + PATCH], dtype=np.float64)
        if chunk.size:
            out[i] = 10 * np.log10(np.mean(chunk * chunk) + 1e-10)
    return out


def load_model():
    try:
        from ai_edge_litert.interpreter import Interpreter
    except ImportError:
        try:
            from tflite_runtime.interpreter import Interpreter
        except ImportError:
            return None
    if not MODEL.exists():
        return None
    model = Interpreter(model_path=str(MODEL), num_threads=4)
    model.allocate_tensors()
    return model


def listen(path, progress=None, should_stop=None, pause=None):
    samples = wav_samples(path)
    count = max(1, 1 + (len(samples) - PATCH) // HOP) if len(samples) >= PATCH else 1
    times = (np.arange(count) * HOP + PATCH / 2) / RATE
    loud = loudness(samples, count)
    model = load_model()
    if model is None:
        from . import fallback
        music, speech, crowd, silence = fallback.scores(samples, count, HOP, PATCH, RATE)
        return Frames(times, music, speech, crowd, silence, loud, "simple")
    feed = model.get_input_details()[0]["index"]
    read = model.get_output_details()[0]["index"]
    music = np.zeros(count)
    speech = np.zeros(count)
    crowd = np.zeros(count)
    silence = np.zeros(count)
    singing = np.zeros(count)
    for i in range(count):
        patch = np.zeros(PATCH, dtype=np.float32)
        chunk = samples[i * HOP:i * HOP + PATCH]
        patch[:len(chunk)] = chunk
        model.set_tensor(feed, patch)
        model.invoke()
        s = model.get_tensor(read)[0]
        music[i] = max(s[MUSIC], s[MUSIC_PARTS].max() * 0.9, s[SINGING].max())
        speech[i] = s[SPEECH].max()
        crowd[i] = s[CROWD].max()
        silence[i] = s[SILENCE]
        singing[i] = s[SINGING].max()
        if i % 200 == 0:
            if should_stop and should_stop():
                raise InterruptedError()
            if pause:
                pause()
            if progress:
                progress(i / count)
    return Frames(times, music, speech, crowd, silence, loud, "yamnet", singing)
