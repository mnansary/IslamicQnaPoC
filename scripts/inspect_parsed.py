#!/usr/bin/env python3
"""Quick helper to inspect parsed JSONL records."""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PARSED_DIR = ROOT / "data" / "parsed"


def main() -> None:
    if len(sys.argv) < 2:
        print(f"Usage: {sys.argv[0]} <source_id> [n=3]")
        print(f"Sources: {[p.stem for p in PARSED_DIR.glob('*.jsonl') if not p.name.endswith('_errors.jsonl')]}")
        sys.exit(1)
    source = sys.argv[1]
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 3
    path = PARSED_DIR / f"{source}.jsonl"
    if not path.exists():
        print(f"No parsed file for {source}")
        sys.exit(1)
    with path.open("r", encoding="utf-8") as f:
        for i, line in enumerate(f):
            if i >= n:
                break
            record = json.loads(line)
            print(f"--- record {i + 1} ---")
            print(f"title: {record.get('title')}")
            print(f"url: {record.get('url')}")
            print(f"content preview: {record.get('content', '')[:400]}...")
            print()


if __name__ == "__main__":
    main()
