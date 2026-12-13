"""Live Album on Windows: what the Start menu and the desktop open. It keeps the app up to date, then opens it.

1. Live Album already open? That window comes to the front (with the panel an App Hub link names), and that's all.
2. A newer version on GitHub? It's fetched into versions\\<id>, its Python parts installed if they changed, and
   used from now on; the two newest versions are kept, older ones removed. No internet: the one here is used.
3. The window opens (engine/livealbum/winapp.py), in its own program, with the tools' folders on its path.

    pythonw start.pyw [livealbum://settings]      open (or bring up) Live Album
    python start.pyw --install                    first install: fetch the app and its parts, and say how it went
Standard library only: it runs before anything else is installed.
"""
import io
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request
import zipfile
from pathlib import Path

REPO = os.environ.get("LIVEALBUM_REPO", "screenersbear/live-album")
HERE = Path(os.environ.get("LIVEALBUM_APP") or Path(__file__).resolve().parent)
DATA = Path(os.environ.get("LIVEALBUM_HOME") or Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "Live Album")
PLACES = ("brain", "settings", "shows")
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
KEEP = 2


def log(words):
    try:
        DATA.mkdir(parents=True, exist_ok=True)
        with open(DATA / "update.log", "a", encoding="utf-8") as handle:
            handle.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')}  {words}\n")
    except OSError:
        pass
    if sys.stdout and not sys.executable.lower().endswith("pythonw.exe"):
        print(words, flush=True)


def read(name, default=""):
    try:
        return (HERE / name).read_text(encoding="utf-8").strip() or default
    except OSError:
        return default


def fetch(url, timeout=60, accept=None):
    request = urllib.request.Request(url, headers={"User-Agent": "live-album", **({"Accept": accept} if accept else {})})
    with urllib.request.urlopen(request, timeout=timeout) as answer:
        return answer.read()


def latest(timeout=5):
    """The newest version's id. Opening waits a few seconds at most on a hung network; the window's own look later
    catches anything missed."""
    sha = fetch(f"https://api.github.com/repos/{REPO}/commits/{read('follow.txt', 'main')}", timeout,
                "application/vnd.github.sha").decode().strip()
    if len(sha) != 40:
        raise ValueError("GitHub didn't give a version")
    return sha


def place_from(args):
    """'settings' from livealbum://settings (App Hub's GO TO APP) or a bare word."""
    for arg in args:
        word = arg.split("://", 1)[-1].strip("/").split("/")[0].split("?")[0].lower()
        if word in PLACES:
            return word
    return None


def bring_up_running(place):
    """True when Live Album is already open: it's asked to come to the front instead of opening a second one."""
    try:
        running = json.loads((DATA / "running.json").read_text(encoding="utf-8"))
        request = urllib.request.Request(f"http://127.0.0.1:{int(running['port'])}/api/show",
                                         data=json.dumps({"place": place}).encode(), method="POST",
                                         headers={"X-Token": running["token"], "Content-Type": "application/json"})
        with urllib.request.urlopen(request, timeout=3) as answer:
            return json.loads(answer.read()).get("ok", False)
    except (OSError, ValueError, KeyError):
        return False


def python(windowless=False):
    """The app's own Python (the venv start.pyw runs in)."""
    folder = Path(sys.executable).parent
    name = "pythonw.exe" if windowless else "python.exe"
    return str(folder / name) if (folder / name).exists() else sys.executable


def pip_install(version, splash=None):
    """Install the version's Python parts. The note is redrawn while pip works, so Windows never calls it stuck."""
    requirements = version / "engine" / "requirements.txt"
    log("Installing Live Album's Python parts (a few minutes the first time)")
    command = [python(), "-m", "pip", "install", "--upgrade", "--disable-pip-version-check", "-q",
               "-r", str(requirements)]
    pip = subprocess.Popen(command, creationflags=NO_WINDOW if not sys.stdout else 0)
    try:
        while (code := pip.poll()) is None:
            if splash:
                splash("Installing Live Album's new parts")
            time.sleep(0.2)
    except KeyboardInterrupt:           # Ctrl+C in the install window stops pip too
        pip.kill()
        raise
    if code:
        raise subprocess.CalledProcessError(code, command)


def install(sha, splash=None):
    """Fetch version `sha` into versions\\<sha> and make it the one in use."""
    old = HERE / "versions" / read("current.txt", "-")
    target = HERE / "versions" / sha
    if not (target / "engine").exists():
        if splash:
            splash("Updating Live Album")
        log(f"Fetching version {sha[:7]}")
        archive = zipfile.ZipFile(io.BytesIO(fetch(f"https://codeload.github.com/{REPO}/zip/{sha}", 300)))
        staging = HERE / "versions" / f"{sha}.part"
        shutil.rmtree(staging, ignore_errors=True)
        archive.extractall(staging)
        inner = next(staging.iterdir())
        shutil.rmtree(target, ignore_errors=True)
        inner.rename(target)
        shutil.rmtree(staging, ignore_errors=True)
    same = (old / "engine/requirements.txt").exists() and \
        (old / "engine/requirements.txt").read_bytes() == (target / "engine/requirements.txt").read_bytes()
    if not same or read("parts.txt") != "ok":          # changed, or never installed here
        pip_install(target, splash)
        (HERE / "parts.txt").write_text("ok", encoding="utf-8")
    for name in ("start.pyw", "live-album.ico"):
        if (target / "windows" / name).exists():
            shutil.copyfile(target / "windows" / name, HERE / name)
    (HERE / "current.txt").write_text(sha, encoding="utf-8")
    log(f"Live Album is now version {sha[:7]}")
    tidy(sha)


