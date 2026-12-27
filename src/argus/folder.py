"""Inspect a folder of Markdown notes, preserving results from readable files."""

from __future__ import annotations

import json
import os
import stat
from dataclasses import asdict, dataclass
from pathlib import Path

from argus.inspector import HINTS, Block, Finding, inspect

SKIP = {".git", ".hg", ".svn", ".venv", "__pycache__", "build", "dist", "node_modules"}
MESSAGES = {
    "invalid-utf8": "无法按 UTF-8 读取。请转换编码后再试。",
    "unreadable": "无法读取。请检查路径和访问权限。",
    "no-markdown": "没有找到 .md 或 .markdown 文件。请检查目录。",
}


@dataclass(frozen=True)
class Document:
    path: str
    blocks: list[Block]
    issues: list[Finding]


@dataclass(frozen=True)
class Failure:
    path: str
    code: str


@dataclass(frozen=True)
class Report:
    files: list[Document]
    errors: list[Failure]

    @property
    def summary(self):
        return {
            "files": len(self.files),
            "blocks": sum(len(f.blocks) for f in self.files),
            "issues": sum(len(f.issues) for f in self.files),
            "errors": len(self.errors),
        }

    def format(self, style: str) -> str:
        counts = self.summary
        if style == "json":
            return json.dumps({"summary": counts, **asdict(self)})
        table = style == "markdown"
        output = [
            f"已读 {counts['files']} 份文档，找到 {counts['blocks']} 个完整代码块，"
            f"{counts['issues']} 条提示，{counts['errors']} 个读取问题。"
        ]
        if table and (counts["issues"] or self.errors):
            output.extend(["", "| 位置 | 问题 | 建议 |", "| --- | --- | --- |"])

        def row(location, code, advice):
            shown = "".join(c if c.isprintable() else ascii(c)[1:-1] for c in location)
            if table:
                shown = shown.replace("`", r"\x60").replace("|", r"\|")
                output.append(f"| `{shown}` | `{code}` | {advice} |")
            else:
                output.append(f"{shown} · {advice}")

        for doc in self.files:
            for issue in doc.issues:
                row(f"{doc.path}:{issue.line}", issue.code, HINTS[issue.code])
        for error in self.errors:
            row(error.path, error.code, MESSAGES[error.code])
        return "\n".join(output)


def scan(root: Path) -> Report:
    """Return deterministic, root-relative paths. Ordinary prose needs no fence."""
    docs: list[Document] = []
    errors: list[Failure] = []

    def unreadable(exc: OSError):
        path = Path(exc.filename) if exc.filename else root
        errors.append(Failure(path.relative_to(root).as_posix(), "unreadable"))

    def regular(path: Path, *, directory: bool) -> bool:
        try:
            info = path.lstat()
        except OSError as exc:
            unreadable(exc)
            return False
        if getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            return False
        kind = stat.S_ISDIR if directory else stat.S_ISREG
        return kind(info.st_mode)

    for current, folders, files in os.walk(root, onerror=unreadable, followlinks=False):
        parent = Path(current)
        folders[:] = [d for d in folders if d not in SKIP and regular(parent / d, directory=True)]
        for name in files:
            path = parent / name
            if path.suffix.lower() not in {".md", ".markdown"} or not regular(
                path, directory=False
            ):
                continue
            key = path.relative_to(root).as_posix()
            try:
                with path.open(encoding="utf-8") as stream:
                    blocks, issues = inspect(stream)
            except UnicodeError:
                errors.append(Failure(key, "invalid-utf8"))
            except OSError:
                errors.append(Failure(key, "unreadable"))
            else:
                docs.append(Document(key, blocks, [f for f in issues if f.code != "no-blocks"]))

    if not docs and not errors:
        errors.append(Failure(".", "no-markdown"))
    return Report(sorted(docs, key=lambda d: d.path), sorted(errors, key=lambda e: e.path))
