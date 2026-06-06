<!-- llm-wiki-workspace -->
# {{WIKI_NAME}} — LLM Wiki

This directory is an **LLM-Wiki workspace** maintained by the `llm-wiki` skill. It implements [Karpathy's LLM Wiki pattern](https://gist.github.com/karpathy/442a6bf555914893e9891c11519de94f): immutable raw sources, a directory of LLM-generated interlinked markdown pages, and this file as the schema.

Created: {{DATE}}

---

## Layout

```
./
├── CLAUDE.md            # this file — the schema
├── raw/                 # immutable sources (PDFs, articles, transcripts)
└── wiki/
    ├── index.md         # catalog of all wiki pages by category
    ├── log.md           # append-only chronological action log
    ├── entities/        # people, products, organizations, places
    ├── concepts/        # ideas, techniques, theories
    ├── sources/         # one summary page per ingested raw source, organized by origin domain
    │   └── <domain>/    # e.g. example-com/, blog-author-com/  (create per publishing domain)
    └── synthesis/       # query answers filed back; cross-cutting analyses
```

Never modify `raw/`. Never rewrite `wiki/log.md` — append only.

**Source-summary pages always live in a domain subdirectory** (`wiki/sources/<domain>/<file>.md`), where `<domain>` is derived from the publishing URL of the source — *not* from where the raw file happened to be saved (e.g. an Obsidian web-clipper folder). **Never create a generic `wiki/sources/clippings/` folder** to bucket unsorted clipper output; always route to a domain folder, creating a new one if the publishing domain is unfamiliar.

---

## Page types

| Type | Folder | Required cross-links |
| --- | --- | --- |
| **Entity** | `wiki/entities/` | Every Source-Summary that references it (in `sources:` frontmatter). |
| **Concept** | `wiki/concepts/` | ≥1 Source-Summary and ≥1 related Concept or Entity. |
| **Source-Summary** | `wiki/sources/<domain>/` | Key Entities/Concepts it touches. One per raw source. `<domain>` identifies the publishing site (e.g. `example-com`). |
| **Synthesis** | `wiki/synthesis/` | ≥2 wiki pages cited. |
| **Index** | `wiki/index.md` | Grouped by page type. |

---

## Frontmatter

Required YAML on every non-index page:

```yaml
---
type: entity | concept | source | synthesis
created: YYYY-MM-DD
updated: YYYY-MM-DD
tags: [tag1, tag2]
sources: [<source-slug>, ...]   # required for entity/concept/synthesis; omit for source pages
---
```

For Source-Summary pages, add:

```yaml
raw: raw/<filename>
title: "<original source title>"
author: "<author or unknown>"
date: <publication date or unknown>
```

---

## Cross-link convention

- **Wiki-to-wiki:** `[[wiki-page-slug]]` (Obsidian-style). Slug is the filename without `.md`.
- **Wiki-to-raw-source citation:** quote block, formatted as:
  ```
  > Source: [<source-slug>](../sources/<source-slug>.md), p.N
  ```
  The page number is optional. The link goes through the Source-Summary, not directly to `raw/`, so the citation has both the LLM-readable summary and the original.
- **Contradictions:** when a page contradicts another, mark it inline:
  ```
  > ⚠ Contradicts: [[other-page]] — <one-line reason>
  ```
  `lint` collects these; don't try to resolve them at ingest time.

---

## Log entry format

`wiki/log.md` is append-only. Every operation appends an entry:

```
## [YYYY-MM-DD HH:MM] <op> | <subject>
- <bullet describing change>
- <bullet describing change>
```

`<op>` is one of `bootstrap`, `ingest`, `query`, `lint`. The `^## \[` prefix makes the log greppable: `grep "^## \[" wiki/log.md | tail -5`.

---

## Operations

The `llm-wiki` skill implements four operations. Trigger them by intent:

- **Ingest:** "ingest raw/<file>", "add this source", "import this article"
- **Query:** "what do I know about X", "search the wiki for Y", any knowledge question
- **Lint:** "lint the wiki", "health check", "find orphans"
- **Bootstrap:** (already done — created this file)

Procedures are defined in the skill's `SKILL.md`. This file is the contract those procedures follow.

---

## Customize me

Safe to extend without touching the skill:

- **Add page types** by adding folders under `wiki/` and rows to the page-types table above.
- **Add tags vocabulary** here as a controlled list if you want consistency.
- **Add domain conventions** (e.g. "every paper page must include arxiv ID", "every person page must include affiliation").

Load-bearing (don't change without thinking — the skill's procedures and scripts assume these):

- Log entry format (`## [YYYY-MM-DD HH:MM] <op> | <subject>`)
- Frontmatter keys (`type`, `created`, `updated`, `sources`)
- Cross-link syntax (`[[slug]]`)
- Contradiction marker (`⚠ Contradicts:`)
- The `<!-- llm-wiki-workspace -->` marker at the top of this file
