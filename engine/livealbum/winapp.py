"""Live Album's Windows window. One program: the engine (server.py) runs inside it, and the page is shown in
Windows' own web view (WebView2, through pywebview). Started by windows/start.pyw, which keeps the app up to date.

What the Mac window does natively, this does too:
- a show dropped on the window: its full path goes to the page (window.liveAlbumDrop), as on the Mac;
- Pick a file, Choose a folder, a cover picture: Windows' own Open dialogs;
- Show in File Explorer;
- the title bar in the sleeve's green (Windows 11; Windows 10 keeps its own);
- one window only: opening Live Album again, or an App Hub link, brings this one up;
- updates: every few hours it looks for a newer version, and when no show is open it restarts into it.
"""
import ctypes
import json
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

from . import server, settings, updates

APP_ID = "Starky.LiveAlbum"
SIZE = (1288, 936)          # the page at 1280 by 860, with Windows' title bar and edges
SMALLEST = (908, 716)       # every screen fits the page at 900 by 640
GREEN = 0x003F8013          # #13803F as Windows writes colours (blue, green, red)
PAPER = 0x00F7FAFA          # #FAFAF7
LOOK_EVERY = 3 * 3600       # seconds between looks for an update
VIDEO_TYPES = ("Concert videos and recordings (*.mp4;*.mkv;*.mov;*.webm;*.m4a;*.mp3;*.flac;*.wav;*.aac;*.ogg;"
               "*.opus;*.m4v;*.avi;*.ts;*.mts)", "All files (*.*)")
PICTURE_TYPES = ("Pictures (*.jpg;*.jpeg;*.png;*.webp;*.heic;*.bmp)", "All files (*.*)")


def running_file():
    return settings.support() / "running.json"


def quiet_tools():
    """ffmpeg, yt-dlp and the rest run without flashing a black window each time."""
    if os.name != "nt":
        return
    flag = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
    original = subprocess.Popen.__init__

    def init(self, *args, **kwargs):
        kwargs["creationflags"] = kwargs.get("creationflags", 0) | flag
        original(self, *args, **kwargs)
    subprocess.Popen.__init__ = init


def natural(paths):
    """Several parts in name order, counting numbers as numbers: part 2 before part 10."""
    import re
    return sorted(paths, key=lambda p: [int(x) if x.isdigit() else x.lower() for x in re.split(r"(\d+)", p)])


def choose(window, kind):
    import webview
    open_dialog = getattr(webview, "FileDialog", None)
    opening = open_dialog.OPEN if open_dialog else webview.OPEN_DIALOG
    folder = open_dialog.FOLDER if open_dialog else webview.FOLDER_DIALOG
    if kind == "folder":
        picked = window.create_file_dialog(folder)
    elif kind == "picture":
        picked = window.create_file_dialog(opening, file_types=PICTURE_TYPES)
    else:
        picked = window.create_file_dialog(opening, allow_multiple=True, file_types=VIDEO_TYPES)
    picked = [str(p) for p in (picked or []) if p]
    if not picked:
        return None
    return natural(picked) if kind == "video" else picked[0]


def colour_title_bar(window):
    """The title bar in the sleeve's green with paper words (Windows 11 only; elsewhere nothing changes)."""
    try:
        hwnd = window.native.Handle.ToInt32()
        dwm = ctypes.windll.dwmapi
        for attribute, colour in ((35, GREEN), (36, PAPER), (34, GREEN)):   # caption, its text, the border
            value = ctypes.c_int(colour)
            dwm.DwmSetWindowAttribute(hwnd, attribute, ctypes.byref(value), ctypes.sizeof(value))
    except Exception:
        pass


def take_drops(window):
    """A file dropped anywhere on the window: Windows gives its full path, which the page takes as on the Mac."""
    from webview.dom import DOMEventHandler

    def dropped(event):
        files = (event.get("dataTransfer") or {}).get("files") or []
        paths = natural([f["pywebviewFullPath"] for f in files if f.get("pywebviewFullPath")])
        if paths:
            window.evaluate_js(f"window.liveAlbumDrop({json.dumps(paths)})")

    window.dom.document.events.dragover += DOMEventHandler(lambda e: None, True, False)
    window.dom.document.events.drop += DOMEventHandler(dropped, True, False)


def bring_up(window, place=None):
    """Opening Live Album again, or an App Hub link: this window comes to the front, with the panel named."""
    try:
        window.restore()
        window.show()
        if place in ("brain", "settings", "shows"):
            window.evaluate_js(f"window.liveAlbumOpenAt && liveAlbumOpenAt({json.dumps(place)})")
    except Exception:
        pass


def restart_now(window):
    """Safe to restart into an update: no show open, no Open panel up and nothing typed on the first screen. Once it says yes, the
    engine is closed to new shows (under the same lock that starts one), so a show can't start in a closing window."""
    try:
        typing = window.evaluate_js("!!(window.liveAlbumHasDraft && window.liveAlbumHasDraft())")
    except Exception:
        return False                    # can't tell: wait
    if typing:
        return False
    with server.LOCK:
        if server.STATE["job"] is not None or server.STATE["picking"]:
            return False
        server.STATE["closing"] = True
    return True


def watch_updates(window, look_every=LOOK_EVERY):
    """Every few hours: is there a newer Live Album? Once no show is open and nothing is typed, restart into it
    (start.pyw installs it)."""
    waiting = False
    while True:
        time.sleep(60 if waiting else look_every)
        try:
            waiting = waiting or updates.newer() is not None
        except Exception:
            continue
        if waiting and updates.starter() and restart_now(window):
            try:
                subprocess.Popen([sys.executable, str(updates.starter()), "--after", str(os.getpid())],
                                 cwd=str(updates.app_folder()))
            except Exception:
                with server.LOCK:
                    server.STATE["closing"] = False     # couldn't restart: shows can start here again
                continue
            window.destroy()
            return


def main(place=None):
    import webview
    from webview import settings as webview_settings

    quiet_tools()
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_ID)   # its own icon on the taskbar
    except Exception:
        pass
    httpd, url = server.make()
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    port = httpd.server_address[1]
    running_file().write_text(json.dumps({"port": port, "token": server.TOKEN, "pid": os.getpid()}))
    url += "&host=windows" + (f"#{place}" if place in ("brain", "settings", "shows") else "")
    webview_settings["ALLOW_DOWNLOADS"] = False
    if os.environ.get("LIVEALBUM_DEBUG_PORT"):         # GitHub's checks drive the real window through this
        webview_settings["REMOTE_DEBUGGING_PORT"] = int(os.environ["LIVEALBUM_DEBUG_PORT"])
    window = webview.create_window("Live Album", url, width=SIZE[0], height=SIZE[1], min_size=SMALLEST,
                                   background_color="#FAFAF7", text_select=True)
    server.SHELL["choose"] = lambda kind: choose(window, kind)
    server.SHELL["show"] = lambda where: bring_up(window, where)

    def loaded():
        colour_title_bar(window)
        try:
            take_drops(window)
        except Exception as err:                        # the page still works: Pick a file and paste a link
            print(f"Drops not taken: {err.__class__.__name__}: {err}", flush=True)
    window.events.loaded += loaded
    threading.Thread(target=watch_updates, args=(window,), daemon=True).start()
    icon = updates.app_folder() / "live-album.ico"
    try:
        webview.start(icon=str(icon) if icon.exists() else None, private_mode=False,
                      storage_path=str(settings.support() / "window"))
    finally:
        try:
            if json.loads(running_file().read_text()).get("pid") == os.getpid():
                running_file().unlink()
        except (OSError, ValueError):
            pass
        httpd.shutdown()
