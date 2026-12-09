"""His saved choices, in ~/Library/Application Support/Live Album/settings.json (on Windows, in
%LOCALAPPDATA%\\Live Album)."""
import json
import os
from pathlib import Path

DEFAULTS = {
    "output": "~/Music/Live Album",
    "min_song": 20,          # seconds of music before it counts as a song
    "banter_min": 20,        # applause or silence this long or longer between songs gets its own track
    "talk_min": 60,          # talking this long or longer gets its own track; shorter stays on the song before
    "keep_banter": True,     # press banter and crowd tracks too
    "cut_talk": False,       # start each show with "Cut out the talking" ticked (chosen before it listens)
    "album_fade_in": 2.0,    # seconds the first track fades in, on a show of more than one song (0 is off)
    "album_fade_out": 5.0,   # seconds the last track fades out, likewise
    "level": "off",          # the level choice each show starts with (chosen before it listens; the sleeve can change it)
    "listen_words": True,    # write down what is said between songs, on this Mac (words.py)
    "intros_next": True,     # "this next one is called…" goes with the song it brings on
    "seen_intro": False,     # the first-run overview has been read (it ends by choosing where albums go)
}


def home_folder():
    """Where the app keeps its settings, shows and models on this computer."""
    if os.name == "nt":
        return Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData/Local") / "Live Album"
    return Path.home() / "Library/Application Support/Live Album"


def support():
    folder = Path(os.environ.get("LIVEALBUM_HOME") or home_folder())
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def load():
    try:
        saved = json.loads((support() / "settings.json").read_text())
    except (OSError, ValueError):
        saved = {}
    return {**DEFAULTS, **{k: v for k, v in saved.items() if k in DEFAULTS}}


def save(changes):
    current = load()
    for key, value in changes.items():
        if key not in DEFAULTS or (key == "level" and value not in ("off", "raise", "limit")):
            continue
        if isinstance(DEFAULTS[key], bool):
            value = bool(value)
        elif isinstance(DEFAULTS[key], float):
            value = round(max(0.0, min(30.0, float(value or 0))), 2)
        elif isinstance(DEFAULTS[key], int):
            value = max(5, min(600, int(float(value))))
        current[key] = value
    (support() / "settings.json").write_text(json.dumps(current, indent=1))
    return current
