"""Running tallies that turn his actions into short lessons for the brain.

Each lesson keeps one id, so a newer note replaces the older one and the brain holds one line per pattern.
"""
from collections import Counter

COVER_WORDS = {"thumb": "the page's picture", "shot": "a shot from the video", "own": "your own picture"}


def _count(tally, key, item):
    box = tally.setdefault(key, {})
    box[item] = box.get(item, 0) + 1
    return Counter(box)


def times(n):
    return "once" if n == 1 else f"{n} times"


def update(tally, line):
    """Change the tally for one action. Yields (kind, note_id, text) for lessons worth writing."""
    kind, action, item = line["kind"], line["action"], line["item"]
    ctx = line.get("context", {})
    if kind == "cuts" and action == "move":
        moves = tally.setdefault("moves", {"n": 0, "later": 0, "sum": 0.0})
        seconds = float(ctx.get("seconds", 0))
        moves["n"] += 1
        moves["later"] += 1 if item == "later" else 0
        moves["sum"] += seconds if item == "later" else -seconds
        side = f"{ctx.get('before', '?')} to {ctx.get('after', '?')}"
        _count(tally, "move_sides", side)
        if moves["n"] >= 2:
            way = "later" if moves["sum"] >= 0 else "earlier"
            avg = abs(moves["sum"]) / moves["n"]
            top = Counter(tally["move_sides"]).most_common(1)[0][0]
            yield ("cuts", "cuts:moves", f"When you fix a cut you move it {way} by {avg:.1f} s on average "
                   f"({moves['later']} of {moves['n']} moves were later). Most fixes are between {top}.")
    elif kind == "types" and action == "change":
        fixes = _count(tally, "type_fixes", item)
        words = ", ".join(f"{k} {times(v)}" for k, v in fixes.most_common(3))
        yield ("types", "types:fixes", f"Tracks you corrected: {words}.")
    elif kind == "types" and action in ("add", "remove"):
        edits = _count(tally, "cut_edits", "added" if action == "add" else "joined")
        yield ("types", "types:cuts", f"You added {edits.get('added', 0)} cuts and joined {edits.get('joined', 0)} "
               f"pairs of tracks the app had split.")
    elif kind == "names" and action == "pick" and ctx.get("field") == "title":
        where = _count(tally, "title_from", ctx.get("from", "typed"))
        n = sum(where.values())
        if n >= 3:
            yield ("names", "names:titles", f"Song titles: {where.get('page', 0)} of {n} kept from the video's page, "
                   f"{where.get('typed', 0)} typed by you.")
    elif kind == "names" and action == "pick" and ctx.get("field") == "genre":
        picks = _count(tally, "genres", item)
        top, c = picks.most_common(1)[0]
        yield ("names", "names:genre", f"Your most picked genre is {top} ({c} of {sum(picks.values())} albums).")
    elif kind == "quality" and action == "change":
        changes = _count(tally, "quality", item)
        top, c = changes.most_common(1)[0]
        yield ("quality", "quality:changes", f"You changed the suggested quality {times(sum(changes.values()))}. "
               f"Most often: {top} ({times(c)}).")
    elif kind == "covers" and action == "pick":
        picks = _count(tally, "covers", item)
        top, c = picks.most_common(1)[0]
        yield ("covers", "covers:pick", f"For covers you pick {COVER_WORDS.get(top, top)} most "
               f"({c} of {sum(picks.values())} albums).")
