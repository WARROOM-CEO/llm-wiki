#!/usr/bin/env python3
"""List capitalized noun-phrases referenced often but lacking a wiki page.

Usage: missing_pages.py <wiki-dir> [--min-count N]

Walks <wiki-dir>, counts capitalized noun-phrases (1-4 words) appearing across
*.md files, then reports those occurring >= min-count times (default 3) that
have no corresponding page in any atomic-note folder.

Atomic-note folders are auto-detected: any direct subfolder of <wiki-dir>
other than `sources` and `synthesis`. The script does NOT classify candidates
into entity/concept/person/book -- that's the LLM's job after reading CLAUDE.md.
"""
from __future__ import annotations

import argparse
import re
import sys
from collections import Counter
from pathlib import Path

NON_ATOMIC_FOLDERS = {"sources", "synthesis"}
EXCLUDE_FILES = {"index.md", "log.md"}

NOUN_PHRASE = re.compile(r"\b([A-Z][a-zA-Z0-9]+(?:\s+[A-Z][a-zA-Z0-9]+){0,3})\b")
FRONTMATTER = re.compile(r"^---\n.*?\n---\n", re.DOTALL)
CODE_FENCE = re.compile(r"```.*?```", re.DOTALL)
WIKILINK = re.compile(r"\[\[([^\]\|#]+?)(?:\|[^\]]*)?(?:#[^\]]*)?\]\]")

STOPWORDS = {
    "The", "This", "That", "These", "Those", "When", "Where", "What", "Why",
    "How", "Who", "Which", "Source", "Sources", "Note", "Notes", "See",
    "Also", "However", "But", "And", "Or", "If", "Then", "Else",
    "English", "Thai", "References", "Summary", "Overview", "Background",
}


def collect_existing_slugs(wiki_dir: Path) -> set[str]:
    slugs: set[str] = set()
    for md in wiki_dir.rglob("*.md"):
        slugs.add(md.stem)
    return slugs


def detect_atomic_folders(wiki_dir: Path) -> list[str]:
    return sorted(
        p.name for p in wiki_dir.iterdir()
        if p.is_dir() and p.name not in NON_ATOMIC_FOLDERS
    )


def normalize(phrase: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", phrase.lower()).strip("-")


def extract_phrases(text: str) -> list[str]:
    text = FRONTMATTER.sub("", text, count=1)
    text = CODE_FENCE.sub("", text)
    text = WIKILINK.sub("", text)
    phrases = []
    for m in NOUN_PHRASE.finditer(text):
        p = m.group(1).strip()
        if p in STOPWORDS:
            continue
        if len(p) < 3:
            continue
        phrases.append(p)
    return phrases


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("wiki_dir")
    parser.add_argument("--min-count", type=int, default=3)
    args = parser.parse_args(argv[1:])

    wiki_dir = Path(args.wiki_dir).resolve()
    if not wiki_dir.is_dir():
        print(f"not a directory: {wiki_dir}", file=sys.stderr)
        return 2

    atomic_folders = detect_atomic_folders(wiki_dir)
    existing_slugs = collect_existing_slugs(wiki_dir)

    counts: Counter[str] = Counter()
    occurrences: dict[str, set[str]] = {}
    for md in wiki_dir.rglob("*.md"):
        if md.name in EXCLUDE_FILES:
            continue
        try:
            text = md.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        seen_in_file: set[str] = set()
        for phrase in extract_phrases(text):
            counts[phrase] += 1
            seen_in_file.add(phrase)
        for phrase in seen_in_file:
            occurrences.setdefault(phrase, set()).add(md.stem)

    candidates: list[tuple[str, int, int]] = []
    for phrase, count in counts.items():
        if count < args.min_count:
            continue
        slug = normalize(phrase)
        if slug in existing_slugs:
            continue
        candidates.append((phrase, count, len(occurrences.get(phrase, ()))))

    candidates.sort(key=lambda x: (-x[1], -x[2], x[0]))

    print(f"atomic-note folders detected: {', '.join(atomic_folders) or '(none)'}")
    print(f"min-count: {args.min_count}")
    if not candidates:
        print("no missing atomic-note candidates")
        return 0
    print(f"{len(candidates)} candidate phrase(s) without a page:")
    for phrase, count, pages in candidates:
        slug = normalize(phrase)
        print(f"  {count:>3}x in {pages:>2} page(s)  {phrase}  (suggested slug: {slug})")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
