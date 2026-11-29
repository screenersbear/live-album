"""Check 6: the window itself, in a headless browser (skipped where no browser is installed).

- The drop screen offers "Another part" right beside "Pull it", before anything is pulled.
- Stopping shows a small note, "Stopped. Nothing was kept.", and OK goes back to the start.
"""
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

from conftest import ROOT, show
from livealbum import jobs, settings

playwright = pytest.importorskip("playwright.sync_api")


@pytest.fixture
def window(tmp_path):
    env = {**os.environ, "PYTHONPATH": str(ROOT / "engine"), "LIVEALBUM_HOME": str(tmp_path / "home"),
           "BRAIN_CONNECTED_DIR": str(tmp_path / "brain")}
    server = subprocess.Popen([sys.executable, "-m", "livealbum", "serve"], env=env, stdout=subprocess.PIPE, text=True)
    url = server.stdout.readline().split()[1]
    try:
        with playwright.sync_playwright() as p:
            chrome = os.environ.get("CHROME")
            try:
                browser = p.chromium.launch(executable_path=chrome) if chrome else p.chromium.launch()
            except Exception as error:
                pytest.skip(f"No browser here: {error}")
            page = browser.new_page(viewport={"width": 1320, "height": 900})
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto(url)
            page.wait_for_selector("#link")
            yield page, tmp_path / "home"
            browser.close()
            assert not errors, errors
    finally:
        server.terminate()


def test_another_part_sits_beside_pull_it_before_pulling(window):
    page, _ = window
    add, pull, link = page.locator("#add-part"), page.locator("#pull"), page.locator("#link")
    a, b, box = add.bounding_box(), pull.bounding_box(), link.bounding_box()
    assert box["x"] + box["width"] <= a["x"] and a["x"] + a["width"] <= b["x"], "order: link, Another part, Pull it"
    assert abs((a["y"] + a["height"] / 2) - (b["y"] + b["height"] / 2)) < 2, "the two buttons line up"
    assert "A show split across videos? Add each part." in page.inner_text(".hint")
    link.fill("https://example.com/watch?v=one")
    add.click()
    page.wait_for_selector(".part-rows li")
    page.fill("#link", "https://example.com/watch?v=two")
    assert page.inner_text("#pull") == "Pull 2 parts"
    page.locator("#add-part").click()
    page.wait_for_function("document.querySelectorAll('.part-rows li').length === 2")
    assert page.inner_text("#pull") == "Pull 2 parts"
    # The same video again, in another link form: it isn't added twice, and he's told which part it is.
    page.fill("#link", "https://youtu.be/one")
    page.evaluate("() => { LA.parts[0] = 'https://www.youtube.com/watch?v=fLmK4rwUFQw&list=RDfLmK4rwUFQw'; render(LA.job); }")
    page.fill("#link", "https://youtu.be/fLmK4rwUFQw?si=x")
    page.locator("#add-part").click()
    page.wait_for_function("document.getElementById('stamp').textContent.includes(\"That's already part 1.\")")
    assert page.locator(".part-rows li").count() == 2
    page.locator("#pull").click()
    page.wait_for_function("document.getElementById('stamp').textContent.includes(\"That's already part 1.\")")
    assert page.locator("#link").is_visible(), "a repeated part is not pulled"
    page.fill("#link", "")
    page.locator(".part-rows li").nth(1).get_by_role("button", name="Remove part 2").click()
    page.wait_for_function("document.querySelectorAll('.part-rows li').length === 1")
    assert page.inner_text("#pull") == "Pull it"


def test_stopping_says_so_and_ok_goes_back_to_the_start(window):
    page, home = window
    source, _ = show("club", 7, "libopus")
    page.evaluate("s => startWith(s)", str(source))
    page.wait_for_selector(".steps .now", timeout=60000)
    page.get_by_role("button", name="Stop").click()
    page.wait_for_selector(".stop-note", timeout=60000)
    assert "stopped" in page.inner_text(".stop-note").lower() and "Nothing was kept." in page.inner_text(".stop-note")
    work = home / "work"
    end = time.time() + 10
    while work.exists() and any(work.iterdir()) and time.time() < end:
        time.sleep(0.2)
    assert not work.exists() or not any(work.iterdir()), "a stopped run left files behind"
    page.locator("#stopped-ok").click()
    page.wait_for_selector(".stop-note", state="detached")
    page.wait_for_selector("#link")
    assert page.locator("#add-part").is_visible()


def test_a_pasted_setlist_names_the_songs_and_fills_the_sleeve(window):
    page, _ = window
    source, truth = show("club", 7, "pcm")
    page.evaluate("s => startWith(s)", str(source))
    page.wait_for_selector(".tracks", timeout=600000)
    page.get_by_role("button", name="Next: the sleeve").first.click()
    page.locator("#import-setlist").click()
    page.wait_for_selector("#setlist-text")
    songs = [f"Song number {k + 1}" for k in range(len(truth))]
    page.fill("#setlist-text", "Setlist\n" + "\n".join(f"{k + 1}. {s} 3:2{k % 10}" for k, s in enumerate(songs)) + "\nEncore:")
    page.locator("#apply-setlist").click()
    page.wait_for_selector("#setlist-said")
    said = page.inner_text("#setlist-said")
    assert "placed from the setlist" in said or "Setlist has" in said
    page.get_by_role("button", name="Back to the setlist").first.click()
    page.wait_for_selector(".tracks")
    titles = page.eval_on_selector_all(".tracks input", "xs => xs.map(x => x.value)")
    assert "Song number 1" in titles


def test_a_failure_is_plain_with_the_detail_one_tap_away(window, tmp_path):
    page, _ = window
    picture = tmp_path / "no sound.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "color=c=black:s=160x90:d=3",
                    "-c:v", "libx264", str(picture)], check=True)
    page.evaluate("s => startWith(s)", str(picture))
    page.wait_for_selector(".problem", timeout=60000)
    assert page.inner_text(".problem") == "There is no sound in this file."
    assert not page.locator(".details").is_visible()
    page.locator("#show-details").click()
    page.wait_for_selector(".details pre")
    assert "NoSound" in page.inner_text(".details pre")
    assert page.inner_text("#show-details") == "Hide details"
