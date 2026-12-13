"""Is there a newer Live Album? For the Windows app, which keeps itself up to date (windows/start.pyw installs it).

The app lives in one folder (LIVEALBUM_APP, set by start.pyw; normally Developer\\live-album in his home folder):
start.pyw, current.txt (the version in use), follow.txt (the branch it follows, normally main) and versions\\<id>.
A newer version is the branch's latest commit on GitHub when that isn't the one in use.
"""
import os
import urllib.request
from pathlib import Path

REPO = os.environ.get("LIVEALBUM_REPO", "screenersbear/live-album")


def app_folder():
    return Path(os.environ.get("LIVEALBUM_APP") or Path.home() / "Developer" / "live-album")


def starter():
    path = app_folder() / "start.pyw"
    return path if path.exists() else None


def _read(name, default=""):
    try:
        return (app_folder() / name).read_text(encoding="utf-8").strip() or default
    except OSError:
        return default


def current():
    return _read("current.txt")


def follows():
    return _read("follow.txt", "main")


def latest(timeout=15):
    """The newest version's id on GitHub, or None when GitHub can't be reached."""
    request = urllib.request.Request(f"https://api.github.com/repos/{REPO}/commits/{follows()}",
                                     headers={"Accept": "application/vnd.github.sha", "User-Agent": "live-album"})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as answer:
            sha = answer.read().decode().strip()
    except (OSError, ValueError):       # no internet, GitHub busy or a bad answer
        return None
    return sha if len(sha) == 40 else None


def newer():
    """The newer version's id, or None when this one is the latest (or it can't tell)."""
    if not current():
        return None
    sha = latest()
    return sha if sha and sha != current() else None
