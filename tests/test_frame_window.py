"""Check 7: the window's own frame (ui/frame.html; docs/DESIGN.md, "The window"), in a headless browser (skipped
where no browser is installed). The real window is checked on a Mac by scripts/window-check.sh.

- The bar has the four buttons in their order, each with its word, then the mango sticker; nothing sits under them.
- The small form is the sleeve: the same four buttons on it, the name big, and one line of what's left.
- The bar and the small form say how the work stands, from the engine's own job.
- Full screen: no edge.
"""
import os
import subprocess
import sys

import pytest

from conftest import ROOT

playwright = pytest.importorskip("playwright.sync_api")

SONGS = [{"type": "song"}, {"type": "banter"}, {"type": "song"}, {"type": "song"}]


@pytest.fixture
def frame(tmp_path):
    env = {**os.environ, "PYTHONPATH": str(ROOT / "engine"), "LIVEALBUM_HOME": str(tmp_path / "home"),
           "BRAIN_CONNECTED_DIR": str(tmp_path / "brain")}
    server = subprocess.Popen([sys.executable, "-m", "livealbum", "serve"], env=env, stdout=subprocess.PIPE, text=True)
    url = server.stdout.readline().split()[1].replace("/?", "/frame.html?")
    try:
        with playwright.sync_playwright() as p:
            chrome = os.environ.get("CHROME")
            try:
                browser = p.chromium.launch(executable_path=chrome) if chrome else p.chromium.launch()
            except Exception as error:
                pytest.skip(f"No browser here: {error}")
            page = browser.new_page(viewport={"width": 1288, "height": 120})
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto(url)
            page.wait_for_function("window.wrap && document.querySelectorAll('.wb').length === 4")
            yield page
            browser.close()
            assert not errors, errors
    finally:
        server.terminate()


def _words(page):
    return page.eval_on_selector_all(".wb", "els => els.map(e => e.getAttribute('aria-label'))")


def _clear(page):
    """Every button is the top thing where it sits (nothing over it), and the buttons don't overlap each other."""
    return page.evaluate("""() => [...document.querySelectorAll('.wb')].every((b, i, all) => {
        const r = b.getBoundingClientRect();
        const top = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
        const next = all[i + 1] && all[i + 1].getBoundingClientRect();
        return top && top.closest('.wb') === b && r.width > 0 && (!next || next.left >= r.right);
    })""")


def test_the_bar_has_the_four_buttons_in_order_then_the_sticker(frame):
    assert _words(frame) == ["Close", "Hide", "Compact", "Full screen"]
    assert _clear(frame)
    last = frame.locator(".wb").nth(3).bounding_box()
    sticker = frame.locator(".sticker").bounding_box()
    assert sticker["x"] >= last["x"] + last["width"], "the sticker comes after the buttons"
    assert frame.inner_text(".sticker").upper() == "LIVE ALBUM"
    bar = frame.locator("#bar").bounding_box()
    assert bar["height"] == 28 and bar["y"] == 4, "the bar sits inside the 4 px edge, 28 high"
    edge = frame.evaluate("getComputedStyle(document.getElementById('wrap')).borderTopWidth")
    assert edge == "4px"


def test_a_word_shows_on_hover(frame):
    frame.hover('[data-do="compact"]')
    assert frame.inner_text("#word").upper() == "COMPACT"
    frame.mouse.move(600, 100)
    assert frame.inner_text("#word") == ""


def test_the_small_form_is_the_sleeve_with_the_same_buttons(frame):
    frame.set_viewport_size({"width": 300, "height": 250})
    frame.evaluate("wrap.form('small')")
    assert frame.locator("#bar").is_hidden() and frame.locator("#sleeve").is_visible()
    assert _words(frame) == ["Close", "Hide", "Expand", "Full screen"], "compact says Expand on the small form"
    assert _clear(frame)
    assert frame.inner_text(".display").replace("\n", " ").upper() == "LIVE ALBUM"
    sleeve, record = frame.locator("#sleeve").bounding_box(), frame.locator("#record").bounding_box()
    assert record["x"] + record["width"] > sleeve["x"] + sleeve["width"], "the record peeks out of the right side"
    frame.evaluate("wrap.form('normal')")
    assert _words(frame)[2] == "Compact" and frame.locator("#bar").is_visible()


def test_the_bar_and_sleeve_say_how_the_work_stands(frame):
    show = "job => LiveAlbumFrame.show(job)"
    frame.evaluate(show, {"stage": "idle"})
    assert frame.inner_text("#bar-words") == "" and frame.locator("#track").is_hidden()
    assert frame.text_content("#open") == "Drop a show or paste a link"
    frame.evaluate(show, {"stage": "cuts", "fraction": 0})
    assert frame.text_content("#open") == "Splitting · 2 to go" and frame.text_content("#bar-words") == "Splitting"
    fill = frame.evaluate("parseFloat(document.getElementById('fill').style.width)")
    assert fill > 0, "the bar never starts empty"
    frame.evaluate(show, {"stage": "read", "fraction": None})
    assert frame.text_content("#open") == "Reading · 7 to go"
    assert frame.evaluate("parseFloat(document.getElementById('fill').style.width)") > 0
    frame.evaluate(show, {"stage": "check", "fraction": 0.5})
    assert frame.text_content("#open") == "Checking · last one"
    frame.evaluate(show, {"stage": "setlist", "tracks": SONGS})
    assert frame.text_content("#bar-words") == "3 songs · 1 talk"
    assert frame.text_content("#open") == "Ready for you · 3 songs" and frame.locator("#track").is_hidden()
    frame.evaluate(show, {"stage": "done", "tracks": SONGS[:1]})
    assert frame.text_content("#open") == "Pressed · 1 song" and frame.text_content("#bar-words") == "1 song"
    frame.evaluate(show, {"stage": "failed"})
    assert frame.text_content("#open") == "Stopped with a problem"


def test_the_frame_reads_the_engines_job(frame):
    # With no show started the engine says idle, and the frame asks it every 1.5 s.
    frame.wait_for_function("document.getElementById('open').textContent === 'Drop a show or paste a link'")
    assert frame.evaluate("LiveAlbumFrame.POLL") == 1500


def test_full_screen_has_no_edge(frame):
    frame.evaluate("wrap.form('full')")
    assert frame.evaluate("getComputedStyle(document.getElementById('wrap')).borderTopWidth") == "0px"
    assert frame.locator("#small").is_hidden()


def test_a_show_dragged_over_the_small_form_is_marked(frame):
    frame.evaluate("wrap.form('small'); wrap.over(true)")
    assert frame.get_attribute("#small", "data-over") == "yes"
    frame.evaluate("wrap.over(false)")
    assert frame.get_attribute("#small", "data-over") == ""
