"""Fire concurrent knowledge and chat requests at the ASGI app, with no AI key.

    ./venv/Scripts/python.exe scripts/measure_concurrency.py
"""
from __future__ import annotations

import asyncio
import os
import statistics
import sys
import time
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

for key in (
    "GEMINI_API_KEY", "CLOUDFLARE_API_TOKEN", "CLOUDFLARE_ACCOUNT_ID",
    "OPENROUTER_API_KEY", "OPENAI_API_KEY", "RAILRADAR_API_KEY",
    "PNR_API_KEY", "PNR_API_URL", "TAVILY_API_KEY",
):
    os.environ[key] = ""

from httpx import ASGITransport, AsyncClient  # noqa: E402

from app.main import app  # noqa: E402


async def main() -> None:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test", timeout=30) as client:
        await client.get("/api/v1/knowledge/status")

        started = time.perf_counter()
        searches = await asyncio.gather(
            *[
                client.get("/api/v1/knowledge/search", params={"q": query})
                for query in (
                    ["refund for cancelled train", "tatkal booking", "wheelchair help",
                     "fire in coach", "luggage rule"] * 4
                )
            ]
        )
        search_ms = (time.perf_counter() - started) * 1000
        codes = {response.status_code for response in searches}
        print(f"20 concurrent searches: {search_ms:.0f} ms, codes={sorted(codes)}")

        started = time.perf_counter()
        chats = await asyncio.gather(
            *[
                client.post("/api/v1/assistant/chat", json={"message": message})
                for message in ["What is RAC?", "Fire in my coach", "Check PNR 1234567890",
                                "Refund for cancelled train", "Does NDLS have a waiting room?"] * 2
            ]
        )
        chat_ms = (time.perf_counter() - started) * 1000
        chat_codes = {response.status_code for response in chats}
        print(f"10 concurrent chats:    {chat_ms:.0f} ms, codes={sorted(chat_codes)}")
        print("sample answer:", chats[0].json()["message"][:120].replace("\n", " "))

        latencies = []
        for _ in range(20):
            begin = time.perf_counter()
            response = await client.get("/api/v1/knowledge/status")
            latencies.append((time.perf_counter() - begin) * 1000)
            assert response.status_code == 200
        latencies.sort()
        print(
            f"status endpoint: median {statistics.median(latencies):.1f} ms, "
            f"p95 {latencies[-2]:.1f} ms"
        )


if __name__ == "__main__":
    asyncio.run(main())
