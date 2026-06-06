#!/usr/bin/env bash
# Tail the last N entries from a wiki log.md.
# Usage: log_tail.sh <path-to-log.md> [N]
# N defaults to 10. Matches the entry prefix `## [` per the wiki schema.
set -euo pipefail

if [ $# -lt 1 ] || [ $# -gt 2 ]; then
  echo "usage: log_tail.sh <path-to-log.md> [N]" >&2
  exit 2
fi

grep "^## \[" "$1" | tail -n "${2:-10}"
