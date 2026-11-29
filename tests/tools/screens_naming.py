"""Pictures of naming the songs: the setlist import on the setlist screen, and a show's parts with no music
named Speech, Audience and Silence, skipped by the setlist.

    CHROME=<chrome path, optional> python3 tests/tools/screens_naming.py <show file> <out dir>
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
SETLIST = "Wildflower\nNight Drive\nPaper Moons\nLast Light\nHome Again\nRock & Roll Heart"


def main(show, out):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    home = tempfile.mkdtemp()
    env = {**os.environ, "PYTHONPATH": str(ROOT / "engine"), "LIVEALBUM_HOME": home,
           "BRAIN_CONNECTED_DIR": str(Path(home) / "brain")}
    server = subprocess.Popen([sys.executable, "-m", "livealbum", "serve"], env=env, stdout=subprocess.PIPE, text=True)
    url = server.stdout.readline().split()[1]
    errors = []
    try:
        with sync_playwright() as p:
            chrome = os.environ.get("CHROME")
            browser = p.chromium.launch(executable_path=chrome) if chrome else p.chromium.launch()
            page = browser.new_page(viewport={"width": 1320, "height": 900}, device_scale_factor=1)
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto(url)
            page.wait_for_selector("#intro-start")
            page.locator("#intro-start").click()
            page.wait_for_selector("#link")
            page.evaluate("s => startWith(s)", str(show))
            page.wait_for_selector(".tracks", timeout=1200000)
            page.wait_for_timeout(500)
            page.screenshot(path=str(out / "23-naming-before.png"), full_page=True)
            page.locator("#import-setlist").click()
            page.locator("#setlist-text").fill(SETLIST)
            page.wait_for_timeout(200)
            page.screenshot(path=str(out / "24-setlist-paste.png"), clip={"x": 0, "y": 0, "width": 1320, "height": 900})
            page.locator("#apply-setlist").click()
            page.wait_for_selector("#setlist-said")
            page.wait_for_timeout(500)
            page.screenshot(path=str(out / "25-setlist-applied.png"), clip={"x": 0, "y": 0, "width": 1320, "height": 900})
            page.locator(".tracks").scroll_into_view_if_needed()
            page.wait_for_timeout(300)
            page.locator(".tracks").screenshot(path=str(out / "26-names-after.png"))
            page.evaluate("window.scrollTo(0, 0)")
            page.locator("#cut-talk").check()
            page.wait_for_function("LA.job && LA.job.cut_talk")
            page.wait_for_timeout(500)
            page.evaluate("window.scrollTo(0, 0)")
            page.screenshot(path=str(out / "27-talk-cut.png"), clip={"x": 0, "y": 0, "width": 1320, "height": 900})
            page.locator(".tracks").screenshot(path=str(out / "28-talk-cut-tracks.png"))
            browser.close()
    finally:
        server.terminate()
    if errors:
        print("Page errors:", errors)
        sys.exit(1)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
