"""Normalized record types for the RAILSETU knowledge layer.

Every record keeps its source file and a verification label. Dataset text is
reference material only: it is never marked official and never overrides live
railway data.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

# Verification values used across the layer.
UNVERIFIED = "unverified_generated"
REFERENCE_ONLY = "reference_only"

KINDS = ("rule", "glossary", "safety", "complaint", "intent", "hallucination")


@dataclass
class Entry:
    """One recovered record from a dataset file."""

    kind: str
    text: str
    answer: str = ""
    language: str = "en"
    category: str = ""
    reference: str = ""
    verification: str = UNVERIFIED
    source_file: str = ""
    source_line: int = 0
    meta: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    def public(self, score: float | None = None) -> dict[str, Any]:
        """A response-safe view. Never exposes file paths beyond the file name."""
        data = {
            "kind": self.kind,
            "text": self.text,
            "answer": self.answer,
            "language": self.language,
            "category": self.category,
            "reference": self.reference or None,
            "verification": self.verification,
            "source_file": self.source_file,
        }
        if score is not None:
            data["score"] = round(score, 3)
        return data


@dataclass
class ComplaintResult:
    category: str
    confidence: float
    department: str
    urgency: str
    raw_category: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class IntentSuggestion:
    intent: str
    raw_label: str
    confidence: float
    example: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
