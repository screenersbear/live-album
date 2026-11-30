"""The real speech model on a test show with real spoken words (espeak-ng): every "this next one is…" starts
the song it introduces, every thank-you stays on the song before. Skipped where the model or espeak-ng isn't."""
import json
import shutil

import pytest

pytest.importorskip("faster_whisper")
if not shutil.which("espeak-ng"):
    pytest.skip("espeak-ng speaks the test show's words", allow_module_level=True)

from conftest import analysed, show  # noqa: E402


def _holder(tracks, t):
    return next(tr for tr in tracks if tr["start"] <= t < tr["end"])


def test_introductions_start_their_song_and_thank_yous_stay_behind():
    data, _ = analysed("hard", 1, "pcm")
    source, _ = show("hard", 1, "pcm")
    truth = json.loads((source.parent / "truth.json").read_text())
    tracks = data["tracks"]
    assert data["heard"], "nothing was written down"
    for a, b in zip(truth["songs"], truth["songs"][1:]):
        for p in truth["parts"]:
            if p["kind"] != "say" or not (a["end"] - 0.01 <= p["start"] and p["end"] <= b["start"] + 0.01):
                continue
            mid = (p["start"] + p["end"]) / 2
            intro = any(w in p["text"].lower() for w in ("next one", "called", "last one"))
            want = _holder(tracks, b["sound_start"] + 1) if intro else _holder(tracks, a["sound_end"] - 1)
            assert _holder(tracks, mid) is want, (p["text"], round(mid, 1))


def test_a_title_said_out_loud_is_never_a_wrong_name():
    import difflib
    data, truth = analysed("hard", 1, "pcm")
    real = [s["title"].casefold() for s in truth]
    for t in data["tracks"]:
        if t.get("title_from") == "heard":
            best = max(difflib.SequenceMatcher(None, t["title"].casefold(), r).ratio() for r in real)
            assert best >= 0.8, t["title"]
