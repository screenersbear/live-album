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
    yield from _open(tmp_path, through_intro=True)


@pytest.fixture
def first_window(tmp_path):
    yield from _open(tmp_path, through_intro=False)


def _open(tmp_path, through_intro):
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
            if through_intro:
                page.locator("#intro-start").click()
                page.wait_for_selector("#link")
            else:
                page.wait_for_selector("#intro-start")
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
    # The setlist is pasted on the naming screen itself (since 4a3a086), before the sleeve.
    page.locator("#import-setlist").click()
    page.wait_for_selector("#setlist-text")
    songs = [f"Song number {k + 1}" for k in range(len(truth))]
    page.fill("#setlist-text", "Setlist\n" + "\n".join(f"{k + 1}. {s} 3:2{k % 10}" for k, s in enumerate(songs)) + "\nEncore:")
    page.locator("#apply-setlist").click()
    page.wait_for_selector("#setlist-said")
    said = page.inner_text("#setlist-said")
    assert "placed from the setlist" in said or "Setlist has" in said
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


def test_the_strip_zooms_and_the_cover_can_be_framed(window, tmp_path):
    page, _ = window
    source, _ = show("club", 7, "pcm")
    page.evaluate("s => startWith(s)", str(source))
    page.wait_for_selector(".tracks", timeout=600000)
    showing = lambda: page.inner_text("#wave-showing")  # noqa: E731
    assert showing() == "Showing the whole show"
    assert page.locator("#zoom-out").is_disabled() and page.locator("#zoom-whole").is_disabled()
    assert not page.locator("#wave-scroll").is_visible()
    page.locator("#zoom-in").click()
    assert showing().startswith("Showing ") and showing() != "Showing the whole show"
    assert page.locator("#wave-scroll").is_visible() and not page.locator("#zoom-out").is_disabled()
    # The zoom row lines up: every control on one line, none over the strip.
    wave = page.locator(".wave").bounding_box()
    mids = [page.locator(s).bounding_box() for s in ("#zoom-out", "#zoom-in", "#zoom-whole", "#wave-scroll")]
    assert all(abs((m["y"] + m["height"] / 2) - (mids[0]["y"] + mids[0]["height"] / 2)) < 3 for m in mids)
    assert all(m["y"] >= wave["y"] + wave["height"] for m in mids)

    # See in timeline on a cut: 4 seconds either side, plus 2 seconds of room each way (seeInTimeline's pad, since
    # 7d36942), drawn from the finer shape.
    page.locator(".cut").first.get_by_role("button", name="See in timeline").click()
    cut = page.evaluate("LA.job.tracks[1].start")
    view = page.evaluate("[LA.waveView.start, LA.waveView.end]")
    assert abs(view[1] - view[0] - 12) < 1e-6 and abs(view[0] - (cut - 6)) < 1e-6
    page.wait_for_function("LA.fine && LA.fine.peaks.length > 500 && LA.fine.from <= LA.waveView.start", timeout=10000)
    # A click picks a spot inside the zoomed stretch, to the hundredth.
    page.locator(".wave").click(position={"x": wave["width"] * 0.25, "y": 40})
    spot = page.evaluate("LA.playhead")
    assert abs(spot - (view[0] + 3)) < 0.05
    # Dragging moves along without moving the spot.
    page.mouse.move(wave["x"] + wave["width"] * 0.6, wave["y"] + 40)
    page.mouse.down()
    page.mouse.move(wave["x"] + wave["width"] * 0.35, wave["y"] + 40, steps=6)
    page.mouse.up()
    moved = page.evaluate("[LA.waveView.start, LA.waveView.end]")
    assert moved[0] > view[0] + 1 and abs(page.evaluate("LA.playhead") - spot) < 1e-9
    page.locator("#zoom-whole").click()
    assert showing() == "Showing the whole show"

    # The cover: his own picture, framed by hand, zoomed out past its edges.
    pic = tmp_path / "wide.jpg"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=orange:s=1600x900:d=1",
                    "-frames:v", "1", str(pic)], check=True)
    page.evaluate("p => api('/api/cover', {path: p}).then(o => { LA.draft.cover = o.picked; render(o); })", str(pic))
    page.get_by_role("button", name="Next: the sleeve").first.click()
    labels = page.eval_on_selector_all(".sleeve-form label", "xs => xs.map(x => x.firstChild.textContent)")
    assert labels == ["Album", "Album artist", "Artist", "Date", "Genre", "Venue"]
    assert page.get_attribute(".sleeve-form label:nth-child(2) input", "placeholder") == "Same as the artist"
    page.locator("#adjust-crop").click()
    page.wait_for_selector(".crop-frame img")
    page.wait_for_function("document.querySelector('.crop-frame img').style.width !== ''")
    page.get_by_role("button", name="Zoom in").click()
    assert page.evaluate("LA.crop.zoom") == pytest.approx(1.25)
    frame = page.locator(".crop-frame").bounding_box()
    page.mouse.move(frame["x"] + frame["width"] / 2, frame["y"] + frame["height"] / 2)
    page.mouse.down()
    page.mouse.move(frame["x"] + frame["width"] * 0.7, frame["y"] + frame["height"] / 2, steps=5)
    page.mouse.up()
    assert page.evaluate("LA.crop.x") == pytest.approx(0.2, abs=0.02)
    page.get_by_role("button", name="Whole picture").click()
    assert page.evaluate("LA.crop.zoom") == pytest.approx(900 / 1600, abs=1e-3)
    page.get_by_role("button", name="Zoom out").click()
    page.get_by_role("button", name="Use this crop").click()
    page.wait_for_function("LA.job.covers.some(c => c.from === 'Your crop')")
    made = page.evaluate("LA.job.covers.find(c => c.from === 'Your crop')")
    assert made["crop"]["zoom"] == pytest.approx(0.45, abs=1e-3)
    assert page.evaluate("LA.draft.cover") == made["id"]
    assert page.inner_text(".cover-from") == "Your crop"


