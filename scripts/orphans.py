#!/usr/bin/env python3
"""List wiki pages with no inbound links.

Usage: orphans.py <wiki-dir>

Reads every *.md under <wiki-dir> (excluding index.md and log.md), builds the set
of slugs referenced by any other page (via [[slug]] or relative *.md links), and
prints pages whose slug is not in that set.
"""
from __future__ import annotations

import os
import re
import sys
from pathlib import Path

WIKILINK = re.compile(r"\[\[([^\]\|#]+?)(?:\|[^\]]*)?(?:#[^\]]*)?\]\]")
MDLINK = re.compile(r"\]\(([^)\s]+\.md)(?:#[^)]*)?\)")
EXCLUDE_NAMES = {"index.md", "log.md"}


def slug(path: Path) -> str:
    return path.stem


def collect_refs(wiki_dir: Path) -> set[str]:
    refs: set[str] = set()
    for md in wiki_dir.rglob("*.md"):
        try:
            text = md.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for m in WIKILINK.finditer(text):
            refs.add(m.group(1).strip())
        for m in MDLINK.finditer(text):
            target = m.group(1)
            base = os.path.basename(target)
            if base.endswith(".md"):
                refs.add(base[:-3])
    return refs


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print("usage: orphans.py <wiki-dir>", file=sys.stderr)
        return 2
    wiki_dir = Path(argv[1]).resolve()
    if not wiki_dir.is_dir():
        print(f"not a directory: {wiki_dir}", file=sys.stderr)
        return 2

    refs = collect_refs(wiki_dir)
    orphans: list[Path] = []
    for md in sorted(wiki_dir.rglob("*.md")):
        if md.name in EXCLUDE_NAMES:
            continue
        if slug(md) not in refs:
            orphans.append(md.relative_to(wiki_dir))

    if not orphans:
        print("no orphan pages")
        return 0
    print(f"{len(orphans)} orphan page(s):")
    for p in orphans:
        print(f"  {p}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
