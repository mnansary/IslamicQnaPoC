#!/usr/bin/env bash
set -euo pipefail

SOURCE="${1:-}"
LIMIT="${2:-}"

if [[ -z "$SOURCE" ]]; then
  echo "Usage: $0 <source_id> [limit]"
  echo "Available sources:"
  qna-poc --help
  exit 1
fi

if [[ -n "$LIMIT" ]]; then
  qna-poc crawl "$SOURCE" --limit "$LIMIT"
else
  qna-poc crawl "$SOURCE"
fi
