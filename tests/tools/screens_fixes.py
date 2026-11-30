"""Pictures of the fixes under each track: a "song" that sounds like talking made Speech with the setlist titles
moving along, Join on every track saying what it joins, Split back, and Reset all cuts.

    CHROME=<chrome path, optional> python3 tests/tools/screens_fixes.py <show file> <out dir>
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
TITLES = ["Wildflower", "Night Drive", "Paper Moons", "Last Light", "Home Again", "Rock & Roll Heart", "Slow Burn",
          "Glass Houses"]


def rows(page, out, name, first, count=3, pad=40):
    """A picture of `count` track rows (and the cuts between them) from row index `first`."""
    tracks = page.locator(".tracks .track")
    a, b = tracks.nth(first), tracks.nth(min(first + count - 1, tracks.count() - 1))
    a.scroll_into_view_if_needed()
    page.wait_for_timeout(200)
    y = page.evaluate("window.scrollY")
    top, bottom = a.bounding_box(), b.bounding_box()
    page.screenshot(path=str(out / name), full_page=True,
                    clip={"x": 0, "y": max(0, top["y"] + y - pad), "width": 1320,
                          "height": bottom["y"] + bottom["height"] - top["y"] + 2 * pad})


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

            # The setlist goes on.
            page.locator("#import-setlist").click()
            songs = page.evaluate("LA.job.tracks.filter(t => t.type === 'song').length")
            page.locator("#setlist-text").fill("\n".join(TITLES[:songs]))
            page.locator("#apply-setlist").click()
            page.wait_for_function("LA.job && LA.job.undo === 'the setlist'")
            page.wait_for_timeout(400)
            print("TRACKS", page.evaluate("LA.job.tracks.map(t => [t.type, t.title, t.talky, t.first_parts])"))

            # A titled "song" that sounds like talking. If the listener heard none in this show, the hint is shown
            # on the second song for the picture; making it Speech goes through the app as usual.
            k = page.evaluate("LA.job.tracks.findIndex(t => t.talky)")
            if k < 0:
                k = page.evaluate("LA.job.tracks.map((t, i) => [t, i]).filter(([t]) => t.type === 'song')[1][1]")
                page.evaluate("k => { LA.job.tracks[k].talky = true; render(LA.job); }", k)
                print("HINT SHOWN BY HAND on row", k)
            page.wait_for_timeout(300)
            rows(page, out, "37-sounds-like-talking.png", max(0, k - 1))
            page.locator(".talky .ring", has_text="Make it Speech").click()
            page.wait_for_function("LA.job && LA.job.undo && LA.job.undo.startsWith('the type')")
            page.wait_for_timeout(400)
            rows(page, out, "38-titles-moved-along.png", max(0, k - 1), 4)

            # Join on every track, then split a joined pair back.
            pair = page.evaluate("LA.job.tracks.findIndex((t, i, all) => t.type === 'song' && all[i + 1] && all[i + 1].type === 'song')")
            rows(page, out, "39-join-on-every-track.png", max(0, pair - 1), 3)
            row = page.locator(".tracks .track").nth(pair + 1)
            row.locator(".join-btn", has_text="Join onto").first.click()
            page.wait_for_function("LA.job.tracks.some(t => t.first_parts >= 2)")
            page.wait_for_timeout(400)
            j = page.evaluate("LA.job.tracks.findIndex(t => t.first_parts >= 2)")
            rows(page, out, "40-split-back.png", max(0, j - 1), 2)

            # Reset all cuts, beside Undo.
            page.locator("#reset-cuts").click()
            page.wait_for_function("LA.job.undo === 'resetting the cuts'")
            page.wait_for_timeout(400)
            page.evaluate("window.scrollTo(0, 0)")
            page.screenshot(path=str(out / "41-reset-all-cuts.png"), clip={"x": 0, "y": 0, "width": 1320, "height": 420})
            browser.close()
    finally:
        server.terminate()
    if errors:
        print("Page errors:", errors)
        sys.exit(1)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
