"""Phase 10: Operations Intelligence Centre - Railway network analytics.

Aggregates data from all modules to provide:
- Network overview statistics
- Delayed train analysis
- Station activity metrics
- Delay distribution
- Punctuality trends
- Crowd demand analytics
- Incident distribution
- Community analytics
- Provider health
- Prediction performance
- Data freshness tracking
- Operational alerts
"""
from datetime import datetime, timezone, timedelta
from typing import Optional, List, Dict, Any
from collections import defaultdict
from statistics import mean
from sqlalchemy import select, func, and_
from sqlalchemy.ext.asyncio import AsyncSession
from app.models import (
    Train, Station, RouteStop, TrainStatusSnapshot,
    CommunityReport, Prediction, DataSource, User,
)
from app.core.config import settings


def _as_utc(value: datetime | None) -> datetime | None:
    """Tag naive database timestamps as UTC so they can be compared to now."""
    if value is not None and value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value


class OperationsService:
    """Operations intelligence service for railway network analytics."""

    def __init__(self):
        pass

    async def get_network_overview(self, db: AsyncSession) -> Dict[str, Any]:
        """Get high-level network statistics."""
        total_stations = (
            (await db.execute(select(func.count(Station.id))))
            .scalar_one()
        )
        total_trains = (
            (await db.execute(select(func.count(Train.id))))
            .scalar_one()
        )

        # Get latest snapshots
        snapshots = (
            (await db.execute(
                select(TrainStatusSnapshot)
                .order_by(TrainStatusSnapshot.captured_at.desc())
                .limit(100)
            ))
            .scalars()
            .all()
        )

        active_trains = len(set(s.train_id for s in snapshots))
        delayed_trains = sum(1 for s in snapshots if s.delay_minutes > 5)
        on_time = sum(1 for s in snapshots if s.delay_minutes <= 5)
        on_time_pct = (on_time / len(snapshots) * 100) if snapshots else 0.0
        avg_delay = mean([s.delay_minutes for s in snapshots]) if snapshots else 0.0

        # Reports
        total_reports = (
            (await db.execute(
                select(func.count(CommunityReport.id))
            ))
            .scalar_one()
        )
        active_reports = (
            (await db.execute(
                select(func.count(CommunityReport.id)).where(
                    CommunityReport.is_expired == False
                )
            ))
            .scalar_one()
        )

        # Predictions
        total_predictions = (
            (await db.execute(
                select(func.count(Prediction.id))
            ))
            .scalar_one()
        )

        # Data freshness
        latest_snapshot = snapshots[0] if snapshots else None
        if latest_snapshot:
            age_minutes = (
                datetime.now(timezone.utc) - _as_utc(latest_snapshot.captured_at)
            ).total_seconds() / 60
            if age_minutes < 5:
                freshness = "live"
            elif age_minutes < 30:
                freshness = "recent"
            elif age_minutes < 60:
                freshness = "stale"
            else:
                freshness = "unavailable"
        else:
            freshness = "unavailable"

        return {
            "total_stations": total_stations,
            "total_trains": total_trains,
            "active_trains": active_trains,
            "delayed_trains": delayed_trains,
            "on_time_percentage": round(on_time_pct, 1),
            "total_reports": total_reports,
            "active_reports": active_reports,
            "total_predictions": total_predictions,
            "avg_delay_minutes": round(avg_delay, 1),
            "data_freshness": freshness,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

    async def get_delayed_trains(
        self, db: AsyncSession, limit: int = 20
    ) -> List[Dict[str, Any]]:
        """Get currently delayed trains."""
        snapshots = (
            (await db.execute(
                select(TrainStatusSnapshot)
                .where(TrainStatusSnapshot.delay_minutes > 0)
                .order_by(TrainStatusSnapshot.delay_minutes.desc())
                .limit(limit)
            ))
            .scalars()
            .all()
        )

        result = []
        for s in snapshots:
            train = (
                (await db.execute(
                    select(Train).where(Train.id == s.train_id)
                ))
                .scalar_one_or_none()
            )
            if train:
                result.append({
                    "train_number": train.number,
                    "train_name": train.name,
                    "delay_minutes": s.delay_minutes,
                    "status": s.status.value,
                    "current_station": s.current_station.code if s.current_station else None,
                    "captured_at": s.captured_at.isoformat(),
                    "source": s.source.value,
                })
        return result

    async def get_station_activity(
        self, db: AsyncSession, limit: int = 20
    ) -> List[Dict[str, Any]]:
        """Get station activity metrics."""
        stations = (
            (await db.execute(
                select(Station).order_by(Station.is_major.desc(), Station.name)
                .limit(limit)
            ))
            .scalars()
            .all()
        )

        result = []
        for station in stations:
            # Count trains passing through
            train_count = (
                (await db.execute(
                    select(func.count(RouteStop.id)).where(
                        RouteStop.station_id == station.id
                    )
                ))
                .scalar_one()
            )

            # Get reports for this station
            report_count = (
                (await db.execute(
                    select(func.count(CommunityReport.id)).where(
                        and_(
                            CommunityReport.station_id == station.id,
                            CommunityReport.is_expired == False,
                        )
                    )
                ))
                .scalar_one()
            )

            # Average delay at this station
            station_snapshots = (
                (await db.execute(
                    select(TrainStatusSnapshot).where(
                        TrainStatusSnapshot.current_station_id == station.id
                    )
                ))
                .scalars()
                .all()
            )
            avg_delay = (
                mean([s.delay_minutes for s in station_snapshots])
                if station_snapshots
                else 0.0
            )

            # Crowd level estimate
            crowd_level = "low"
            if station.is_major and train_count > 10:
                crowd_level = "high"
            elif train_count > 5:
                crowd_level = "moderate"

            result.append({
                "station_code": station.code,
                "station_name": station.name,
                "trains_passing": train_count,
                "avg_delay_minutes": round(avg_delay, 1),
                "reports_count": report_count,
                "crowd_level": crowd_level,
                "is_major": station.is_major,
            })

        return result

    async def get_delay_distribution(
        self, db: AsyncSession
    ) -> List[Dict[str, Any]]:
        """Get distribution of delays across ranges."""
        snapshots = (
            (await db.execute(
                select(TrainStatusSnapshot)
            ))
            .scalars()
            .all()
        )

        if not snapshots:
            return [
                {"range_label": "0-5 min", "count": 0, "percentage": 0.0},
                {"range_label": "6-15 min", "count": 0, "percentage": 0.0},
                {"range_label": "16-30 min", "count": 0, "percentage": 0.0},
                {"range_label": "31-60 min", "count": 0, "percentage": 0.0},
                {"range_label": "60+ min", "count": 0, "percentage": 0.0},
            ]

        ranges = [
            ("0-5 min", 0, 5),
            ("6-15 min", 6, 15),
            ("16-30 min", 16, 30),
            ("31-60 min", 31, 60),
            ("60+ min", 61, 9999),
        ]

        distribution = []
        total = len(snapshots)
        for label, low, high in ranges:
            count = sum(1 for s in snapshots if low <= s.delay_minutes <= high)
            distribution.append({
                "range_label": label,
                "count": count,
                "percentage": round(count / total * 100, 1) if total else 0.0,
            })

        return distribution

    async def get_punctuality_trends(
        self, db: AsyncSession, days: int = 7
    ) -> List[Dict[str, Any]]:
        """Get punctuality trends over time."""
        now = datetime.now(timezone.utc)
        trends = []

        for d in range(days):
            day_start = (
                now - timedelta(days=days - 1 - d)
            ).replace(hour=0, minute=0, second=0, microsecond=0)
            day_end = day_start + timedelta(days=1)

            day_snapshots = (
                (await db.execute(
                    select(TrainStatusSnapshot).where(
                        and_(
                            TrainStatusSnapshot.captured_at >= day_start,
                            TrainStatusSnapshot.captured_at < day_end,
                        )
                    )
                ))
                .scalars()
                .all()
            )

            if day_snapshots:
                on_time = sum(1 for s in day_snapshots if s.delay_minutes <= 5)
                avg_delay = mean([s.delay_minutes for s in day_snapshots])
                on_time_pct = on_time / len(day_snapshots) * 100
            else:
                on_time_pct = 0.0
                avg_delay = 0.0

            trends.append({
                "date": day_start.date().isoformat(),
                "on_time_percentage": round(on_time_pct, 1),
                "avg_delay_minutes": round(avg_delay, 1),
                "total_trains": len(day_snapshots),
            })

        return trends

    async def get_crowd_demand(
        self, db: AsyncSession, limit: int = 10
    ) -> List[Dict[str, Any]]:
        """Get crowd demand data from reports and estimates."""
        reports = (
            (await db.execute(
                select(CommunityReport)
                .where(
                    and_(
                        CommunityReport.is_expired == False,
                        CommunityReport.category == "crowd",
                    )
                )
                .order_by(CommunityReport.created_at.desc())
                .limit(limit)
            ))
            .scalars()
            .all()
        )

        result = []
        for r in reports:
            station_code = r.station.code if r.station else None
            train_number = r.train.number if r.train else None
            result.append({
                "report_id": r.id,
                "station_code": station_code,
                "train_number": train_number,
                "title": r.title,
                "upvotes": r.upvotes,
                "is_confirmed": r.is_confirmed,
                "created_at": r.created_at.isoformat(),
            })

        return result

    async def get_incident_distribution(
        self, db: AsyncSession
    ) -> List[Dict[str, Any]]:
        """Get distribution of incidents by category."""
        reports = (
            (await db.execute(
                select(CommunityReport)
                .where(CommunityReport.is_expired == False)
            ))
            .scalars()
            .all()
        )

        category_counts: Dict[str, int] = defaultdict(int)
        for r in reports:
            category_counts[r.category] += 1

        result = [
            {"category": cat, "count": count}
            for cat, count in sorted(
                category_counts.items(), key=lambda x: x[1], reverse=True
            )
        ]
        return result

    async def get_community_analytics(
        self, db: AsyncSession
    ) -> Dict[str, Any]:
        """Get community reporting analytics."""
        total_reports = (
            (await db.execute(
                select(func.count(CommunityReport.id))
            ))
            .scalar_one()
        )
        active_reports = (
            (await db.execute(
                select(func.count(CommunityReport.id)).where(
                    CommunityReport.is_expired == False
                )
            ))
            .scalar_one()
        )
        confirmed_reports = (
            (await db.execute(
                select(func.count(CommunityReport.id)).where(
                    CommunityReport.is_confirmed == True
                )
            ))
            .scalar_one()
        )
        moderated_reports = (
            (await db.execute(
                select(func.count(CommunityReport.id)).where(
                    CommunityReport.is_moderated == True
                )
            ))
            .scalar_one()
        )

        # Top reporters
        top_reporters = (
            (await db.execute(
                select(
                    User.username,
                    func.count(CommunityReport.id).label("report_count"),
                )
                .join(CommunityReport, CommunityReport.author_id == User.id)
                .group_by(User.id, User.username)
                .order_by(func.count(CommunityReport.id).desc())
                .limit(5)
            ))
            .all()
        )

        return {
            "total_reports": total_reports,
            "active_reports": active_reports,
            "confirmed_reports": confirmed_reports,
            "moderated_reports": moderated_reports,
            "confirmation_rate": (
                round(confirmed_reports / active_reports * 100, 1)
                if active_reports else 0.0
            ),
            "top_reporters": [
                {"username": r.username, "report_count": r.report_count}
                for r in top_reporters
            ],
        }

    async def get_provider_health(
        self, db: AsyncSession
    ) -> List[Dict[str, Any]]:
        """Get provider health status."""
        # Check data sources in snapshots
        snapshots = (
            (await db.execute(
                select(TrainStatusSnapshot)
                .order_by(TrainStatusSnapshot.captured_at.desc())
                .limit(50)
            ))
            .scalars()
            .all()
        )

        source_counts: Dict[str, int] = defaultdict(int)
        for s in snapshots:
            source_counts[s.source.value] += 1

        train_count = (await db.execute(select(func.count(Train.id)))).scalar() or 0
        community_report_count = (
            await db.execute(select(func.count(CommunityReport.id)))
        ).scalar() or 0

        providers = [
            {
                "name": "RailRadar",
                "status": "configured" if settings.RAILRADAR_API_KEY else "not_configured",
                "configured": bool(settings.RAILRADAR_API_KEY),
                "last_check": (
                    snapshots[0].captured_at.isoformat()
                    if snapshots and snapshots[0].source.value == "third_party"
                    else None
                ),
                "latency_ms": None,
                "error": None,
            },
            {
                "name": "Seed Data",
                "status": "active" if train_count > 0 else "inactive",
                "configured": True,
                "last_check": (
                    snapshots[0].captured_at.isoformat()
                    if snapshots and snapshots[0].source.value == "official"
                    else None
                ),
                "latency_ms": None,
                "error": None,
            },
            {
                "name": "Community",
                "status": "active" if community_report_count > 0 else "inactive",
                "configured": True,
                "last_check": None,
                "latency_ms": None,
                "error": None,
            },
        ]
        return providers

    async def get_prediction_performance(
        self, db: AsyncSession
    ) -> List[Dict[str, Any]]:
        """Get prediction model performance metrics."""
        predictions = (
            (await db.execute(
                select(Prediction)
            ))
            .scalars()
            .all()
        )

        if not predictions:
            return [
                {
                    "model_version": "v1.0",
                    "metric": "MAE",
                    "value": 0.0,
                    "sample_size": 0,
                    "description": "No predictions generated yet",
                }
            ]

        # Calculate basic metrics from predictions
        delays = [p.delay_minutes for p in predictions if p.delay_minutes is not None]
        mae = mean(delays) if delays else 0.0

        return [
            {
                "model_version": predictions[0].model_version or "v1.0",
                "metric": "MAE",
                "value": round(mae, 2),
                "sample_size": len(delays),
                "description": "Mean Absolute Error of delay predictions",
            },
            {
                "model_version": predictions[0].model_version or "v1.0",
                "metric": "coverage",
                "value": round(len(delays) / len(predictions) * 100, 1),
                "sample_size": len(predictions),
                "description": "Percentage of predictions with delay values",
            },
        ]

    async def get_data_freshness(
        self, db: AsyncSession
    ) -> Dict[str, Any]:
        """Get data freshness across all data sources."""
        now = datetime.now(timezone.utc)

        # Latest snapshot
        latest_snapshot = (
            (await db.execute(
                select(TrainStatusSnapshot)
                .order_by(TrainStatusSnapshot.captured_at.desc())
                .limit(1)
            ))
            .scalar_one_or_none()
        )

        # Latest report
        latest_report = (
            (await db.execute(
                select(CommunityReport)
                .order_by(CommunityReport.created_at.desc())
                .limit(1)
            ))
            .scalar_one_or_none()
        )

        # Latest prediction
        latest_prediction = (
            (await db.execute(
                select(Prediction)
                .order_by(Prediction.created_at.desc())
                .limit(1)
            ))
            .scalar_one_or_none()
        )

        def freshness_label(dt):
            dt = _as_utc(dt)
            if not dt:
                return "unavailable"
            age = (now - dt).total_seconds()
            if age < 300:  # 5 min
                return "live"
            elif age < 1800:  # 30 min
                return "recent"
            elif age < 3600:  # 1 hr
                return "stale"
            else:
                return "old"

        return {
            "tracking": {
                "last_update": latest_snapshot.captured_at.isoformat() if latest_snapshot else None,
                "freshness": freshness_label(latest_snapshot.captured_at if latest_snapshot else None),
            },
            "community": {
                "last_update": latest_report.created_at.isoformat() if latest_report else None,
                "freshness": freshness_label(latest_report.created_at if latest_report else None),
            },
            "predictions": {
                "last_update": latest_prediction.created_at.isoformat() if latest_prediction else None,
                "freshness": freshness_label(latest_prediction.created_at if latest_prediction else None),
            },
        }

    async def get_operational_alerts(
        self, db: AsyncSession, limit: int = 10
    ) -> List[Dict[str, Any]]:
        """Get operational alerts."""
        alerts = []

        # Delay alerts
        delayed = (
            (await db.execute(
                select(TrainStatusSnapshot)
                .where(TrainStatusSnapshot.delay_minutes > 30)
                .order_by(TrainStatusSnapshot.delay_minutes.desc())
                .limit(5)
            ))
            .scalars()
            .all()
        )
        for s in delayed:
            train = (
                (await db.execute(
                    select(Train).where(Train.id == s.train_id)
                ))
                .scalar_one_or_none()
            )
            if train:
                alerts.append({
                    "id": f"delay_{s.id}",
                    "type": "delay",
                    "title": f"Train {train.number} significantly delayed",
                    "message": f"Train {train.name} is {s.delay_minutes} minutes late.",
                    "severity": "high" if s.delay_minutes > 60 else "medium",
                    "entity_type": "train",
                    "entity_id": train.number,
                    "created_at": s.captured_at.isoformat(),
                })

        # Community disruption alerts
        disruptions = (
            (await db.execute(
                select(CommunityReport)
                .where(
                    and_(
                        CommunityReport.category == "disruption",
                        CommunityReport.is_expired == False,
                    )
                )
                .order_by(CommunityReport.created_at.desc())
                .limit(5)
            ))
            .scalars()
            .all()
        )
        for r in disruptions:
            station = r.station.code if r.station else None
            train = r.train.number if r.train else None
            entity_id = station or train or str(r.id)
            alerts.append({
                "id": f"disruption_{r.id}",
                "type": "disruption",
                "title": r.title,
                "message": r.description or "Community reported disruption",
                "severity": "high" if r.is_confirmed else "medium",
                "entity_type": "station" if station else "train" if train else "community",
                "entity_id": entity_id,
                "created_at": r.created_at.isoformat(),
            })

        return alerts[:limit]

    async def get_full_operations_data(
        self,
        db: AsyncSession,
        date_filter: Optional[str] = None,
        route_filter: Optional[str] = None,
        station_filter: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Get complete operations intelligence data."""
        overview = await self.get_network_overview(db)
        delayed = await self.get_delayed_trains(db)
        station_activity = await self.get_station_activity(db)
        delay_dist = await self.get_delay_distribution(db)
        punctuality = await self.get_punctuality_trends(db)
        crowd = await self.get_crowd_demand(db)
        incidents = await self.get_incident_distribution(db)
        community = await self.get_community_analytics(db)
        providers = await self.get_provider_health(db)
        prediction_perf = await self.get_prediction_performance(db)
        freshness = await self.get_data_freshness(db)
        alerts = await self.get_operational_alerts(db)

        return {
            "overview": overview,
            "delayed_trains": delayed,
            "station_activity": station_activity,
            "delay_distribution": delay_dist,
            "punctuality_trends": punctuality,
            "crowd_demand": crowd,
            "incident_distribution": incidents,
            "community_analytics": community,
            "provider_health": providers,
            "prediction_performance": prediction_perf,
            "data_freshness": freshness,
            "operational_alerts": alerts,
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "data_limitations": [
                "Analytics based on seed/demo data and community reports",
                "Live provider data requires RailRadar API credentials",
                "Punctuality trends limited by available snapshot history",
                "This is NOT an official railway control centre",
            ],
        }


# Global service instance
_operations_service: Optional[OperationsService] = None


def get_operations_service() -> OperationsService:
    global _operations_service
    if _operations_service is None:
        _operations_service = OperationsService()
    return _operations_service
