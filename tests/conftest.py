"""Shared test setup.

- The engine is imported from engine/.
- House rule: tests pause while the Mac is under heavy thermal pressure, before each test starts.
- Test shows are built once per run from free recordings (see make_concert.py) and shared.
"""
import os
import sys
import tempfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "engine"))
sys.path.insert(0, str(Path(__file__).parent))

from livealbum import thermal  # noqa: E402

SCRATCH = Path(os.environ.get("LIVEALBUM_TEST_DIR") or tempfile.mkdtemp(prefix="live-album-tests-"))


@pytest.fixture(autouse=True)
def cool_mac():
    waited = thermal.wait_until_cool(say=lambda words: print("\n" + words))
    if waited:
        print(f"Waited {waited} s for the Mac to cool down.")
    yield


@pytest.fixture(autouse=True)
def own_home(tmp_path, monkeypatch):
    """Every test gets its own settings folder and its own pretend brain folder."""
    monkeypatch.setenv("LIVEALBUM_HOME", str(tmp_path / "home"))
    monkeypatch.setenv("BRAIN_CONNECTED_DIR", str(tmp_path / "brain-connected"))


_SHOWS = {}


def show(layout, seed, codec):
    """(source file, truth) for a test show, built once per run."""
    import make_concert as mc
    key = (layout, seed, codec)
    if key not in _SHOWS:
        folder = SCRATCH / f"{layout}-{seed}-{codec}"
        wav, truth = mc.build(folder, seed, layout)
        if codec == "pcm":
            source = wav
        else:
            ext = {"libopus": "mkv", "aac": "mp4"}[codec]
            source = mc.as_video(wav, folder / f"show.{ext}", codec, "160k")
        _SHOWS[key] = (Path(source), truth)
    return _SHOWS[key]


_ANALYSED = {}


def analysed(layout, seed, codec):
    """The engine's first setlist for a show, worked out once per run."""
    from livealbum import analyze, fetch
    key = (layout, seed, codec)
    if key not in _ANALYSED:
        source, truth = show(*key)
        _ANALYSED[key] = (analyze.analyze(str(source), fetch.file_meta(source), source.parent / "work"), truth)
    return _ANALYSED[key]
