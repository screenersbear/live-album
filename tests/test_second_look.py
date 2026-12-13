"""Second Look's check set for Live Album (secondlook.json): every check is on a rule, and the watches catch what
they should."""
import json
import re
from pathlib import Path

CONFIG = json.loads((Path(__file__).parent.parent / "secondlook.json").read_text())
WATCH = {w["name"]: re.compile(w["pattern"]) for w in CONFIG["build"]["watch"]}


def test_every_check_is_on_a_rule_and_every_rule_names_real_checks():
    names = {c["name"] for c in CONFIG["build"]["commands"]} | set(WATCH) | {"Secret check"}
    used = [name for rule in CONFIG["rules"] for name in rule.get("checks", [])]
    assert names == set(used)
    assert all(rule.get("by") == "eyes" or rule.get("checks") for rule in CONFIG["rules"])


def test_mac_only_checks_have_rules_of_their_own():
    for command in CONFIG["build"]["commands"]:
        if command.get("on"):
            rules = [r for r in CONFIG["rules"] if command["name"] in r.get("checks", [])]
            assert rules and all(r["checks"] == [command["name"]] for r in rules)


def test_its_time_covers_every_command():
    assert CONFIG["timeout"] >= sum(c["timeout"] for c in CONFIG["build"]["commands"])


def test_the_watches():
    assert WATCH["No model company"].search('url = "https://api.openai.com/v1/chat"')
    assert not WATCH["No model company"].search('yt_dlp.YoutubeDL(options).download([link])')
    assert WATCH["No skipped tests"].search("@pytest.mark.skip(reason='later')")
    assert WATCH["No skipped tests"].search("@pytest.mark.xfail")
    assert WATCH["No skipped tests"].search("@pytest.mark.skipif(True, reason='later')")
    assert not WATCH["No skipped tests"].search("@pytest.mark.skipif(sys.platform == 'win32', reason='Windows only')")
    assert not WATCH["No skipped tests"].search("                pytest.skip(f'No browser here: {error}')")
    assert not WATCH["No skipped tests"].search("def test_a_plain_video_link_skips_the_question(site):")
    assert WATCH["No model company"].search("import openai")
    assert WATCH["No model company"].search("from anthropic import Anthropic")
    assert not WATCH["No model company"].search("import yt_dlp")
