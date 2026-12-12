"""Phase 11: Railway Digital Twin endpoints.

Interactive railway simulation engine:
- Select train and route
- Apply hypothetical delays and disruption scenarios
- Calculate downstream delay propagation
- Compare baseline vs simulated timelines
- Store scenario history
- Replay simulations
"""
from fastapi import APIRouter, Depends, Query, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from app.models import get_db
from app.services.digital_twin import get_digital_twin_service
from app.services.seed_data import ensure_seed_data

router = APIRouter(prefix="/digital-twin", tags=["digital-twin"])


@router.post("/simulate")
async def simulate_delay(
    train_number: str = Query(..., description="Train number to simulate"),
    delay_minutes: int = Query(..., ge=0, le=720, description="Initial delay in minutes"),
    disruption_type: str | None = Query(None, description="Type of disruption"),
    affected_station_index: int | None = Query(
        None, ge=0, description="Route index where delay starts"
    ),
    name: str | None = Query(None, max_length=255, description="Scenario name"),
    db: AsyncSession = Depends(get_db),
):
    """Run a delay simulation for a train.

    Simulates how an initial delay propagates downstream through the route.
    Every result is labeled SIMULATED.
    """
    await ensure_seed_data(db)
    service = get_digital_twin_service()
    result = await service.simulate_delay(
        db, train_number, delay_minutes,
        disruption_type, affected_station_index, name,
    )
    if result is None:
        raise HTTPException(
            status_code=404,
            detail="Train not found or no route data available",
        )
    return result


@router.get("/history")
async def get_simulation_history(
    train_number: str | None = None,
    limit: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
):
    """Get simulation history, optionally filtered by train."""
    service = get_digital_twin_service()
    history = await service.get_simulation_history(db, train_number, limit)
    return {"history": history, "count": len(history)}


@router.get("/scenarios/{scenario_id}")
async def get_simulation(
    scenario_id: int,
    db: AsyncSession = Depends(get_db),
):
    """Get a specific simulation result by ID."""
    service = get_digital_twin_service()
    result = await service.get_simulation(db, scenario_id)
    if result is None:
        raise HTTPException(status_code=404, detail="Simulation not found")
    return result
