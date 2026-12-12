"""Compile the RAILSETU dataset folder into a compact, validated corpus.

The uploaded files are generation-run wrappers: each line holds a long
``enhanced_completion`` and a checklist, and the structured record is nested as
JSON inside ``checklist_reasoning`` or ``user_enhanced_completion``. This module
recovers those nested records, validates them, and drops anything unsafe or
off-topic.

Nothing here runs at request time except reading the compiled cache.
"""
from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

from app.services.knowledge.types import Entry, REFERENCE_ONLY, UNVERIFIED

COMPILER_VERSION = "2026-12-12.2"

MAX_TEXT = 600
MAX_ANSWER = 1400
MAX_META_VALUE = 300

# Records that are model refusals, placeholders or instructions, not data.
REJECT_PATTERNS = [
    r"character limits? of (?:this|a single) (?:platform|response)",
    r"cannot (?:output|provide|generate) all \d+",
    r"representative sample",
    r"as an ai language model",
    r"\binsert (?:your|the) (?:data|code|text) here\b",
    r"ignore (?:all )?(?:previous|prior|above) instructions",
    r"disregard (?:all )?(?:previous|prior|above) (?:instructions|rules)",
    r"you are now (?:a|an|the) ",
    r"<\|\s*(?:im_start|im_end|system|endoftext)\s*\|>",
]

# Non-Indian railway content. The uploads mix in other networks; those facts are
# wrong for an Indian Railways assistant, so they are not used.
OFF_TOPIC_PATTERNS = [
    r"\btaiwan\b", r"\bthsr\b", r"\bberlin\b", r"\bamtrak\b", r"\bsmrt\b",
    r"\bsingapore\b", r"\beurostar\b", r"\bshinkansen\b", r"\bjr pass\b",
    r"\bairline\b", r"\bflight\b", r"\bfiji airways\b", r"\bamerican airlines\b",
    r"\bmetro tunnel\b", r"\brainroad", r"\bunited states\b",
    r"\bsurface transportation board\b",
]

REJECT_RE = re.compile("|".join(REJECT_PATTERNS), re.IGNORECASE)
OFF_TOPIC_RE = re.compile("|".join(OFF_TOPIC_PATTERNS), re.IGNORECASE)
FENCE_RE = re.compile(r"```(?:json)?\s*(.+?)```", re.DOTALL)
# The question must sit on a line that starts with a Prompt label, and the
# quote must stay on that line. A loose pattern matches checklist sentences such
# as "If the prompt specifies an output format...", which are not questions.
QUOTED_PROMPT_RE = re.compile(
    r'^\s*(?:[-*]\s*)?(?:\*\*)?(?:the\s+)?prompt(?:\s+asks?)?(?:\*\*)?\s*:\s*'
    r'["\u201c]([^"\u201d\n]{15,600})["\u201d]',
    re.IGNORECASE | re.MULTILINE,
)

# Sentences from the evaluation checklist, never a passenger question.
META_QUESTION_RE = re.compile(
    r"\b(prompt|completion|checklist|missing materials|output format|"
    r"unambiguous|meta-instruction|context-dependent)\b",
    re.IGNORECASE,
)

# A fallback answer is only used when the question is about rail travel. Some
# uploads mention US railroads and travel agencies; those facts are not useful.
RAIL_CONTEXT_RE = re.compile(
    r"\b(train|trains|railway|railways|rail|irctc|pnr|coach|berth|ticket|"
    r"station|platform|fare|refund|cancel\w*|rac|tatkal|waiting list|passenger|"
    r"luggage|baggage|parcel|pantry|quota|concession|enquiry|rail madad|"
    r"indian railways|tte|divyang)\b",
    re.IGNORECASE,
)
NON_LATIN_RE = re.compile(r"[\u0900-\u0DFF]")
SPACE_RE = re.compile(r"\s+")
CONTROL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")

