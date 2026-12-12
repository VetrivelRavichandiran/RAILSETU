"""Measure real RAILSETU AI latency against the configured providers.

Run from the backend folder:

    ./venv/Scripts/python.exe scripts/time_assistant.py

It prints the first-token time and the total time for a few questions. It uses
the real provider keys from .env and never prints a key.
"""
import asyncio
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.models import async_session_factory  # noqa: E402
from app.services.assistant import get_assistant_service  # noqa: E402


QUESTIONS = [
    "Where is train 12627 now?",
    "Tell me about train 12951",
    "Find trains from NDLS to HWH",
    "Explain RAC and waiting list",
]


async def run() -> None:
    service = get_assistant_service()
    print("providers:", [p.name for p in service.orchestrator.configured_providers])
    async with async_session_factory() as session:
        for question in QUESTIONS:
            started = time.perf_counter()
            first_chunk_at = None
            answer = ""
            async for event in service.stream_chat(session, question):
                if event.get("type") == "delta" and first_chunk_at is None:
                    first_chunk_at = time.perf_counter() - started
                if event.get("type") == "done":
                    answer = event.get("message") or ""
                    info = event.get("source_info") or {}
                    provider = info.get("provider")
                    elapsed = info.get("elapsed_ms")
            total = time.perf_counter() - started
            print(
                f"\nQ: {question}\n"
                f"  provider={provider} first_token={first_chunk_at and round(first_chunk_at, 2)}s "
                f"total={round(total, 2)}s server={elapsed}ms chars={len(answer)}"
            )
            print("  " + answer.replace("\n", "\n  ")[:400])


if __name__ == "__main__":
    asyncio.run(run())
