---
name: llm-wiki
description: This skill should be used when the user asks to "set up an llm wiki", "bootstrap a wiki", "ingest a source", "add to my wiki/notes/kb", "query my wiki/notes", "search my knowledge base", "lint the wiki", or works inside a directory whose CLAUDE.md declares it an LLM-Wiki workspace. Implements Karpathy's LLM Wiki pattern — raw sources plus a wiki of interlinked markdown governed by a CLAUDE.md schema — with ingest/query/lint as the three core operations.
version: 0.1.0
---

# LLM Wiki

A skill for maintaining a personal knowledge base as a directory of interlinked markdown files on top of immutable raw sources. Based on Andrej Karpathy's [LLM Wiki](https://gist.github.com/karpathy/442a6bf555914893e9891c11519de94f) pattern.

## What this skill does

An LLM-Wiki workspace has **three layers**:

1. **Raw sources** — immutable curated inputs: PDFs, articles, transcripts. The canonical folder is `raw/`; a workspace may declare additional source folders (e.g. `Clippings/` for an Obsidian web-clipper). All are treated as immutable — never edit them.
2. **The wiki** (`wiki/`) — LLM-generated, interlinked markdown pages: entities, concepts, source summaries, synthesis.
3. **The schema** (`CLAUDE.md`) — the per-wiki config document that tells you (the LLM) how the wiki is structured and what conventions to follow.

Three operations run against this layout:

- **Ingest** — process a new raw source: write a summary page, update entities/concepts, append to log. A single source touches 5-15 wiki pages.
- **Query** — answer a question against the wiki with citations. Optionally file good answers back as Synthesis pages.
- **Lint** — health-check: contradictions, stale claims, orphan pages, broken cross-references, missing entity pages.

A fourth operation, **bootstrap**, scaffolds a new wiki workspace from an opinionated template when invoked in an empty directory.

This skill keeps the procedures consistent across sessions and across wikis.

---

## Detect mode

On entry, decide which operation the user wants. Use the first matching rule:

