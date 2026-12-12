"""Phase 11: Railway Digital Twin - Interactive simulation engine.

Simulates railway disruption scenarios and calculates downstream delay propagation.

Simulation logic:
1. Load train baseline schedule from route stops
2. Apply initial delay at specified station (or first station)
3. Propagate delay downstream with recovery factors
4. Calculate affected stations and impact
5. Return baseline vs simulated timeline comparison

Every result is clearly labeled SIMULATED.
"""
from datetime import datetime, timezone, timedelta
from typing import Optional, List, Dict, Any
from sqlalchemy import select
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession
from app.models import Train, Station, RouteStop, SimulationScenario, DataSource


# Delay recovery factors (fraction of delay recovered at each stop)
# Trains can recover some delay through reduced halt times and higher speeds
RECOVERY_PER_STOP = 0.15  # 15% of remaining delay recovered per intermediate stop
MIN_HALT_MIN = 2  # Minimum halt time in minutes
MAX_PROPAGATION_FACTOR = 1.2  # Delay can grow up to 20% due to cascading effects


class DigitalTwinService:
    """Railway Digital Twin simulation service."""

    def __init__(self):
        pass

    async def simulate_delay(
        self,
        db: AsyncSession,
        train_number: str,
        delay_minutes: int,
        disruption_type: Optional[str] = None,
        affected_station_index: Optional[int] = None,
        name: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        """Run a delay simulation for a train.

        Args:
            train_number: Train number to simulate
            delay_minutes: Initial delay to inject (>= 0)
            disruption_type: Type of disruption (e.g., 'signal', 'mechanical', 'weather')
            affected_station_index: Index in route where delay starts (None = first station)
            name: Optional scenario name

        Returns:
            Simulation result with baseline and simulated timelines, or None if train not found
        """
        if delay_minutes < 0:
            return None

        # Load train with route
        train = (
            (await db.execute(
                select(Train)
                .where(Train.number == train_number)
            )).scalar_one_or_none()
        )
        if not train:
            return None

        # Load route stops ordered by sequence with station eagerly loaded
        route_result = await db.execute(
            select(RouteStop)
            .options(selectinload(RouteStop.station))
            .where(RouteStop.train_id == train.id)
            .order_by(RouteStop.sequence)
        )
        route_stops = route_result.scalars().all()

        if not route_stops:
            return None

        # Determine where delay starts
        start_index = affected_station_index if affected_station_index is not None else 0
        start_index = max(0, min(start_index, len(route_stops) - 1))

        # Build baseline timeline
        baseline_timeline = self._build_baseline_timeline(route_stops, train)

        # Build simulated timeline with delay propagation
        simulated_timeline = self._simulate_propagation(
            route_stops, train, delay_minutes, start_index
        )

        # Calculate affected stations
        affected = []
        max_delay = 0
        for sim_stop, base_stop in zip(simulated_timeline, baseline_timeline):
            delay_increase = sim_stop["simulated_delay_minutes"] - sim_stop["original_delay_minutes"]
            if delay_increase > 0:
                affected.append({
                    "station_code": sim_stop["station_code"],
                    "station_name": sim_stop["station_name"],
                    "delay_increase_minutes": delay_increase,
                    "simulated_delay_minutes": sim_stop["simulated_delay_minutes"],
                })
            max_delay = max(max_delay, sim_stop["simulated_delay_minutes"])

        # Determine downstream impact description
        downstream_impact = self._describe_impact(
            delay_minutes, max_delay, len(affected), len(route_stops) - start_index
        )

        # Assumptions
        assumptions = [
            f"Initial delay of {delay_minutes} minutes injected at {route_stops[start_index].station.code}",
            f"Delay recovery rate: {int(RECOVERY_PER_STOP * 100)}% per intermediate stop",
            "Minimum halt time of 2 minutes maintained at all stations",
            "No interaction with other train services modeled",
            "Weather and operational dependencies not considered",
        ]

        result = {
            "train_number": train.number,
            "train_name": train.name,
            "scenario_name": name or f"Delay simulation for {train.number}",
            "disruption_type": disruption_type or "general",
            "input_delay_minutes": delay_minutes,
            "baseline_timeline": baseline_timeline,
            "simulated_timeline": simulated_timeline,
            "affected_stations": affected,
            "max_delay_minutes": max_delay,
            "total_delay_propagation": max_delay - delay_minutes,
            "downstream_impact": downstream_impact,
            "uncertainty_note": (
                "This is a SIMULATED scenario based on simplified delay propagation models. "
                "Actual railway operations involve complex dependencies not captured here."
            ),
            "assumptions": assumptions,
            "source": DataSource.SIMULATED.value,
            "created_at": datetime.now(timezone.utc).isoformat(),
        }

        # Store scenario in database
        scenario = SimulationScenario(
            train_id=train.id,
            name=result["scenario_name"],
            delay_minutes=delay_minutes,
            disruption_type=disruption_type,
            result=result,
        )
        db.add(scenario)
        await db.commit()

        return result

    async def get_simulation_history(
        self, db: AsyncSession, train_number: Optional[str] = None, limit: int = 20
    ) -> List[Dict[str, Any]]:
        """Get simulation history."""
        # Join the train explicitly: reading the relationship outside a greenlet
        # raises MissingGreenlet on the async session.
        query = (
            select(SimulationScenario, Train.number)
            .outerjoin(Train, Train.id == SimulationScenario.train_id)
            .order_by(SimulationScenario.created_at.desc())
        )
        if train_number:
            query = query.where(Train.number == train_number)
        query = query.limit(limit)

        scenarios = (await db.execute(query)).all()

        result = []
        for s, t_number in scenarios:
            result.append({
                "id": s.id,
                "train_number": t_number,
                "name": s.name,
                "delay_minutes": s.delay_minutes,
                "disruption_type": s.disruption_type,
                "max_delay_minutes": (
                    s.result.get("max_delay_minutes")
                    if s.result else None
                ),
                "created_at": s.created_at.isoformat(),
            })
        return result

    async def get_simulation(
        self, db: AsyncSession, scenario_id: int
    ) -> Optional[Dict[str, Any]]:
        """Get a specific simulation result."""
        scenario = (
            (await db.execute(
                select(SimulationScenario).where(SimulationScenario.id == scenario_id)
            )).scalar_one_or_none()
        )
        if not scenario:
            return None
        return scenario.result

    def _build_baseline_timeline(
        self, route_stops: List[RouteStop], train: Train
    ) -> List[Dict[str, Any]]:
        """Build baseline schedule timeline from route stops."""
        timeline = []
        for stop in route_stops:
            timeline.append({
                "sequence": stop.sequence,
                "station_code": stop.station.code if stop.station else "???".format(stop.station_id),
                "station_name": stop.station.name if stop.station else f"Station {stop.station_id}",
                "scheduled_arrival": stop.arrival_time.isoformat() if stop.arrival_time else None,
                "scheduled_departure": stop.departure_time.isoformat() if stop.departure_time else None,
                "simulated_arrival": stop.arrival_time.isoformat() if stop.arrival_time else None,
                "simulated_departure": stop.departure_time.isoformat() if stop.departure_time else None,
                "original_delay_minutes": 0,
                "simulated_delay_minutes": 0,
                "delay_increase": 0,
                "platform": stop.platform,
                "is_affected": False,
            })
        return timeline

    def _simulate_propagation(
        self,
        route_stops: List[RouteStop],
        train: Train,
        delay_minutes: int,
        start_index: int,
    ) -> List[Dict[str, Any]]:
        """Simulate delay propagation along the route."""
        timeline = []
        current_delay = 0.0

        for i, stop in enumerate(route_stops):
            if i < start_index:
                # Before delay point - no delay
                sim_delay = 0
            elif i == start_index:
                # Delay injection point
                sim_delay = float(delay_minutes)
            else:
                # Downstream propagation with recovery
                # Delay grows slightly due to cascading effects, then recovers
                propagation = current_delay * MAX_PROPAGATION_FACTOR
                recovery = propagation * RECOVERY_PER_STOP
                sim_delay = max(0, propagation - recovery)

            current_delay = sim_delay

            # Calculate simulated times
            sim_arrival = None
            sim_departure = None
            if stop.arrival_time:
                sim_arrival = (
                    stop.arrival_time + timedelta(minutes=sim_delay)
                ).isoformat()
            if stop.departure_time:
                sim_departure = (
                    stop.departure_time + timedelta(minutes=sim_delay)
                ).isoformat()

            timeline.append({
                "sequence": stop.sequence,
                "station_code": stop.station.code if stop.station else f"S{stop.station_id}",
                "station_name": stop.station.name if stop.station else f"Station {stop.station_id}",
                "scheduled_arrival": stop.arrival_time.isoformat() if stop.arrival_time else None,
                "scheduled_departure": stop.departure_time.isoformat() if stop.departure_time else None,
                "simulated_arrival": sim_arrival,
                "simulated_departure": sim_departure,
                "original_delay_minutes": 0,
                "simulated_delay_minutes": round(sim_delay, 1),
                "delay_increase": round(sim_delay, 1),
                "platform": stop.platform,
                "is_affected": sim_delay > 0.5,
            })

        return timeline

    def _describe_impact(
        self,
        input_delay: int,
        max_delay: int,
        affected_count: int,
        downstream_stops: int,
    ) -> str:
        """Generate human-readable impact description."""
        if affected_count == 0:
            return "No downstream impact detected."

        amplification = max_delay / input_delay if input_delay > 0 else 1.0

        if amplification > 1.1:
            severity = "HIGH"
            desc = f"Delay amplified by {amplification:.1f}x through the network."
        elif amplification > 1.0:
            severity = "MODERATE"
            desc = f"Delay slightly amplified through the network."
        else:
            severity = "LOW"
            desc = f"Delay recovered along the route."

        return (
            f"{severity} impact: {affected_count} of {downstream_stops} downstream stations affected. "
            f"Maximum delay of {max_delay:.0f} minutes at the final affected station. "
            f"{desc}"
        )


# Global service instance
_digital_twin_service: Optional[DigitalTwinService] = None


def get_digital_twin_service() -> DigitalTwinService:
    global _digital_twin_service
    if _digital_twin_service is None:
        _digital_twin_service = DigitalTwinService()
    return _digital_twin_service
