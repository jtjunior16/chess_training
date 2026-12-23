#!/usr/bin/env python3
"""CI check: the PR body has a filled-in "Lessons for other projects" section (universal-rules §3).

Checks only that the question was asked: the section exists and holds text other than
HTML comments ("None" counts). Whether a lesson is worth keeping is judgment, not a gate.
"""

from __future__ import annotations

import re
import sys

HEADING = "## Lessons for other projects"


def section_text(body: str) -> str | None:
    """Text under the heading, up to the next ## heading, comments removed; None if no heading."""
    lines = body.replace("\r\n", "\n").split("\n")
    try:
        start = next(i for i, ln in enumerate(lines) if ln.strip() == HEADING)
    except StopIteration:
        return None
    rest = []
    for ln in lines[start + 1 :]:
        if ln.startswith("## "):
            break
        rest.append(ln)
    return re.sub(r"<!--.*?-->", "", "\n".join(rest), flags=re.S).strip()


def main() -> int:
    if len(sys.argv) < 2:
        print("check_pr_body: no PR body file given", file=sys.stderr)
        return 1
    with open(sys.argv[1], encoding="utf-8") as f:
        text = section_text(f.read())
    if text is None:
        print(
            f"✗ The PR body has no `{HEADING}` section (universal-rules §3).\n"
            "  Add it with `None` or the lessons, or add the skip-lessons label.",
            file=sys.stderr,
        )
        return 1
    if not text:
        print(
            f"✗ The `{HEADING}` section is empty. "
            "Write `None` or the lessons (universal-rules §4).",
            file=sys.stderr,
        )
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
