#!/usr/bin/env python3
"""
unlinked_mentions.py — find prose mentions of known wiki slugs not wrapped in [[links]].

Usage:
    python3 unlinked_mentions.py <wiki-dir> [--min-count N]

Output (one line per finding):
    wiki/concepts/compaction.md:37: [[plan-mode]]  "plan mode"  …snippet…

--min-count N  only report slugs that appear unlinked >= N times across the whole wiki.
               Useful for prioritising: start with --min-count 2 to find the most common gaps.
"""

import re
import sys
from pathlib import Path

# Minimum display-form length to avoid spurious matches on very short strings.
MIN_FORM_LEN = 3

# Regex matching any [[...]] span (captures inner content).
WIKILINK_RE = re.compile(r'\[\[([^\]]+)\]\]')

# Regex matching inline code spans (`...`).
INLINE_CODE_RE = re.compile(r'`[^`\n]+`')


def slug_to_forms(slug: str) -> list[str]:
    """Return display forms for a slug, longest first (to check longer matches first)."""
    spaced = slug.replace("-", " ")
    forms = {slug, spaced, spaced.title()}
    return sorted(forms, key=len, reverse=True)


def collect_slugs(wiki_dir: Path) -> set[str]:
    """Collect all page slugs from the wiki tree (excluding index and log)."""
    slugs = set()
    for f in wiki_dir.rglob("*.md"):
        if f.stem not in ("index", "log"):
            slugs.add(f.stem)
    return slugs


def already_linked(line: str, slug: str, form: str) -> bool:
    """Return True if slug or form already appear inside a [[...]] on this line."""
    for m in WIKILINK_RE.finditer(line):
        inner = m.group(1)
        # inner may be: slug, slug|label, slug#anchor, slug#anchor|label
        slug_part = inner.split("|")[0].split("#")[0].strip().lower()
        label_part = inner.split("|")[-1].strip().lower() if "|" in inner else ""
        slug_spaced = slug_part.replace("-", " ")
        for candidate in (slug_part, label_part, slug_spaced):
            if form.lower() == candidate or slug.lower() == candidate:
                return True
    return False


def build_patterns(all_slugs: set[str], source_slug: str) -> list[tuple[str, str, re.Pattern]]:
    """Build (slug, form, compiled-regex) tuples for every slug except the page's own slug."""
    patterns = []
    for slug in all_slugs:
        if slug == source_slug:
            continue
        for form in slug_to_forms(slug):
            if len(form) < MIN_FORM_LEN:
                continue
            pat = re.compile(
                r"(?<!\[)\b" + re.escape(form) + r"\b(?!\])",
                re.IGNORECASE,
            )
            patterns.append((slug, form, pat))
    # Longest form first so a match on "plan mode" takes priority over "mode".
    patterns.sort(key=lambda t: len(t[1]), reverse=True)
    return patterns


def scan_page(path: Path, all_slugs: set[str]) -> list[tuple[int, str, str, str]]:
    """Return list of (lineno, slug, matched_form, snippet) for unlinked mentions."""
    source_slug = path.stem
    try:
        text = path.read_text(encoding="utf-8")
    except Exception:
        return []

    patterns = build_patterns(all_slugs, source_slug)
    findings = []

    in_frontmatter = False
    fm_dividers = 0
    in_code_block = False
    in_thai_section = False

    for lineno, line in enumerate(text.split("\n"), 1):
        stripped = line.strip()

        # --- frontmatter ---
        if stripped == "---":
            fm_dividers += 1
            if fm_dividers == 1:
                in_frontmatter = True
            elif fm_dividers == 2:
                in_frontmatter = False
            continue
        if in_frontmatter:
            continue

        # --- fenced code blocks ---
        if stripped.startswith("```"):
            in_code_block = not in_code_block
        if in_code_block:
            continue

        # --- Thai section (skip — Thai prose can't reliably match English slug names) ---
        if stripped == "## ภาษาไทย":
            in_thai_section = True
        if in_thai_section:
            continue

        # --- skip citation lines, table separator rows, and horizontal rules ---
        if (
            stripped.startswith("> Source:")
            or stripped.startswith("| ---")
            or stripped == "---"
        ):
            continue

        # Remove inline code so backtick-quoted names don't produce false positives.
        clean = INLINE_CODE_RE.sub("", line)

        seen_slugs_this_line: set[str] = set()
        for slug, form, pat in patterns:
            if slug in seen_slugs_this_line:
                continue
            if pat.search(clean) and not already_linked(clean, slug, form):
                findings.append((lineno, slug, form, stripped[:120]))
                seen_slugs_this_line.add(slug)

    return findings


def main() -> None:
    if len(sys.argv) < 2:
        print("Usage: unlinked_mentions.py <wiki-dir> [--min-count N]", file=sys.stderr)
        sys.exit(1)

    wiki_dir = Path(sys.argv[1])
    if not wiki_dir.is_dir():
        print(f"Not a directory: {wiki_dir}", file=sys.stderr)
        sys.exit(1)

    min_count = 1
    if "--min-count" in sys.argv:
        idx = sys.argv.index("--min-count")
        try:
            min_count = int(sys.argv[idx + 1])
        except (IndexError, ValueError):
            print("--min-count requires an integer argument", file=sys.stderr)
            sys.exit(1)

    all_slugs = collect_slugs(wiki_dir)
    raw_results: dict[Path, list] = {}

    for md_file in sorted(wiki_dir.rglob("*.md")):
        if md_file.stem in ("index", "log"):
            continue
        findings = scan_page(md_file, all_slugs)
        if findings:
            raw_results[md_file] = findings

    if min_count > 1:
        # Count how many times each slug appears unlinked across all files.
        slug_totals: dict[str, int] = {}
        for findings in raw_results.values():
            for _, slug, _, _ in findings:
                slug_totals[slug] = slug_totals.get(slug, 0) + 1
        keep_slugs = {s for s, n in slug_totals.items() if n >= min_count}
        raw_results = {
            p: [f for f in findings if f[1] in keep_slugs]
            for p, findings in raw_results.items()
        }
        raw_results = {p: f for p, f in raw_results.items() if f}

    if not raw_results:
        print("No unlinked mentions found.")
        return

    total = sum(len(v) for v in raw_results.values())
    print(f"Found {total} unlinked mention(s) across {len(raw_results)} file(s):\n")

    for path, findings in sorted(raw_results.items()):
        try:
            rel = path.relative_to(wiki_dir.parent)
        except ValueError:
            rel = path
        for lineno, slug, form, snippet in sorted(findings, key=lambda x: x[0]):
            print(f"{rel}:{lineno}: [[{slug}]]  \"{form}\"  …{snippet}…")


if __name__ == "__main__":
    main()
