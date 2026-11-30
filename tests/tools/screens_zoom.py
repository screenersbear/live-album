"""Pictures of the zoomed-in strip and of framing the cover by hand.

    CHROME=<chrome path, optional> python3 tests/tools/screens_zoom.py <show file> <out dir>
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
            page.wait_for_timeout(500)
            page.screenshot(path=str(out / "20-first-run.png"), full_page=True)
            page.locator("#intro-start").click()
            page.wait_for_selector("#link")
            page.evaluate("s => startWith(s)", str(show))
            page.wait_for_selector(".tracks", timeout=1200000)
            page.locator(".cut").nth(1).get_by_role("button", name="See in timeline").click()
            page.wait_for_function("LA.fine && LA.fine.from <= LA.waveView.start", timeout=20000)
            box = page.locator(".wave").bounding_box()
            page.locator(".wave").click(position={"x": box["width"] * 0.56, "y": 50})
            page.wait_for_timeout(400)
            page.evaluate("window.scrollTo(0, 0)")
            page.wait_for_timeout(300)
            page.screenshot(path=str(out / "16-zoomed-strip.png"), clip={"x": 0, "y": 0, "width": 1320, "height": 900})

            page.get_by_role("button", name="Next: the sleeve").first.click()
            page.wait_for_selector("#adjust-crop")
            page.locator("#adjust-crop").click()
            page.wait_for_function("document.querySelector('.crop-frame img')?.style.width")
            page.get_by_role("button", name="Whole picture").click()
            page.get_by_role("button", name="Zoom out").click()
            page.evaluate("() => { LA.crop.y = -0.08; document.querySelector('.crop-zoom').dispatchEvent(new Event('input')); }")
            page.wait_for_timeout(400)
            page.screenshot(path=str(out / "17-cover-zoomed-out.png"))
            page.get_by_role("button", name="Reset").click()
            for _ in range(3):
                page.get_by_role("button", name="Zoom in").click()
            frame = page.locator(".crop-frame").bounding_box()
            page.mouse.move(frame["x"] + frame["width"] / 2, frame["y"] + frame["height"] / 2)
            page.mouse.down()
            page.mouse.move(frame["x"] + frame["width"] * 0.62, frame["y"] + frame["height"] * 0.55, steps=5)
            page.mouse.up()
            page.wait_for_timeout(300)
            page.screenshot(path=str(out / "18-cover-zoomed-in.png"))
            page.get_by_role("button", name="Use this crop").click()
            page.wait_for_function("LA.job.covers.some(c => c.from === 'Your crop')")
            page.wait_for_timeout(800)
            page.screenshot(path=str(out / "19-cover-cropped.png"))
            page.locator(".level[data-id='limit']").click()
            page.locator(".level-part").scroll_into_view_if_needed()
            page.wait_for_timeout(300)
            page.screenshot(path=str(out / "21-level.png"))
            page.get_by_role("button", name="Press it").click()
            page.wait_for_selector("ul.results", timeout=600000)
            page.wait_for_timeout(500)
            page.screenshot(path=str(out / "22-done-level.png"), full_page=True)
            browser.close()
    finally:
        server.terminate()
    if errors:
        print("Page errors:", errors)
        sys.exit(1)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
