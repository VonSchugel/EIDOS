"""Command line entry point for local operation."""
import argparse
import json
import sqlite3
from pathlib import Path

from . import __version__
from .archive import Archive
from .config import default_config
from .experiments import TITLES, run
from .measure import benchmark, pilot, replicate


def parser():
    p = argparse.ArgumentParser(prog="python -m eidos", description="Local abstract-world research laboratory")
    p.add_argument("--version", action="version", version=__version__)
    p.add_argument("--db", default="eidos.sqlite3", help="local SQLite archive or :memory:")
    sub = p.add_subparsers(dest="cmd", required=True)
    serve = sub.add_parser("serve", help="start the loopback observatory")
    serve.add_argument("--port", type=int, default=8765)
    serve.add_argument("--open", action="store_true")
    sim = sub.add_parser("simulate", help="run a declared world collection")
    group = sim.add_mutually_exclusive_group()
    group.add_argument("--config", type=Path)
    group.add_argument("--seed", type=int, default=17)
    sim.add_argument("--edits", type=Path, help="JSON array of world transformations")
    exp = sub.add_parser("study", help="run a single protocol with detailed results")
    exp.add_argument("code", choices=TITLES)
    exp.add_argument("--seed", type=int, default=17)
    panel = sub.add_parser("pilot", help="replicate a protocol, the stage2 panel or all protocols")
    panel.add_argument("code", choices=["all", "stage2"] + list(TITLES))
    panel.add_argument("--seed", type=int, default=1000)
    panel.add_argument("--repeats", type=int, default=16)
    panel.add_argument("--workers", type=int, default=1)
    panel.add_argument("--out", type=Path)
    check = sub.add_parser("replicate", help="recompute a pilot and verify the reported results")
    check.add_argument("path", type=Path)
    check.add_argument("--workers", type=int, default=1)
    bench = sub.add_parser("benchmark")
    bench.add_argument("--ticks", type=int, default=256)
    bench.add_argument("--out", type=Path)
    sub.add_parser("list")
    show = sub.add_parser("show", help="read a saved protocol result without recomputing it")
    show.add_argument("id", type=int)
    summary = sub.add_parser("summary", help="compare stored trials of one protocol")
    summary.add_argument("ids", type=int, nargs="+")
    verify = sub.add_parser("verify")
    export = sub.add_parser("export")
    resume = sub.add_parser("resume")
    branch = sub.add_parser("branch")
    branch.add_argument("--changes", type=json.loads, default={})
    for command in (verify, export, resume, branch):
        command.add_argument("run", type=int)
    branch.add_argument("tick", type=int)
    export.add_argument("path", type=Path)
    for command in (sim, resume, branch):
        command.add_argument("--steps", type=int, default=64)
    return p


def execute(args):
    if args.cmd == "serve":
        from .server import serve
        serve(args.db, args.port, args.open)
        return
    if args.cmd == "benchmark":
        return benchmark(args.ticks)
    if args.cmd == "replicate":
        if args.path.stat().st_size > 2**21:
            raise ValueError("Report too large")
        return replicate(json.loads(args.path.read_text("utf-8-sig")), args.workers)
    db = Archive(args.db)
    try:
        if args.cmd == "study":
            return db.study(run(args.code, args.seed))
        if args.cmd == "pilot":
            return pilot(db, args.code, args.seed, args.repeats, args.workers)
        if args.cmd == "verify":
            return db.verify(args.run)
        if args.cmd == "list":
            return db.listing()
        if args.cmd == "show":
            return db.study_by_id(args.id)
        if args.cmd == "summary":
            return db.summarize_studies(args.ids)
        if args.cmd == "export":
            db.get(args.run)
            with args.path.open("x", encoding="utf8") as out:
                db.export(args.run, out)
            return dict(exported=str(args.path))
        if not 1 <= args.steps <= 4096:
            raise ValueError("steps must be between 1 and 4096")
        if args.cmd == "simulate":
            if args.config and args.config.stat().st_size > 65536:
                raise ValueError("Config exceeds 64 KiB")
            spec = json.loads(args.config.read_text("utf-8-sig")) if args.config else default_config(args.seed)
            if args.edits:
                from .design import derive
                if args.edits.stat().st_size > 65536:
                    raise ValueError("Edit script exceeds 64 KiB")
                spec = derive(spec, json.loads(args.edits.read_text("utf-8-sig")))
            rid = db.new(spec)
        elif args.cmd == "branch":
            if args.tick + args.steps > 4096:
                raise ValueError("Branch would exceed tick quota")
            rid = db.branch(args.run, args.tick, args.changes)
        else:
            rid = args.run
        engine = db.advance(rid, args.steps)
        return dict(run=rid, **engine.metrics())
    finally:
        db.close()


def main():
    args = parser().parse_args()
    try:
        result = execute(args)
        if result is not None:
            text = json.dumps(result, allow_nan=False, indent=2)
            if getattr(args, "out", None):
                with args.out.open("x", encoding="utf8") as out:
                    out.write(text + "\n")
                print(args.out)
            else:
                print(text)
    except (OSError, sqlite3.Error, ValueError, RecursionError, OverflowError) as exc:
        raise SystemExit("EIDOS | " + str(exc)) from None


if __name__ == "__main__":
    main()
