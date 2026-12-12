"""Phase 7: Predictive ETA and Delay Intelligence service.

Implements a transparent statistical prediction engine:
Historical Data → Data Cleaning → Feature Engineering → Baseline Model → Evaluation → Prediction API
"""
import math
from datetime import datetime, timezone, timedelta
from typing import Optional, List, Dict, Any
from collections import defaultdict
from statistics import mean, stdev
from sqlalchemy import select, func, and_
from sqlalchemy.ext.asyncio import AsyncSession
from app.models import Train, Station, RouteStop, TrainStatusSnapshot, Prediction, DataSource
from app.services.cache import get_prediction_cache


class PredictionEngine:
    """Statistical prediction engine for train ETA and delays.

    Uses transparent statistical models with clear methodology.
    No complex ML unless sufficient data is available.
    """

    def __init__(self):
        self._cache = get_prediction_cache()
        self._model_version = "v1.0-statistical"

    async def predict_eta(
        self,
        db: AsyncSession,
        train_number: str,
        station_code: str,
    ) -> Optional[Dict[str, Any]]:
        """Predict ETA for a train at a specific station.

        Methodology:
        1. Get scheduled arrival time from route
        2. Calculate current delay from latest snapshot/provider
        3. Apply historical punctuality factor
        4. Return predicted arrival with confidence interval
        """
        cache_key = f"eta:{train_number}:{station_code}"
        cached = await self._cache.get(cache_key)
        if cached:
            return cached

        # Get train and route
        train = (
            (await db.execute(
                select(Train).where(Train.number == train_number)
            )).scalar_one_or_none()
        )
        if not train:
            return None

        # Get scheduled arrival at target station
        route_stop = (
            (await db.execute(
                select(RouteStop, Station)
                .join(Station, RouteStop.station_id == Station.id)
                .where(
                    and_(
                        RouteStop.train_id == train.id,
                        Station.code == station_code,
                    )
                )
            )).first()
        )
        if not route_stop:
            return None

        stop, station = route_stop
        scheduled_arrival = stop.arrival_time

        # Get current delay from latest snapshot
        current_delay = await self._get_current_delay(db, train.id)

        # Get historical punctuality for this train
        historical_delay = await self._get_historical_delay(db, train.id)

        # Predicted delay = current delay weighted with historical average
        if historical_delay is not None and current_delay is not None:
            # Weight: 70% current, 30% historical
            predicted_delay = int(0.7 * current_delay + 0.3 * historical_delay)
        elif current_delay is not None:
            predicted_delay = current_delay
        elif historical_delay is not None:
            predicted_delay = int(historical_delay)
        else:
            predicted_delay = 0

        # Calculate predicted arrival
        predicted_arrival = None
        if scheduled_arrival:
            predicted_arrival = scheduled_arrival + timedelta(minutes=predicted_delay)

        # Calculate confidence and uncertainty
        uncertainty = await self._calculate_uncertainty(db, train.id)
        confidence = max(0.0, 1.0 - (uncertainty / 60.0))  # Higher uncertainty = lower confidence

        result = {
            "train_number": train_number,
            "station_code": station_code,
            "scheduled_arrival": scheduled_arrival.isoformat() if scheduled_arrival else None,
            "predicted_arrival": predicted_arrival.isoformat() if predicted_arrival else None,
            "scheduled_departure": stop.departure_time.isoformat() if stop.departure_time else None,
            "predicted_departure": None,
            "delay_minutes": predicted_delay,
            "confidence": round(confidence, 2),
            "model_version": self._model_version,
            "method": "statistical",
            "features": {
                "current_delay": current_delay,
                "historical_avg_delay": historical_delay,
                "uncertainty_minutes": uncertainty,
            },
            "uncertainty_minutes": round(uncertainty, 1),
            "source": "ai_predicted",
            "created_at": datetime.now(timezone.utc).isoformat(),
        }

        await self._cache.set(cache_key, result, ttl=600)
        return result

    async def predict_delay(
        self,
        db: AsyncSession,
        train_number: str,
        station_code: str,
    ) -> Optional[Dict[str, Any]]:
        """Predict delay for a train at a specific station."""
        eta = await self.predict_eta(db, train_number, station_code)
        if eta is None:
            return None
        return {
            "train_number": train_number,
            "station_code": station_code,
            "predicted_delay_minutes": eta["delay_minutes"],
            "confidence": eta["confidence"],
            "uncertainty_minutes": eta["uncertainty_minutes"],
            "method": eta["method"],
            "model_version": eta["model_version"],
        }

    async def get_historical_punctuality(
        self, db: AsyncSession, train_number: str
    ) -> Dict[str, Any]:
        """Get historical punctuality statistics for a train."""
        train = (
            (await db.execute(
                select(Train).where(Train.number == train_number)
            )).scalar_one_or_none()
        )
        if not train:
            return {}

        snapshots = (
            (await db.execute(
                select(TrainStatusSnapshot)
                .where(TrainStatusSnapshot.train_id == train.id)
                .limit(100)
            )).scalars().all()
        )

        if not snapshots:
            return {
                "train_number": train_number,
                "sample_size": 0,
                "avg_delay": None,
                "pct_on_time": None,
                "pct_delayed": None,
            }

        delays = [s.delay_minutes for s in snapshots]
        on_time = sum(1 for d in delays if d <= 5)
        delayed = sum(1 for d in delays if d > 5)

        return {
            "train_number": train_number,
            "sample_size": len(snapshots),
            "avg_delay": round(mean(delays), 1) if delays else 0,
            "max_delay": max(delays) if delays else 0,
            "min_delay": min(delays) if delays else 0,
            "pct_on_time": round(100 * on_time / len(delays), 1),
            "pct_delayed": round(100 * delayed / len(delays), 1),
        }

    async def evaluate_model(
        self, db: AsyncSession
    ) -> List[Dict[str, Any]]:
        """Evaluate prediction model performance.

        Measures MAE, RMSE on historical data.
        Uses time-based validation to avoid data leakage.
        """
        trains = (
            (await db.execute(select(Train))).scalars().all()
        )

        errors = []
        for train in trains:
            snapshots = (
                (await db.execute(
                    select(TrainStatusSnapshot)
                    .where(TrainStatusSnapshot.train_id == train.id)
                    .order_by(TrainStatusSnapshot.captured_at)
                    .limit(50)
                )).scalars().all()
            )

            if len(snapshots) < 5:
                continue

            # Split: use first 80% for "training", last 20% for "testing"
            split = int(len(snapshots) * 0.8)
            test_set = snapshots[split:]

            for snap in test_set:
                # Simple baseline: predict current delay stays same
                if split > 0:
                    predicted = snapshots[split - 1].delay_minutes
                    actual = snap.delay_minutes
                    errors.append(abs(predicted - actual))

        if not errors:
            return [
                {
                    "model_version": self._model_version,
                    "metric": "no_data",
                    "value": 0.0,
                    "sample_size": 0,
                    "description": "Insufficient data for evaluation",
                }
            ]

        mae = mean(errors)
        rmse = math.sqrt(mean(e ** 2 for e in errors))

        return [
            {
                "model_version": self._model_version,
                "metric": "MAE",
                "value": round(mae, 2),
                "sample_size": len(errors),
                "description": "Mean Absolute Error in minutes",
            },
            {
                "model_version": self._model_version,
                "metric": "RMSE",
                "value": round(rmse, 2),
                "sample_size": len(errors),
                "description": "Root Mean Square Error in minutes",
            },
            {
                "model_version": self._model_version,
                "metric": "MAE_le_10",
                "value": round(100 * sum(1 for e in errors if e <= 10) / len(errors), 1),
                "sample_size": len(errors),
                "description": "Percentage of predictions within 10 minutes",
            },
        ]

    async def _get_current_delay(
        self, db: AsyncSession, train_id: int
    ) -> Optional[int]:
        """Get current delay from latest snapshot."""
        snapshot = (
            (await db.execute(
                select(TrainStatusSnapshot)
                .where(TrainStatusSnapshot.train_id == train_id)
                .order_by(TrainStatusSnapshot.captured_at.desc())
                .limit(1)
            )).scalars().first()
        )
        return snapshot.delay_minutes if snapshot else None

    async def _get_historical_delay(
        self, db: AsyncSession, train_id: int
    ) -> Optional[float]:
        """Get historical average delay for a train."""
        snapshots = (
            (await db.execute(
                select(TrainStatusSnapshot)
                .where(TrainStatusSnapshot.train_id == train_id)
                .limit(50)
            )).scalars().all()
        )
        if not snapshots:
            return None
        return mean([s.delay_minutes for s in snapshots])

    async def _calculate_uncertainty(
        self, db: AsyncSession, train_id: int
    ) -> float:
        """Calculate prediction uncertainty based on historical variance."""
        snapshots = (
            (await db.execute(
                select(TrainStatusSnapshot)
                .where(TrainStatusSnapshot.train_id == train_id)
                .limit(50)
            )).scalars().all()
        )
        if len(snapshots) < 3:
            return 15.0  # Default uncertainty for insufficient data

        delays = [s.delay_minutes for s in snapshots]
        if len(delays) < 2:
            return 15.0

        std = stdev(delays) if len(delays) > 1 else 0
        return max(5.0, min(std, 30.0))  # Clamp between 5 and 30 minutes


# Global prediction engine
_prediction_engine: Optional[PredictionEngine] = None


def get_prediction_engine() -> PredictionEngine:
    global _prediction_engine
    if _prediction_engine is None:
        _prediction_engine = PredictionEngine()
    return _prediction_engine
