"""Summarize fenced Markdown one line at a time without recording its contents."""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass

OPEN = re.compile(r" {0,3}(`{3,}|~{3,})(.*)")
LANGUAGE = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_+.#-]{0,63}")


@dataclass(frozen=True)
class Block:
    language: str
    lines: int
    start: int

    def public(self):
        return {"language": self.language, "lines": self.lines}


@dataclass(frozen=True)
class Finding:
    line: int
    code: str


def inspect(lines: Iterable[str]) -> tuple[list[Block], list[Finding]]:
    """Return completed blocks and diagnostics. Line numbers start at one."""
    blocks: list[Block] = []
    issues: list[Finding] = []
    fence = ""
    language = ""
    opened = 0
    has_text = False
    for number, raw in enumerate(lines, start=1):
        line = raw.rstrip("\r\n")
        if number == 1:
            line = line.removeprefix("\ufeff")
        if fence:
            left = line.lstrip(" ")
            stripped = left.rstrip(" \t")
            closes = (
                len(line) - len(left) <= 3
                and len(stripped) >= len(fence)
                and not stripped.strip(fence[0])
            )
            if closes:
                blocks.append(Block(language or "text", number - opened - 1, opened))
                if not has_text:
                    issues.append(Finding(opened, "empty-block"))
                fence = ""
            elif line.strip():
                has_text = True
            continue

        match = OPEN.fullmatch(line)
        if not match:
            continue
        delimiter, info = match.groups()
        if delimiter.startswith("`") and "`" in info:
            continue
        fence, opened, has_text = delimiter, number, False
        first = info.strip().split(maxsplit=1)
        language = first[0] if first and LANGUAGE.fullmatch(first[0]) else ""
        if not language:
            issues.append(Finding(opened, "invalid-language" if first else "missing-language"))

    if fence:
        issues.append(Finding(opened, "unclosed-fence"))
    if not blocks and not issues:
        issues.append(Finding(1, "no-blocks"))
    return blocks, issues


def markdown(blocks: list[Block], findings: list[Finding]) -> str:
    """Emit safe table cells. Language tokens use a limited character set."""
    output = ["| Start | Language | Lines |", "| ---: | --- | ---: |"]
    output.extend(f"| {b.start} | `{b.language}` | {b.lines} |" for b in blocks)
    if findings:
        output.append("")
        output.extend(f"- Line {issue.line} · `{issue.code}`" for issue in findings)
    return "\n".join(output)