def test_the_first_run_explains_then_asks_where_albums_go(first_window):
    page, home = first_window
    steps = page.eval_on_selector_all(".intro-steps h3", "xs => xs.map(x => x.textContent)")
    assert steps == ["Drop a show in", "It listens", "You check the setlist", "The sleeve", "Press it"]
    assert "where should pressed albums go" in page.inner_text(".intro-last").lower()
    assert page.inner_text("#intro-where").endswith("Live Album")
    row = [page.locator(s).bounding_box() for s in ("#intro-where", "#intro-pick", "#intro-start")]
    assert all(abs((b["y"] + b["height"] / 2) - (row[1]["y"] + row[1]["height"] / 2)) < 3 for b in row)
    page.locator("#intro-start").click()
    page.wait_for_selector("#link")
    assert settings_saved(home)["seen_intro"] is True
    page.reload()
    page.wait_for_selector("#link")
    assert page.locator("#intro-start").count() == 0, "shown once, not every launch"


def settings_saved(home):
    import json
    return json.loads((home / "settings.json").read_text())


def test_a_livealbum_link_opens_for_the_brain_and_leaves_it_open(window):
    """livealbum://brain (App Hub's GO TO APP, mac/window/Link.swift): the page opens For the brain, and a second
    link leaves it open; a place it doesn't know does nothing."""
    page, _ = window
    page.evaluate("() => liveAlbumOpenAt('brain')")
    page.wait_for_function("document.getElementById('panel-title').textContent === 'For the brain'")
    page.evaluate("() => liveAlbumOpenAt('brain')")
    page.wait_for_timeout(300)
    assert page.locator("#panel").is_visible() and page.text_content("#panel-title") == "For the brain"
    page.evaluate("() => liveAlbumOpenAt('settings')")
    page.wait_for_function("document.getElementById('panel-title').textContent === 'Settings'")
    page.evaluate("() => liveAlbumOpenAt('elsewhere')")
    assert page.text_content("#panel-title") == "Settings"


def test_a_link_that_started_the_app_opens_its_panel_as_the_page_loads(window):
    page, _ = window
    page.goto(page.url.split("#")[0] + "#brain")
    page.reload()
    page.wait_for_function("document.getElementById('panel-title').textContent === 'For the brain'")
    assert page.locator("#panel").is_visible()