def tidy(sha):
    """Keep the version in use and the one before it; older ones go."""
    folder = HERE / "versions"
    others = sorted((p for p in folder.iterdir() if p.is_dir() and p.name != sha), key=lambda p: p.stat().st_mtime)
    for old in others[:max(0, len(others) - (KEEP - 1))]:
        shutil.rmtree(old, ignore_errors=True)


def tool_path():
    """Windows' own PATH from the registry (so tools installed a minute ago are found), and winget's links."""
    parts = []
    try:
        import winreg
        for root, key in ((winreg.HKEY_CURRENT_USER, "Environment"),
                          (winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\Session Manager\Environment")):
            try:
                with winreg.OpenKey(root, key) as handle:
                    parts += os.path.expandvars(winreg.QueryValueEx(handle, "Path")[0]).split(";")
            except OSError:
                pass
    except ImportError:
        pass
    links = Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft" / "WinGet" / "Links"
    parts = [str(links)] + parts + os.environ.get("PATH", "").split(os.pathsep)
    seen = []
    for part in parts:
        if part and part not in seen:
            seen.append(part)
    return os.pathsep.join(seen)


def open_window(place):
    version = HERE / "versions" / read("current.txt")
    env = {**os.environ, "PATH": tool_path(), "PYTHONPATH": str(version / "engine"), "PYTHONUTF8": "1",
           "LIVEALBUM_UI": str(version / "ui"), "LIVEALBUM_APP": str(HERE)}
    log_file = open(DATA / "engine.log", "a", encoding="utf-8")
    subprocess.Popen([python(windowless=True), "-X", "utf8", "-m", "livealbum", "window"] + ([place] if place else []),
                     env=env, cwd=str(version), stdout=log_file, stderr=log_file)


class Splash:
    """A small green note while an update is fetched, so a slow start isn't a mystery."""
    def __init__(self):
        self.root = None

    def __call__(self, words):
        try:
            import tkinter
            if self.root is None:
                self.root = tkinter.Tk()
                self.root.overrideredirect(True)
                self.root.configure(bg="#13803F")
                w, h = 360, 96
                x, y = (self.root.winfo_screenwidth() - w) // 2, (self.root.winfo_screenheight() - h) // 2
                self.root.geometry(f"{w}x{h}+{x}+{y}")
                self.label = tkinter.Label(self.root, bg="#13803F", fg="#FAFAF7", font=("Segoe UI", 13, "bold"))
                self.label.pack(expand=True)
            self.label.configure(text=words + "…")
            self.root.update()
        except Exception:
            pass

    def close(self):
        if self.root is not None:
            try:
                self.root.destroy()
            except Exception:
                pass


def wait_for(pid, most=30):
    """After an update the old window closes first, so the new one doesn't find it open. False if it's still there."""
    for _ in range(most * 4):
        try:
            os.kill(pid, 0) if os.name != "nt" else _alive_nt(pid)
        except OSError:
            return True
        time.sleep(0.25)
    return False


def _alive_nt(pid):
    import ctypes
    handle = ctypes.windll.kernel32.OpenProcess(0x1000, False, pid)   # PROCESS_QUERY_LIMITED_INFORMATION
    if not handle:
        raise OSError("gone")
    code = ctypes.c_ulong()
    ctypes.windll.kernel32.GetExitCodeProcess(handle, ctypes.byref(code))
    ctypes.windll.kernel32.CloseHandle(handle)
    if code.value != 259:                                               # STILL_ACTIVE
        raise OSError("gone")


def main(args):
    DATA.mkdir(parents=True, exist_ok=True)
    (HERE / "versions").mkdir(parents=True, exist_ok=True)
    updating = "--after" in args
    if updating:
        updating = wait_for(int(args[args.index("--after") + 1]))   # an old window that won't close is brought up
    if "--install" in args:
        install(latest(15))
        return 0
    place = place_from(args)
    if not updating and bring_up_running(place):     # after an update the old window is closing: open the new one
        return 0
    splash = Splash()
    try:
        sha = latest()
        if sha != read("current.txt"):
            install(sha, splash)
    except Exception as err:            # no internet, GitHub busy: open the version that's here
        log(f"Couldn't update just now ({err.__class__.__name__}: {err}); opening the version here")
    finally:
        splash.close()
    if not read("current.txt"):
        log("Live Album isn't installed yet: run the install line again")
        return 1
    open_window(place)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