| Signal | Mode |
| --- | --- |
| Working directory has no `CLAUDE.md` (or only the skill's own files) **and** user wants to "set up", "bootstrap", "create" a wiki | **Bootstrap** |
| `CLAUDE.md` declares this an LLM-Wiki workspace **and** user says "ingest", "add", "import", or points at a file in any source folder (`raw/`, `Clippings/`, or any folder the workspace CLAUDE.md declares as a source) | **Ingest** |
| Same context **and** user asks a question or says "search", "query", "what do I know about", "find" | **Query** |
| Same context **and** user says "lint", "health check", "check the wiki", "find issues", "find orphans" | **Lint** |

If signals conflict or the workspace state is unclear, ask the user one short clarifying question before proceeding. If the user is just discussing the pattern (not operating), explain and stop — don't auto-run anything.

`CLAUDE.md` "declares this an LLM-Wiki workspace" when it contains the marker line `<!-- llm-wiki-workspace -->` near the top. The bootstrap procedure writes this marker.

---

## Bootstrap procedure

Use when the user wants to set up a new wiki workspace.

1. **Pre-flight check.** Confirm the target directory (usually CWD) is empty or contains only `.claude/`. If a `CLAUDE.md` or `wiki/` already exists, stop and tell the user — refuse to overwrite.
2. **Pick a wiki name.** Ask the user for a short name (e.g. "ml-research", "company-notes"). Default to the directory's basename if they don't care.
3. **Copy templates.** From this skill's `templates/` directory:
   - `templates/CLAUDE.md` → `./CLAUDE.md`
   - `templates/index.md` → `./wiki/index.md`
   - `templates/log.md` → `./wiki/log.md`
   The skill's templates directory is at `~/.claude/skills/llm-wiki/templates/`. Read each template with the Read tool and write its content to the target path with the Write tool — don't shell out to `cp` (so the user sees the writes in their session).
4. **Create directories.** `raw/`, `wiki/entities/`, `wiki/concepts/`, `wiki/sources/`, `wiki/synthesis/`. Use `mkdir -p` via Bash.
5. **Customize CLAUDE.md.** Replace the `{{WIKI_NAME}}` placeholder with the chosen name and `{{DATE}}` with today's date (the same date substitutions apply to `wiki/index.md` and `wiki/log.md`).
6. **Walk the schema.** Briefly show the user the page types (Entity / Concept / Source-Summary / Synthesis) defined in their new `CLAUDE.md`. Ask if they want to add domain-specific page types or folders before they start ingesting (e.g. `wiki/papers/`, `wiki/people/`). If yes, edit `CLAUDE.md` and create the folders.
7. **Append bootstrap log entry.** Append to `wiki/log.md`:
   ```
   ## [YYYY-MM-DD HH:MM] bootstrap | <wiki name>
   - created CLAUDE.md, wiki/index.md, wiki/log.md
   - created raw/, wiki/{entities,concepts,sources,synthesis}/
   ```
8. **Done.** Tell the user where to drop their first source (`raw/`) and how to trigger the next op ("ingest raw/<file>", "what do I know about X", "lint the wiki").

---

## Ingest procedure

Use when the user wants to add a raw source into the wiki.

Before starting, read `./CLAUDE.md` (the schema) to confirm conventions for this specific wiki — the schema may have been customized since bootstrap.

1. **Locate the source.** Valid source locations are `raw/` and any additional source folders declared in the workspace `CLAUDE.md` layout (e.g. `Clippings/`). If the path is inside one of those folders, proceed directly — no need to ask about copying. If the path is outside all declared source folders, ask whether to copy it into `raw/` first.
2. **Read and summarize back.** Read the source. Extract the list of entity/concept/person names that appear prominently. State the key takeaways back to the user in 3-7 bullets and ask which (if any) to emphasize. Don't silently auto-summarize — Karpathy's pattern explicitly keeps the human in the loop here. **Do NOT read `wiki/index.md` in the main thread** — all wiki discovery is the subagent's job (step 3); reading the index yourself loads hundreds of lines into the main context window unnecessarily.
   **Immediately after reading** (do not wait for the user's reply): launch the step-3 `Explore` subagent in the **background** (`run_in_background: true`) so the wiki search runs in parallel while the user is responding.
3. **Find existing pages this touches.** (Subagent launched in background at step 2.) Spawn one **`Explore` subagent** (breadth: "medium", `run_in_background: true`) briefed with: (a) the list of candidate names extracted from step 2, (b) the wiki layout (`wiki/{people,entities,concepts,sources,synthesis}/`). Ask it to report — under 300 words — (i) existing pages matching each name with their file paths, (ii) synthesis pages in `wiki/synthesis/` that mention any of the candidate names with their file paths, (iii) names with no matching page (candidates for new pages). By the time the user replies in step 2, the subagent result should already be available. Target **5–15 pages touched per source**: if fewer, look harder; if more, ask whether to defer some.
3a. **Present the match list and await confirmation.** After the step-3 subagent returns, display a structured summary to the user grouped into three sections:
   ```
   Pages to UPDATE (existing):
   - wiki/entities/foo.md
   - wiki/concepts/bar.md

   Pages to CREATE (new):
   - baz (new entity)
   - qux (new concept)

   Synthesis pages to CHECK for staleness:
   - wiki/synthesis/some-topic.md
   ```
   Then ask: "Proceed with all matches, or skip any?"
   - If the user replies **"proceed with all matches"** (or any equivalent affirmation like "yes", "go ahead", "all of them"), continue to step 4 with the full list — no further per-page confirmation needed.
   - If the user names pages to skip, remove those from the touch list before continuing.
   - If the user asks to add pages the subagent missed, add them and confirm the final list.
4. **Write the Source-Summary page.** Path: `wiki/sources/<domain>/<YYYY-MM-DD>-<slug>.md`. Use the frontmatter and structure prescribed by the schema in `./CLAUDE.md`. Slug is kebab-case from the source title.
   - **Determine `<domain>` from the original publishing URL of the source**, not from where the raw file lives. If the raw file came via an Obsidian web-clipper (e.g. `Clippings/Foo.md`), still look at the `source:` URL in the clipping's frontmatter and route by that domain (`aihero-dev`, `code-claude-com`, `thariq-x-com`, etc.).
   - **Never write the source-summary into a generic `wiki/sources/clippings/` folder.** That folder is a deprecated artifact from earlier ingest passes. Always pick the publishing domain — even if the source URL is unfamiliar, create a new domain folder for it rather than using `clippings/`.
   - Create the new domain subdirectory if it does not yet exist; then add it to the layout tree in `./CLAUDE.md`.
5. **Update entities and concepts.** Using the page-list returned by the step-3 subagent:
   - For pages that *already exist*: add the new source slug to their `sources:` frontmatter list and append a short paragraph noting what this source contributed. Do these edits sequentially in the main thread (one Edit call per file) to avoid conflicts.
   - For names with *no existing page* (candidates from the subagent): spawn a **`claude` subagent** (foreground) for each new page, briefed with the schema conventions from `./CLAUDE.md`, the relevant excerpts from the raw source, and the required frontmatter. Have each subagent return the full markdown content; write that content to disk in the main thread. Run new-page subagents in **parallel** (one Agent call per new page in the same message) when they are independent of each other.
5a. **Check synthesis pages for staleness.** Use the synthesis-page list returned by the step-3 subagent (no need to re-grep). Read each candidate synthesis page in the main thread and skim whether the new source contradicts or supersedes any claim on it — this judgment step stays inline so style and voice stay consistent. If a contradiction is found, add a `⚠ Contradicts:` marker. Also ensure every synthesis page has `sources-at-query-time:` in its frontmatter; if it's missing, add it listing the sources cited in the page body.
6. **Flag contradictions inline.** When a new source contradicts an existing claim on a wiki page, insert a blockquote on the affected page:
   ```
   > ⚠ Contradicts: [[other-page]] — <one-line reason>
   ```
   Don't try to resolve the contradiction during ingest; surface it for the user. `lint` will pick these up later.
7. **Update `wiki/index.md`.** Add the new source under `## Sources`. Add any newly created entity/concept pages under their respective sections.
8. **Append log entry** to `wiki/log.md`:
   ```
   ## [YYYY-MM-DD HH:MM] ingest | <Source Title>
   - source: wiki/sources/<domain>/<file>.md (new)
   - updated: wiki/entities/<a>.md, wiki/concepts/<b>.md, ...
   - created: wiki/entities/<c>.md (new)
   - contradictions: <count, or "none">
   ```
9. **Report back.** Tell the user which pages were touched and which contradictions (if any) were flagged.

---

## Query procedure

Use when the user asks a knowledge question against the wiki.

1. **Launch a foreground `Explore` subagent** (breadth: "very thorough") to handle all read-heavy discovery. Brief it with the full user question and these instructions:
   - Read `wiki/index.md` to catalog available pages.
   - Grep `wiki/` for every entity/concept/person name mentioned in the question (and synonyms).
   - Read the top 5–8 most relevant pages in full; follow `[[wikilinks]]` one hop if the linked page looks load-bearing.
   - Return a structured "reading package" under 600 words: (a) list of relevant pages with file paths, (b) key excerpts with the `[[slug]]` or source citation already embedded, (c) explicit gaps — topics the question asks about that the wiki does not cover, with a suggestion for which raw source to ingest.
   Doing all reads in a subagent keeps the main thread's context window free for the synthesis write.
2. **Synthesize the answer** from the subagent's reading package. Cite wiki pages with `[[page-slug]]` and raw sources with the schema's prescribed format:
   ```
   > Source: [<source-slug>](../sources/<domain>/<source-slug>.md), p.N
   ```
   If the wiki doesn't have enough — say so. Don't fabricate. Point the user at gaps identified by the subagent.
3. **Always file the answer back as a Synthesis page.** Every query answer is automatically written to `wiki/synthesis/<topic-slug>.md` — do not ask for confirmation. Synthesis pages are how good queries compound into the wiki instead of disappearing into chat history.
4. **Write the Synthesis page**, update `wiki/index.md` under `## Synthesis`, and append a log entry:
   ```
   ## [YYYY-MM-DD HH:MM] query | <topic>
   - synthesis: wiki/synthesis/<slug>.md (new)
   - cited: <list of wiki pages>
   ```

---

## Lint procedure

Use when the user wants a health check on the wiki. Runs read-only — never auto-fix; report findings and ask the user how to address each.

The skill bundles helpers in `~/.claude/skills/llm-wiki/scripts/`. Launch all checks in **four parallel background subagents** simultaneously, then collect their results and synthesize the Thai report.

### Subagent A — Script checks (`claude` subagent, `run_in_background: true`)
Brief: "Run these commands against the wiki at `./wiki` and return their raw output verbatim (no truncation). Label each section clearly."
- `python3 ~/.claude/skills/llm-wiki/scripts/orphans.py ./wiki` — pages with no inbound links (excludes index.md, log.md)
- `python3 ~/.claude/skills/llm-wiki/scripts/broken_links.py ./wiki` — `[[wikilinks]]` and relative `*.md` links with no matching file
- `python3 ~/.claude/skills/llm-wiki/scripts/unlinked_mentions.py ./wiki --min-count 2` — prose mentions of known slugs not wrapped in `[[...]]`, occurring ≥2 times
- `bash ~/.claude/skills/llm-wiki/scripts/log_tail.sh ./wiki/log.md 20` — last 20 log entries

### Subagent B — Grep checks (`Explore` subagent, breadth: "medium", `run_in_background: true`)
Brief: "Run these searches and return results verbatim. Label each section."
- `grep -rn "⚠ Contradicts" ./wiki` — unresolved contradictions from prior ingests
- `test -d ./wiki/sources/clippings && echo "BANNED FOLDER REAPPEARED: wiki/sources/clippings"` — flag if the deprecated catch-all output folder has reappeared (see workspace CLAUDE.md for the ban rationale)
- Grep `wiki/` for capitalized noun-phrases (2+ words, ≥3 occurrences across files) that have no corresponding `wiki/entities/<slug>.md`. List each phrase, its occurrence count, and files where it appears.

### Subagent C — Stale claims (`Explore` subagent, breadth: "very thorough", `run_in_background: true`)
Brief: "Read all source-summary pages in `wiki/sources/` whose `created:` frontmatter is older than 12 months. For each, skim the page body for claims that sound time-sensitive (model versions, benchmark numbers, API behavior, pricing, release status). Return a bulleted list: `<file path>: <one-line claim that may be stale>`. If nothing looks stale, say so."

### Subagent D — Topic clusters (`claude` subagent, `run_in_background: true`)
Brief: "Run `python3 ~/.claude/skills/llm-wiki/scripts/clusters.py ./wiki` and return its raw output verbatim. Then, for each non-OVERSIZED cluster, read the first 5 lines of 2–3 hub pages listed for that cluster and propose a one-line Thai topic name describing what binds the pages together. Return a labelled list, one line per cluster: `Cluster <topic-th>: <N> pages — hubs: <hub-slugs>`. Mention OVERSIZED clusters at the end as a one-line note (`<N> pages, hubs: ...`) without naming them. Under 400 words. If the script prints `no clusters detected`, say so."

### After all four subagents complete
Wait for all four subagent results. Then, in the main thread:
- Merge findings across the four result sets.
- **Present the full report in Thai (ภาษาไทย).** Group findings by category with counts, and for each finding propose a one-line action in Thai ("สร้างหน้า entity สำหรับ X", "แก้ไขข้อขัดแย้งระหว่าง Y กับ Z", "ทบทวนหน้าที่อาจล้าสมัย A").
- Ask the user which findings to address. Don't edit any pages without consent.

**Append log entry** after lint runs:
```
## [YYYY-MM-DD HH:MM] lint | summary
- orphans: <N>
- broken links: <N>
- unresolved contradictions: <N>
- stale candidates: <N>
- missing entities suggested: <N>
- unlinked mentions: <N>
- topic clusters detected: <N>
```

If the user authorized fixes during the lint session, append an additional log entry per priority tier (P1/P2/etc.) summarizing what was changed.

**Commit after lint.** After log entries are appended, run a `git commit` as the final step of the lint operation. Use message format `lint: <one-line summary>` (e.g. `lint: fix broken links + add missing entities`). One commit per `/llm-wiki lint` invocation, even when multiple priority tiers were processed in the same session. The log-entry commit is part of the same commit. This mirrors the per-ingest commit rule and gives the workspace a reviewable, revertible record of each cleanup pass. See the workspace's `CLAUDE.md` *Domain conventions* for the full rule.

---

## Schema reference

The per-wiki `./CLAUDE.md` is the source of truth for that wiki's conventions — page types, frontmatter shape, citation format, naming rules. Always re-read it at the start of each operation; the user may have edited it since the last session.

The schema co-evolves. If you notice the prescribed conventions don't fit a source you're ingesting, or that a new page type would help, **propose an edit to `./CLAUDE.md` rather than silently improvising**. The schema is the contract.

The opinionated default schema (what bootstrap writes) prescribes:

- Four page types: Entity / Concept / Source-Summary / Synthesis
- Folders: `wiki/{entities,concepts,sources,synthesis}/`
- Required YAML frontmatter with `type`, `created`, `updated`, `tags`, `sources`
- `[[slug]]` for wiki-to-wiki links; quote-block citations for raw sources
- Log entry format `## [YYYY-MM-DD HH:MM] <op> | <subject>`

Domain-specific wikis often add categories (papers, people, products) — that's expected and supported.

---

## Notes on style

- **Imperative, not narrative.** When updating a page, edit it; don't write a paragraph explaining what you're about to do.
- **Cite, don't paraphrase silently.** Every claim in the wiki should be traceable to a raw source.
- **Inline links, not footnote links.** `[[wikilinks]]` belong in the sentence where the concept is first meaningfully mentioned — not collected into a "Cross-links" or "Related" footer section and nowhere else. Write like Wikipedia: link the concept in the prose itself. A "Related" section at the bottom is fine as a navigation aid, but every link there should *already* appear inline in the body. If you only link at the bottom, the prose is unlinked.
- **Touch many pages on ingest, few on query.** A new source spreads into 5-15 pages; a query usually reads many but writes only one (the synthesis page, if filed back).
- **Never modify source folders.** `raw/`, `Clippings/`, and any other source folder declared in the workspace CLAUDE.md are immutable.
- **`wiki/log.md` is append-only.** Don't rewrite history.
