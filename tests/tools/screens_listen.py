"""Pictures of the listening box: a cut heard with the running line across it, the cut moved inside the box,
the talking on a song heard under its mango band, and the plainer labels on the list.

    CHROME=<chrome path, optional> python3 tests/tools/screens_listen.py <show file> <out dir>
"""
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
TITLES = ["Wildflower", "Night Drive", "Paper Moons", "Last Light", "Home Again", "Rock & Roll Heart", "Slow Burn",
          "Glass Houses"]


def box(page, out, name):
    """A picture of the box with a little of the page round it."""
    b = page.locator(".listen-box").bounding_box()
    page.screenshot(path=str(out / name), clip={"x": max(0, b["x"] - 30), "y": max(0, b["y"] - 30),
                                                "width": b["width"] + 60, "height": b["height"] + 60})


def playing(page, past=1.2):
    """Wait until the running line is a little way in."""
    page.wait_for_function("Player.playing === Listen.play", timeout=15000)
    page.wait_for_function(f"document.getElementById('player').currentTime > {past}", timeout=20000)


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
            args = ["--autoplay-policy=no-user-gesture-required"]
            browser = p.chromium.launch(executable_path=chrome, args=args) if chrome else p.chromium.launch(args=args)
            page = browser.new_page(viewport={"width": 1320, "height": 900}, device_scale_factor=1)
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto(url)
            page.wait_for_selector("#intro-start")
            page.locator("#intro-start").click()
            page.wait_for_selector("#link")
            page.evaluate("s => startWith(s)", str(show))
            page.wait_for_selector(".tracks", timeout=1200000)
            page.wait_for_timeout(500)
            page.locator("#import-setlist").click()
            songs = page.evaluate("LA.job.tracks.filter(t => t.type === 'song').length")
            page.locator("#setlist-text").fill("\n".join(TITLES[:songs]))
            page.locator("#apply-setlist").click()
            page.wait_for_function("LA.job && LA.job.undo === 'the setlist'")
            page.wait_for_timeout(400)

            # The list with its plainer labels: one cut and the rows either side.
            first = page.locator(".tracks .track").nth(0)
            first.scroll_into_view_if_needed()
            y = page.evaluate("window.scrollY")
            a = first.bounding_box()
            b = page.locator(".tracks .track").nth(1).bounding_box()
            page.screenshot(path=str(out / "42-plainer-labels.png"), full_page=True,
                            clip={"x": 0, "y": a["y"] + y - 30, "width": 1320, "height": b["y"] + b["height"] - a["y"] + 60})

            # A cut heard in the box, the line running across.
            page.locator(".hear-cut").first.click()
            page.wait_for_selector(".listen-box[open]")
            playing(page, 3.2)
            box(page, out, "43-hearing-a-cut.png")

            # Moved a second later inside the box: it redraws and plays again.
            was = page.evaluate("LA.job.tracks[1].start")
            page.locator(".listen-tools .ring", has_text=re.compile(r"^1s ▶$")).click()
            page.wait_for_function(f"LA.job.tracks[1].start > {was} + 0.5")
            playing(page, 4.6)
            box(page, out, "44-cut-moved-in-the-box.png")
            page.keyboard.press("Escape")
            page.wait_for_function("!document.querySelector('.listen-box[open]') && !Player.playing")

            # Talking on a song: put a Speech track onto the song before it if the show has none riding yet.
            if not page.evaluate("LA.job.tracks.some(t => t.talk_at != null)"):
                k = page.evaluate("LA.job.tracks.findIndex((t, i, all) => t.type === 'banter' && i > 0 && all[i - 1].type === 'song')")
                print("TALK MADE BY JOINING track", k)
                page.locator(".tracks .track").nth(k).locator(".join-btn").first.click()
                page.wait_for_function("LA.job.tracks.some(t => t.talk_at != null)")
                page.wait_for_timeout(300)
            page.locator(".talk-line .ring", has_text="Hear the talk").first.click()
            page.wait_for_selector(".listen-box[open]")
            playing(page, 2.5)
            box(page, out, "45-hearing-the-talk.png")
            page.locator(".listen-head .ring", has_text="Close").click()
            browser.close()
    finally:
        server.terminate()
    if errors:
        print("Page errors:", errors)
        sys.exit(1)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
