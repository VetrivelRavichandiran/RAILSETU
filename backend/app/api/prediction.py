"""Phase 7: Predictive ETA and Delay Intelligence endpoints."""
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, Query, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from app.models import get_db, Train, Station
from app.services.prediction import get_prediction_engine
from app.services.seed_data import ensure_seed_data
from sqlalchemy import select

router = APIRouter(prefix="/predict", tags=["prediction"])


@router.get("/eta/{train_number}/{station_code}")
async def get_eta_prediction(
    train_number: str,
    station_code: str,
    db: AsyncSession = Depends(get_db),
):
    """Get ETA prediction for a train at a station."""
    await ensure_seed_data(db)
    train = (
        (await db.execute(
            select(Train).where(Train.number == train_number)
        )).scalar_one_or_none()
    )
    if not train:
        raise HTTPException(status_code=404, detail="Train not found")

    station = (
        (await db.execute(
            select(Station).where(Station.code == station_code)
        )).scalar_one_or_none()
    )
    if not station:
        raise HTTPException(status_code=404, detail="Station not found")

    engine = get_prediction_engine()
    result = await engine.predict_eta(db, train_number, station_code)
    if result is None:
        raise HTTPException(status_code=404, detail="No route found for this station")
    return result


@router.get("/delay/{train_number}/{station_code}")
async def get_delay_prediction(
    train_number: str,
    station_code: str,
    db: AsyncSession = Depends(get_db),
):
    """Get delay prediction for a train at a station."""
    await ensure_seed_data(db)
    engine = get_prediction_engine()
    result = await engine.predict_delay(db, train_number, station_code)
    if result is None:
        raise HTTPException(status_code=404, detail="Prediction not available")
    return result


@router.get("/punctuality/{train_number}")
async def get_train_punctuality(
    train_number: str,
    db: AsyncSession = Depends(get_db),
):
    """Get historical punctuality statistics for a train."""
    await ensure_seed_data(db)
    engine = get_prediction_engine()
    result = await engine.get_historical_punctuality(db, train_number)
    if not result:
        raise HTTPException(status_code=404, detail="Train not found")
    return result


@router.get("/evaluation")
async def get_model_evaluation(
    db: AsyncSession = Depends(get_db),
):
    """Get prediction model evaluation metrics."""
    engine = get_prediction_engine()
    evaluation = await engine.evaluate_model(db)
    return {
        "evaluation": evaluation,
        "model_version": engine._model_version,
        "generated_at": datetime.now(timezone.utc),
    }


@router.get("/report")
async def get_prediction_report(
    db: AsyncSession = Depends(get_db),
):
    """Get comprehensive prediction report with evaluations."""
    engine = get_prediction_engine()
    evaluation = await engine.evaluate_model(db)

    # Generate predictions for all trains at their next station
    trains = (
        (await db.execute(
            select(Train)
        )).scalars().all()
    )

    predictions = []
    for train in trains:
        # Get next stop
        stops = (
            (await db.execute(
                select(Station)
                .join(
                    __import__("sqlalchemy").orm.aliased(
                        __import__("app.models", fromlist=["RouteStop"]).RouteStop
                    )
                )
                .where(__import__("app.models", fromlist=["RouteStop"]).RouteStop.train_id == train.id)
                .limit(1)
            )).scalars().all()
        )
        if stops:
            result = await engine.predict_eta(db, train.number, stops[0].code)
            if result:
                predictions.append(result)

    return {
        "predictions": predictions,
        "evaluation": evaluation,
        "model_version": engine._model_version,
        "generated_at": datetime.now(timezone.utc),
    }
