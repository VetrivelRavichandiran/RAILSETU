"""Phase 9: Community Intelligence endpoints.

Passenger-generated information platform with:
- Report creation, listing, and retrieval
- Voting (upvote, confirm, dispute)
- Moderation (admin only)
- Trust scoring
- Spam protection
"""
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, Query, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from app.models import get_db, User
from app.api.dependencies import get_current_user
from app.services.community import get_community_service, VALID_CATEGORIES
from app.services.seed_data import ensure_seed_data

router = APIRouter(prefix="/community", tags=["community"])


@router.get("/categories")
async def get_report_categories():
    """Get valid report categories."""
    return {"categories": VALID_CATEGORIES}


@router.post("/reports", status_code=201)
async def create_report(
    train_number: str | None = None,
    station_code: str | None = None,
    category: str = Query(..., description="Report category"),
    title: str = Query(..., min_length=5, max_length=255, description="Report title"),
    description: str | None = Query(None, max_length=2000, description="Report description"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Create a new community report.

    - Must specify either train_number or station_code
    - Category must be one of the valid categories
    - Title must be 5-255 characters
    - Spam protection prevents duplicate reports within 1 hour
    """
    if not train_number and not station_code:
        raise HTTPException(
            status_code=400,
            detail="Must specify either train_number or station_code",
        )

    await ensure_seed_data(db)
    service = get_community_service()
    report = await service.create_report(
        db, current_user, train_number, station_code,
        category, title, description,
    )
    if report is None:
        raise HTTPException(
            status_code=400,
            detail="Invalid report data or duplicate report detected",
        )
    return report


@router.get("/reports")
async def list_reports(
    train_number: str | None = None,
    station_code: str | None = None,
    category: str | None = None,
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db),
    current_user: User | None = Depends(get_current_user, use_cache=False),
):
    """List community reports with optional filters.

    Reports are ordered by upvotes (desc) then recency.
    """
    service = get_community_service()
    result = await service.list_reports(
        db, train_number, station_code, category,
        limit, offset, current_user.id if current_user else None,
    )
    return result


@router.get("/reports/{report_id}")
async def get_report(
    report_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User | None = Depends(get_current_user, use_cache=False),
):
    """Get a single report by ID."""
    service = get_community_service()
    report = await service.get_report(db, report_id, current_user.id if current_user else None)
    if not report:
        raise HTTPException(status_code=404, detail="Report not found")
    return report


@router.post("/reports/{report_id}/vote")
async def vote_on_report(
    report_id: int,
    vote_type: str = Query(..., description="upvote, confirm, or dispute"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Vote on a community report.

    - upvote: Increase report visibility
    - confirm: Mark report as verified
    - dispute: Challenge report accuracy

    Each user can vote once per report. Changing vote type replaces the previous vote.
    Cannot vote on own report.
    """
    service = get_community_service()
    result = await service.vote(db, current_user, report_id, vote_type)
    if result is None:
        raise HTTPException(
            status_code=400,
            detail="Invalid vote type or cannot vote on own report",
        )
    return result


@router.post("/reports/{report_id}/moderate")
async def moderate_report(
    report_id: int,
    action: str = Query(..., description="approve, reject, edit, or remove"),
    reason: str | None = Query(None, max_length=500),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Moderate a community report (admin only).

    - approve: Mark as reviewed and approved
    - reject: Mark as reviewed but rejected
    - edit: Mark as edited by moderator
    - remove: Expire/remove the report
    """
    if current_user.role.value != "admin":
        raise HTTPException(
            status_code=403,
            detail="Admin access required for moderation",
        )

    service = get_community_service()
    success = await service.moderate(db, current_user, report_id, action, reason)
    if not success:
        raise HTTPException(status_code=404, detail="Report not found")
    return {"status": "ok", "action": action, "report_id": report_id}


@router.get("/trust/{user_id}")
async def get_trust_score(
    user_id: int,
    db: AsyncSession = Depends(get_db),
):
    """Get trust score for a user."""
    service = get_community_service()
    result = await service.get_user_trust_score(db, user_id)
    if not result:
        raise HTTPException(status_code=404, detail="User not found")
    return result


@router.post("/trust/recalculate")
async def recalculate_trust_scores(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Recalculate trust scores for all users (admin only)."""
    if current_user.role.value != "admin":
        raise HTTPException(
            status_code=403,
            detail="Admin access required",
        )
    service = get_community_service()
    count = await service.recalculate_trust_scores(db)
    return {"status": "ok", "users_updated": count}


@router.post("/reports/expire")
async def expire_old_reports(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Expire reports past their expiration date (admin only)."""
    if current_user.role.value != "admin":
        raise HTTPException(
            status_code=403,
            detail="Admin access required",
        )
    service = get_community_service()
    count = await service.expire_old_reports(db)
    return {"status": "ok", "reports_expired": count}