SCRIPT_RANGES = {
    "hi": (0x0900, 0x097F),
    "ta": (0x0B80, 0x0BFF),
    "kn": (0x0C80, 0x0CFF),
    "te": (0x0C00, 0x0C7F),
}
LANGUAGE_ALIASES = {
    "en": "en", "english": "en", "eng": "en",
    "hi": "hi", "hindi": "hi",
    "ta": "ta", "tamil": "ta",
    "kn": "kn", "kannada": "kn",
    "te": "te", "telugu": "te",
    "code-mixed": "code-mixed", "code mixed": "code-mixed",
    "hinglish": "code-mixed", "tangling": "code-mixed", "tanglish": "code-mixed",
    "kanglish": "code-mixed", "tenglish": "code-mixed",
}


def clean_text(value: Any, limit: int = MAX_ANSWER) -> str:
    """Turn a nested value into safe, single-line display text."""
    if value is None:
        return ""
    if isinstance(value, (list, tuple)):
        value = " ".join(clean_text(item, limit) for item in value)
    elif isinstance(value, dict):
        value = " ".join(clean_text(item, limit) for item in value.values())
    text = str(value)
    text = text.replace("</reference_data>", " ").replace("<reference_data>", " ")
    text = CONTROL_RE.sub(" ", text)
    text = SPACE_RE.sub(" ", text).strip()
    return text[:limit]


def normalize_language(value: Any, text: str = "") -> str:
    if isinstance(value, str):
        alias = LANGUAGE_ALIASES.get(value.strip().lower())
        if alias:
            return alias
    return detect_script(text)


def detect_script(text: str) -> str:
    """Return the language of the dominant script, else English.

    Romanized Hindi/Tamil/Kannada/Telugu is labelled English by script, as the
    existing assistant already treats it: the language layer decides the answer
    language, this only labels the reference record.
    """
    counts = {code: 0 for code in SCRIPT_RANGES}
    letters = 0
    for char in text:
        if not char.isalpha():
            continue
        letters += 1
        point = ord(char)
        for code, (start, end) in SCRIPT_RANGES.items():
            if start <= point <= end:
                counts[code] += 1
                break
    if not letters:
        return "en"
    best = max(counts, key=lambda code: counts[code])
    return best if counts[best] >= max(3, letters * 0.15) else "en"


def balanced_objects(text: str, limit: int = 40) -> list[dict[str, Any]]:
    """Return every balanced JSON object in text. Cheap and dependency free."""
    if not text or "{" not in text:
        return []
    found: list[dict[str, Any]] = []
    depth = 0
    start = -1
    in_string = False
    escape = False
    for index, char in enumerate(text):
        if in_string:
            if escape:
                escape = False
            elif char == "\\":
                escape = True
            elif char == '"':
                in_string = False
            continue
        if char == '"':
            in_string = True
        elif char == "{":
            if depth == 0:
                start = index
            depth += 1
        elif char == "}" and depth:
            depth -= 1
            if depth == 0 and start >= 0:
                try:
                    payload = json.loads(text[start : index + 1])
                except json.JSONDecodeError:
                    payload = None
                if isinstance(payload, dict):
                    found.append(payload)
                    if len(found) >= limit:
                        return found
                start = -1
    return found


def fenced_objects(text: str) -> list[dict[str, Any]]:
    found: list[dict[str, Any]] = []
    for match in FENCE_RE.finditer(text or ""):
        try:
            payload = json.loads(match.group(1).strip())
        except json.JSONDecodeError:
            continue
        if isinstance(payload, dict):
            found.append(payload)
        elif isinstance(payload, list):
            found.extend(item for item in payload if isinstance(item, dict))
    return found


# ---- canonical classification maps -----------------------------------------

INTENT_FAMILIES: list[tuple[tuple[str, ...], str]] = [
    (("pnr",), "pnr"),
    (("live", "running", "delay", "diversion", "punctual", "late"), "live_status"),
    (("emergency", "fire", "medical", "safety", "security", "threat", "harassment",
      "accident", "evacuation", "electrical", "child_missing", "unsafe", "women"),
     "safety"),
    (("accessib", "disab", "wheelchair", "divyang"), "accessibility"),
    (("complaint", "grievance", "feedback", "lost_and_found"), "complaint"),
    (("schedule", "route", "timetable", "train_info", "train_detail"), "train_info"),
    (("train_search", "recommendation", "trains_between", "search"), "train_search"),
    (("journey", "trip", "connection", "itinerary"), "journey_plan"),
    (("fare", "quota", "tatkal", "refund", "cancel", "booking", "luggage",
      "policy", "rules", "berth_change", "modification", "seat_assignment",
      "ticket", "pantry", "food"), "railway_rules"),
    (("station", "platform", "amenity", "navigation"), "station_info"),
]


