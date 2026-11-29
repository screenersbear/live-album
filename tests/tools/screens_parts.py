"""Pictures of the screens for a show in several parts and for a playlist.

    CHROME=<chrome path, optional> python3 tests/tools/screens_parts.py <out dir> <part file> <part file> [...]

The playlist screen needs a playlist, so the engine runs here with the playlist reader and the download
stood in for by the part files (nothing is changed in the app itself).
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]

STAND_IN = """
import sys
from pathlib import Path
from livealbum import fetch
parts = sys.argv[1:]
sys.argv = [sys.argv[0], "serve"]
links = {f"https://www.youtube.com/watch?v=part{k + 1}": p for k, p in enumerate(parts)}
def playlist(url):
    if "list=" not in url:
        return None
    return {"title": "The Night Owls - Live at the Roundhouse 2024", "uploader": "Night Owls Fan",
            "entries": [{"url": u, "title": f"Live at the Roundhouse 2024 (Part {k + 1} of {len(links)})",
                         "duration": 0.0} for k, u in enumerate(links)],
            "hidden": 1, "single": None}
def download_audio(url, folder, progress=None, should_stop=None):
    path = Path(links[url.split("&")[0]])
    return path, fetch.file_meta(path)
fetch.playlist, fetch.download_audio = playlist, download_audio
from livealbum.cli import main
main()
"""


def main(out, parts):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    home = tempfile.mkdtemp()
    env = {**os.environ, "PYTHONPATH": str(ROOT / "engine"), "LIVEALBUM_HOME": home,
           "BRAIN_CONNECTED_DIR": str(Path(home) / "brain")}
    server = subprocess.Popen([sys.executable, "-c", STAND_IN, *parts], env=env, stdout=subprocess.PIPE, text=True)
    url = server.stdout.readline().split()[1]
    errors = []
    try:
        with sync_playwright() as p:
            chrome = os.environ.get("CHROME")
            browser = p.chromium.launch(executable_path=chrome) if chrome else p.chromium.launch()
            page = browser.new_page(viewport={"width": 1320, "height": 900}, device_scale_factor=1)
            page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto(url)
            page.wait_for_selector("#intro-start")
            page.locator("#intro-start").click()
            page.wait_for_selector("#link")
            page.evaluate("list => addParts(list)", [str(x) for x in parts])
            page.wait_for_timeout(600)
            page.screenshot(path=out / "9-parts.png")
            page.locator("#pull").click()
            page.wait_for_selector(".steps .now", timeout=60000)
            page.wait_for_timeout(1200)
            page.screenshot(path=out / "10-joining.png")
            page.wait_for_selector(".tracks", timeout=600000)
            page.wait_for_timeout(600)
            page.screenshot(path=out / "11-joined-setlist.png")
            page.get_by_role("button", name="Next: the sleeve").first.click()
            page.locator("#import-setlist").click()
            page.fill("#setlist-text", "1. Wildflower 4:12\n2. Night Drive\n3. Paper Moons\nEncore:\n4. Last Light")
            page.locator("#apply-setlist").click()
            page.wait_for_selector("#setlist-said")
            page.wait_for_timeout(500)
            page.screenshot(path=out / "15-setlist-import.png", full_page=True)
            page.evaluate("() => { LA.job = null; LA.screen = null; LA.parts = []; render(null); }")
            page.wait_for_selector("#link")
            page.fill("#link", "https://www.youtube.com/playlist?list=PLroundhouse")
            page.get_by_role("button", name="Pull it").click()
            page.wait_for_selector(".choose", timeout=60000)
            page.wait_for_timeout(600)
            page.screenshot(path=out / "12-playlist.png")
            # Stopping, and a part that's already in the list.
            page.evaluate("() => { LA.job = null; LA.screen = null; LA.parts = []; render(null); }")
            page.wait_for_selector("#link")
            page.evaluate("s => startWith(s)", str(parts[0]))
            page.wait_for_selector(".steps .now", timeout=60000)
            page.get_by_role("button", name="Stop").click()
            page.wait_for_selector(".stop-note", timeout=60000)
            page.wait_for_timeout(500)
            page.screenshot(path=out / "13-stopped.png")
            page.locator("#stopped-ok").click()
            page.wait_for_selector(".stop-note", state="detached")
            page.wait_for_timeout(300)
            page.evaluate("list => addParts(list)", ["https://www.youtube.com/watch?v=fLmK4rwUFQw&list=RDfLmK4rwUFQw&start_radio=1",
                                                     "https://www.youtube.com/watch?v=k7Vn2JqRrW0"])
            page.fill("#link", "https://youtu.be/fLmK4rwUFQw")
            page.locator("#add-part").click()
            page.wait_for_timeout(400)
            page.screenshot(path=out / "14-already-a-part.png")
            browser.close()
    finally:
        server.terminate()
    print("console errors:", errors or "none")
    return errors


if __name__ == "__main__":
    sys.exit(1 if main(sys.argv[1], sys.argv[2:]) else 0)
