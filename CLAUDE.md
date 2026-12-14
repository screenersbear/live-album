# Live Album: notes for Claude

A Mac and Windows app that turns a concert video into an album (see README).

## Checks from a cloud session (Linux)

    sudo apt-get install -y ffmpeg espeak-ng      # the cloud setup script already does this
    python3 -m venv .venv && .venv/bin/pip install -r engine/requirements.txt pytest
    .venv/bin/python -m pytest -q tests/

The full suite takes about 8 minutes. `tests/test_words_real.py` downloads the faster-whisper model from
Hugging Face the first time; if the network blocks that host it fails with "nothing was written down",
which is a network problem, not a code one. GitHub runs the same tests on Linux and Windows for free
(public repo).

## Stays on the Mac

The Mac app (`mac/`) and its window checks (`scripts/window-check.sh`, needs AppKit). The Windows app
(`windows/`) is checked by GitHub's Windows job or on the PC.

## Rules

Repo is public: code only. Cloud sessions are the backup for when the Mac is off.
