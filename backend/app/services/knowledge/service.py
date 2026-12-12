"""Knowledge service: compile once, cache, and serve lookups.

The dataset folder holds about 210 MB of raw generation output. It is compiled
into one small gzip file, keyed by the source file size and modification time.
A request never reads the raw JSONL files and never parses them twice.

If the folder is missing, a file is malformed, or the build fails, the service
reports itself unavailable and every caller falls back to the existing
assistant. It never raises into a chat request.
"""
from __future__ import annotations

import asyncio
import gzip
import hashlib
import json
import logging
import os
import tempfile
import threading
import time
from pathlib import Path
from typing import Any, Optional

from app.core.config import settings
from app.services.knowledge.extract import COMPILER_VERSION, compile_datasets
from app.services.knowledge.retrieval import (
    BM25,
    GlossaryIndex,
    NaiveBayesClassifier,
    NearestIntentIndex,
    rule_based_complaint,
)
from app.services.knowledge.types import (
    ComplaintResult,
    Entry,
    IntentSuggestion,
    UNVERIFIED,
)

logger = logging.getLogger("railsetu.knowledge")

BACKEND_DIR = Path(__file__).resolve().parents[3]
REPO_DIR = BACKEND_DIR.parent


def dataset_dir() -> Path:
    configured = (settings.KNOWLEDGE_DATASET_DIR or "").strip()
    if configured:
        path = Path(configured)
        return path if path.is_absolute() else (BACKEND_DIR / path)
    return REPO_DIR / "datasets"


def cache_dir() -> Path:
    configured = (settings.KNOWLEDGE_CACHE_DIR or "").strip()
    if configured:
        path = Path(configured)
        return path if path.is_absolute() else (BACKEND_DIR / path)
    return BACKEND_DIR / "data" / "knowledge"


def _signature(directory: Path) -> str:
    parts = [COMPILER_VERSION]
    for name in sorted(p.name for p in directory.glob("*.jsonl")):
        stat = (directory / name).stat()
        parts.append(f"{name}:{stat.st_size}:{stat.st_mtime_ns}")
    return hashlib.sha1("|".join(parts).encode("utf-8")).hexdigest()


