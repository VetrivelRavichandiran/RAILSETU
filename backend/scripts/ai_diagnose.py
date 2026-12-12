"""Live AI provider diagnostic.

Prints the models each configured provider offers and does one tiny real
request per provider, so a bad model name or a bad key is visible at once.
Keys are never printed.
"""
from __future__ import annotations

import asyncio
import json
import sys

import httpx

from app.core.config import settings


def mask(value: str) -> str:
    return f"{value[:3]}...{value[-3:]}" if len(value) > 8 else ("set" if value else "EMPTY")


async def gemini_models(client: httpx.AsyncClient) -> list[str]:
    resp = await client.get(
        f"{settings.GEMINI_BASE_URL.rstrip('/')}/v1beta/models",
        params={"key": settings.GEMINI_API_KEY},
        timeout=25,
    )
    print("gemini list status:", resp.status_code)
    if resp.status_code >= 400:
        print(resp.text[:400])
        return []
    names = [m["name"].split("/")[-1] for m in resp.json().get("models", [])]
    return names


async def gemini_one(client: httpx.AsyncClient) -> None:
    resp = await client.post(
        f"{settings.GEMINI_BASE_URL.rstrip('/')}/v1beta/models/{settings.GEMINI_MODEL}:generateContent",
        params={"key": settings.GEMINI_API_KEY},
        json={"contents": [{"role": "user", "parts": [{"text": "Say ok"}]}]},
        timeout=25,
    )
    print("gemini generate status:", resp.status_code)
    print(resp.text[:600])


async def openrouter_models(client: httpx.AsyncClient) -> list[str]:
    resp = await client.get(
        f"{settings.OPENROUTER_BASE_URL.rstrip('/')}/models",
        headers={"Authorization": f"Bearer {settings.OPENROUTER_API_KEY}"},
        timeout=25,
    )
    print("openrouter list status:", resp.status_code)
    if resp.status_code >= 400:
        print(resp.text[:400])
        return []
    return [m["id"] for m in resp.json().get("data", [])]


async def openrouter_one(client: httpx.AsyncClient) -> None:
    resp = await client.post(
        f"{settings.OPENROUTER_BASE_URL.rstrip('/')}/chat/completions",
        headers={
            "Authorization": f"Bearer {settings.OPENROUTER_API_KEY}",
            "Content-Type": "application/json",
        },
        json={
            "model": settings.OPENROUTER_MODEL,
            "messages": [{"role": "user", "content": "Say ok"}],
            "max_tokens": 8,
        },
        timeout=30,
    )
    print("openrouter chat status:", resp.status_code)
    print(resp.text[:600])


async def cloudflare_one(client: httpx.AsyncClient) -> None:
    resp = await client.post(
        f"{settings.CLOUDFLARE_BASE_URL.rstrip('/')}/accounts/{settings.CLOUDFLARE_ACCOUNT_ID}/ai/v1/chat/completions",
        headers={
            "Authorization": f"Bearer {settings.CLOUDFLARE_API_TOKEN}",
            "Content-Type": "application/json",
        },
        json={
            "model": settings.CLOUDFLARE_MODEL,
            "messages": [{"role": "user", "content": "Say ok"}],
            "max_tokens": 8,
        },
        timeout=30,
    )
    print("cloudflare chat status:", resp.status_code)
    print(resp.text[:600])


async def main() -> None:
    print("gemini key:", mask(settings.GEMINI_API_KEY), "model:", settings.GEMINI_MODEL)
    print("cf token:", mask(settings.CLOUDFLARE_API_TOKEN), "account:", mask(settings.CLOUDFLARE_ACCOUNT_ID), "model:", settings.CLOUDFLARE_MODEL)
    print("openrouter key:", mask(settings.OPENROUTER_API_KEY), "model:", settings.OPENROUTER_MODEL)
    print()

    async with httpx.AsyncClient() as client:
        if settings.GEMINI_API_KEY:
            names = await gemini_models(client)
            flash = [n for n in names if "flash" in n]
            print("gemini flash models:", flash[:20])
            await gemini_one(client)
            print()
        if settings.OPENROUTER_API_KEY:
            names = await openrouter_models(client)
            print("openrouter model count:", len(names))
            print("openrouter matches for configured model:", [n for n in names if n == settings.OPENROUTER_MODEL])
            free = [n for n in names if n.endswith(":free")][:25]
            print("openrouter free models sample:", free)
            await openrouter_one(client)
            print()
        if settings.CLOUDFLARE_API_TOKEN and settings.CLOUDFLARE_ACCOUNT_ID:
            await cloudflare_one(client)


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
