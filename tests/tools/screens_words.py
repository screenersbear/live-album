"""Pictures of a show cut while listening to the words, with no setlist: what it says it did, a song that starts
with its introduction, and the two switches in Settings.

    CHROME=<chrome path, optional> python3 tests/tools/screens_words.py <show file> <out dir>
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]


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
            page.evaluate("p => api('/api/settings', {output: p})", str(Path(home) / "Albums"))
            page.evaluate("s => startWith(s)", str(show))
            page.wait_for_selector(".step-words, .steps", timeout=600000)
            try:
                page.wait_for_function("LA.job && LA.job.stage === 'words'", timeout=600000)
                page.wait_for_timeout(300)
                page.screenshot(path=str(out / "62-writing-down-the-words.png"))
            except Exception as error:                  # it can be quicker than the page looks
                print("NO WORDS STAGE SEEN", error)
            page.wait_for_selector(".tracks", timeout=1200000)
            page.wait_for_timeout(500)
            print("SAID", page.evaluate("LA.job.setlist_note"))
            print("TRACKS", page.evaluate(
                "LA.job.tracks.map(t => [t.type, t.title, t.title_from, Math.round(t.start), t.talk_at, t.talk_until])"))
            page.screenshot(path=str(out / "63-introductions-go-with-the-song.png"))
            start = page.locator(".tracks .track", has_text="of talking at the start")
            if start.count():
                start.first.scroll_into_view_if_needed()
                page.wait_for_timeout(200)
                page.screenshot(path=str(out / "64-song-starts-with-its-introduction.png"))
            page.locator("#open-settings").click()
            page.wait_for_selector("#panel-body .set-row")
            row = page.locator("#panel-body .set-row", has_text="Listen to the words")
            row.scroll_into_view_if_needed()
            page.wait_for_timeout(300)
            page.screenshot(path=str(out / "65-settings-listen-to-the-words.png"))
            browser.close()
    finally:
        server.terminate()
    if errors:
        print("Page errors:", errors)
        sys.exit(1)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
