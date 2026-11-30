"""Pictures of the worn green: the first screen before and after, a close look at the sleeve, the empty cover,
and probes (words hidden) to measure what sits behind the small words.

    CHROME=<chrome path, optional> python3 tests/tools/screens_wear.py <out dir>
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
FLAT = ".sleeve, .cover-big { background-image: radial-gradient(rgba(250,250,247,.09) 1px, transparent 1.4px) !important;" \
       " background-size: 5px 5px !important; }"
HIDE = ".sleeve *, .cover-big * { color: transparent !important; }"


def main(out):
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
            page = browser.new_page(viewport={"width": 1320, "height": 820}, device_scale_factor=1)
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto(url)
            page.wait_for_selector("#intro-start")
            page.locator("#intro-start").click()
            page.wait_for_selector(".sleeve")
            page.wait_for_timeout(800)
            page.screenshot(path=str(out / "34-sleeve-worn.png"))
            flat = page.add_style_tag(content=FLAT)
            page.wait_for_timeout(300)
            page.screenshot(path=str(out / "33-sleeve-before.png"))
            flat.evaluate("n => n.remove()")

            # The empty cover from the sleeve screen, with its "No cover" word.
            page.evaluate("""() => { const box = el("div", { id: "cover-test", style: "position:fixed;left:40px;top:40px;width:420px;z-index:9" },
                el("div", { class: "cover-big" }, el("p", { class: "caps" }, "No cover")));
                document.body.append(box); }""")
            page.wait_for_timeout(500)
            page.locator("#cover-test").screenshot(path=str(out / "36-empty-cover.png"))
            page.add_style_tag(content=HIDE)
            page.wait_for_timeout(200)
            page.locator("#cover-test").screenshot(path=str(out / "probe-cover.png"))
            page.evaluate("document.getElementById('cover-test').remove()")
            page.wait_for_timeout(200)
            page.locator(".sleeve").screenshot(path=str(out / "probe-sleeve.png"))
            boxes = page.evaluate("""() => { const s = document.querySelector('.sleeve').getBoundingClientRect();
                return [...document.querySelectorAll('.sleeve .caps, .sleeve .display')].map(n => {
                  const r = n.getBoundingClientRect(); return [n.className, r.left - s.left, r.top - s.top, r.width, r.height]; }); }""")
            print("BOXES", boxes)
            browser.close()

            browser = (p.chromium.launch(executable_path=chrome) if chrome else p.chromium.launch())
            page = browser.new_page(viewport={"width": 1320, "height": 820}, device_scale_factor=2)
            page.goto(url)
            page.wait_for_selector(".sleeve, #intro-start")
            if page.locator("#intro-start").count():
                page.locator("#intro-start").click()
            page.wait_for_selector(".sleeve")
            page.wait_for_timeout(800)
            page.locator(".sleeve-art").screenshot(path=str(out / "35-sleeve-close.png"))
            browser.close()
    finally:
        server.terminate()
    if errors:
        print("Page errors:", errors)
        sys.exit(1)


if __name__ == "__main__":
    main(sys.argv[1])
