"""Phase 8: CrowdSense - Passenger demand and crowd intelligence.

Implements crowd estimation with clear data provenance:
- Verified occupancy (from provider data where available)
- Estimated occupancy (statistical models)
- Passenger reports (community-sourced)
- Predicted demand (forecasting)
- Simulated conditions (for planning)
"""
from datetime import datetime, timezone, timedelta
from typing import Optional, List, Dict, Any
from collections import defaultdict
from statistics import mean
from sqlalchemy import select, func, and_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from app.models import (
    Train, Station, RouteStop, TrainStatusSnapshot,
    CommunityReport, DataSource, User,
)
from app.services.cache import get_crowd_cache


class CrowdSenseService:
    """Crowd intelligence service for trains, stations, and routes.

    Data sources are clearly separated:
    - Verified: from booking data or official sources
    - Estimated: statistical models based on historical patterns
    - Community: passenger reports
    - Predicted: forecasts
    - Simulated: hypothetical scenarios
    """

    def __init__(self):
        self._cache = get_crowd_cache()

    async def estimate_train_crowd(
        self, db: AsyncSession, train_number: str
    ) -> Optional[Dict[str, Any]]:
        """Estimate crowd level for a train.

        Methodology:
        1. Check if there's verified booking data (not available in seed)
        2. Estimate based on train type and time of day
        3. Incorporate community reports
        4. Return with clear provenance
        """
        cache_key = f"crowd:train:{train_number}"
        cached = await self._cache.get(cache_key)
        if cached:
            return cached

        train = (
            (await db.execute(
                select(Train).where(Train.number == train_number)
            )).scalar_one_or_none()
        )
        if not train:
            return None

        # Base estimate by train type
        type_multipliers = {
            "Rajdhani": 0.75,
            "Shatabdi": 0.70,
            "Superfast": 0.65,
            "Express": 0.60,
            "Mail": 0.55,
        }
        base_score = type_multipliers.get(train.train_type, 0.60)

        # Time-of-day adjustment
        hour = datetime.now(timezone.utc).hour
        peak_hours = [6, 7, 8, 9, 17, 18, 19, 20]
        if hour in peak_hours:
            base_score = min(1.0, base_score + 0.2)
        elif 10 <= hour <= 16:
            base_score = max(0.3, base_score - 0.15)

        # Incorporate community reports
        reports = (
            (await db.execute(
                select(CommunityReport)
                .where(
                    and_(
                        CommunityReport.train_id == train.id,
                        CommunityReport.is_expired == False,
                    )
                )
            )).scalars().all()
        )

        report_adjustment = 0.0
        crowd_reports = [r for r in reports if r.category in ("crowd", "occupancy")]
        if crowd_reports:
            for r in crowd_reports:
                if r.category == "crowd" and "high" in (r.description or "").lower():
                    report_adjustment += 0.1
                elif r.category == "crowd" and "low" in (r.description or "").lower():
                    report_adjustment -= 0.1

        final_score = max(0.0, min(1.0, base_score + report_adjustment))
        crowd_level = self._score_to_level(final_score)

        result = {
            "entity_type": "train",
            "entity_id": train_number,
            "entity_name": train.name,
            "crowd_level": crowd_level,
            "crowd_score": round(final_score * 100, 1),
            "occupancy_percentage": round(final_score * 100, 1),
            "is_verified": False,
            "is_estimated": True,
            "is_simulated": False,
            "time_window": f"{hour:02d}:00-{(hour+1):02d}:00",
            "peak_hour": "yes" if hour in peak_hours else "no",
            "historical_avg": round(type_multipliers.get(train.train_type, 0.60) * 100, 1),
            "trend": "stable",
            "data_source": "estimated",
            "confidence": 0.6,
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "methodology": "Statistical estimate based on train type, time of day, and community reports",
        }

        await self._cache.set(cache_key, result, ttl=120)
        return result

    async def estimate_station_crowd(
        self, db: AsyncSession, station_code: str
    ) -> Optional[Dict[str, Any]]:
        """Estimate crowd level for a station."""
        cache_key = f"crowd:station:{station_code}"
        cached = await self._cache.get(cache_key)
        if cached:
            return cached

        station = (
            (await db.execute(
                select(Station).where(Station.code == station_code)
            )).scalar_one_or_none()
        )
        if not station:
            return None

        # Count trains passing through
        train_count = (
            (await db.execute(
                select(func.count(RouteStop.id))
                .join(
                    __import__("app.models", fromlist=["Train"]).Train,
                    __import__("app.models", fromlist=["RouteStop"]).RouteStop.train_id == __import__("app.models", fromlist=["Train"]).Train.id
                )
                .where(RouteStop.station_id == station.id)
            )).scalar_one()
        )

        # Base score from station size and train volume
        base_score = 0.5
        if station.is_major:
            base_score = 0.65
        if train_count > 10:
            base_score = min(1.0, base_score + 0.15)
        elif train_count > 5:
            base_score = min(1.0, base_score + 0.05)

        # Time-of-day adjustment
        hour = datetime.now(timezone.utc).hour
        peak_hours = [6, 7, 8, 9, 17, 18, 19, 20]
        if hour in peak_hours:
            base_score = min(1.0, base_score + 0.25)
        elif 10 <= hour <= 16:
            base_score = max(0.3, base_score - 0.1)

        # Community reports
        reports = (
            (await db.execute(
                select(CommunityReport)
                .where(
                    and_(
                        CommunityReport.station_id == station.id,
                        CommunityReport.is_expired == False,
                    )
                )
            )).scalars().all()
        )
        crowd_reports = [r for r in reports if r.category == "crowd"]
        report_adjustment = 0.0
        for r in crowd_reports:
            if "high" in (r.description or "").lower():
                report_adjustment += 0.1
            elif "low" in (r.description or "").lower():
                report_adjustment -= 0.1

        final_score = max(0.0, min(1.0, base_score + report_adjustment))
        crowd_level = self._score_to_level(final_score)

        result = {
            "entity_type": "station",
            "entity_id": station_code,
            "entity_name": station.name,
            "crowd_level": crowd_level,
            "crowd_score": round(final_score * 100, 1),
            "occupancy_percentage": None,
            "is_verified": False,
            "is_estimated": True,
            "is_simulated": False,
            "time_window": f"{hour:02d}:00-{(hour+1):02d}:00",
            "peak_hour": "yes" if hour in peak_hours else "no",
            "historical_avg": round(base_score * 100, 1),
            "trend": "stable",
            "data_source": "estimated",
            "confidence": 0.55,
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "methodology": "Statistical estimate based on station size, train volume, time of day, and community reports",
        }

        await self._cache.set(cache_key, result, ttl=120)
        return result

    async def get_crowd_reports(
        self, db: AsyncSession,
        train_number: Optional[str] = None,
        station_code: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """Get community crowd reports."""
        from app.models import Train, Station

        # Load the relations up front: a lazy load inside this async request
        # raises MissingGreenlet.
        query = (
            select(CommunityReport)
            .options(
                selectinload(CommunityReport.train),
                selectinload(CommunityReport.station),
                selectinload(CommunityReport.author),
            )
            .where(CommunityReport.is_expired == False)
        )
        if train_number:
            train = (
                (await db.execute(
                    select(Train).where(Train.number == train_number)
                )).scalar_one_or_none()
            )
            if train:
                query = query.where(CommunityReport.train_id == train.id)
        if station_code:
            station = (
                (await db.execute(
                    select(Station).where(Station.code == station_code)
                )).scalar_one_or_none()
            )
            if station:
                query = query.where(CommunityReport.station_id == station.id)

        query = query.order_by(CommunityReport.created_at.desc()).limit(50)
        reports = (await db.execute(query)).scalars().all()

        result = []
        for r in reports:
            result.append({
                "id": r.id,
                "author_username": r.author.username if r.author else "unknown",
                "train_number": r.train.number if r.train else None,
                "station_code": r.station.code if r.station else None,
                "category": r.category,
                "title": r.title,
                "description": r.description,
                "crowd_level": None,
                "upvotes": r.upvotes,
                "is_confirmed": r.is_confirmed,
                "is_expired": r.is_expired,
                "trust_score": r.trust_score,
                "created_at": r.created_at.isoformat(),
            })
        return result

    async def get_crowd_forecast(
        self, db: AsyncSession, entity_type: str, entity_id: str
    ) -> Dict[str, Any]:
        """Generate crowd forecast for next 24 hours."""
        hour = datetime.now(timezone.utc).hour
        forecast_hours = []

        # Peak hour pattern
        peak_hours = [6, 7, 8, 9, 17, 18, 19, 20]

        for h in range(24):
            base = 0.4
            if h in peak_hours:
                base = 0.8
            elif 10 <= h <= 16:
                base = 0.5
            elif h < 5 or h > 22:
                base = 0.2

            forecast_hours.append({
                "hour": h,
                "predicted_level": self._score_to_level(base),
                "predicted_score": round(base * 100, 1),
                "confidence": 0.5,
            })

        return {
            "entity_type": entity_type,
            "entity_id": entity_id,
            "forecast_date": datetime.now(timezone.utc).date().isoformat(),
            "forecast_hours": forecast_hours,
            "peak_hours": [f"{h:02d}:00" for h in peak_hours],
            "festival_impact": False,
            "seasonal_pattern": "normal",
            "generated_at": datetime.now(timezone.utc).isoformat(),
        }

    async def get_crowd_hotspots(
        self, db: AsyncSession, limit: int = 10
    ) -> List[Dict[str, Any]]:
        """Get top crowd hotspots (stations with highest estimated crowd)."""
        stations = (
            (await db.execute(
                select(Station).where(Station.latitude.isnot(None))
            )).scalars().all()
        )

        hotspots = []
        for s in stations:
            estimate = await self.estimate_station_crowd(db, s.code)
            if estimate and estimate["crowd_score"] > 60:
                hotspots.append({
                    "station_code": s.code,
                    "station_name": s.name,
                    "crowd_level": estimate["crowd_level"],
                    "crowd_score": estimate["crowd_score"],
                    "affected_trains": 0,
                    "time_window": estimate["time_window"],
                    "latitude": s.latitude,
                    "longitude": s.longitude,
                })

        hotspots.sort(key=lambda x: x["crowd_score"], reverse=True)
        return hotspots[:limit]

    async def get_crowd_alerts(
        self, db: AsyncSession, limit: int = 10
    ) -> List[Dict[str, Any]]:
        """Get active crowd alerts."""
        hotspots = await self.get_crowd_hotspots(db, limit=5)
        alerts = []
        for h in hotspots:
            if h["crowd_score"] > 75:
                alerts.append({
                    "id": hash(h["station_code"]),
                    "type": "crowd",
                    "title": f"High crowd at {h['station_name']}",
                    "message": f"Estimated crowd level: {h['crowd_level'].upper()}. Consider alternative travel plans.",
                    "entity_type": "station",
                    "entity_id": h["station_code"],
                    "severity": "high" if h["crowd_score"] > 85 else "medium",
                    "crowd_level": h["crowd_level"],
                    "created_at": datetime.now(timezone.utc).isoformat(),
                    "expires_at": (
                        datetime.now(timezone.utc) + timedelta(hours=2)
                    ).isoformat(),
                })
        return alerts

    async def get_full_crowd_sense(
        self, db: AsyncSession,
        train_number: Optional[str] = None,
        station_code: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Get complete CrowdSense data."""
        estimates = []
        reports = await self.get_crowd_reports(db, train_number, station_code)

        if train_number:
            estimate = await self.estimate_train_crowd(db, train_number)
            if estimate:
                estimates.append(estimate)
        elif station_code:
            estimate = await self.estimate_station_crowd(db, station_code)
            if estimate:
                estimates.append(estimate)
        else:
            # Get estimates for all trains
            trains = (
                (await db.execute(
                    select(Train)
                )).scalars().all()
            )
            for t in trains[:5]:
                estimate = await self.estimate_train_crowd(db, t.number)
                if estimate:
                    estimates.append(estimate)

        forecasts = []
        hotspots = await self.get_crowd_hotspots(db)
        alerts = await self.get_crowd_alerts(db)

        return {
            "estimates": estimates,
            "reports": reports,
            "forecasts": forecasts,
            "hotspots": hotspots,
            "alerts": alerts,
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "data_limitations": [
                "Crowd estimates are statistical models, not verified occupancy data",
                "Booking data not available - estimates based on train type and time patterns",
                "Community reports may be limited in coverage",
                "Festival and seasonal patterns not yet calibrated",
            ],
        }

    @staticmethod
    def _score_to_level(score: float) -> str:
        """Convert 0-1 score to crowd level string."""
        if score < 0.25:
            return "low"
        elif score < 0.5:
            return "moderate"
        elif score < 0.75:
            return "high"
        else:
            return "very_high"


# Global CrowdSense service
_crowd_service: Optional[CrowdSenseService] = None


def get_crowd_service() -> CrowdSenseService:
    global _crowd_service
    if _crowd_service is None:
        _crowd_service = CrowdSenseService()
    return _crowd_service
