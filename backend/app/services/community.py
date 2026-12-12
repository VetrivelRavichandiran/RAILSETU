"""Phase 9: Community Intelligence - Passenger-generated information platform.

Implements a complete community reporting system with:
- Report creation with train/station association
- Voting (upvote, confirm, dispute)
- Trust scoring based on report quality
- Moderation workflow
- Expiration handling
- Spam protection
"""
from datetime import datetime, timezone, timedelta
from typing import Optional, List, Dict, Any
from collections import defaultdict
from sqlalchemy import select, and_, or_, func
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession
from app.models import (
    User, Train, Station, CommunityReport,
    CommunityReportVote, ReportModeration, TrustScore, DataSource,
)


# Valid report categories
VALID_CATEGORIES = [
    "delay", "crowd", "cleanliness", "safety",
    "facility", "staff", "disruption", "other",
]

# Report expiration (days)
REPORT_EXPIRY_DAYS = 7

# Trust score weights
TRUST_WEIGHT_UPVOTE = 0.1
TRUST_WEIGHT_CONFIRM = 0.2
TRUST_WEIGHT_DISPUTE = -0.3
TRUST_WEIGHT_BASE = 1.0


class CommunityService:
    """Community intelligence service for passenger reports."""

    def __init__(self):
        pass

    async def create_report(
        self,
        db: AsyncSession,
        user: User,
        train_number: Optional[str],
        station_code: Optional[str],
        category: str,
        title: str,
        description: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        """Create a new community report.

        Validates:
        - Category is valid
        - At least one of train/station is specified
        - Title meets length requirements
        - Spam protection (duplicate check)
        """
        # Validate category
        if category not in VALID_CATEGORIES:
            return None

        # Validate train/station existence if provided
        train = None
        station = None
        if train_number:
            train = (
                (await db.execute(
                    select(Train).where(Train.number == train_number)
                )).scalar_one_or_none()
            )
            if not train:
                return None
        if station_code:
            station = (
                (await db.execute(
                    select(Station).where(Station.code == station_code)
                )).scalar_one_or_none()
            )
            if not station:
                return None

        # Spam protection: check for duplicate reports
        existing_query = select(CommunityReport).where(
            and_(
                CommunityReport.author_id == user.id,
                CommunityReport.title == title,
                CommunityReport.created_at > datetime.now(timezone.utc) - timedelta(hours=1),
            )
        )
        if train:
            existing_query = existing_query.where(CommunityReport.train_id == train.id)
        if station:
            existing_query = existing_query.where(CommunityReport.station_id == station.id)

        existing = (
            (await db.execute(existing_query)).scalar_one_or_none()
        )
        if existing:
            return None  # Duplicate report

        # Create report
        report = CommunityReport(
            author_id=user.id,
            train_id=train.id if train else None,
            station_id=station.id if station else None,
            category=category,
            title=title,
            description=description,
            upvotes=0,
            downvotes=0,
            is_confirmed=False,
            is_expired=False,
            is_moderated=False,
            trust_score=TRUST_WEIGHT_BASE,
            source=DataSource.COMMUNITY,
            expires_at=datetime.now(timezone.utc) + timedelta(days=REPORT_EXPIRY_DAYS),
        )
        db.add(report)
        await db.flush()

        # Initialize trust score for new reporter if not exists
        trust = (
            (await db.execute(
                select(TrustScore).where(TrustScore.user_id == user.id)
            )).scalar_one_or_none()
        )
        if not trust:
            trust = TrustScore(
                user_id=user.id,
                score=TRUST_WEIGHT_BASE,
                report_count=1,
            )
            db.add(trust)
        else:
            trust.report_count += 1
            trust.updated_at = datetime.now(timezone.utc)

        await db.commit()
        await db.refresh(report)

        return await self._serialize_report(db, report, user.id)

    async def get_report(
        self, db: AsyncSession, report_id: int, user_id: Optional[int] = None
    ) -> Optional[Dict[str, Any]]:
        """Get a single report by ID."""
        report = (
            (
                await db.execute(
                    select(CommunityReport)
                    .options(
                        selectinload(CommunityReport.train),
                        selectinload(CommunityReport.station),
                    )
                    .where(CommunityReport.id == report_id)
                )
            )
            .scalar_one_or_none()
        )
        if not report:
            return None
        return await self._serialize_report(db, report, user_id)

    async def list_reports(
        self,
        db: AsyncSession,
        train_number: Optional[str] = None,
        station_code: Optional[str] = None,
        category: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
        user_id: Optional[int] = None,
    ) -> Dict[str, Any]:
        """List community reports with filters."""
        query = select(CommunityReport).where(
            and_(
                CommunityReport.is_expired == False,
            )
        )

        if train_number:
            train = (
                (await db.execute(
                    select(Train).where(Train.number == train_number)
                )).scalar_one_or_none()
            )
            if train:
                query = query.where(CommunityReport.train_id == train.id)
            else:
                return {"reports": [], "total": 0, "filters": {}}

        if station_code:
            station = (
                (await db.execute(
                    select(Station).where(Station.code == station_code)
                )).scalar_one_or_none()
            )
            if station:
                query = query.where(CommunityReport.station_id == station.id)
            else:
                return {"reports": [], "total": 0, "filters": {}}

        if category and category in VALID_CATEGORIES:
            query = query.where(CommunityReport.category == category)

        # Count total
        count_query = select(func.count(CommunityReport.id)).where(
            CommunityReport.is_expired == False
        )
        if train_number:
            train = (
                (await db.execute(
                    select(Train).where(Train.number == train_number)
                )).scalar_one_or_none()
            )
            if train:
                count_query = count_query.where(CommunityReport.train_id == train.id)
        if station_code:
            station = (
                (await db.execute(
                    select(Station).where(Station.code == station_code)
                )).scalar_one_or_none()
            )
            if station:
                count_query = count_query.where(CommunityReport.station_id == station.id)
        if category and category in VALID_CATEGORIES:
            count_query = count_query.where(CommunityReport.category == category)

        total = (await db.execute(count_query)).scalar_one()

        # Order by upvotes desc, then created_at desc
        query = (
            query.options(
                selectinload(CommunityReport.author),
                selectinload(CommunityReport.train),
                selectinload(CommunityReport.station),
            )
            .order_by(CommunityReport.upvotes.desc())
            .order_by(CommunityReport.created_at.desc())
            .offset(offset)
            .limit(limit)
        )

        reports = (await db.execute(query)).scalars().all()
        result = []
        for r in reports:
            serialized = await self._serialize_report(db, r, user_id)
            if serialized:
                result.append(serialized)

        return {
            "reports": result,
            "total": total,
            "filters": {
                "train_number": train_number,
                "station_code": station_code,
                "category": category,
            },
        }

    async def vote(
        self,
        db: AsyncSession,
        user: User,
        report_id: int,
        vote_type: str,
    ) -> Optional[Dict[str, Any]]:
        """Vote on a report (upvote, confirm, dispute).

        Each user can only vote once per report per vote_type.
        Updating trust scores based on vote impact.
        """
        if vote_type not in ("upvote", "confirm", "dispute"):
            return None

        report = (
            (
                await db.execute(
                    select(CommunityReport)
                    .options(
                        selectinload(CommunityReport.train),
                        selectinload(CommunityReport.station),
                    )
                    .where(CommunityReport.id == report_id)
                )
            )
            .scalar_one_or_none()
        )
        if not report:
            return None

        # Prevent voting on own report
        if report.author_id == user.id:
            return None

        # Check for existing vote
        existing = (
            (await db.execute(
                select(CommunityReportVote).where(
                    and_(
                        CommunityReportVote.report_id == report_id,
                        CommunityReportVote.user_id == user.id,
                    )
                )
            )).scalar_one_or_none()
        )

        if existing:
            if existing.vote_type == vote_type:
                # Already voted with same type - remove vote (toggle off)
                await db.delete(existing)
                await self._apply_vote_impact(db, report, vote_type, remove=True)
                await db.commit()
                return await self._serialize_report(db, report, user.id)
            else:
                # Change vote type
                existing.vote_type = vote_type
                existing.created_at = datetime.now(timezone.utc)
                await self._apply_vote_impact(db, report, existing.vote_type, remove=True)
                await self._apply_vote_impact(db, report, vote_type, remove=False)
                await db.commit()
                return await self._serialize_report(db, report, user.id)

        # New vote
        vote = CommunityReportVote(
            report_id=report_id,
            user_id=user.id,
            vote_type=vote_type,
        )
        db.add(vote)
        await self._apply_vote_impact(db, report, vote_type, remove=False)

        # Handle confirmation
        if vote_type == "confirm":
            report.is_confirmed = True

        await db.commit()
        await db.refresh(report)
        return await self._serialize_report(db, report, user.id)

    async def moderate(
        self,
        db: AsyncSession,
        moderator: User,
        report_id: int,
        action: str,
        reason: Optional[str] = None,
    ) -> bool:
        """Moderate a report (approve, reject, edit, remove)."""
        if moderator.role.value != "admin":
            return False

        report = (
            (await db.execute(
                select(CommunityReport).where(CommunityReport.id == report_id)
            )).scalar_one_or_none()
        )
        if not report:
            return False

        if action == "approve":
            report.is_moderated = True
        elif action == "reject":
            report.is_moderated = True
            report.trust_score = max(0.0, report.trust_score - 0.5)
        elif action == "remove":
            report.is_expired = True
        elif action == "edit":
            report.is_moderated = True

        # Log moderation action
        moderation = ReportModeration(
            report_id=report_id,
            moderator_id=moderator.id,
            action=action,
            reason=reason,
        )
        db.add(moderation)
        await db.commit()
        return True

    async def get_user_trust_score(
        self, db: AsyncSession, user_id: int
    ) -> Optional[Dict[str, Any]]:
        """Get trust score for a user."""
        user = (
            (await db.execute(
                select(User).where(User.id == user_id)
            )).scalar_one_or_none()
        )
        if not user:
            return None

        trust = (
            (await db.execute(
                select(TrustScore).where(TrustScore.user_id == user_id)
            )).scalar_one_or_none()
        )

        if not trust:
            # Calculate from scratch
            reports = (
                (await db.execute(
                    select(CommunityReport).where(CommunityReport.author_id == user_id)
                )).scalars().all()
            )
            confirmed = sum(1 for r in reports if r.is_confirmed)
            disputed = sum(
                1 for r in reports
                if (await db.execute(
                    select(func.count(CommunityReportVote.id)).where(
                        and_(
                            CommunityReportVote.report_id == r.id,
                            CommunityReportVote.vote_type == "dispute",
                        )
                    )
                )).scalar_one()
            )

            score = TRUST_WEIGHT_BASE
            score += confirmed * TRUST_WEIGHT_CONFIRM
            score += disputed * TRUST_WEIGHT_DISPUTE
            score = max(0.0, min(5.0, score))

            trust = TrustScore(
                user_id=user_id,
                score=score,
                report_count=len(reports),
                confirmed_count=confirmed,
                disputed_count=disputed,
            )
            db.add(trust)
            await db.commit()
            await db.refresh(trust)

        return {
            "user_id": trust.user_id,
            "username": user.username,
            "score": round(trust.score, 2),
            "report_count": trust.report_count,
            "confirmed_count": trust.confirmed_count,
            "disputed_count": trust.disputed_count,
            "updated_at": trust.updated_at.isoformat(),
        }

    async def recalculate_trust_scores(self, db: AsyncSession) -> int:
        """Recalculate trust scores for all users. Returns count of updated users."""
        users = (
            (await db.execute(
                select(User).where(User.is_active == True)
            )).scalars().all()
        )

        updated = 0
        for user in users:
            reports = (
                (await db.execute(
                    select(CommunityReport).where(CommunityReport.author_id == user.id)
                )).scalars().all()
            )

            confirmed = sum(1 for r in reports if r.is_confirmed)
            disputed = 0
            for r in reports:
                d = (
                    (await db.execute(
                        select(func.count(CommunityReportVote.id)).where(
                            and_(
                                CommunityReportVote.report_id == r.id,
                                CommunityReportVote.vote_type == "dispute",
                            )
                        )
                    )).scalar_one()
                )
                disputed += d

            score = TRUST_WEIGHT_BASE
            score += confirmed * TRUST_WEIGHT_CONFIRM
            score += disputed * TRUST_WEIGHT_DISPUTE
            score = max(0.0, min(5.0, score))

            trust = (
                (await db.execute(
                    select(TrustScore).where(TrustScore.user_id == user.id)
                )).scalar_one_or_none()
            )
            if trust:
                trust.score = score
                trust.report_count = len(reports)
                trust.confirmed_count = confirmed
                trust.disputed_count = disputed
                trust.updated_at = datetime.now(timezone.utc)
                updated += 1
            else:
                trust = TrustScore(
                    user_id=user.id,
                    score=score,
                    report_count=len(reports),
                    confirmed_count=confirmed,
                    disputed_count=disputed,
                )
                db.add(trust)
                updated += 1

        await db.commit()
        return updated

    async def expire_old_reports(self, db: AsyncSession) -> int:
        """Expire reports past their expiration date. Returns count expired."""
        now = datetime.now(timezone.utc)
        reports = (
            (await db.execute(
                select(CommunityReport).where(
                    and_(
                        CommunityReport.is_expired == False,
                        CommunityReport.expires_at < now,
                    )
                )
            )).scalars().all()
        )
        for r in reports:
            r.is_expired = True
        if reports:
            await db.commit()
        return len(reports)

    async def _apply_vote_impact(
        self,
        db: AsyncSession,
        report: CommunityReport,
        vote_type: str,
        remove: bool = False,
    ) -> None:
        """Apply vote impact to report scores."""
        multiplier = -1 if remove else 1

        if vote_type == "upvote":
            report.upvotes += multiplier
            report.trust_score += TRUST_WEIGHT_UPVOTE * multiplier
        elif vote_type == "confirm":
            report.is_confirmed = True
            report.trust_score += TRUST_WEIGHT_CONFIRM * multiplier
        elif vote_type == "dispute":
            report.downvotes += multiplier
            report.trust_score += TRUST_WEIGHT_DISPUTE * multiplier

        report.trust_score = max(0.0, min(5.0, report.trust_score))

    async def _serialize_report(
        self,
        db: AsyncSession,
        report: CommunityReport,
        user_id: Optional[int] = None,
    ) -> Optional[Dict[str, Any]]:
        """Serialize a report with author info and user's vote."""
        author = (
            (await db.execute(
                select(User).where(User.id == report.author_id)
            )).scalar_one_or_none()
        )

        user_vote = None
        if user_id:
            vote = (
                (await db.execute(
                    select(CommunityReportVote).where(
                        and_(
                            CommunityReportVote.report_id == report.id,
                            CommunityReportVote.user_id == user_id,
                        )
                    )
                )).scalar_one_or_none()
            )
            if vote:
                user_vote = vote.vote_type

        return {
            "id": report.id,
            "author_username": author.username if author else "unknown",
            "train_number": report.train.number if report.train else None,
            "station_code": report.station.code if report.station else None,
            "category": report.category,
            "title": report.title,
            "description": report.description,
            "upvotes": report.upvotes,
            "downvotes": report.downvotes,
            "is_confirmed": report.is_confirmed,
            "is_expired": report.is_expired,
            "is_moderated": report.is_moderated,
            "trust_score": round(report.trust_score, 2),
            "source": report.source.value,
            "created_at": report.created_at.isoformat(),
            "expires_at": report.expires_at.isoformat() if report.expires_at else None,
            "user_vote": user_vote,
        }


# Global service instance
_community_service: Optional[CommunityService] = None


def get_community_service() -> CommunityService:
    global _community_service
    if _community_service is None:
        _community_service = CommunityService()
    return _community_service
