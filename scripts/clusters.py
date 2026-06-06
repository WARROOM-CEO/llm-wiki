#!/usr/bin/env python3
"""Detect topic clusters in the wiki via label propagation on the [[wikilink]] graph.

Usage: clusters.py <wiki-dir> [--min-size N] [--max-size N]

Builds an undirected graph from [[wikilinks]] (and relative *.md links) between
pages under <wiki-dir>, excluding index.md and log.md. Runs label propagation
(seeded for reproducibility) and prints clusters whose size is in [min-size,
max-size]. Clusters larger than max-size are summarised as OVERSIZED.
"""
from __future__ import annotations

import os
import random
import re
import sys
from collections import Counter
from pathlib import Path

WIKILINK = re.compile(r"\[\[([^\]\|#]+?)(?:\|[^\]]*)?(?:#[^\]]*)?\]\]")
MDLINK = re.compile(r"\]\(([^)\s]+\.md)(?:#[^)]*)?\)")
EXCLUDE_NAMES = {"index.md", "log.md"}

DEFAULT_MIN_SIZE = 3
DEFAULT_MAX_SIZE = 40
MAX_ITERATIONS = 20
RANDOM_SEED = 0


def slug(path: Path) -> str:
    return path.stem


def discover_pages(wiki_dir: Path) -> dict[str, Path]:
    pages: dict[str, Path] = {}
    for md in wiki_dir.rglob("*.md"):
        if md.name in EXCLUDE_NAMES:
            continue
        pages[slug(md)] = md
    return pages


def build_graph(pages: dict[str, Path]) -> dict[str, set[str]]:
    adj: dict[str, set[str]] = {s: set() for s in pages}
    for src_slug, path in pages.items():
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        targets: set[str] = set()
        for m in WIKILINK.finditer(text):
            targets.add(m.group(1).strip())
        for m in MDLINK.finditer(text):
            base = os.path.basename(m.group(1))
            if base.endswith(".md"):
                targets.add(base[:-3])
        for tgt_slug in targets:
            if tgt_slug == src_slug:
                continue
            if tgt_slug not in adj:
                continue
            adj[src_slug].add(tgt_slug)
            adj[tgt_slug].add(src_slug)
    return adj


def label_propagation(adj: dict[str, set[str]]) -> dict[str, str]:
    rng = random.Random(RANDOM_SEED)
    labels: dict[str, str] = {node: node for node in adj}
    nodes = list(adj.keys())
    for _ in range(MAX_ITERATIONS):
        rng.shuffle(nodes)
        changed = False
        for node in nodes:
            neighbours = adj[node]
            if not neighbours:
                continue
            counts = Counter(labels[n] for n in neighbours)
            top_count = max(counts.values())
            best = sorted(lbl for lbl, c in counts.items() if c == top_count)
            new_label = best[0]
            if labels[node] != new_label:
                labels[node] = new_label
                changed = True
        if not changed:
            break
    return labels


def group_clusters(labels: dict[str, str]) -> list[list[str]]:
    clusters: dict[str, list[str]] = {}
    for node, lbl in labels.items():
        clusters.setdefault(lbl, []).append(node)
    grouped = [sorted(members) for members in clusters.values()]
    grouped.sort(key=lambda c: (-len(c), c[0]))
    return grouped


def hub_nodes(members: list[str], adj: dict[str, set[str]], k: int = 3) -> list[str]:
    member_set = set(members)
    ranked = sorted(
        members,
        key=lambda n: (-len(adj[n] & member_set), n),
    )
    return ranked[:k]


def parse_args(argv: list[str]) -> tuple[Path, int, int]:
    if len(argv) < 2:
        raise SystemExit("usage: clusters.py <wiki-dir> [--min-size N] [--max-size N]")
    wiki_dir = Path(argv[1]).resolve()
    min_size = DEFAULT_MIN_SIZE
    max_size = DEFAULT_MAX_SIZE
    i = 2
    while i < len(argv):
        arg = argv[i]
        if arg == "--min-size" and i + 1 < len(argv):
            min_size = int(argv[i + 1])
            i += 2
        elif arg == "--max-size" and i + 1 < len(argv):
            max_size = int(argv[i + 1])
            i += 2
        else:
            raise SystemExit(f"unknown argument: {arg}")
    return wiki_dir, min_size, max_size


def main(argv: list[str]) -> int:
    wiki_dir, min_size, max_size = parse_args(argv)
    if not wiki_dir.is_dir():
        print(f"not a directory: {wiki_dir}", file=sys.stderr)
        return 2

    pages = discover_pages(wiki_dir)
    if not pages:
        print("no pages found")
        return 0
    adj = build_graph(pages)
    labels = label_propagation(adj)
    clusters = group_clusters(labels)

    kept = [c for c in clusters if len(c) >= min_size]
    if not kept:
        print("no clusters detected")
        return 0

    cluster_idx = 0
    for members in kept:
        size = len(members)
        if size > max_size:
            hubs = hub_nodes(members, adj)
            print(f"OVERSIZED CLUSTER (size={size})")
            print(f"  hubs: {', '.join(hubs)}")
            print("  (not reported in detail)")
            print()
            continue
        cluster_idx += 1
        hubs = hub_nodes(members, adj)
        print(f"CLUSTER {cluster_idx} (size={size})")
        print(f"  hubs: {', '.join(hubs)}")
        print("  members:")
        for m in members:
            print(f"    - {m}")
        print()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
