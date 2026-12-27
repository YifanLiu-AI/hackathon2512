"""Offline CLI. No model, GUI, subprocess, or desktop integration is imported."""

from __future__ import annotations

import argparse
import json
import sys
from contextlib import nullcontext
from dataclasses import asdict
from pathlib import Path

from argus import __version__
from argus.inspector import Block, inspect, markdown


def build_parser():
    parser = argparse.ArgumentParser(
        prog="argus-inspect",
        description="Inspect Markdown fences without executing their contents.",
        allow_abbrev=False,
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--inspect", metavar="FILE", help="read UTF-8 Markdown or - for stdin")
    mode.add_argument("--doctor", action="store_true", help="run a built-in offline self-test")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    parser.add_argument("--strict", action="store_true", help="report fence issues and fail on any")
    parser.add_argument("--format", choices=("json", "markdown"), default="json")
    return parser


def main(argv: list[str] | None = None):
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.inspect is None:
        if args.strict or args.format != "json":
            parser.error("--strict and --format markdown require --inspect")
        if args.doctor:
            blocks, issues = inspect(["~~~text", "sample", "~~~"])
            ok = blocks == [Block("text", 1, 1)] and not issues
            print(json.dumps({"ok": ok, "version": __version__}))
            if not ok:
                raise SystemExit(1)
        else:
            parser.print_help()
        return

    try:
        if args.inspect == "-":
            if hasattr(sys.stdin, "reconfigure"):
                sys.stdin.reconfigure(encoding="utf-8", errors="strict")
            source = nullcontext(sys.stdin)
        else:
            path = Path(args.inspect)
            if not path.is_file():
                parser.error("expected a regular Markdown file or -")
            source = path.open(encoding="utf-8")
        with source as lines:
            blocks, issues = inspect(lines)
    except (OSError, UnicodeError) as exc:
        parser.error(str(exc))

    if args.format == "markdown":
        print(markdown(blocks, issues if args.strict else []))
    else:
        result = {"count": len(blocks), "blocks": [b.public() for b in blocks]}
        if args.strict:
            result["issues"] = [asdict(f) for f in issues]
        print(json.dumps(result))
    if args.strict and issues:
        raise SystemExit(1)
