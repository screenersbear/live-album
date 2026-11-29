"""Walk the whole app in a headless browser and save a picture of every screen.

    python3 tests/tools/screens.py <show file> <out dir> [chrome path]
"""
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]


def main(show, out, chrome=None):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    home = tempfile.mkdtemp()
    brain = Path(home) / "brain-connected"
    brain.mkdir()
    env = {**os.environ, "PYTHONPATH": str(ROOT / "engine"), "LIVEALBUM_HOME": home,
           "BRAIN_CONNECTED_DIR": str(brain)}
    server = subprocess.Popen([sys.executable, "-m", "livealbum", "serve"], env=env, stdout=subprocess.PIPE,
                              text=True)
    url = server.stdout.readline().split()[1]
    errors = []
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(executable_path=chrome) if chrome else p.chromium.launch()
            page = browser.new_page(viewport={"width": 1320, "height": 900}, device_scale_factor=1)
            page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto(url)
            page.wait_for_selector("#intro-start")
            page.locator("#intro-start").click()
            page.wait_for_selector("#link")
            page.wait_for_timeout(400)
            page.screenshot(path=out / "1-drop.png")
            page.evaluate("p => api('/api/settings', {output: p})", str(Path(home) / "Albums"))
            page.evaluate("s => startWith(s)", str(show))
            page.wait_for_selector(".steps .now", timeout=60000)
            page.wait_for_timeout(1500)
            page.screenshot(path=out / "2-listening.png")
            page.wait_for_selector(".tracks", timeout=600000)
            page.wait_for_timeout(400)
            box = page.locator(".wave").bounding_box()
            page.mouse.click(box["x"] + box["width"] * 0.31, box["y"] + box["height"] / 2)
            page.locator(".cut .nudges .ring").nth(2).click()
            page.wait_for_timeout(700)
            page.screenshot(path=out / "3-setlist.png")
            page.screenshot(path=out / "3-setlist-full.png", full_page=True)
            page.get_by_role("button", name="Next: the sleeve").first.click()
            page.wait_for_selector(".formats")
            page.locator(".cover").nth(1).click()
            page.wait_for_timeout(600)
            page.screenshot(path=out / "4-sleeve.png", full_page=True)
            page.get_by_role("button", name="Press it").click()
            page.wait_for_selector(".steps", timeout=60000)
            page.wait_for_timeout(800)
            page.screenshot(path=out / "5-pressing.png")
            page.wait_for_selector(".results", timeout=900000)
            page.wait_for_timeout(400)
            page.screenshot(path=out / "6-pressed.png", full_page=True)
            page.click("#open-brain")
            page.wait_for_selector(".kinds")
            page.locator(".kinds .toggle").nth(4).click()
            page.wait_for_timeout(600)
            page.screenshot(path=out / "7-for-the-brain.png")
            page.click("#open-settings")
            page.wait_for_selector(".set-row")
            page.wait_for_timeout(400)
            page.screenshot(path=out / "8-settings.png")
            browser.close()
    finally:
        server.terminate()
    print("console errors:", errors or "none")
    print("brain folder:", sorted(p.name for p in (brain / "live-album").glob("*")))
    return errors


if __name__ == "__main__":
    sys.exit(1 if main(sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else None) else 0)
