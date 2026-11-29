"""Pictures of undo and of talking riding on a song: the talk shaded on the strip and named in the list, a speech
track joined onto the song after it, and Command-Z taking it back.

    CHROME=<chrome path, optional> python3 tests/tools/screens_undo.py <show file> <out dir>
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
TOP = {"x": 0, "y": 0, "width": 1320, "height": 900}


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

            # Join the first Speech track onto the song after it, so talk shows at a song's start too.
            attach = page.locator(".talk-line.attach .ring", has_text="Join onto").last
            speech = page.locator(".track", has=page.locator("select option[value=banter][selected]"))
            if speech.count():
                speech.first.locator(".talk-line.attach .ring").last.click()
            elif attach.count():
                attach.click()
            page.wait_for_function("LA.job && LA.job.undo")
            page.wait_for_timeout(500)
            page.evaluate("window.scrollTo(0, 0)")
            page.screenshot(path=str(out / "29-undo-after-join.png"), clip=TOP)

            # Talking riding on a song: zoom onto it, then the strip and the list together.
            talk = page.locator(".talk-line:not(.attach)").first
            if talk.count():
                talk.locator("[aria-label='Show it on the strip']").click()
                page.wait_for_timeout(900)
                page.locator(".wave").scroll_into_view_if_needed()
                page.locator(".wave-wrap").screenshot(path=str(out / "30-talk-on-the-strip.png"))
                row = page.locator(".track", has=page.locator(".talk-line:not(.attach)")).first
                row.scroll_into_view_if_needed()
                page.wait_for_timeout(200)
                box = row.bounding_box()
                page.screenshot(path=str(out / "31-talk-in-the-list.png"),
                                clip={"x": 0, "y": max(0, box["y"] - 120), "width": 1320, "height": box["height"] + 260})

            # Command-Z takes the join back.
            page.locator("h1").click()
            page.keyboard.press("Control+z")
            page.wait_for_function("LA.job && LA.job.undo_note && LA.job.undo_note.startsWith('Undid')")
            page.wait_for_timeout(500)
            page.evaluate("window.scrollTo(0, 0)")
            page.screenshot(path=str(out / "32-undone.png"), clip=TOP)
            browser.close()
    finally:
        server.terminate()
    if errors:
        print("Page errors:", errors)
        sys.exit(1)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
