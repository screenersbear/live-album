"""Open the installed Windows app (start.pyw, as the Start menu does) and walk it with a test show, saving a picture
of the whole window at each screen. Run on GitHub's Windows machines after windows/install.ps1.

    python tests/tools/screens_windows.py <out dir>

The app's own web view (WebView2) is driven through its debugging port, so this is the real window, not a browser.
"""
import ctypes
import ctypes.wintypes
import json
import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

from PIL import ImageGrab
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tests"))
APP = Path(os.environ.get("LIVEALBUM_APP") or Path.home() / "Developer" / "live-album")
DATA = Path(os.environ.get("LOCALAPPDATA")) / "Live Album"
PORT = 9333


def window_box():
    hwnd = ctypes.windll.user32.FindWindowW(None, "Live Album")
    if not hwnd:
        return None
    rect = ctypes.wintypes.RECT()
    ctypes.windll.dwmapi.DwmGetWindowAttribute(hwnd, 9, ctypes.byref(rect), ctypes.sizeof(rect))  # frame bounds
    ctypes.windll.user32.SetForegroundWindow(hwnd)
    return rect.left, rect.top, rect.right, rect.bottom


PAGE = None


def grab(out, name, full=False):
    """The whole window as Windows draws it (title bar included), and the page alone as a fallback."""
    time.sleep(0.5)
    box = window_box()
    ImageGrab.grab(bbox=box, all_screens=True).save(out / name)
    PAGE.screenshot(path=out / name.replace(".png", "-page.png"), full_page=full)
    print("saved", name, box, flush=True)


def main(out):
    import make_concert as mc
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    show = mc.as_video(mc.build(out / "show", 7, "club")[0], out / "show" / "Club Night (live).mkv", "aac", "160k")
    pythonw = DATA / "venv" / "Scripts" / "pythonw.exe"
    env = {**os.environ, "LIVEALBUM_DEBUG_PORT": str(PORT)}
    subprocess.Popen([str(pythonw), str(APP / "start.pyw")], cwd=str(APP), env=env)
    seen = []
    for _ in range(240):                       # wait until the window shows Live Album's page, not just a blank one
        try:
            seen = json.loads(urllib.request.urlopen(f"http://127.0.0.1:{PORT}/json/list", timeout=2).read())
            if any("host=windows" in t.get("url", "") for t in seen if t.get("type") == "page"):
                break
        except (OSError, ValueError):
            pass
        time.sleep(1)
    else:
        print("The window never showed the page. Seen:", [t.get("url") for t in seen])
        return 1
    errors = []
    with sync_playwright() as p:
        browser = p.chromium.connect_over_cdp(f"http://127.0.0.1:{PORT}")
        global PAGE
        pages = [pg for c in browser.contexts for pg in c.pages if "host=windows" in pg.url]
        if not pages:
            print("Connected, but the page isn't listed:", [pg.url for c in browser.contexts for pg in c.pages])
            return 1
        page = PAGE = pages[0]
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.wait_for_selector("#intro-start", timeout=120000)
        page.wait_for_timeout(800)
        grab(out, "w1-first-run.png")
        page.evaluate("p => api('/api/settings', {output: p})", str(Path.home() / "Music" / "Live Album"))
        page.locator("#intro-start").click()
        page.wait_for_selector("#link")
        grab(out, "w2-drop.png")
        page.evaluate("paths => window.liveAlbumDrop(paths)", [str(show)])
        page.wait_for_selector(".steps .now", timeout=60000)
        page.wait_for_timeout(1500)
        grab(out, "w3-listening.png")
        page.wait_for_selector(".tracks", timeout=1200000)
        page.wait_for_timeout(800)
        grab(out, "w4-setlist.png", full=True)
        page.get_by_role("button", name="Next: the sleeve").first.click()
        page.wait_for_selector(".formats")
        page.get_by_label("Artist", exact=True).fill("The Test Band")
        page.keyboard.press("Tab")
        page.get_by_label("Album", exact=True).fill("Club Night (live)")
        page.keyboard.press("Tab")
        page.wait_for_timeout(600)
        grab(out, "w5-sleeve.png", full=True)
        page.get_by_role("button", name="Press it").click()
        page.wait_for_selector(".results", timeout=1200000)
        page.wait_for_timeout(600)
        grab(out, "w6-pressed.png", full=True)
        page.click("#open-settings")
        page.wait_for_selector(".set-row")
        page.wait_for_timeout(500)
        grab(out, "w7-settings.png")
        job = page.evaluate("() => api('/api/job')")
        browser.close()
    folder = Path(job["result"]["folder"])
    files = sorted(p.name for p in folder.iterdir())
    print("album folder:", folder)
    print("files:", json.dumps(files, indent=1))
    print("checks:", json.dumps([(c["format"], c["ok"], c["says"]) for c in job["result"]["checks"]], indent=1))
    print("console errors:", errors or "none")
    bad = [c for c in job["result"]["checks"] if not c["ok"]]
    return 1 if errors or bad or not files else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
