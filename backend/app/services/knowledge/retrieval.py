"""Lightweight retrieval for the RAILSETU knowledge layer.

No vector database and no embedding service: a BM25 index over a few thousand
short records, a term index for the glossary, a nearest-example intent matcher
and a small Naive Bayes complaint classifier. All of it is built once from the
compiled corpus and kept in memory.
"""
from __future__ import annotations

import math
import re
from collections import Counter, defaultdict
from typing import Iterable, Optional

from app.services.knowledge.types import ComplaintResult, Entry, IntentSuggestion

TOKEN_RE = re.compile(r"[0-9a-z\u0900-\u0DFF]{2,}")

STOPWORDS = {
    "the", "a", "an", "is", "are", "was", "were", "be", "been", "to", "of", "in",
    "on", "at", "for", "from", "and", "or", "if", "it", "this", "that", "with",
    "as", "by", "my", "me", "i", "we", "you", "your", "can", "do", "does", "how",
    "what", "when", "where", "which", "who", "will", "would", "should", "there",
    "have", "has", "not", "about", "please", "tell", "want", "need", "any",
    "kya", "hai", "ho", "ka", "ki", "ke", "mein", "main", "aur", "se", "ko",
}


def tokenize(text: str) -> list[str]:
    lowered = (text or "").lower()
    tokens = [token for token in TOKEN_RE.findall(lowered) if token not in STOPWORDS]
    # Bigrams help English and romanized code-mixed queries without a stemmer.
    bigrams = [
        f"{tokens[index]}_{tokens[index + 1]}"
        for index in range(len(tokens) - 1)
        if tokens[index].isascii() and tokens[index + 1].isascii()
    ]
    return tokens + bigrams


class BM25:
    """Okapi BM25 with a small in-memory inverted index."""

    def __init__(self, entries: Iterable[Entry], answer_chars: int = 400) -> None:
        self.entries: list[Entry] = list(entries)
        self.frequencies: list[Counter] = []
        self.lengths: list[int] = []
        self.postings: dict[str, list[tuple[int, int]]] = defaultdict(list)
        for index, entry in enumerate(self.entries):
            # The question is the best signal: index it twice so a long answer
            # cannot outrank a record that actually asks the same thing.
            tokens = tokenize(entry.text) * 2 + tokenize(entry.answer[:answer_chars])
            counts = Counter(tokens)
            self.frequencies.append(counts)
            self.lengths.append(sum(counts.values()) or 1)
            for token, count in counts.items():
                self.postings[token].append((index, count))
        self.total = max(1, len(self.entries))
        self.average_length = (
            sum(self.lengths) / self.total if self.entries else 1.0
        )
        self.idf = {
            token: math.log(
                1 + (self.total - len(items) + 0.5) / (len(items) + 0.5)
            )
            for token, items in self.postings.items()
        }

    def __len__(self) -> int:
        return len(self.entries)

    def search(
        self, query: str, limit: int = 3, min_score: float = 0.8
    ) -> list[tuple[Entry, float]]:
        tokens = tokenize(query)
        if not tokens or not self.entries:
            return []
        scores: dict[int, float] = defaultdict(float)
        k1, b = 1.2, 0.75
        for token in set(tokens):
            idf = self.idf.get(token)
            if idf is None:
                continue
            for index, count in self.postings[token]:
                length_norm = k1 * (
                    1 - b + b * (self.lengths[index] / self.average_length)
                )
                scores[index] += idf * (count * (k1 + 1)) / (count + length_norm)
        ranked = sorted(scores.items(), key=lambda item: item[1], reverse=True)
        return [
            (self.entries[index], score)
            for index, score in ranked[:limit]
            if score >= min_score
        ]


class GlossaryIndex:
    """Exact and substring term lookup over the glossary records."""

    def __init__(self, entries: Iterable[Entry]) -> None:
        self.entries = list(entries)
        self.by_term: dict[str, Entry] = {}
        for entry in self.entries:
            self.by_term.setdefault(entry.text.strip().lower(), entry)
        # Longest phrase first. On a tie, an English entry wins: an English
        # query must not receive a Telugu or Tamil duplicate of the same term.
        self.phrases: list[tuple[str, Entry]] = sorted(
            (
                (phrase, entry)
                for entry in self.entries
                for phrase in self._phrases(entry)
            ),
            key=lambda item: (len(item[0]), item[1].language == "en"),
            reverse=True,
        )
        self.bm25 = BM25(self.entries, answer_chars=200)

    @staticmethod
    def _phrases(entry: Entry) -> list[str]:
        phrases = [entry.text.strip().lower()]
        aliases = str(entry.meta.get("aliases") or "")
        for alias in aliases.split(","):
            alias = alias.strip().lower()
            if 2 <= len(alias) <= 60:
                phrases.append(alias)
        full_form = str(entry.meta.get("full_form") or "").strip().lower()
        if full_form:
            phrases.append(full_form)
        return [phrase for phrase in set(phrases) if phrase]

    def lookup(self, query: str, limit: int = 2) -> list[tuple[Entry, float]]:
        text = f" {(query or '').lower()} "
        if not text.strip():
            return []
        found: list[tuple[Entry, float]] = []
        used: set[int] = set()
        used_terms: set[str] = set()
        for phrase, entry in self.phrases:
            if len(found) >= limit:
                break
            term = entry.text.strip().lower()
            if id(entry) in used or term in used_terms:
                continue
            if phrase in text or (len(phrase) >= 4 and phrase in text.replace(" ", "")):
                found.append((entry, 1.0))
                used.add(id(entry))
                used_terms.add(term)
        if len(found) < limit:
            for entry, score in self.bm25.search(query, limit=limit, min_score=1.4):
                if len(found) >= limit:
                    break
                term = entry.text.strip().lower()
                if id(entry) in used or term in used_terms:
                    continue
                found.append((entry, min(0.7, score / 4)))
                used.add(id(entry))
                used_terms.add(term)
        return found