class KnowledgeService:
    def __init__(self, source_dir: Optional[Path] = None, cache: Optional[Path] = None):
        self.source_dir = Path(source_dir) if source_dir else dataset_dir()
        self.cache_path = Path(cache) if cache else cache_dir()
        self._lock = threading.Lock()
        self._loaded = False
        self._loading: Optional[asyncio.Future] = None
        self._error: Optional[str] = None
        self._corpus: dict[str, Any] = {}
        self._rules: Optional[BM25] = None
        self._safety: Optional[BM25] = None
        self._glossary: Optional[GlossaryIndex] = None
        self._intents: Optional[NearestIntentIndex] = None
        self._complaints: Optional[NaiveBayesClassifier] = None
        self.load_ms = 0
        self.cache_state = "none"

    # ---- loading ----
    @property
    def available(self) -> bool:
        if not settings.KNOWLEDGE_ENABLED:
            return False
        self._ensure_sync()
        return bool(self._corpus.get("entries")) and self._error is None

    def _ensure_sync(self) -> None:
        if self._loaded:
            return
        with self._lock:
            if self._loaded:
                return
            started = time.perf_counter()
            try:
                self._build_or_load()
            except Exception as exc:  # noqa: BLE001 - never break a request
                self._error = f"{type(exc).__name__}: knowledge layer unavailable"
                logger.warning("Knowledge layer disabled: %s", self._error)
                self._corpus = {}
            finally:
                self._loaded = True
                self.load_ms = int((time.perf_counter() - started) * 1000)

    async def ensure_loaded(self) -> "KnowledgeService":
        if self._loaded or not settings.KNOWLEDGE_ENABLED:
            self._ensure_sync()
            return self
        if self._loading is not None:
            # A first load is already running in a worker thread: wait for it
            # instead of starting a second build or reporting unavailable.
            try:
                await asyncio.shield(self._loading)
            except Exception:  # noqa: BLE001
                pass
            return self
        self._loading = asyncio.get_running_loop().create_future()
        try:
            await asyncio.wait_for(
                asyncio.to_thread(self._ensure_sync),
                timeout=max(1.0, settings.KNOWLEDGE_LOAD_TIMEOUT_SECONDS),
            )
        except asyncio.TimeoutError:
            self._error = "knowledge layer load timed out"
            logger.warning("Knowledge layer load timed out")
        except Exception as exc:  # noqa: BLE001
            self._error = f"{type(exc).__name__}: knowledge layer unavailable"
            logger.warning("Knowledge layer load failed: %s", self._error)
        finally:
            if not self._loading.done():
                self._loading.set_result(None)
        return self

    def _build_or_load(self) -> None:
        if not settings.KNOWLEDGE_ENABLED:
            self._error = "knowledge layer is disabled"
            return
        if not self.source_dir.is_dir():
            self._error = "dataset folder not found"
            logger.info("Knowledge layer: dataset folder not found at %s", self.source_dir)
            return

        signature = _signature(self.source_dir)
        cached = self._read_cache(signature)
        if cached is not None:
            self._corpus = cached
            self.cache_state = "hit"
        else:
            corpus = compile_datasets(self.source_dir)
            corpus["signature"] = signature
            self._corpus = corpus
            self.cache_state = "rebuilt"
            self._write_cache(corpus)

        self._index()

    def _read_cache(self, signature: str) -> Optional[dict[str, Any]]:
        manifest_path = self.cache_path / "manifest.json"
        corpus_path = self.cache_path / "corpus.json.gz"
        if not manifest_path.is_file() or not corpus_path.is_file():
            return None
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return None
        if manifest.get("signature") != signature:
            return None
        try:
            with gzip.open(corpus_path, "rt", encoding="utf-8") as handle:
                corpus = json.load(handle)
        except (OSError, json.JSONDecodeError):
            return None
        if not isinstance(corpus.get("entries"), list):
            return None
        return corpus

    def _write_cache(self, corpus: dict[str, Any]) -> None:
        try:
            self.cache_path.mkdir(parents=True, exist_ok=True)
            handle, temp_name = tempfile.mkstemp(dir=self.cache_path, suffix=".gz")
            os.close(handle)
            with gzip.open(temp_name, "wt", encoding="utf-8", compresslevel=6) as out:
                json.dump(corpus, out, ensure_ascii=False)
            os.replace(temp_name, self.cache_path / "corpus.json.gz")
            manifest = {
                "signature": corpus.get("signature"),
                "compiler_version": corpus.get("compiler_version"),
                "built_at": corpus.get("built_at"),
                "total_entries": corpus.get("total_entries"),
            }
            (self.cache_path / "manifest.json").write_text(
                json.dumps(manifest, indent=2), encoding="utf-8"
            )
        except OSError as exc:
            # A read-only deployment still works: the corpus stays in memory.
            logger.warning("Could not write knowledge cache: %s", type(exc).__name__)

    def _index(self) -> None:
        entries = [Entry(**item) for item in self._corpus.get("entries", [])]
        self._entries = entries
        by_kind: dict[str, list[Entry]] = {
            "rule": [], "glossary": [], "safety": [], "complaint": [],
            "intent": [], "hallucination": [],
        }
        for entry in entries:
            by_kind.setdefault(entry.kind, []).append(entry)
        self._rules = BM25(by_kind["rule"]) if by_kind["rule"] else None
        self._safety = BM25(by_kind["safety"]) if by_kind["safety"] else None
        self._glossary = GlossaryIndex(by_kind["glossary"]) if by_kind["glossary"] else None
        self._intents = NearestIntentIndex(by_kind["intent"]) if by_kind["intent"] else None
        self._complaints = (
            NaiveBayesClassifier(by_kind["complaint"]) if by_kind["complaint"] else None
        )

    # ---- lookups ----
    def rules(self, query: str, limit: Optional[int] = None) -> list[tuple[Entry, float]]:
        if not self.available or self._rules is None:
            return []
        return self._rules.search(query, limit=limit or settings.KNOWLEDGE_TOP_K)

    def safety(self, query: str, limit: Optional[int] = None) -> list[tuple[Entry, float]]:
        if not self.available or self._safety is None:
            return []
        return self._safety.search(query, limit=limit or settings.KNOWLEDGE_TOP_K)

    def glossary(self, query: str, limit: int = 2) -> list[tuple[Entry, float]]:
        if not self.available or self._glossary is None:
            return []
        return self._glossary.lookup(query, limit=limit)

    def suggest_intent(self, text: str) -> Optional[IntentSuggestion]:
        if not self.available or self._intents is None:
            return None
        return self._intents.suggest(text)

    def classify_complaint(self, text: str) -> ComplaintResult:
        if not self.available or self._complaints is None or len(self._complaints) < 10:
            return rule_based_complaint(text)
        label, confidence = self._complaints.predict(text)
        from app.services.knowledge.extract import COMPLAINT_DEPARTMENTS

        lowered = (text or "").lower()
        urgency = (
            "high"
            if label in {"safety", "accessibility"}
            or any(word in lowered for word in ("urgent", "emergency", "harass", "unsafe"))
            else "medium"
        )
        if confidence < 0.25:
            return rule_based_complaint(text)
        if confidence < 0.4:
            fallback = rule_based_complaint(text)
            if fallback.category != "other":
                return fallback
        return ComplaintResult(
            category=label,
            confidence=confidence,
            department=COMPLAINT_DEPARTMENTS.get(label, COMPLAINT_DEPARTMENTS["other"]),
            urgency=urgency,
        )

    def search(self, kind: str, query: str, limit: int = 3) -> list[dict[str, Any]]:
        kind = (kind or "").strip().lower()
        if kind == "glossary":
            return [entry.public(score) for entry, score in self.glossary(query, limit)]
        if kind == "safety":
            matches = self.safety(query, limit)
        elif kind == "rules":
            matches = self.rules(query, limit)
        else:
            return []
        return [entry.public(score) for entry, score in matches]

    def entries(self, kind: str) -> list[Entry]:
        """Records of one kind. Used by the offline evaluation script."""
        if not self.available:
            return []
        return [entry for entry in getattr(self, "_entries", []) if entry.kind == kind]

    def entry_count(self, kind: str) -> int:
        return len(self.entries(kind))

    # ---- status ----
    def status(self) -> dict[str, Any]:
        self._ensure_sync()
        corpus = self._corpus or {}
        counts = {
            kind: self.entry_count(kind)
            for kind in ("rule", "glossary", "safety", "complaint", "intent", "hallucination")
        }
        rejected = sum(
            value for key, value in (corpus.get("counts") or {}).items()
            if key.startswith("rejected_")
        )
        return {
            "enabled": bool(settings.KNOWLEDGE_ENABLED),
            "available": self.available,
            "error": self._error,
            "cache": self.cache_state,
            "load_ms": self.load_ms,
            "compiled_at": corpus.get("built_at"),
            "compiler_version": corpus.get("compiler_version"),
            "dataset_files": [item.get("file") for item in corpus.get("files") or []],
            "missing_files": corpus.get("missing_files") or [],
            "records_read": sum(int(item.get("records") or 0) for item in corpus.get("files") or []),
            "records_rejected": rejected,
            "entries": counts,
            "total_entries": sum(counts.values()),
            "verification": UNVERIFIED,
            "disclaimer": (
                "Dataset content is unverified reference text. It is not official "
                "railway policy and never overrides live railway data."
            ),
        }

    def rejection_report(self) -> dict[str, Any]:
        corpus = self._corpus or {}
        return {
            "counts": corpus.get("counts") or {},
            "rejections": corpus.get("rejections") or [],
        }


_service: Optional[KnowledgeService] = None
_service_lock = threading.Lock()


def get_knowledge_service() -> KnowledgeService:
    global _service
    if _service is None:
        with _service_lock:
            if _service is None:
                _service = KnowledgeService()
    return _service


def reset_knowledge_service(service: Optional[KnowledgeService] = None) -> None:
    """Replace the singleton. Used by tests and after a dataset update."""
    global _service
    _service = service
