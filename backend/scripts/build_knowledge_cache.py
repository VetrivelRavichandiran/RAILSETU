"""Build and validate the knowledge cache from the dataset folder.

Run after adding or replacing a dataset file:

    ./venv/Scripts/python.exe scripts/build_knowledge_cache.py

The cache is keyed by the source file size and modification time, so the
application also rebuilds it on its own at first use.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

from app.services.knowledge.service import (  # noqa: E402
    KnowledgeService,
    cache_dir,
    dataset_dir,
)


def main() -> int:
    source = dataset_dir()
    print(f"datasets: {source}")
    print(f"cache:    {cache_dir()}")
    if not source.is_dir():
        print("dataset folder not found: nothing to build")
        return 2

    started = time.perf_counter()
    service = KnowledgeService(source, cache_dir())
    status = service.status()
    elapsed = time.perf_counter() - started

    print(json.dumps(status, indent=2))
    report = service.rejection_report()
    rejected = {
        key: value for key, value in report["counts"].items() if key.startswith("rejected_")
    }
    print("rejections:", json.dumps(rejected, indent=2))
    print(f"build+load: {elapsed:.2f}s (cache {status['cache']})")
    return 0 if status["available"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
