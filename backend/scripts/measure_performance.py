"""Measure knowledge layer cost against the same assistant with it disabled.

No AI provider is called: an orchestrator with no configured providers answers
from railway data only, so the measurement shows the knowledge overhead itself.

    ./venv/Scripts/python.exe scripts/measure_performance.py
"""
from __future__ import annotations

import asyncio
import os
import statistics
import sys
import time
import tracemalloc
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

os.environ["RAILRADAR_API_KEY"] = ""
os.environ["PNR_API_URL"] = ""
os.environ["PNR_API_KEY"] = ""
os.environ["TAVILY_API_KEY"] = ""

from app.core.config import settings  # noqa: E402
from app.models import async_session_factory  # noqa: E402
from app.services.ai.intent import detect_intent  # noqa: E402
from app.services.ai.orchestrator import AIOrchestrator  # noqa: E402
from app.services.assistant import RailwayAssistantService  # noqa: E402
from app.services.knowledge.service import (  # noqa: E402
    KnowledgeService,
    cache_dir,
    dataset_dir,
)

QUERIES = [
    "Check my PNR 1234567890",
    "Where is train 12627 now?",
    "What is the refund rule for a cancelled train?",
    "Does NDLS have a waiting room?",
    "Fire in my coach, what should I do?",
    "I want to file a complaint about a dirty coach",
    "What is RAC?",
    "Tatkal booking timings",
]


async def timed_chat(service, db, query: str) -> float:
    started = time.perf_counter()
    await service.chat(db, query)
    return (time.perf_counter() - started) * 1000


async def main() -> None:
    tracemalloc.start()

    started = time.perf_counter()
    knowledge = KnowledgeService(dataset_dir(), cache_dir())
    status = knowledge.status()
    load_ms = (time.perf_counter() - started) * 1000
    current, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    print("knowledge load:", round(load_ms, 1), "ms", status["cache"])
    # tracemalloc measures Python objects only (corpus, index maps). The native
    # interpreter overhead is not included.
    print("python memory after load: current", round(current / 1048576, 1), "MB peak",
          round(peak / 1048576, 1), "MB")

    service = RailwayAssistantService(orchestrator=AIOrchestrator({}))
    assert service.is_configured is False
    async with async_session_factory() as db:
        for label, enabled in (("enabled", True), ("disabled", False)):
            settings.KNOWLEDGE_ENABLED = enabled
            # The service caches the loaded corpus; disabling only skips enrichment.
            for query in QUERIES:
                await timed_chat(service, db, query)
            timings = []
            for _ in range(6):
                for query in QUERIES:
                    timings.append(await timed_chat(service, db, query))
            timings.sort()
            print(
                f"chat {label:8s}: median {statistics.median(timings):6.1f} ms, "
                f"p95 {timings[int(len(timings) * 0.95) - 1]:6.1f} ms"
            )
        settings.KNOWLEDGE_ENABLED = True

    # Retrieval only.
    timings = []
    for _ in range(60):
        for query in QUERIES:
            started = time.perf_counter()
            knowledge.rules(query, limit=2)
            knowledge.safety(query, limit=2)
            knowledge.glossary(query, limit=2)
            knowledge.classify_complaint(query)
            knowledge.suggest_intent(query)
            timings.append((time.perf_counter() - started) * 1000)
    timings.sort()
    print(
        f"retrieval bundle: median {statistics.median(timings):.2f} ms, "
        f"p95 {timings[int(len(timings) * 0.95) - 1]:.2f} ms"
    )


if __name__ == "__main__":
    asyncio.run(main())
