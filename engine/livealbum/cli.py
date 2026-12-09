"""Live Album from the Terminal, handy for testing.

    python3 -m livealbum serve
    python3 -m livealbum run "https://…"  or  run concert.mp4   (straight through with the suggested settings)
"""
import argparse
import sys
import time

from . import brain, jobs, settings, thermal


def _bar(job):
    fraction = job.fraction if job.fraction is not None else 0
    filled = int(fraction * 30)
    sys.stdout.write(f"\r[{'#' * filled}{'.' * (30 - filled)}] {jobs.STAGE_WORDS.get(job.stage, '')[:46]:<46}")
    sys.stdout.flush()


def _wait(job, until):
    while job.stage not in until:
        _bar(job)
        time.sleep(0.5)
    print()


def run(source, artist="", album="", output=None, formats=None):
    """Link or file in, finished album out. Returns the job."""
    if output:
        settings.save({"output": output})
    job = jobs.Job(source, settings.support(), brain.Brain(settings.support())).start()
    _wait(job, ("setlist", "failed", "stopped"))
    if job.stage != "setlist":
        raise SystemExit(f"Stopped: {job.message}")
    details = {k: v for k, v in (("artist", artist), ("album_artist", artist), ("album", album)) if v}
    job.make(details, formats or {}, job.cover_pick)
    _wait(job, ("done", "failed", "stopped"))
    if job.stage != "done":
        raise SystemExit(f"Stopped: {job.message}")
    return job


def main(argv=None):
    parser = argparse.ArgumentParser(prog="livealbum")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("serve")
    window = sub.add_parser("window")          # the Windows app's window (winapp.py)
    window.add_argument("place", nargs="?")
    go = sub.add_parser("run")
    go.add_argument("source")
    go.add_argument("--artist", default="")
    go.add_argument("--album", default="")
    go.add_argument("--output")
    sub.add_parser("heat")
    args = parser.parse_args(argv)
    if args.command == "serve":
        from . import server
        server.serve()
    elif args.command == "window":
        from . import winapp
        winapp.main(args.place)
    elif args.command == "heat":
        print(f"CPU speed limit: {thermal.speed_limit()}")
    else:
        job = run(args.source, args.artist, args.album, args.output)
        for t in job.data["tracks"]:
            print(f"{t['number']:2d}  {t['type']:7s} {t['start']:8.2f}  {t['title']}  {t['check']}")
        print(job.result["folder"])
        for c in job.result["checks"]:
            print(("PASS " if c["ok"] else "LOOK ") + f"{c['format']:8s} {c['file']}: {c['says']}")


if __name__ == "__main__":
    main()
