#!/usr/bin/env bash
set -euo pipefail

LIMIT="${1:-}"

if [[ -n "$LIMIT" ]]; then
  qna-poc crawl-all --limit "$LIMIT"
else
  qna-poc crawl-all
fi

qna-poc normalize
qna-poc report
