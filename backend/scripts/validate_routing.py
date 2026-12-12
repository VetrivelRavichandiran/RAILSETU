"""Independent routing and multilingual validation for RAILSETU.

Runs the real intent detector, the real prefetch router and the real knowledge
pipeline. Live provider keys are cleared before the app imports, so no external
API is called and no quota is spent.

    ./venv/Scripts/python.exe scripts/validate_routing.py
"""
from __future__ import annotations

import asyncio
import os
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

# Clear live integrations first: this script measures routing, not live data.
os.environ["RAILRADAR_API_KEY"] = ""
os.environ["PNR_API_URL"] = ""
os.environ["PNR_API_KEY"] = ""
os.environ["TAVILY_API_KEY"] = ""

from app.models import async_session_factory  # noqa: E402
from app.services.ai.intent import detect_intent  # noqa: E402
from app.services.assistant import RailwayAssistantService  # noqa: E402
from app.services.knowledge.pipeline import enrich  # noqa: E402
from app.services.knowledge.service import get_knowledge_service  # noqa: E402

CASES = [
    ("PNR status", "Check my PNR 1234567890"),
    ("Running status", "Where is train 12951 now?"),
    ("Schedule", "What is the schedule of train 12627?"),
    ("Route", "Show me the full route of 12627"),
    ("Platform", "Which platform does 12627 arrive at NDLS?"),
    ("Cancellation", "How do I cancel my ticket and what is the charge?"),
    ("Refund", "When will I get my refund for a cancelled train?"),
    ("Seat availability", "Are seats available in 2A on 12627 for tomorrow?"),
    ("Rules", "Can I carry a bicycle in the train?"),
    ("RAC", "Explain RAC and waiting list"),
    ("Tatkal", "Tatkal booking rules and timings"),
    ("Station facilities", "Does NDLS have a waiting room?"),
    ("Luggage with train", "What is the luggage rule for train 12627?"),
    ("Safety", "Is it safe to travel alone at night?"),
    ("Emergency", "Fire in my coach, what should I do?"),
    ("Complaint", "I want to file a complaint about a dirty coach on train 12627"),
    ("General", "Tell me about Indian Railways"),
    ("Ambiguous", "What about tomorrow?"),
    ("Accessibility", "I need wheelchair assistance at NDLS"),
]

MULTILINGUAL = [
    ("en", "Where is train 12627 now?"),
    ("en-misspelling", "wher is train 12627 now"),
    ("hi", "ट्रेन 12627 अभी कहां है?"),
    ("hi", "मेरी टिकट रद्द करने का नियम क्या है?"),
    ("hi-roman", "meri train kahan hai abhi"),
    ("ta", "ரயில் 12627 இப்போது எங்கே உள்ளது?"),
    ("ta", "என் டிக்கெட் நிலை என்ன?"),
    ("kn", "ರೈಲು 12627 ಈಗ ಎಲ್ಲಿ ಇದೆ?"),
    ("kn", "ನನ್ನ ಟಿಕೆಟ್ ರದ್ದತಿ ನಿಯಮ ಏನು?"),
    ("te", "రైలు 12627 ఇప్పుడు ఎక్కడ ఉంది?"),
    ("te", "నా టికెట్ రద్దు నియమం ఏమిటి?"),
    ("code-mixed", "Train late hai, refund milega kya?"),
    ("code-mixed", "PNR 1234567890 status sollu"),
    ("incomplete", "12627"),
    ("incomplete", "refund?"),
    ("follow-up", "Where is it now?"),
]


async def routing() -> None:
    service = get_knowledge_service()
    assistant = RailwayAssistantService(openai_api_key=None)
    print("=" * 78)
    print("ROUTING (live providers disabled)")
    print("=" * 78)
    async with async_session_factory() as db:
        for label, query in CASES:
            intent = detect_intent(query)
            context = enrich(query, intent, service)
            prefetched = await assistant._prefetch(db, intent)
            tools = [item["tool"] for item in prefetched]
            notes = len(context.notes) if context else 0
            terms = [entry.text for entry, _ in context.terms] if context else []
            safety = len(context.safety) if context else 0
            complaint = context.complaint.category if context and context.complaint else None
            top = context.notes[0][0].text[:70] if context and context.notes else ""
            print(f"\n[{label}] {query}")
            print(
                f"  intent={intent.name} conf={intent.confidence} "
                f"lang={intent.language} train={intent.train_number} pnr={intent.pnr} "
                f"codes={intent.station_codes}"
            )
            print(f"  tools={tools}")
            print(
                f"  knowledge: notes={notes} terms={terms} safety={safety} "
                f"complaint={complaint}"
            )
            if top:
                print(f"  top_note={top}")


def multilingual() -> None:
    print("\n" + "=" * 78)
    print("LANGUAGE AND INTENT")
    print("=" * 78)
    for label, query in MULTILINGUAL:
        intent = detect_intent(query)
        print(
            f"{label:14s} lang={intent.language:2s} intent={intent.name:14s} "
            f"conf={intent.confidence:.2f} train={intent.train_number or '-':6s} "
            f"pnr={intent.pnr or '-':10s} q={query}"
        )


if __name__ == "__main__":
    multilingual()
    asyncio.run(routing())
