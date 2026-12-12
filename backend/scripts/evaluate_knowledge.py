"""Offline evaluation of the RAILSETU knowledge layer.

Measures what the layer can actually do, on its own records. It does not call
any AI provider and does not expose evaluation data to passengers.

    ./venv/Scripts/python.exe scripts/evaluate_knowledge.py
"""
from __future__ import annotations

import json
import random
import statistics
import sys
import time
from collections import Counter
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

from app.services.ai.intent import detect_intent  # noqa: E402
from app.services.knowledge.extract import (  # noqa: E402
    OFF_TOPIC_RE,
    REJECT_RE,
)
from app.services.knowledge.retrieval import (  # noqa: E402
    NaiveBayesClassifier,
    NearestIntentIndex,
)
from app.services.knowledge.service import (  # noqa: E402
    KnowledgeService,
    cache_dir,
    dataset_dir,
)

SEED = 7


def split(items: list, ratio: float = 0.8) -> tuple[list, list]:
    shuffled = list(items)
    random.Random(SEED).shuffle(shuffled)
    cut = int(len(shuffled) * ratio)
    return shuffled[:cut], shuffled[cut:]


def main() -> int:
    started = time.perf_counter()
    service = KnowledgeService(dataset_dir(), cache_dir())
    status = service.status()
    if not status["available"]:
        print(json.dumps(status, indent=2))
        print("knowledge layer is not available: nothing to evaluate")
        return 2

    report: dict = {"status": status, "metrics": {}}
    metrics = report["metrics"]

    # ---- intent classification ----
    intent_entries = service.entries("intent")
    train, test = split(intent_entries)
    index = NearestIntentIndex(train)
    correct = rules_correct = 0
    for entry in test:
        suggestion = index.suggest(entry.text, threshold=0.0)
        predicted = suggestion.intent if suggestion else "general"
        correct += predicted == entry.category
        rules_correct += detect_intent(entry.text).name == entry.category
    def near_duplicates(train_entries, test_entries, threshold: float = 0.8) -> int:
        """Test items that are almost the same text as a training item."""
        from app.services.knowledge.retrieval import tokenize

        train_sets = [set(tokenize(item.text)) for item in train_entries]
        count = 0
        for item in test_entries:
            current = set(tokenize(item.text))
            if not current:
                continue
            for other in train_sets:
                union = current | other
                if union and len(current & other) / len(union) >= threshold:
                    count += 1
                    break
        return count

    labels_in_test = [entry.category for entry in test]
    majority = max(Counter(labels_in_test).values()) / max(1, len(test))
    metrics["intent"] = {
        "examples": len(intent_entries),
        "test_examples": len(test),
        "classes": len({entry.category for entry in intent_entries}),
        "largest_class_share": round(
            max(Counter(entry.category for entry in intent_entries).values())
            / max(1, len(intent_entries)),
            3,
        ),
        "majority_baseline": round(majority, 3),
        "dataset_classifier_accuracy": round(correct / max(1, len(test)), 3),
        "rules_only_accuracy": round(rules_correct / max(1, len(test)), 3),
        "near_duplicate_test_items": near_duplicates(train, test),
    }

    # ---- glossary retrieval ----
    glossary = service.entries("glossary")
    sample = random.Random(SEED).sample(glossary, min(200, len(glossary)))
    hits = 0
    for entry in sample:
        matches = service.glossary(entry.text, limit=1)
        if matches and matches[0][0].text.strip().lower() == entry.text.strip().lower():
            hits += 1
    metrics["glossary"] = {
        "terms": len(glossary),
        "tested": len(sample),
        "top1_accuracy": round(hits / max(1, len(sample)), 3),
    }

    # ---- rules and safety retrieval ----
    def self_recall(entries, search, limit=3) -> dict:
        sample = random.Random(SEED).sample(entries, min(150, len(entries)))
        hits = 0
        for entry in sample:
            found = [item[0] for item in search(entry.text, limit=limit)]
            hits += any(
                item.source_file == entry.source_file
                and item.source_line == entry.source_line
                and item.text == entry.text
                for item in found
            )
        return {"records": len(entries), "tested": len(sample), "recall_at_3": round(hits / max(1, len(sample)), 3)}

    # Self-retrieval proves the index contains every record; it is not an
    # answer-quality score. Paraphrased questions are not measured here.
    metrics["rules_retrieval"] = self_recall(service.entries("rule"), service.rules)
    metrics["safety_retrieval"] = self_recall(service.entries("safety"), service.safety)

    # ---- complaint classification ----
    complaints = service.entries("complaint")
    train, test = split(complaints)
    classifier = NaiveBayesClassifier(train)
    labels = {entry.category for entry in complaints}
    correct = 0
    valid = 0
    for entry in test:
        predicted, _confidence = classifier.predict(entry.text)
        correct += predicted == entry.category
        valid += predicted in labels
    complaint_test_labels = [entry.category for entry in test]
    complaint_majority = (
        max(Counter(complaint_test_labels).values()) / max(1, len(test))
        if complaint_test_labels
        else 0
    )
    metrics["complaint"] = {
        "records": len(complaints),
        "categories": len(labels),
        "largest_class_share": round(
            max(Counter(entry.category for entry in complaints).values())
            / max(1, len(complaints)),
            3,
        ),
        "test_records": len(test),
        "majority_baseline": round(complaint_majority, 3),
        "accuracy": round(correct / max(1, len(test)), 3),
        "valid_label_rate": round(valid / max(1, len(test)), 3),
        "near_duplicate_test_items": near_duplicates(train, test),
    }

    # ---- data quality gates ----
    unsafe = 0
    off_topic = 0
    for kind in ("rule", "glossary", "safety", "complaint", "intent", "hallucination"):
        for entry in service.entries(kind):
            blob = entry.text + " " + entry.answer
            unsafe += bool(REJECT_RE.search(blob))
            off_topic += bool(OFF_TOPIC_RE.search(blob))
    hallucination = service.entries("hallucination")
    metrics["quality"] = {
        "unsafe_records": unsafe,
        "off_topic_records": off_topic,
        "rejected_source_records": status["records_rejected"],
        "hallucination_cases": len(hallucination),
        "hallucination_cases_with_misleading_claim": sum(
            1 for entry in hallucination if entry.meta.get("misleading_response")
        ),
    }

    # ---- latency ----
    queries = [
        "What is RAC?",
        "Can I carry an oxygen cylinder?",
        "refund for cancelled train",
        "fire in the coach",
        "wheelchair assistance at the station",
        "tatkal booking rules",
        "AC coach is dirty",
        "bag chori ho gaya",
    ]
    timings = []
    for _ in range(40):
        for query in queries:
            begin = time.perf_counter()
            service.rules(query, limit=2)
            service.safety(query, limit=2)
            service.glossary(query, limit=2)
            service.classify_complaint(query)
            service.suggest_intent(query)
            timings.append((time.perf_counter() - begin) * 1000)
    timings.sort()
    metrics["latency_ms"] = {
        "lookups": len(timings),
        "median": round(statistics.median(timings), 2),
        "p95": round(timings[int(len(timings) * 0.95) - 1], 2),
        "max": round(timings[-1], 2),
    }

    report["evaluation_seconds"] = round(time.perf_counter() - started, 2)
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
