"""Read-only knowledge layer endpoints.

These endpoints expose the compiled reference layer for debugging and for the
complaint classifier. They never expose the raw dataset paths, internal
evaluation data or any secret.
"""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from app.services.knowledge.service import get_knowledge_service
from app.services.knowledge.types import UNVERIFIED

router = APIRouter(prefix="/knowledge", tags=["knowledge"])

DISCLAIMER = (
    "Dataset content is unverified reference text. It is not official railway "
    "policy and never overrides live railway data."
)


class ComplaintClassifyRequest(BaseModel):
    text: str = Field(..., min_length=5, max_length=1000)


@router.get("/status")
async def knowledge_status():
    """Dataset availability, compiled record counts and build time."""
    service = get_knowledge_service()
    await service.ensure_loaded()
    return service.status()


@router.get("/search")
async def knowledge_search(
    q: str = Query(..., min_length=2, max_length=300),
    kind: str = Query("rules", pattern="^(rules|glossary|safety)$"),
    limit: int = Query(3, ge=1, le=10),
):
    """Search one knowledge kind. Results always carry a verification label."""
    service = get_knowledge_service()
    await service.ensure_loaded()
    results = service.search(kind, q, limit=limit)
    return {
        "query": q,
        "kind": kind,
        "results": results,
        "count": len(results),
        "verification": UNVERIFIED,
        "disclaimer": DISCLAIMER,
    }


@router.get("/glossary")
async def knowledge_glossary(
    term: str = Query(..., min_length=1, max_length=120),
    limit: int = Query(2, ge=1, le=5),
):
    """Look up a railway term in the glossary."""
    service = get_knowledge_service()
    await service.ensure_loaded()
    results = [
        entry.public(score) for entry, score in service.glossary(term, limit=limit)
    ]
    return {
        "term": term,
        "results": results,
        "count": len(results),
        "verification": UNVERIFIED,
        "disclaimer": DISCLAIMER,
    }


@router.post("/complaints/classify")
async def classify_complaint(payload: ComplaintClassifyRequest):
    """Suggest a complaint category. Does not submit or store anything."""
    service = get_knowledge_service()
    await service.ensure_loaded()
    result = service.classify_complaint(payload.text)
    return {
        "classification": result.to_dict(),
        "suggested_route": "/community",
        "submitted": False,
        "disclaimer": DISCLAIMER,
    }


@router.get("/datasets")
async def knowledge_datasets(detail: bool = Query(False)):
    """Per-file record counts and rejection reasons. Evaluation data is excluded."""
    service = get_knowledge_service()
    await service.ensure_loaded()
    status = service.status()
    response = {
        "files": status["dataset_files"],
        "missing_files": status["missing_files"],
        "records_read": status["records_read"],
        "records_rejected": status["records_rejected"],
        "entries": status["entries"],
        "compiled_at": status["compiled_at"],
        "disclaimer": DISCLAIMER,
    }
    if detail:
        report = service.rejection_report()
        response["rejection_counts"] = {
            key: value
            for key, value in report["counts"].items()
            if key.startswith("rejected_")
        }
        response["rejection_samples"] = report["rejections"][:50]
    return response
