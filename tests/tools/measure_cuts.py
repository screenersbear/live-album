"""How well the cuts land, against the hand-marked answer each test show is built with.

    python3 tests/tools/measure_cuts.py [OUT.json]

For each show, with and without the setlist typed in before it listens:
- songs: songs found / songs in the show; extra = tracks called songs that aren't one
- blends: cuts inside a song (notes cut off); merges: two songs left in one track
- spill: seconds of applause landing at the start of the next song instead of the end of the one before
- off by: average seconds between each cut and the ideal one (the end of the applause and thank-yous, or the
  start of a spoken intro, which belongs to the song it introduces)
- intros: spoken intros that start the song they introduce; thanks: thank-yous left on the song before
- titles: songs given their right title (after the setlist is put on, as the app does)
- titles heard: songs introduced by name on stage that get that name from the words alone, with no setlist
"""
import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "engine"))
sys.path.insert(0, str(ROOT / "tests"))

from conftest import show  # noqa: E402
from livealbum import analyze, fetch, reflow, setlist_import  # noqa: E402

SHOWS = [("club", 7, "pcm"), ("festival", 3, "libopus"), ("hard", 1, "pcm"), ("hard", 2, "libopus")]


def _intro(text):
    words = text.lower()
    return "called" in words or "last one is" in words or "next one" in words


def _within(t, track):
    return track["start"] <= t < track["end"]


def score(data, truth):
    songs, parts = truth["songs"], truth.get("parts", [])
    tracks = data["tracks"]
    cuts = [t["start"] for t in tracks[1:]]
    found = [t for t in tracks if t["type"] == "song"]
    holder = lambda t: next((tr for tr in tracks if _within(t, tr)), tracks[-1])  # noqa: E731
    out = {"songs": f"{len(found)}/{len(songs)}"}
    out["extra"] = sum(1 for t in found if not any(s["start"] <= (t["start"] + t["end"]) / 2 <= s["end"]
                                                     or (t["start"] < s["sound_start"] and t["end"] > s["sound_end"])
                                                     for s in songs))
    out["blends"] = sum(1 for s in songs for c in cuts if s["sound_start"] + 0.05 < c < s["sound_end"] - 0.05)
    out["merges"] = sum(1 for a, b in zip(songs, songs[1:])
                        if not any(a["sound_end"] - 0.05 <= c <= b["sound_start"] + 0.05 for c in cuts))
    spill, errors, intros, thanks = 0.0, [], [0, 0], [0, 0]
    for a, b in zip(songs, songs[1:]):
        gap = [p for p in parts if p["start"] >= a["end"] - 0.01 and p["end"] <= b["start"] + 0.01]
        cut = holder(b["sound_start"] + 0.01)["start"]        # where the track holding the next song begins
        said = [p for p in gap if p["kind"] == "say"]
        first_intro = next((p for p in said if _intro(p["text"])), None)
        before = [p for p in gap if first_intro is None or p["end"] <= first_intro["start"] + 0.01]
        ideal = first_intro["start"] if first_intro else max([a["sound_end"]] + [p["end"] for p in before
                                                                                  if p["kind"] != "crowd"])
        ideal = min(ideal, b["sound_start"])
        errors.append(abs(cut - ideal))
        for p in before:
            if p["kind"] == "clap" and p["end"] > cut:
                spill += p["end"] - max(cut, p["start"])
        for p in said:
            mid = (p["start"] + p["end"]) / 2
            if _intro(p["text"]):
                intros[1] += 1
                intros[0] += _within(mid, holder(b["sound_start"] + 1))
            else:
                thanks[1] += 1
                thanks[0] += _within(mid, holder(a["sound_end"] - 1))
    out["spill"] = round(spill, 1)
    out["off by"] = round(sum(errors) / len(errors), 2) if errors else None
    out["intros"] = f"{intros[0]}/{intros[1]}" if intros[1] else "-"
    out["thanks"] = f"{thanks[0]}/{thanks[1]}" if thanks[1] else "-"
    right = 0
    for s in songs:
        t = holder((s["sound_start"] + s["sound_end"]) / 2)
        right += t["type"] == "song" and (t.get("title") or "").casefold() == s["title"].casefold()
    out["titles"] = f"{right}/{len(songs)}"
    return out


def _same(a, b):
    import difflib
    return bool(a) and difflib.SequenceMatcher(None, a.casefold(), b.casefold()).ratio() >= 0.85


def _holding(data, song):
    mid = (song["sound_start"] + song["sound_end"]) / 2
    return next((t for t in data["tracks"] if _within(mid, t)), data["tracks"][-1])


def run(layout, seed, codec, typed):
    source, _ = show(layout, seed, codec)
    truth = json.loads((source.parent / "truth.json").read_text())
    titles = [s["title"] for s in truth["songs"]]
    meta = fetch.file_meta(source)
    if typed:
        meta["setlist_songs"] = titles
    began = time.time()
    data = analyze.analyze(str(source), meta, source.parent / f"work-{'typed' if typed else 'plain'}")
    seconds = time.time() - began
    heard = {id(t): t.get("title") if t.get("title_from") == "heard" else "" for t in data["tracks"]}
    setlist_import.apply(data, {}, {"songs": titles})     # titles in order, as the app does with either box
    data["setlist_titles"] = titles
    reflow.place_titles(data)
    row = score(data, truth)
    said = [b for a, b in zip([{"end": 0.0}] + truth["songs"], truth["songs"])
            if any(p["kind"] == "say" and p["start"] >= a["end"] - 0.01 and p["end"] <= b["start"] + 0.01
                   and b["title"].casefold() in p["text"].casefold() for p in truth.get("parts", []))]
    named = sum(1 for s in said if _same(heard.get(id(_holding(data, s)), ""), s["title"]))
    row["titles heard"] = f"{named}/{len(said)}" if said and not typed else "-"
    if layout == "hard" and os.environ.get("SHOW_TRACKS"):
        print("TRUTH", [(round(s["sound_start"], 1), round(s["sound_end"], 1), s["title"]) for s in truth["songs"]])
        print("PARTS", [(p["kind"], round(p["start"], 1), round(p["end"], 1)) for p in truth["parts"]])
        for t in data["tracks"]:
            print("TRACK", t["type"], round(t["start"], 2), round(t["end"], 2), t.get("music_start"), t.get("music_end"),
                  t.get("tail_talk"), t.get("talk_at"), t.get("check"))
        print("FIT", data.get("fit_note"))
    row["show"], row["setlist first"], row["seconds"] = f"{layout} {seed} {codec}", "yes" if typed else "no", round(seconds)
    row["listener"] = data.get("listener")
    return row


def main(out=None):
    rows = [run(*s, typed) for s in SHOWS for typed in (False, True)]
    keys = ["show", "setlist first", "songs", "extra", "blends", "merges", "spill", "off by", "intros", "thanks",
            "titles", "titles heard", "seconds", "listener"]
    print("| " + " | ".join(keys) + " |")
    print("|" + "---|" * len(keys))
    for r in rows:
        print("| " + " | ".join(str(r.get(k, "")) for k in keys) + " |")
    if out:
        Path(out).write_text(json.dumps(rows, indent=1))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else None)
