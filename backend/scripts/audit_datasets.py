"""Audit the RAILSETU dataset folder without changing the application.

Reads every JSONL file once, reports the schema, duplicate keys, empty fields,
language mix and records that look like model refusals or off-topic content.
Run from the backend folder:

    ./venv/Scripts/python.exe scripts/audit_datasets.py
"""
from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from pathlib import Path

DATASET_DIR = Path(__file__).resolve().parents[2] / "datasets"

REFUSAL_PATTERNS = [
    r"character limits? of this platform",
    r"cannot output all \d+ records",
    r"representative sample",
    r"i cannot (?:provide|generate|output)",
    r"as an ai language model",
]

FOREIGN_RAIL_PATTERNS = [
    r"taiwan high speed",
    r"\bthsr\b",
    r"\bberlin\b",
    r"\bsmrt\b",
    r"singapore",
    r"\bamtrak\b",
    r"\bmetro tunnel\b",
]

TEXT_FIELDS = ("raw_text", "question", "prompt", "query", "input", "enhanced_prompt",
               "chosen", "completion", "enhanced_completion", "answer", "response",
               "text", "term", "definition", "explanation")


def text_of(record: dict) -> str:
    parts = []
    for key, value in record.items():
        if isinstance(value, str):
            parts.append(value)
        elif isinstance(value, (list, dict)):
            parts.append(json.dumps(value, ensure_ascii=False))
    return " ".join(parts)


def main() -> None:
    files = sorted(DATASET_DIR.glob("*.jsonl"))
    print(f"folder: {DATASET_DIR}")
    print(f"files:  {len(files)}\n")

    report = []
    for path in files:
        keys = Counter()
        total = 0
        bad_json = 0
        empty = 0
        dupes = 0
        seen = set()
        refusals = 0
        foreign = 0
        chars = 0
        sample_keys = None
        field_presence = Counter()
        category_counts: Counter = Counter()
        language_counts: Counter = Counter()

        with path.open("r", encoding="utf-8", errors="replace") as handle:
            for line in handle:
                line = line.strip()
                if not line:
                    continue
                total += 1
                try:
                    record = json.loads(line)
                except json.JSONDecodeError:
                    bad_json += 1
                    continue
                if not isinstance(record, dict):
                    bad_json += 1
                    continue
                if sample_keys is None:
                    sample_keys = (path.name, list(record.keys()))
                keys.update(record.keys())
                digest = hashlib.sha1(text_of(record).encode("utf-8")).hexdigest()
                if digest in seen:
                    dupes += 1
                seen.add(digest)
                text = text_of(record)
                chars += len(text)
                if not text.strip():
                    empty += 1
                for field in TEXT_FIELDS:
                    if isinstance(record.get(field), str) and record[field].strip():
                        field_presence[field] += 1
                lowered = text.lower()
                if any(re.search(p, lowered) for p in REFUSAL_PATTERNS):
                    refusals += 1
                if any(re.search(p, lowered) for p in FOREIGN_RAIL_PATTERNS):
                    foreign += 1
                category = (
                    record.get("primary_category")
                    or record.get("category")
                    or record.get("intent")
                    or record.get("label")
                    or record.get("topic")
                )
                if isinstance(category, str) and category.strip():
                    category_counts[category.strip()] += 1
                language = (
                    record.get("language")
                    or record.get("lang")
                    or record.get("source_language")
                )
                if isinstance(language, str) and language.strip():
                    language_counts[language.strip()] += 1

        entry = {
            "file": path.name,
            "mb": round(path.stat().st_size / (1024 * 1024), 1),
            "records": total,
            "bad_json": bad_json,
            "empty": empty,
            "duplicates": dupes,
            "refusal_like": refusals,
            "foreign_rail": foreign,
            "avg_chars": int(chars / total) if total else 0,
            "keys": dict(keys),
            "sample_keys": sample_keys[1] if sample_keys else [],
            "text_fields": dict(field_presence),
            "categories": dict(category_counts.most_common(12)),
            "languages": dict(language_counts.most_common(12)),
        }
        report.append(entry)

        print(f"== {entry['file']}  ({entry['mb']} MB)")
        print(f"   records={total} bad_json={bad_json} empty={empty} dupes={dupes}")
        print(f"   refusal_like={refusals} foreign_rail={foreign} avg_chars={entry['avg_chars']}")
        print(f"   keys={entry['keys']}")
        print(f"   text_fields={entry['text_fields']}")
        if category_counts:
            print(f"   categories={entry['categories']}")
        if language_counts:
            print(f"   languages={entry['languages']}")
        print()

    out = path_out()
    out.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"report written to {out}")


def path_out() -> Path:
    return DATASET_DIR.parent / "DATASET_AUDIT.json"


if __name__ == "__main__":
    main()
