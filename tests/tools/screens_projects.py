"""Pictures of the level choice before it listens, the sleeve saying whether a boost is advised, the finished album
with "Fix something", the sleeve when pressing again over the same album, and Your shows. Also checks that the
second press replaced the first album rather than making a copy.

    CHROME=<chrome path, optional> python3 tests/tools/screens_projects.py <show file> <out dir>
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
MEASURED = "[...document.querySelectorAll('[data-advice=raise]')].every(n => n.textContent && !n.textContent.startsWith('Measuring'))"


def albums(home):
    return sorted(str(p.relative_to(home)) for p in Path(home, "Albums").glob("*/*") if p.is_dir())


def to_sleeve(page):
    page.get_by_role("button", name="Next: the sleeve").first.click()
    page.wait_for_selector(".level-pick")
    page.wait_for_function(MEASURED, timeout=120000)
    page.wait_for_timeout(300)


def press(page):
    page.get_by_role("button", name="Press it").click()
    page.wait_for_selector(".results", timeout=900000)
    page.wait_for_timeout(400)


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
            page.wait_for_selector("#start-level")
            page.locator("#start-level").select_option("raise")
            page.wait_for_function("LA.settings.level === 'raise'")
            page.wait_for_timeout(300)
            page.screenshot(path=str(out / "54-level-before-it-listens.png"))
            page.evaluate("p => api('/api/settings', {output: p})", str(Path(home) / "Albums"))
            page.evaluate("s => startWith(s)", str(show))
            page.wait_for_selector(".tracks", timeout=1200000)
            page.wait_for_timeout(500)

            to_sleeve(page)
            assert page.locator("input[name=level][value=raise]").is_checked(), "the level chosen up front"
            print("ADVICE", page.evaluate("[...document.querySelectorAll('[data-advice]')].map(n => [n.dataset.advice, n.className, n.textContent])"))
            page.locator(".level-part").scroll_into_view_if_needed()
            page.locator(".level-part").screenshot(path=str(out / "55-is-a-boost-advised.png"))
            press(page)
            first = albums(home)
            print("FIRST PRESS", first)
            page.screenshot(path=str(out / "56-album-with-fix-something.png"))

            page.locator("#fix-show").click()
            page.wait_for_selector(".tracks")
            title = page.locator(".tracks .track .title-in").first
            title.fill("Wildflower")
            title.press("Enter")
            page.wait_for_function("LA.job.tracks[0].title === 'Wildflower'")
            to_sleeve(page)
            page.wait_for_selector("#replace-album:checked")
            r = page.locator(".replace-row")
            r.scroll_into_view_if_needed()
            b = r.bounding_box()
            page.screenshot(path=str(out / "57-press-again-replaces.png"),
                            clip={"x": max(0, b["x"] - 24), "y": max(0, b["y"] - 24), "width": b["width"] + 48, "height": b["height"] + 48})
            press(page)
            again = albums(home)
            print("SECOND PRESS", again)
            assert len(again) == len(first) == 1, (first, again)

            page.locator("#open-shows").click()
            page.wait_for_selector(".shows li")
            page.wait_for_timeout(300)
            page.screenshot(path=str(out / "58-your-shows.png"))
            listed = page.evaluate("api('/api/projects')")
            print("SHOWS", [(s["album"], s["tracks"], s["pressed"], s["sound"]) for s in listed["projects"]])
            assert len(listed["projects"]) == 1 and listed["projects"][0]["pressed"]
            browser.close()
    finally:
        server.terminate()
    if errors:
        print("Page errors:", errors)
        sys.exit(1)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
