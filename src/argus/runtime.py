"""Offline CLI. No model, GUI, subprocess, or desktop integration is imported."""

from __future__ import annotations

import argparse
import json
import sys
from contextlib import nullcontext
from dataclasses import asdict
from pathlib import Path

from argus import __version__
from argus.inspector import Block, explain, inspect, markdown


def build_parser():
    parser = argparse.ArgumentParser(
        prog="argus-inspect",
        description="找出 Markdown 里的代码块和没有配对的结束标记。",
        allow_abbrev=False,
        epilog="试试看  argus-inspect answer.md",
    )
    parser.add_argument(
        "file",
        nargs="?",
        metavar="FILE",
        help="输入 UTF-8 文件名，或用 - 从标准输入读取",
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--inspect", metavar="FILE", help="读取文件或标准输入，默认返回 JSON")
    mode.add_argument("--doctor", action="store_true", help="运行内置小例子，检查工具是否正常")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    parser.add_argument("--strict", action="store_true", help="发现问题时返回退出码 1")
    parser.add_argument(
        "--format",
        choices=("text", "json", "markdown"),
        help="选择文字、JSON 或 Markdown 表格",
    )
    return parser


def main(argv: list[str] | None = None):
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.file is not None and (args.inspect is not None or args.doctor):
        parser.error("choose FILE, --inspect FILE, or --doctor")
    filename = args.file if args.file is not None else args.inspect
    if filename is None:
        if args.strict or args.format is not None:
            parser.error("--strict and --format require input")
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
        if filename == "-":
            if hasattr(sys.stdin, "reconfigure"):
                sys.stdin.reconfigure(encoding="utf-8", errors="strict")
            source = nullcontext(sys.stdin)
        else:
            path = Path(filename)
            if not path.is_file():
                parser.error("expected a regular Markdown file or -")
            source = path.open(encoding="utf-8")
        with source as lines:
            blocks, issues = inspect(lines)
    except (OSError, UnicodeError) as exc:
        parser.error(str(exc))

    output_format = args.format or ("text" if args.file is not None else "json")
    if output_format == "text":
        message = explain(blocks, issues)
        try:
            print(message)
        except UnicodeEncodeError:
            sys.stdout.buffer.write((message + "\n").encode("utf-8"))
    elif output_format == "markdown":
        print(markdown(blocks, issues if args.strict else []))
    else:
        result = {"count": len(blocks), "blocks": [b.public() for b in blocks]}
        if args.strict:
            result["issues"] = [asdict(f) for f in issues]
        print(json.dumps(result))
    if args.strict and issues:
        raise SystemExit(1)