class NearestIntentIndex:
    """Nearest labelled example, used only to fill a low-confidence intent."""

    def __init__(self, entries: Iterable[Entry]) -> None:
        self.entries = list(entries)
        self.vectors: list[dict[str, float]] = []
        self.document_frequency: Counter = Counter()
        tokenized = [tokenize(entry.text) for entry in self.entries]
        for tokens in tokenized:
            self.document_frequency.update(set(tokens))
        self.total = max(1, len(tokenized))
        for tokens in tokenized:
            counts = Counter(tokens)
            length = math.sqrt(sum(value * value for value in counts.values())) or 1.0
            self.vectors.append(
                {
                    token: (count / length)
                    * math.log(1 + self.total / (1 + self.document_frequency[token]))
                    for token, count in counts.items()
                }
            )

    def __len__(self) -> int:
        return len(self.entries)

    def suggest(self, text: str, threshold: float = 0.42) -> Optional[IntentSuggestion]:
        tokens = tokenize(text)
        if not tokens or not self.entries:
            return None
        counts = Counter(tokens)
        length = math.sqrt(sum(value * value for value in counts.values())) or 1.0
        query = {
            token: (count / length)
            * math.log(1 + self.total / (1 + self.document_frequency[token]))
            for token, count in counts.items()
        }
        best_index = -1
        best_score = 0.0
        for index, vector in enumerate(self.vectors):
            score = sum(
                weight * vector.get(token, 0.0) for token, weight in query.items()
            )
            if score > best_score:
                best_score = score
                best_index = index
        if best_index < 0 or best_score < threshold:
            return None
        entry = self.entries[best_index]
        return IntentSuggestion(
            intent=entry.category,
            raw_label=str(entry.meta.get("raw_label") or ""),
            confidence=round(min(0.9, best_score), 2),
            example=entry.text,
        )


class NaiveBayesClassifier:
    """Multinomial Naive Bayes over tokens. Small, deterministic, explainable."""

    def __init__(self, entries: Iterable[Entry]) -> None:
        self.entries = list(entries)
        self.class_counts: Counter = Counter()
        self.token_counts: dict[str, Counter] = defaultdict(Counter)
        self.vocabulary: set[str] = set()
        for entry in self.entries:
            label = entry.category
            self.class_counts[label] += 1
            counts = Counter(tokenize(entry.text + " " + str(entry.meta.get("raw_category", ""))))
            self.token_counts[label].update(counts)
            self.vocabulary.update(counts)
        self.classes = list(self.class_counts)

    def __len__(self) -> int:
        return len(self.entries)

    def predict(self, text: str) -> tuple[str, float]:
        if not self.classes:
            return "other", 0.0
        tokens = tokenize(text) or ["unknowntoken"]
        total_docs = sum(self.class_counts.values())
        vocabulary_size = max(1, len(self.vocabulary))
        scores: dict[str, float] = {}
        for label in self.classes:
            score = math.log(self.class_counts[label] / total_docs)
            totals = sum(self.token_counts[label].values()) + vocabulary_size
            counts = self.token_counts[label]
            for token in tokens:
                score += math.log((counts[token] + 1) / totals)
            scores[label] = score
        best = max(scores, key=scores.get)
        peak = scores[best]
        denominator = sum(math.exp(value - peak) for value in scores.values())
        confidence = 1 / denominator if denominator else 0.0
        return best, round(confidence, 2)


def rule_based_complaint(text: str) -> ComplaintResult:
    from app.services.knowledge.extract import (
        COMPLAINT_DEPARTMENTS,
        canonical_complaint,
    )

    lowered = (text or "").lower()
    family = canonical_complaint("", lowered)
    urgency = (
        "high"
        if family in {"safety", "accessibility"}
        or any(word in lowered for word in ("urgent", "emergency", "harass", "unsafe"))
        else "medium"
    )
    return ComplaintResult(
        category=family,
        confidence=0.35 if family != "other" else 0.2,
        department=COMPLAINT_DEPARTMENTS.get(family, COMPLAINT_DEPARTMENTS["other"]),
        urgency=urgency,
        raw_category="",
    )
