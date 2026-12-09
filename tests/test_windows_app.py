"""The Windows app's own parts, checked on any computer: file names Windows accepts, the updater in
windows/start.pyw (with GitHub faked), one-window-only, and the picker hooks the window hands the engine."""
import importlib.machinery
import importlib.util
import io
import json
import sys
import threading
import types
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


def load_start(monkeypatch, app, data):
    monkeypatch.setenv("LIVEALBUM_APP", str(app))
    monkeypatch.setenv("LIVEALBUM_HOME", str(data))
    loader = importlib.machinery.SourceFileLoader("start_pyw", str(ROOT / "windows" / "start.pyw"))
    spec = importlib.util.spec_from_loader("start_pyw", loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


def fake_zip(sha, requirements="numpy\n"):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        top = f"live-album-{sha}/"
        archive.writestr(top + "engine/requirements.txt", requirements)
        archive.writestr(top + "engine/livealbum/__init__.py", "")
        archive.writestr(top + "windows/start.pyw", f"# version {sha}\n")
        archive.writestr(top + "windows/live-album.ico", b"ico")
    return buffer.getvalue()


def test_names_windows_accepts():
    from livealbum import export
    assert export.safe("AC/DC: Live?") == "AC DC Live"
    assert export.safe('a<b>c|d*e"f') == "a b c d e f"
    assert export.safe("con") == "con (live)"
    assert export.safe("LPT1") == "LPT1 (live)"
    assert export.safe("Encore. ") == "Encore"
    assert export.safe("   ") == "Untitled"
    assert len(export.safe("x" * 400)) <= 120


def test_place_from_links(monkeypatch, tmp_path):
    start = load_start(monkeypatch, tmp_path / "app", tmp_path / "data")
    assert start.place_from(["livealbum://settings"]) == "settings"
    assert start.place_from(["livealbum://brain/?from=hub"]) == "brain"
    assert start.place_from(["shows"]) == "shows"
    assert start.place_from(["livealbum://elsewhere"]) is None
    assert start.place_from([]) is None


def test_update_installs_and_keeps_two(monkeypatch, tmp_path):
    app, data = tmp_path / "app", tmp_path / "data"
    start = load_start(monkeypatch, app, data)
    (app / "versions").mkdir(parents=True)
    installs = []
    shas = ["a" * 40, "b" * 40, "c" * 40]
    zips = {sha: fake_zip(sha, "numpy\n" if sha != "c" * 40 else "numpy\nmutagen\n") for sha in shas}
    monkeypatch.setattr(start, "fetch", lambda url, *a, **k: zips[url.rsplit("/", 1)[-1]])
    monkeypatch.setattr(start, "pip_install", lambda version: installs.append(version.name))

    start.install(shas[0])
    assert start.read("current.txt") == shas[0]
    assert (app / "start.pyw").read_text() == f"# version {shas[0]}\n"
    assert (app / "live-album.ico").exists()
    assert installs == [shas[0]]                    # first time: its parts are installed

    start.install(shas[1])
    assert installs == [shas[0]]                    # same parts: nothing to install
    start.install(shas[2])
    assert installs == [shas[0], shas[2]]           # parts changed: installed again
    left = sorted(p.name for p in (app / "versions").iterdir())
    assert left == [shas[1], shas[2]]               # the one in use and the one before
    assert not any(p.name.endswith(".part") for p in (app / "versions").iterdir())


def test_no_internet_opens_the_version_here(monkeypatch, tmp_path):
    app, data = tmp_path / "app", tmp_path / "data"
    start = load_start(monkeypatch, app, data)
    (app / "versions").mkdir(parents=True)
    (app / "current.txt").write_text("d" * 40)
    opened = []

    def offline(*a, **k):
        raise OSError("no internet")
    monkeypatch.setattr(start, "fetch", offline)
    monkeypatch.setattr(start, "bring_up_running", lambda place: False)
    monkeypatch.setattr(start, "open_window", lambda place: opened.append(place))
    assert start.main(["livealbum://settings"]) == 0
    assert opened == ["settings"]
    assert "Couldn't update just now" in (data / "update.log").read_text()


def test_second_launch_brings_up_the_first(monkeypatch, tmp_path):
    from livealbum import server
    httpd, url = server.make()
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    asked = []
    monkeypatch.setitem(server.SHELL, "show", asked.append)
    try:
        data = tmp_path / "data"
        data.mkdir()
        (data / "running.json").write_text(json.dumps({"port": httpd.server_address[1], "token": server.TOKEN}))
        start = load_start(monkeypatch, tmp_path / "app", data)
        assert start.bring_up_running("brain") is True
        assert asked == ["brain"]
        (data / "running.json").write_text(json.dumps({"port": httpd.server_address[1], "token": "wrong"}))
        assert start.bring_up_running(None) is False
    finally:
        httpd.shutdown()
    (data / "running.json").write_text(json.dumps({"port": httpd.server_address[1], "token": server.TOKEN}))
    assert start.bring_up_running(None) is False    # nothing answering: open a new window


def test_settings_say_which_computer(monkeypatch):
    import urllib.request
    from livealbum import server
    monkeypatch.setitem(server.SHELL, "choose", lambda kind: None)
    httpd, url = server.make()
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    try:
        port = httpd.server_address[1]
        request = urllib.request.Request(f"http://127.0.0.1:{port}/api/settings", headers={"X-Token": server.TOKEN})
        got = json.loads(urllib.request.urlopen(request, timeout=10).read())
    finally:
        httpd.shutdown()
    assert got["os"] == {"win32": "windows", "darwin": "mac"}.get(sys.platform, "other")
    assert got["can_pick"] is True


def test_newer_version(monkeypatch, tmp_path):
    from livealbum import updates
    app = tmp_path / "app"
    app.mkdir()
    monkeypatch.setenv("LIVEALBUM_APP", str(app))
    assert updates.newer() is None                  # not installed by start.pyw: never updates itself
    (app / "current.txt").write_text("a" * 40)
    monkeypatch.setattr(updates, "latest", lambda timeout=15: "a" * 40)
    assert updates.newer() is None
    monkeypatch.setattr(updates, "latest", lambda timeout=15: "b" * 40)
    assert updates.newer() == "b" * 40
    (app / "follow.txt").write_text("windows\n")
    assert updates.follows() == "windows"


def test_pickers_use_windows_dialogs(monkeypatch):
    fake = types.SimpleNamespace(FileDialog=types.SimpleNamespace(OPEN=10, FOLDER=20))
    monkeypatch.setitem(sys.modules, "webview", fake)
    from livealbum import winapp
    asked = []

    class Window:
        def create_file_dialog(self, dialog, **options):
            asked.append((dialog, options))
            return {10: ["C:/Shows/part 10.mkv", "C:/Shows/part 2.mkv"], 20: ["C:/Music"]}[dialog]
    window = Window()
    assert winapp.choose(window, "video") == ["C:/Shows/part 2.mkv", "C:/Shows/part 10.mkv"]
    assert asked[-1][1]["allow_multiple"] is True
    assert winapp.choose(window, "folder") == "C:/Music"
    assert winapp.choose(window, "picture") == "C:/Shows/part 10.mkv"
    assert asked[-1][1]["file_types"] == winapp.PICTURE_TYPES


def test_page_names_leave_room_for_the_window():
    """Windows' window runs its own script in the page (pywebview's evaluate_js), which declares var keys, value
    and element at the top level. A page-wide let or const with one of those names breaks it, and with it drops."""
    import re
    taken = {"keys", "value", "element", "pywebview"}
    for script in (ROOT / "ui" / "js").glob("*.js"):
        for name in re.findall(r"^(?:let|const|class)\s+([A-Za-z_$][\w$]*)", script.read_text(), re.M):
            assert name not in taken, f"{script.name} declares {name}, which the Windows window needs"
