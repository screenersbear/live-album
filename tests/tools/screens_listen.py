"""Pictures of the listening box: a cut heard with the running line across it, the cut moved inside the box, and
the plainer labels on the list (the talk's listen and moves in its own row), the talk choices before it listens,
and every Speech track left off once "Cut out the talking" is ticked, one made Speech afterwards too.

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
            # The choices before it listens, the box ticked for the picture, then unticked for this show.
            page.wait_for_selector("#start-cut-talk")
            page.locator("#start-cut-talk").check()
            page.wait_for_function("LA.settings.cut_talk === true")
            page.locator("#start-talk-min").fill("90")
            page.locator("#start-talk-min").dispatch_event("change")
            page.wait_for_function("LA.settings.talk_min === 90")
            page.wait_for_timeout(300)
            page.screenshot(path=str(out / "45-before-it-listens.png"), clip={"x": 0, "y": 0, "width": 1320, "height": 900})
            page.locator("#start-cut-talk").uncheck()
            page.wait_for_function("LA.settings.cut_talk === false")
            page.locator("#start-talk-min").fill("60")
            page.locator("#start-talk-min").dispatch_event("change")
            page.wait_for_function("LA.settings.cut_talk === false && LA.settings.talk_min === 60")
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

            # Listen here plays on past a 20 s piece, the line running across the strip; Space stops it.
            page.evaluate("LA.playhead = 30; render(LA.job)")
            page.locator("#listen-here").click()
            page.wait_for_function("ShowPlay.now() > 54", timeout=60000)
            strip = page.locator(".wave").bounding_box()
            page.screenshot(path=str(out / "48-listen-here-plays-on.png"),
                            clip={"x": 0, "y": strip["y"] - 20, "width": 1320, "height": strip["height"] + 110})
            page.locator(".wave").click(position={"x": 5, "y": 5}, trial=True)
            page.keyboard.press("Escape")
            page.evaluate("document.activeElement.blur()")
            page.keyboard.press("Space")
            page.wait_for_function("!ShowPlay.playing() && LA.playhead > 54")
            print("LISTEN HERE STOPPED AT", page.evaluate("LA.playhead"))

            # A track's play button plays the whole track, past a 20 s piece, and says Stop; pressed again it stops.
            k = page.evaluate("LA.job.tracks.reduce((b, t, i, a) => t.type === 'song' && (b < 0 || t.end - t.start > a[b].end - a[b].start) ? i : b, -1)")
            row = page.locator(".tracks .track").nth(k)
            row.locator("[data-play^='track:']").first.click()
            page.wait_for_function(f"ShowPlay.key === 'track:' + LA.job.tracks[{k}].id && "
                                   f"ShowPlay.now() > Math.min(LA.job.tracks[{k}].start + 26, LA.job.tracks[{k}].end - 3)", timeout=60000)
            row.scroll_into_view_if_needed()
            page.wait_for_timeout(200)
            y = page.evaluate("window.scrollY")
            a = row.bounding_box()
            page.screenshot(path=str(out / "50-whole-track-plays.png"), full_page=True,
                            clip={"x": 0, "y": a["y"] + y - 20, "width": 1320, "height": a["height"] + 40})
            print("TRACK PLAYING AT", page.evaluate("ShowPlay.now()"), "OF", page.evaluate(f"LA.job.tracks[{k}].end"), "ICON",
                  row.locator("[data-play^='track:'] use").first.get_attribute("href"),
                  "BUTTON", row.locator("[data-play^='track:'] .play-words").all_text_contents())
            row.locator("[data-play^='track:']").first.click()
            page.wait_for_function("!ShowPlay.playing()")

            # See in timeline under a track's title: up to the strip, zoomed in on it, shaded mango.
            row.locator(".see-link").click()
            page.wait_for_function(f"LA.waveView && LA.highlight && LA.highlight[0] === LA.job.tracks[{k}].start")
            page.wait_for_timeout(900)
            strip = page.locator(".wave").bounding_box()
            y = page.evaluate("window.scrollY")
            page.screenshot(path=str(out / "51-see-in-timeline.png"), full_page=True,
                            clip={"x": 0, "y": strip["y"] + y - 20, "width": 1320, "height": strip["height"] + 110})
            print("SEE IN TIMELINE", page.evaluate("[LA.waveView.start, LA.waveView.end, LA.highlight]"))
            page.evaluate("LA.highlight = null; setWaveView(LA.job, 0, LA.job.duration)")

            # Fades: the album's picks above the strip, and one track's own fade out, drawn as a ramp.
            page.evaluate("window.scrollTo(0, 0)")
            print("FADES AT START", page.evaluate("[LA.job.fades, LA.job.fade_at]"))
            row = page.locator(".tracks .track").nth(k)
            row.locator(".fade-pick select").nth(1).select_option("5")
            page.wait_for_function(f"LA.job.fade_at[LA.job.tracks[{k}].id][1] === 5 && LA.job.undo.includes('fades')")
            page.evaluate(f"setWaveView(LA.job, LA.job.tracks[{k}].end - 14, 20)")
            page.evaluate("window.scrollTo(0, 0)")
            page.wait_for_timeout(500)
            top = page.locator(".fades-part").bounding_box()
            strip = page.locator(".wave").bounding_box()
            y = page.evaluate("window.scrollY")
            page.screenshot(path=str(out / "52-fades.png"), full_page=True,
                            clip={"x": 0, "y": top["y"] + y - 16, "width": 1320, "height": strip["y"] + strip["height"] - top["y"] + 40})
            row.scroll_into_view_if_needed()
            page.wait_for_timeout(200)
            y = page.evaluate("window.scrollY")
            a = row.bounding_box()
            page.screenshot(path=str(out / "53-a-track-fades-out.png"), full_page=True,
                            clip={"x": 0, "y": a["y"] + y - 20, "width": 1320, "height": a["height"] + 40})
            page.evaluate("document.activeElement.blur()")
            page.keyboard.press("Meta+z" if sys.platform == "darwin" else "Control+z")
            page.wait_for_function(f"!(LA.job.tracks[{k}].fade_out)")
            page.evaluate("setWaveView(LA.job, 0, LA.job.duration); window.scrollTo(0, 0)")

            # Drag cut 2's arrowhead along the strip: the time shows while dragging, the list and Undo follow.
            page.evaluate("window.scrollTo(0, 0)")
            box2 = page.locator(".wave").bounding_box()
            was2 = page.evaluate("LA.job.tracks[2].start")
            x = box2["x"] + was2 / page.evaluate("LA.job.duration") * box2["width"]
            page.mouse.move(x, box2["y"] + 3)
            page.mouse.down()
            for step in range(1, 9):
                page.mouse.move(x - step * 4, box2["y"] + 3)
            page.wait_for_timeout(200)
            page.screenshot(path=str(out / "49-dragging-a-cut.png"),
                            clip={"x": 0, "y": box2["y"] - 20, "width": 1320, "height": box2["height"] + 40})
            page.mouse.up()
            page.wait_for_function(f"LA.job.tracks[2].start < {was2} - 3 && LA.job.undo && LA.job.undo.includes('cut')")
            print("CUT 2 DRAGGED", was2, "->", page.evaluate("LA.job.tracks[2].start"), page.evaluate("LA.job.undo"))
            page.keyboard.press("Meta+z" if sys.platform == "darwin" else "Control+z")
            page.wait_for_function(f"Math.abs(LA.job.tracks[2].start - {was2}) < 0.01")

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

            # Cut out the talking, then a song made Speech afterwards: it is left off too, and says why.
            page.locator("#cut-talk").check()
            page.wait_for_function("LA.job.cut_talk === true")
            k = page.evaluate("LA.job.tracks.map((t, i) => [t, i]).filter(([t]) => t.type === 'song')[1][1]")
            page.locator(".tracks .track").nth(k).locator("select").first.select_option("banter")
            page.wait_for_function(f"LA.job.tracks[{k}].type === 'banter' && LA.job.tracks[{k}].keep === false")
            page.wait_for_timeout(300)
            off = page.evaluate("LA.job.tracks.filter(t => t.type === 'banter').map(t => [t.number, t.keep, t.talk_off, t.talk_split])")
            print("SPEECH AFTER TICKING", off)
            assert all(keep is False for _, keep, _, _ in off), off
            row = page.locator(".tracks .track").nth(max(0, k - 1))
            row.scroll_into_view_if_needed()
            y = page.evaluate("window.scrollY")
            a, b = row.bounding_box(), page.locator(".tracks .track").nth(k).bounding_box()
            page.screenshot(path=str(out / "46-speech-left-off.png"), full_page=True,
                            clip={"x": 0, "y": a["y"] + y - 30, "width": 1320, "height": b["y"] + b["height"] - a["y"] + 60})
            page.evaluate("window.scrollTo(0, 0)")
            page.wait_for_timeout(200)
            t = page.locator(".talk-part").bounding_box()
            page.screenshot(path=str(out / "47-talk-box-says-how-many.png"),
                            clip={"x": 0, "y": t["y"] - 20, "width": 1320, "height": t["height"] + 40})
            browser.close()
    finally:
        server.terminate()
    if errors:
        print("Page errors:", errors)
        sys.exit(1)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
