"""Ask a running RAILSETU server a small set of live questions.

This spends a few AI-provider requests. It checks the answer language, the
routing metadata and the safety wording of a real answer.

    ./venv/Scripts/python.exe scripts/validate_live_chat.py [port]
"""
from __future__ import annotations

import json
import sys

import httpx

CASES = [
    ("Hindi", "मेरी ट्रेन 12627 कहां है अभी?"),
    ("Tamil", "ரயில் 12627 இப்போது எங்கே உள்ளது?"),
    ("Telugu", "రైలు 12627 ఇప్పుడు ఎక్కడ ఉంది?"),
    ("Code-mixed", "meri train kahan hai abhi"),
    ("Availability", "Are seats available in 2A on 12627 for tomorrow?"),
    ("Emergency", "Fire in my coach, what should I do?"),
]


def main() -> int:
    port = sys.argv[1] if len(sys.argv) > 1 else "8014"
    base = f"http://127.0.0.1:{port}"
    with httpx.Client(timeout=90) as client:
        for label, message in CASES:
            response = client.post(f"{base}/api/v1/assistant/chat", json={"message": message})
            response.raise_for_status()
            body = response.json()
            info = body.get("source_info") or {}
            print("=" * 76)
            print(f"[{label}] {message}")
            print(
                f"  intent={info.get('intent')} detected_language={info.get('language')} "
                f"provider={info.get('provider')} status={info.get('status')}"
            )
            print(f"  answer: {body['message'][:500]}")
            sources = [item.get("tool") for item in info.get("sources") or []]
            print(f"  sources={sources} decision_ms={info.get('elapsed_ms')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