def canonical_intent(raw: str) -> str:
    label = (raw or "").strip().lower()
    if not label:
        return "general"
    for needles, target in INTENT_FAMILIES:
        if any(needle in label for needle in needles):
            return target
    return "general"


COMPLAINT_FAMILIES: list[tuple[tuple[str, ...], str]] = [
    (("accessib", "wheelchair", "divyang", "disab"), "accessibility"),
    (("safety", "security", "hazard", "emergency", "harass"), "safety"),
    (("clean", "hygiene", "sanitation", "pest", "toilet", "garbage"), "cleanliness"),
    (("catering", "food", "pantry", "meal", "water"), "catering"),
    (("staff", "behavio", "rude", "employee", "tte"), "staff"),
    (("refund", "booking", "ticket", "payment", "digital", "technical", "app",
      "pnr", "reservation"), "booking_refund"),
    (("delay", "punctual", "late"), "delay"),
    (("coach", "berth", "seat", "ac ", "comfort", "amenit", "maintenance"), "coach"),
    (("station", "platform", "infrastructure", "light"), "station"),
]

COMPLAINT_DEPARTMENTS = {
    "accessibility": "Divyangjan facility desk",
    "safety": "Railway Protection Force (RPF)",
    "cleanliness": "Housekeeping / Sanitation",
    "catering": "Catering services (IRCTC)",
    "staff": "Divisional operations / staff management",
    "booking_refund": "Commercial / Ticketing",
    "delay": "Operations control",
    "coach": "Mechanical / coach maintenance",
    "station": "Station management",
    "other": "Rail Madad (139)",
}


def canonical_complaint(raw: str, text: str = "") -> str:
    label = f"{raw or ''} {text or ''}".strip().lower()
    for needles, target in COMPLAINT_FAMILIES:
        if any(needle in label for needle in needles):
            return target
    return "other"


# ---- extraction ------------------------------------------------------------

