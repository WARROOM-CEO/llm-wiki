#!/usr/bin/env python3
"""Flag broken wiki links.

Usage: broken_links.py <wiki-dir>

Scans every *.md under <wiki-dir> for [[wikilinks]] and relative *.md links.
For each, checks that the target resolves on disk. Prints one line per broken
link: <file>:<line>: <link-text> -> <resolved-target> NOT FOUND.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path
from urllib.parse import unquote

WIKILINK = re.compile(r"\[\[([^\]\|#]+?)(?:\|[^\]]*)?(?:#[^\]]*)?\]\]")
MDLINK = re.compile(r"\]\(([^)\s]+\.md)(?:#[^)]*)?\)")
FENCE = re.compile(r"^\s*(```|~~~)")
INLINE_CODE = re.compile(r"`[^`]*`")
EXCLUDE_NAMES = {"log.md"}


def strip_inline_code(line: str) -> str:
    return INLINE_CODE.sub("", line)


def wikilink_resolves(slug: str, wiki_dir: Path) -> bool:
    slug = slug.strip().rstrip("\\")
    for md in wiki_dir.rglob("*.md"):
        if md.stem == slug:
            return True
    return False


def relative_link_resolves(source: Path, target: str) -> bool:
    candidate = (source.parent / unquote(target)).resolve()
    return candidate.is_file()


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print("usage: broken_links.py <wiki-dir>", file=sys.stderr)
        return 2
    wiki_dir = Path(argv[1]).resolve()
    if not wiki_dir.is_dir():
        print(f"not a directory: {wiki_dir}", file=sys.stderr)
        return 2

    findings: list[str] = []
    for md in sorted(wiki_dir.rglob("*.md")):
        if md.name in EXCLUDE_NAMES:
            continue
        try:
            lines = md.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            continue
        rel = md.relative_to(wiki_dir)
        in_fence = False
        for i, line in enumerate(lines, start=1):
            if FENCE.match(line):
                in_fence = not in_fence
                continue
            if in_fence:
                continue
            scan = strip_inline_code(line)
            for m in WIKILINK.finditer(scan):
                slug = m.group(1).strip()
                if "\\" in slug:
                    continue
                if not wikilink_resolves(slug, wiki_dir):
                    findings.append(f"{rel}:{i}: [[{slug}]] -> wiki/**/{slug}.md NOT FOUND")
            for m in MDLINK.finditer(scan):
                target = m.group(1)
                if not relative_link_resolves(md, target):
                    findings.append(f"{rel}:{i}: ]({target}) NOT FOUND")

    if not findings:
        print("no broken links")
        return 0
    print(f"{len(findings)} broken link(s):")
    for f in findings:
        print(f"  {f}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
