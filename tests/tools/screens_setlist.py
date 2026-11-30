"""Pictures of the setlist box before it listens and the setlist screen once it has used it, on the hard test show.

    CHROME=<chrome path, optional> python3 tests/tools/screens_setlist.py <show file> <out dir> <one title per line>
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]


def main(show, out, titles):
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
            page.wait_for_selector("#start-setlist")
            page.locator("#start-setlist").fill(titles)
            page.wait_for_timeout(300)
            page.screenshot(path=str(out / "59-setlist-before-it-listens.png"))
            page.evaluate("p => api('/api/settings', {output: p})", str(Path(home) / "Albums"))
            page.evaluate("s => startWith(s)", str(show))
            page.wait_for_selector(".tracks", timeout=1200000)
            page.wait_for_timeout(500)
            print("SAID", page.evaluate("LA.job.setlist_note"))
            print("TRACKS", page.evaluate("LA.job.tracks.map(t => [t.type, t.title, Math.round(t.start), t.check])"))
            page.screenshot(path=str(out / "60-songs-found-to-match.png"), full_page=True)
            joined = page.locator(".tracks .track", has_text="Joined to match")
            if joined.count():
                joined.first.scroll_into_view_if_needed()
                page.wait_for_timeout(200)
                page.screenshot(path=str(out / "61-joined-to-match.png"))
            browser.close()
    finally:
        server.terminate()
    if errors:
        print("Page errors:", errors)
        sys.exit(1)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], Path(sys.argv[3]).read_text())