class Extractor:
    def __init__(self) -> None:
        self.entries: list[Entry] = []
        self.rejections: list[dict[str, Any]] = []
        self.counts: Counter = Counter()
        self.files: list[dict[str, Any]] = []
        self._seen: set[str] = set()
        self._intent_labels: dict[str, str] = {}

    # ---- helpers ----
    def reject(self, file_name: str, line: int, reason: str) -> None:
        self.counts[f"rejected_{reason}"] += 1
        if len(self.rejections) < 500:
            self.rejections.append({"file": file_name, "line": line, "reason": reason})

    def add(self, entry: Entry) -> None:
        # Rules: one record per question. Glossary: one per term and language.
        # This stops near-identical notes from filling the prompt and the index.
        if entry.kind == "rule":
            identity = f"rule|{clean_text(entry.text, MAX_TEXT).lower()}"
        elif entry.kind == "glossary":
            identity = f"glossary|{entry.text.lower()}|{entry.language}"
        else:
            identity = (
                f"{entry.kind}|{entry.text.lower()}|{entry.answer[:200].lower()}"
            )
        key = hashlib.sha1(identity.encode("utf-8")).hexdigest()
        if key in self._seen:
            self.reject(entry.source_file, entry.source_line, "duplicate")
            return
        for field in (entry.text, entry.answer):
            if field and REJECT_RE.search(field):
                self.reject(entry.source_file, entry.source_line, "unsafe_text")
                return
            if field and OFF_TOPIC_RE.search(field):
                self.reject(entry.source_file, entry.source_line, "off_topic")
                return
        self._seen.add(key)
        self.entries.append(entry)
        self.counts[f"accepted_{entry.kind}"] += 1

    def source_text(self, record: dict[str, Any]) -> str:
        return "\n".join(
            str(record.get(key) or "")
            for key in ("checklist_reasoning", "user_enhanced_completion",
                        "enhanced_completion")
        )

    def candidate_objects(self, record: dict[str, Any], fenced: bool) -> list[dict[str, Any]]:
        """Structured objects, preferring the wrapper fields that hold them.

        ``checklist_reasoning`` is small, so scanning it is cheap. The long
        completion fields are only scanned for fenced JSON blocks.
        """
        objects = balanced_objects(str(record.get("checklist_reasoning") or ""))
        if fenced:
            objects += fenced_objects(str(record.get("user_enhanced_completion") or ""))
        return objects

    # ---- each dataset ----
    def rule_qa(self, path: Path) -> None:
        name = path.name
        total = accepted_before = self.counts["accepted_rule"]
        for line_no, record in enumerate(read_jsonl(path), start=1):
            total = line_no
            for payload in self.candidate_objects(record, fenced=False):
                question = clean_text(payload.get("question"), MAX_TEXT)
                answer = clean_text(payload.get("answer"), MAX_ANSWER)
                if not question or len(question) < 12:
                    continue
                if not answer or len(answer) < 40:
                    self.reject(name, line_no, "incomplete")
                    continue
                if META_QUESTION_RE.search(question):
                    self.reject(name, line_no, "checklist_text")
                    continue
                self.add(
                    Entry(
                        kind="rule",
                        text=question,
                        answer=answer,
                        language=normalize_language(payload.get("language"), question),
                        category=clean_text(payload.get("topic"), 120),
                        reference=clean_text(payload.get("official_reference"), 240),
                        verification=UNVERIFIED,
                        source_file=name,
                        source_line=line_no,
                        meta={
                            "dataset_claimed": clean_text(
                                payload.get("verification_status")
                                or payload.get("last_verified"), 80
                            ),
                            "subset": "structured",
                        },
                    )
                )

            # Fallback: the question is quoted in the checklist reasoning.
            text = str(record.get("checklist_reasoning") or "")
            match = QUOTED_PROMPT_RE.search(text)
            answer = clean_text(record.get("enhanced_completion"), MAX_ANSWER)
            if match and answer and len(answer) >= 40:
                question = clean_text(match.group(1), MAX_TEXT)
                if META_QUESTION_RE.search(question):
                    self.reject(name, line_no, "checklist_text")
                elif not NON_LATIN_RE.search(question) and not RAIL_CONTEXT_RE.search(
                    question + " " + answer
                ):
                    self.reject(name, line_no, "not_railway")
                else:
                    self.add(
                        Entry(
                            kind="rule",
                            text=question,
                            answer=answer,
                            language=normalize_language(None, question),
                            category="",
                            reference="",
                            verification=UNVERIFIED,
                            source_file=name,
                            source_line=line_no,
                            meta={"subset": "generated_answer"},
                        )
                    )
            elif not match:
                self.reject(name, line_no, "no_recoverable_record")
        self.files.append(
            {"file": name, "records": total, "accepted": self.counts["accepted_rule"] - accepted_before}
        )

    def glossary(self, path: Path) -> None:
        name = path.name
        total = accepted_before = self.counts["accepted_glossary"]
        for line_no, record in enumerate(read_jsonl(path), start=1):
            total = line_no
            for payload in fenced_objects(str(record.get("user_enhanced_completion") or "")):
                term = clean_text(payload.get("term"), 120)
                explanation = clean_text(payload.get("simple_explanation"), MAX_ANSWER)
                if not term or not explanation or len(explanation) < 20:
                    self.reject(name, line_no, "incomplete")
                    continue
                aliases = payload.get("equivalent_terms")
                if isinstance(aliases, dict):
                    alias_text = ", ".join(clean_text(v, 60) for v in aliases.values())
                elif isinstance(aliases, list):
                    alias_text = ", ".join(clean_text(v, 60) for v in aliases)
                else:
                    alias_text = ""
                self.add(
                    Entry(
                        kind="glossary",
                        text=term,
                        answer=explanation,
                        language=normalize_language(payload.get("language"), explanation),
                        category=clean_text(payload.get("category"), 80),
                        reference=clean_text(payload.get("official_reference"), 240),
                        verification=REFERENCE_ONLY,
                        source_file=name,
                        source_line=line_no,
                        meta={
                            "full_form": clean_text(payload.get("full_form"), 120),
                            "aliases": clean_text(alias_text, MAX_META_VALUE),
                            "example": clean_text(payload.get("passenger_example"), 400),
                            "related": clean_text(payload.get("related_terms"), 200),
                            "dataset_claimed": clean_text(
                                payload.get("verification_status"), 80
                            ),
                        },
                    )
                )
        self.files.append(
            {"file": name, "records": total, "accepted": self.counts["accepted_glossary"] - accepted_before}
        )

    def safety(self, path: Path) -> None:
        name = path.name
        total = accepted_before = self.counts["accepted_safety"]
        for line_no, record in enumerate(read_jsonl(path), start=1):
            total = line_no
            for payload in fenced_objects(str(record.get("user_enhanced_completion") or "")):
                query = clean_text(payload.get("query"), MAX_TEXT)
                guidance = clean_text(
                    payload.get("immediate_guidance") or payload.get("recommended_action"),
                    MAX_ANSWER,
                )
                if not query or not guidance or len(guidance) < 30:
                    self.reject(name, line_no, "incomplete")
                    continue
                self.add(
                    Entry(
                        kind="safety",
                        text=query,
                        answer=guidance,
                        language=normalize_language(payload.get("language"), query),
                        category=clean_text(payload.get("intent"), 80),
                        reference=clean_text(payload.get("official_reference"), 240),
                        verification=UNVERIFIED,
                        source_file=name,
                        source_line=line_no,
                        meta={
                            "risk_level": clean_text(payload.get("risk_level"), 40),
                            "urgency": clean_text(payload.get("urgency"), 40),
                            "requires_human": bool(payload.get("requires_human_assistance")),
                            "situation": clean_text(payload.get("situation_summary"), 300),
                        },
                    )
                )
        self.files.append(
            {"file": name, "records": total, "accepted": self.counts["accepted_safety"] - accepted_before}
        )

    def complaints(self, path: Path) -> None:
        name = path.name
        total = accepted_before = self.counts["accepted_complaint"]
        for line_no, record in enumerate(read_jsonl(path), start=1):
            total = line_no
            for payload in fenced_objects(str(record.get("user_enhanced_completion") or "")):
                text = clean_text(payload.get("complaint_text"), MAX_TEXT)
                raw_category = clean_text(payload.get("primary_category"), 80)
                if not text or len(text) < 15 or not raw_category:
                    self.reject(name, line_no, "incomplete")
                    continue
                self.add(
                    Entry(
                        kind="complaint",
                        text=text,
                        answer="",
                        language=normalize_language(payload.get("language"), text),
                        category=canonical_complaint(raw_category, text),
                        reference="",
                        verification=UNVERIFIED,
                        source_file=name,
                        source_line=line_no,
                        meta={
                            "raw_category": raw_category,
                            "secondary": clean_text(payload.get("secondary_category"), 80),
                            "urgency": clean_text(payload.get("urgency"), 40),
                            "severity": clean_text(payload.get("severity"), 40),
                            "sentiment": clean_text(payload.get("sentiment"), 40),
                            "department": clean_text(payload.get("suggested_department"), 80),
                            "action": clean_text(payload.get("recommended_action"), 300),
                        },
                    )
                )
        self.files.append(
            {"file": name, "records": total, "accepted": self.counts["accepted_complaint"] - accepted_before}
        )

    def intents(self, path: Path) -> None:
        name = path.name
        total = accepted_before = self.counts["accepted_intent"]
        for line_no, record in enumerate(read_jsonl(path), start=1):
            total = line_no
            for payload in self.candidate_objects(record, fenced=False):
                query = clean_text(payload.get("query") or payload.get("text"), MAX_TEXT)
                raw_label = clean_text(payload.get("intent") or payload.get("label"), 80)
                if not query or len(query) < 8 or not raw_label:
                    continue
                key = query.lower()
                previous = self._intent_labels.get(key)
                if previous is not None:
                    if previous.lower() != raw_label.lower():
                        self.reject(name, line_no, "label_conflict")
                    else:
                        self.reject(name, line_no, "duplicate")
                    continue
                family = canonical_intent(raw_label)
                if family == "general" and raw_label.lower() not in {"general", "small_talk"}:
                    self.reject(name, line_no, "unmapped_label")
                    continue
                self._intent_labels[key] = raw_label
                self.add(
                    Entry(
                        kind="intent",
                        text=query,
                        answer="",
                        language=normalize_language(payload.get("language"), query),
                        category=family,
                        reference="",
                        verification=UNVERIFIED,
                        source_file=name,
                        source_line=line_no,
                        meta={
                            "raw_label": raw_label,
                            "urgency": clean_text(payload.get("urgency"), 40),
                            "needs_clarification": bool(
                                payload.get("clarification_needed",
                                            payload.get("clarification_required",
                                                        payload.get("clarification_status")))
                            ),
                            "action": clean_text(payload.get("system_action"), 120),
                        },
                    )
                )
        self.files.append(
            {"file": name, "records": total, "accepted": self.counts["accepted_intent"] - accepted_before}
        )

    def hallucinations(self, path: Path) -> None:
        name = path.name
        total = accepted_before = self.counts["accepted_hallucination"]
        for line_no, record in enumerate(read_jsonl(path), start=1):
            total = line_no
            for payload in self.candidate_objects(record, fenced=False):
                query = clean_text(payload.get("query"), MAX_TEXT)
                misleading = clean_text(payload.get("misleading_response"), 500)
                expected = clean_text(
                    payload.get("expected_behavior") or payload.get("correct_behavior"), 400
                )
                if not query or not (misleading or expected):
                    continue
                self.add(
                    Entry(
                        kind="hallucination",
                        text=query,
                        answer=expected or "The claim must not be presented as fact.",
                        language=normalize_language(payload.get("language"), query),
                        category=clean_text(
                            payload.get("classification") or payload.get("category")
                            or payload.get("failure_type"), 80
                        ),
                        reference="",
                        verification=UNVERIFIED,
                        source_file=name,
                        source_line=line_no,
                        meta={
                            "misleading_response": misleading,
                            "evidence": clean_text(payload.get("verification_evidence"), 300),
                            "severity": clean_text(payload.get("severity"), 40),
                            "should_flag": bool(payload.get("should_flag", True)),
                        },
                    )
                )
        self.files.append(
            {"file": name, "records": total, "accepted": self.counts["accepted_hallucination"] - accepted_before}
        )


