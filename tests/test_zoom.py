"""Check 20: a zoomed-in strip is drawn from the sound itself, at the same scale as the whole show."""
import numpy as np

from livealbum import waveform
from livealbum.listen import RATE


def _wav(path, samples):
    data = np.asarray(samples, "<f4").tobytes()
    head = (b"RIFF" + (36 + len(data)).to_bytes(4, "little") + b"WAVEfmt " + (16).to_bytes(4, "little") +
            (3).to_bytes(2, "little") + (1).to_bytes(2, "little") + RATE.to_bytes(4, "little") +
            (RATE * 4).to_bytes(4, "little") + (4).to_bytes(2, "little") + (32).to_bytes(2, "little") +
            b"data" + len(data).to_bytes(4, "little"))
    path.write_bytes(head + data)
    return str(path)


def test_a_close_up_finds_a_click_the_whole_strip_blurs(tmp_path):
    sound = np.full(RATE * 60, 0.1, "f4")
    sound[RATE * 30 + 100] = 0.8           # one short loud sample at 30 s
    sound[RATE * 50] = 1.0                 # the loudest moment of the show
    path = _wav(tmp_path / "listen.wav", sound)
    out = waveform.window_peaks(path, 29.5, 30.5, 1000)
    assert len(out["peaks"]) == 1000 and out["from"] == 29.5 and out["to"] == 30.5
    loud = int(np.argmax(out["peaks"]))
    assert abs((out["from"] + (loud + 0.5) / 1000) - (30 + 100 / RATE)) < 0.002
    assert out["peaks"][loud] == 0.8 and min(out["peaks"]) == 0.1      # same scale as the whole show
    assert waveform.window_peaks(path, 55, 99, 100)["to"] == 60.0
