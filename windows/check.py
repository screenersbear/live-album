"""Live Album on Windows: is everything it needs here and working? Run by the install line at its end, and by the
Windows test run. Prints one line per part and ends 'All good' or names what isn't.

    python windows\\check.py
"""
import importlib
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "engine"))


def check():
    bad = []

    def line(ok, name, says):
        print(f"{'OK  ' if ok else 'LOOK'} {name}: {says}", flush=True)
        if not ok:
            bad.append(name)

    for tool, flag in (("ffmpeg", "-version"), ("ffprobe", "-version"), ("deno", "--version")):
        path = shutil.which(tool)
        if not path:
            line(False, tool, "not found on the PATH")
            continue
        out = subprocess.run([path, flag], capture_output=True, text=True, timeout=30)
        line(out.returncode == 0, tool, (out.stdout or out.stderr).splitlines()[0][:70] if out.stdout or out.stderr else path)
    for module in ("numpy", "mutagen", "yt_dlp", "ai_edge_litert", "faster_whisper", "webview"):
        try:
            importlib.import_module(module)
            line(True, module, "ready")
        except Exception as err:
            line(False, module, f"{err.__class__.__name__}: {err}")
    try:
        import numpy as np
        from livealbum import listen
        model = listen.load_model()
        line(model is not None, "sound model", "YAMNet loads" if model is not None else "didn't load (the simpler listener is used)")
    except Exception as err:
        line(False, "sound model", f"{err.__class__.__name__}: {err}")
    try:
        from livealbum import words
        line(words.downloaded(), "speech model", "here" if words.downloaded() else "not fetched yet (fetched the first time it's needed)")
    except Exception as err:
        line(False, "speech model", f"{err.__class__.__name__}: {err}")
    print("All good" if not bad else f"Not ready: {', '.join(bad)}", flush=True)
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(check())