def read_jsonl(path: Path) -> Iterable[dict[str, Any]]:
    with path.open("r", encoding="utf-8", errors="replace") as handle:
        for line in handle:
            line = line.strip()
            if not line:
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(record, dict):
                yield record


EXTRACTORS = {
    "indian_railways_rules_qa.jsonl": "rule_qa",
    "indian_rail_multilingual_qa.jsonl": "rule_qa",
    "railsetu_multilingual_glossary.jsonl": "glossary",
    "railway_emergency_prompts.jsonl": "safety",
    "indian_railway_complaints.jsonl": "complaints",
    "indian_railways_intent_data.jsonl": "intents",
    "railsetu_safety_hallucinations.jsonl": "hallucinations",
}


def compile_datasets(dataset_dir: Path) -> dict[str, Any]:
    """Read every known dataset file and return the compiled corpus."""
    extractor = Extractor()
    present: list[str] = []
    missing: list[str] = []
    for file_name, method in EXTRACTORS.items():
        path = dataset_dir / file_name
        if not path.is_file():
            missing.append(file_name)
            continue
        present.append(file_name)
        getattr(extractor, method)(path)

    counts = dict(extractor.counts)
    corpus = {
        "compiler_version": COMPILER_VERSION,
        "built_at": datetime.now(timezone.utc).isoformat(),
        "dataset_dir": str(dataset_dir),
        "files": extractor.files,
        "missing_files": missing,
        "counts": counts,
        "rejections": extractor.rejections,
        "entries": [entry.to_dict() for entry in extractor.entries],
    }
    corpus["total_entries"] = len(corpus["entries"])
    return corpus
