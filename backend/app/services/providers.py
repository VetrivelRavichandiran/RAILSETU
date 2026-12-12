"""Provider abstraction layer for railway data sources.

This module defines the interface and implementations for railway data providers.
Primary provider: RailRadar (https://railradar.in/docs)
Fallback provider: Mock provider for testing without credentials.
"""
from abc import ABC, abstractmethod
import asyncio
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Optional
import httpx
from app.core.config import settings


@dataclass
class ProviderHealth:
    """Health status of a data provider."""
    name: str
    status: str  # "healthy", "degraded", "unavailable"
    configured: bool
    last_check: Optional[datetime] = None
    latency_ms: Optional[int] = None
    error: Optional[str] = None


@dataclass
class TrainInfo:
    """Train information from a provider."""
    number: str
    name: str
    train_type: Optional[str] = None
    source_station_code: Optional[str] = None
    destination_station_code: Optional[str] = None
    days_of_operation: Optional[str] = None
    average_speed: Optional[float] = None
    source_timestamp: Optional[datetime] = None
    provider: str = "unknown"


@dataclass
class StationInfo:
    """Station information from a provider."""
    code: str
    name: str
    city: Optional[str] = None
    state: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    platform_count: Optional[int] = None
    is_major: bool = False
    source_timestamp: Optional[datetime] = None
    provider: str = "unknown"


@dataclass
class TrainRunningStatus:
    """Real-time running status of a train."""
    train_number: str
    status: str  # on_time, moving, stopped, delayed, arrived, cancelled
    current_station_code: Optional[str] = None
    previous_station_code: Optional[str] = None
    next_station_code: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    delay_minutes: int = 0
    speed_kmph: Optional[float] = None
    source_timestamp: Optional[datetime] = None
    provider: str = "unknown"
    # RailRadar reports isLive=false when the position is estimated from the
    # timetable instead of observed GPS reports. Never present it as live.
    is_live: bool = True


@dataclass
class RouteStopInfo:
    """A single stop in a train's route."""
    station_code: str
    station_name: str
    sequence: int
    arrival_time: Optional[datetime] = None
    departure_time: Optional[datetime] = None
    halt_duration_min: Optional[int] = None
    distance_km: Optional[float] = None
    platform: Optional[str] = None


@dataclass
class TrainRoute:
    """Complete route for a train."""
    train_number: str
    train_name: str
    stops: list[RouteStopInfo] = field(default_factory=list)
    source_timestamp: Optional[datetime] = None
    provider: str = "unknown"


class RailwayProvider(ABC):
    """Abstract base class for railway data providers."""

    @property
    @abstractmethod
    def name(self) -> str:
        ...

    @abstractmethod
    async def health_check(self) -> ProviderHealth:
        ...

    @abstractmethod
    async def search_trains(self, query: str, limit: int = 20) -> list[TrainInfo]:
        ...

    @abstractmethod
    async def search_stations(self, query: str, limit: int = 20) -> list[StationInfo]:
        ...

    @abstractmethod
    async def get_train_details(self, train_number: str) -> Optional[TrainInfo]:
        ...

    @abstractmethod
    async def get_train_route(self, train_number: str) -> Optional[TrainRoute]:
        ...

    @abstractmethod
    async def get_train_running_status(self, train_number: str) -> Optional[TrainRunningStatus]:
        ...


class RailRadarProvider(RailwayProvider):
    """RailRadar API provider (https://railradar.in/docs).

    Endpoints used (all under /v1 and wrapped in a {success, data, meta} envelope):
      GET /v1/lookup/search/trains?q=
      GET /v1/lookup/search/stations?q=&limit=
      GET /v1/trains/{number}?haltsOnly=true
      GET /v1/trains/{number}/live?includeCoordinates=true

    Auth: `Authorization: Bearer <key>` (or `X-Api-Key`).
    """

    def __init__(self, api_key: str = "", base_url: str = "", client: Optional[httpx.AsyncClient] = None):
        self.api_key = api_key or settings.RAILRADAR_API_KEY
        self.base_url = (base_url or settings.RAILRADAR_BASE_URL).rstrip("/")
        self._client = client
        self._owns_client = client is None
        self._circuit_breaker_failures = 0
        self._circuit_breaker_open_until: Optional[datetime] = None
        self._rate_limit_remaining = 100
        self._rate_limit_reset: Optional[datetime] = None

    @property
    def name(self) -> str:
        return "railradar"

    def _get_client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            headers = {"Accept": "application/json"}
            if self.api_key:
                headers["Authorization"] = f"Bearer {self.api_key}"
                headers["X-Api-Key"] = self.api_key
            self._client = httpx.AsyncClient(
                base_url=self.base_url,
                headers=headers,
                timeout=25.0,
            )
            self._owns_client = True
        return self._client

    async def close(self):
        if self._client and not self._client.is_closed and self._owns_client:
            await self._client.aclose()

    async def _request(
        self, path: str, params: Optional[dict] = None, timeout: Optional[float] = None
    ) -> Optional[dict]:
        """Call RailRadar and return the `data` member of the envelope.

        Returns None for 404. Raises typed provider errors for everything else
        so the service layer can retry, degrade or report honestly.
        """
        if not self.api_key:
            raise ProviderAuthError("RailRadar API key is not configured")

        await self._check_rate_limit()
        headers = {"Accept": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
            headers["X-Api-Key"] = self.api_key
        try:
            resp = await self._get_client().get(
                path,
                params=params,
                headers=headers,
                timeout=timeout if timeout is not None else 25.0,
            )
        except httpx.TimeoutException:
            raise ProviderTimeout("RailRadar request timed out")
        except httpx.HTTPError as e:
            raise ProviderError(f"RailRadar request failed: {e}")

        self._update_rate_limit(dict(resp.headers))

        if resp.status_code == 404:
            return None
        if resp.status_code in (401, 403):
            raise ProviderAuthError(
                "RailRadar rejected the API key (HTTP %s)" % resp.status_code
            )
        if resp.status_code == 429:
            raise RateLimitExceeded("RailRadar rate limit exceeded")
        if resp.status_code >= 400:
            detail = ""
            try:
                body = resp.json()
                err = body.get("error") or {}
                detail = err.get("message") or body.get("message") or ""
            except ValueError:
                pass
            raise ProviderError(f"RailRadar HTTP {resp.status_code}: {detail or 'request failed'}")

        try:
            payload = resp.json()
        except ValueError:
            raise ProviderError("RailRadar returned invalid JSON")

        if not isinstance(payload, dict) or payload.get("success") is False:
            raise ProviderError("RailRadar reported an unsuccessful response")
        return payload.get("data")

    async def health_check(self) -> ProviderHealth:
        if not self.api_key:
            return ProviderHealth(
                name=self.name,
                status="unavailable",
                configured=False,
                error="API key not configured",
            )

        if self._circuit_breaker_open_until and datetime.now(timezone.utc) < self._circuit_breaker_open_until:
            return ProviderHealth(
                name=self.name,
                status="unavailable",
                configured=True,
                error="Circuit breaker open",
            )

        start = datetime.now(timezone.utc)
        try:
            await self._request("/v1/lookup/search/stations", params={"q": "NDLS", "limit": 1})
            latency = int((datetime.now(timezone.utc) - start).total_seconds() * 1000)
            self._circuit_breaker_failures = 0
            return ProviderHealth(
                name=self.name,
                status="healthy",
                configured=True,
                last_check=start,
                latency_ms=latency,
            )
        except ProviderAuthError as e:
            return ProviderHealth(
                name=self.name,
                status="degraded",
                configured=True,
                last_check=start,
                error=str(e),
            )
        except Exception as e:
            self._circuit_breaker_failures += 1
            if self._circuit_breaker_failures >= 5:
                self._circuit_breaker_open_until = datetime.now(timezone.utc) + timedelta(minutes=1)
            return ProviderHealth(
                name=self.name,
                status="unavailable",
                configured=True,
                last_check=start,
                error=str(e),
            )

    async def _check_rate_limit(self):
        """Check local rate limit tracking."""
        if self._rate_limit_reset and datetime.now(timezone.utc) > self._rate_limit_reset:
            self._rate_limit_remaining = 100
            self._rate_limit_reset = None

        if self._rate_limit_remaining <= 0:
            raise RateLimitExceeded("Rate limit exceeded")

    def _update_rate_limit(self, headers: dict):
        """Update rate limit tracking from response headers."""
        lowered = {str(k).lower(): v for k, v in headers.items()}
        remaining = lowered.get("x-ratelimit-remaining")
        reset = lowered.get("x-ratelimit-reset")
        if remaining is not None:
            try:
                self._rate_limit_remaining = int(remaining)
            except (TypeError, ValueError):
                pass
        if reset:
            try:
                self._rate_limit_reset = datetime.fromtimestamp(int(reset), tz=timezone.utc)
            except (ValueError, OSError, TypeError):
                pass

    # ---- Public provider interface ----
    async def search_trains(self, query: str, limit: int = 20) -> list[TrainInfo]:
        data = await self._request(
            "/v1/lookup/search/trains", params={"q": query}
        )
        return self._parse_train_list(data or [], limit)

    async def search_stations(self, query: str, limit: int = 20) -> list[StationInfo]:
        data = await self._request(
            "/v1/lookup/search/stations",
            params={"q": query, "limit": max(1, min(limit, 50))},
        )
        return self._parse_station_list(data or [])

    async def get_train_details(self, train_number: str) -> Optional[TrainInfo]:
        data = await self._request(
            f"/v1/trains/{train_number}", params={"haltsOnly": "true"}
        )
        if not data or not data.get("train"):
            return None
        return self._parse_train_info(data["train"])

    async def get_train_route(self, train_number: str) -> Optional[TrainRoute]:
        data = await self._request(
            f"/v1/trains/{train_number}", params={"haltsOnly": "true"}
        )
        if not data or not data.get("route"):
            return None
        return self._parse_route(data)

    async def get_train_running_status(self, train_number: str) -> Optional[TrainRunningStatus]:
        # RailRadar's live endpoint stalls now and then. A good answer comes in
        # 1-3 s, so a short timeout and three tries are faster than one long wait.
        # haltsOnly keeps the body small.
        params = {"includeCoordinates": "true", "haltsOnly": "true"}
        data = None
        for attempt in range(3):
            try:
                data = await self._request(
                    f"/v1/trains/{train_number}/live",
                    params=params,
                    timeout=10.0,
                )
                break
            except ProviderTimeout:
                if attempt == 2:
                    raise
                await asyncio.sleep(0.5)
            except ProviderError as exc:
                # HTTP 5xx from the edge is worth another try; 4xx is not.
                if attempt < 2 and " HTTP 5" in str(exc):
                    await asyncio.sleep(0.5)
                    continue
                raise
        if not data:
            return None
        return self._parse_running_status(data)

    # ---- Parsing helpers ----
    @staticmethod
    def _days_of_operation(run_days: Optional[list]) -> Optional[str]:
        """Compact MTWTFSS-style string from RailRadar's ['mon', ...] list."""
        if not run_days:
            return None
        order = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
        lowered = {str(d).lower()[:3] for d in run_days}
        if lowered >= set(order):
            return "MTWTFSS"
        return "".join(d[0].upper() for d in order if d in lowered)

    @staticmethod
    def _station_code(value: Optional[dict]) -> Optional[str]:
        if not isinstance(value, dict):
            return None
        return value.get("code")

    def _parse_train_list(self, data, limit: int) -> list[TrainInfo]:
        if not isinstance(data, list):
            return []
        results = []
        for item in data[:limit]:
            results.append(
                TrainInfo(
                    number=str(item.get("number", "")),
                    name=str(item.get("name", "")),
                    train_type=item.get("type"),
                    source_station_code=item.get("source"),
                    destination_station_code=item.get("dest"),
                    days_of_operation=self._days_of_operation(item.get("runDays")),
                    average_speed=item.get("avgSpeed"),
                    source_timestamp=datetime.now(timezone.utc),
                    provider=self.name,
                )
            )
        return results

    def _parse_station_list(self, data) -> list[StationInfo]:
        if not isinstance(data, list):
            return []
        return [
            StationInfo(
                code=str(item.get("code", "")),
                name=str(item.get("name", "")),
                city=item.get("city"),
                state=item.get("state"),
                latitude=item.get("lat"),
                longitude=item.get("lng") or item.get("lon"),
                platform_count=item.get("platforms"),
                is_major=(item.get("haltCount") or 0) >= 100,
                source_timestamp=datetime.now(timezone.utc),
                provider=self.name,
            )
            for item in data
        ]

    def _parse_train_info(self, item: dict) -> TrainInfo:
        return TrainInfo(
            number=str(item.get("number", "")),
            name=str(item.get("name", "")),
            train_type=item.get("type"),
            source_station_code=self._station_code(item.get("source")),
            destination_station_code=self._station_code(item.get("destination")),
            days_of_operation=self._days_of_operation(item.get("runDays")),
            average_speed=item.get("avgSpeed"),
            source_timestamp=datetime.now(timezone.utc),
            provider=self.name,
        )

    @staticmethod
    def _clock(value: Optional[str], day: Optional[int]) -> Optional[datetime]:
        """Turn a RailRadar "HH:MM" + day offset into a datetime.

        RailRadar schedules carry wall-clock times and a day number. The date
        part is built from today, so callers must treat it as timetable data.
        """
        if not value or ":" not in str(value):
            return None
        try:
            hours, minutes = str(value).split(":")[:2]
            base = datetime.now(timezone.utc) + timedelta(days=max(int(day or 1) - 1, 0))
            return base.replace(hour=int(hours), minute=int(minutes), second=0, microsecond=0)
        except (ValueError, TypeError):
            return None

    def _parse_route(self, data: dict) -> TrainRoute:
        train = data.get("train") or {}
        stops = []
        for idx, item in enumerate(data.get("route") or []):
            station = item.get("station") or {}
            arrival = self._clock(item.get("arrival"), item.get("arrivalDay"))
            departure = self._clock(item.get("departure"), item.get("departureDay"))
            halt = None
            if arrival and departure and departure >= arrival:
                halt = int((departure - arrival).total_seconds() // 60)
            stops.append(
                RouteStopInfo(
                    station_code=str(station.get("code", "")),
                    station_name=str(station.get("name", "")),
                    sequence=int(item.get("sequence", idx + 1)),
                    arrival_time=arrival,
                    departure_time=departure,
                    halt_duration_min=halt,
                    distance_km=item.get("distance"),
                    platform=str(item.get("platform")) if item.get("platform") else None,
                )
            )

        return TrainRoute(
            train_number=str(train.get("number", "")),
            train_name=str(train.get("name", "")),
            stops=stops,
            source_timestamp=datetime.now(timezone.utc),
            provider=self.name,
        )

    def _parse_running_status(self, data: dict) -> TrainRunningStatus:
        current = data.get("currentLocation") or {}
        previous = data.get("previousHalt") or {}
        next_halt = data.get("nextHalt") or {}
        raw_status = str(data.get("status") or "").lower()
        delay = int(data.get("delayMinutes") or 0)
        speed = current.get("speedKmh")

        if raw_status in ("completed", "arrived", "terminated"):
            status = "arrived"
        elif speed and float(speed) > 5:
            status = "moving"
        elif current.get("status") == "at-station" or raw_status in ("not-started", "yet-to-start"):
            status = "stopped"
        elif delay >= 5:
            status = "delayed"
        else:
            status = "moving"

        if status == "moving" and delay >= 5:
            status = "delayed"

        # Coordinates come from the matching route stop when the provider
        # includes them; otherwise the last known station is reported instead.
        latitude = None
        longitude = None
        current_code = current.get("stationCode")
        for stop in data.get("route") or []:
            if stop.get("stationCode") == current_code and stop.get("lat") is not None:
                latitude = stop.get("lat")
                longitude = stop.get("lng")
                break

        source_timestamp = None
        if data.get("lastUpdatedAt"):
            try:
                source_timestamp = datetime.fromisoformat(str(data["lastUpdatedAt"]).replace("Z", "+00:00"))
            except ValueError:
                source_timestamp = None

        return TrainRunningStatus(
            train_number=str(data.get("trainNumber", "")),
            status=status,
            current_station_code=current_code,
            previous_station_code=previous.get("stationCode"),
            next_station_code=next_halt.get("stationCode"),
            latitude=latitude,
            longitude=longitude,
            delay_minutes=delay,
            speed_kmph=speed,
            source_timestamp=source_timestamp or datetime.now(timezone.utc),
            provider=self.name,
            is_live=bool(data.get("isLive", False)),
        )


class MockRailwayProvider(RailwayProvider):
    """Mock provider for testing without external credentials.

    Provides deterministic mock data based on the seed dataset.
    """

    def __init__(self):
        self._seed_trains = {
            "12301": TrainInfo(number="12301", name="Howrah Rajdhani", train_type="Rajdhani",
                               source_station_code="NDLS", destination_station_code="HWH",
                               days_of_operation="MTWTFSS", average_speed=85.0, provider="mock"),
            "12951": TrainInfo(number="12951", name="Mumbai Rajdhani", train_type="Rajdhani",
                               source_station_code="BCT", destination_station_code="NDLS",
                               days_of_operation="MTWTFSS", average_speed=85.0, provider="mock"),
            "12621": TrainInfo(number="12621", name="Tamil Nadu Express", train_type="Superfast",
                               source_station_code="NDLS", destination_station_code="MAS",
                               days_of_operation="MTWTFSS", average_speed=80.0, provider="mock"),
            "12002": TrainInfo(number="12002", name="Bhopal Shatabdi", train_type="Shatabdi",
                               source_station_code="NDLS", destination_station_code="BPL",
                               days_of_operation="MTWTFSS", average_speed=90.0, provider="mock"),
            "12627": TrainInfo(number="12627", name="Karnataka Express", train_type="Superfast",
                               source_station_code="NDLS", destination_station_code="SBC",
                               days_of_operation="MTWTFSS", average_speed=78.0, provider="mock"),
            "16348": TrainInfo(number="16348", name="Mangaluru Express", train_type="Superfast",
                               source_station_code="SBC", destination_station_code="TVC",
                               days_of_operation="MTWTFSS", average_speed=75.0, provider="mock"),
            "12302": TrainInfo(number="12302", name="New Delhi Rajdhani", train_type="Rajdhani",
                               source_station_code="HWH", destination_station_code="NDLS",
                               days_of_operation="MTWTFSS", average_speed=85.0, provider="mock"),
            "12952": TrainInfo(number="12952", name="New Delhi Rajdhani", train_type="Rajdhani",
                               source_station_code="NDLS", destination_station_code="BCT",
                               days_of_operation="MTWTFSS", average_speed=85.0, provider="mock"),
        }

        self._seed_stations = {
            "NDLS": StationInfo(code="NDLS", name="New Delhi", city="New Delhi", state="Delhi",
                                latitude=28.6431, longitude=77.2200, platform_count=16, is_major=True, provider="mock"),
            "CSMT": StationInfo(code="CSMT", name="Mumbai Chhatrapati Shivaji Maharaj Terminus", city="Mumbai",
                                state="Maharashtra", latitude=18.9401, longitude=72.8350, platform_count=18, is_major=True, provider="mock"),
            "HWH": StationInfo(code="HWH", name="Howrah Junction", city="Kolkata", state="West Bengal",
                               latitude=22.5840, longitude=88.3426, platform_count=23, is_major=True, provider="mock"),
            "MAS": StationInfo(code="MAS", name="Chennai Central", city="Chennai", state="Tamil Nadu",
                               latitude=13.0827, longitude=80.2707, platform_count=16, is_major=True, provider="mock"),
            "SBC": StationInfo(code="SBC", name="KSR Bengaluru City Junction", city="Bengaluru", state="Karnataka",
                               latitude=12.9772, longitude=77.5655, platform_count=10, is_major=True, provider="mock"),
            "BCT": StationInfo(code="BCT", name="Mumbai Central", city="Mumbai", state="Maharashtra",
                               latitude=18.9685, longitude=72.8197, platform_count=6, is_major=True, provider="mock"),
            "BPL": StationInfo(code="BPL", name="Bhopal Junction", city="Bhopal", state="Madhya Pradesh",
                               latitude=23.2546, longitude=77.3911, platform_count=7, is_major=True, provider="mock"),
            "AGC": StationInfo(code="AGC", name="Agra Cantt", city="Agra", state="Uttar Pradesh",
                               latitude=27.1626, longitude=78.0150, platform_count=6, is_major=True, provider="mock"),
            "CNB": StationInfo(code="CNB", name="Kanpur Central", city="Kanpur", state="Uttar Pradesh",
                               latitude=26.4652, longitude=80.3319, platform_count=8, is_major=True, provider="mock"),
            "PNBE": StationInfo(code="PNBE", name="Patna Junction", city="Patna", state="Bihar",
                                latitude=25.6093, longitude=85.1416, platform_count=8, is_major=True, provider="mock"),
        }

    @property
    def name(self) -> str:
        return "mock"

    async def health_check(self) -> ProviderHealth:
        return ProviderHealth(name=self.name, status="healthy", configured=True,
                              last_check=datetime.now(timezone.utc), latency_ms=0)

    async def search_trains(self, query: str, limit: int = 20) -> list[TrainInfo]:
        query_upper = query.upper()
        results = []
        for t in self._seed_trains.values():
            if (query_upper in t.number or query_upper in t.name.upper()):
                results.append(t)
            if len(results) >= limit:
                break
        return results

    async def search_stations(self, query: str, limit: int = 20) -> list[StationInfo]:
        query_upper = query.upper()
        results = []
        for s in self._seed_stations.values():
            if (query_upper in s.code or query_upper in s.name.upper() or
                    (s.city and query_upper in s.city.upper())):
                results.append(s)
            if len(results) >= limit:
                break
        return results

    async def get_train_details(self, train_number: str) -> Optional[TrainInfo]:
        return self._seed_trains.get(train_number)

    async def get_train_route(self, train_number: str) -> Optional[TrainRoute]:
        routes = {
            "12301": [("NDLS", "New Delhi"), ("AGC", "Agra Cantt"), ("CNB", "Kanpur Central"),
                      ("ALD", "Prayagraj Junction"), ("MGS", "Mughal Sarai Junction"),
                      ("PNBE", "Patna Junction"), ("HWH", "Howrah Junction")],
            "12951": [("BCT", "Mumbai Central"), ("BRC", "Vadodara Junction"), ("BPL", "Bhopal Junction"),
                      ("AGC", "Agra Cantt"), ("NDLS", "New Delhi")],
            "12621": [("NDLS", "New Delhi"), ("AGC", "Agra Cantt"), ("BPL", "Bhopal Junction"),
                      ("BRC", "Vadodara Junction"), ("BCT", "Mumbai Central"),
                      ("PUNE", "Pune Junction"), ("MAS", "Chennai Central")],
        }
        if train_number not in routes:
            return None
        stops = [
            RouteStopInfo(
                station_code=code,
                station_name=name,
                sequence=idx,
                distance_km=idx * 250.0,
                halt_duration_min=2,
            )
            for idx, (code, name) in enumerate(routes[train_number])
        ]
        return TrainRoute(
            train_number=train_number,
            train_name=self._seed_trains[train_number].name,
            stops=stops,
            provider=self.name,
        )

    async def get_train_running_status(self, train_number: str) -> Optional[TrainRunningStatus]:
        """The demo provider has no live feed.

        It must never invent a position, delay or speed. Returning None makes
        the API report "live data unavailable" instead of showing fake live
        tracking. Configure RAILRADAR_API_KEY to enable a real feed.
        """
        return None


# ---- Custom exceptions ----
class ProviderError(Exception):
    """Base provider error."""
    pass


class ProviderAuthError(ProviderError):
    """Provider authentication failed."""
    pass


class ProviderTimeout(ProviderError):
    """Provider request timed out."""
    pass


class RateLimitExceeded(ProviderError):
    """Rate limit exceeded."""
    pass


# ---- Provider registry ----
class ProviderRegistry:
    """Registry for railway data providers with fallback support."""

    def __init__(self):
        self._providers: dict[str, RailwayProvider] = {}
        self._primary: Optional[str] = None
        self._fallback: Optional[str] = None

    def register(self, provider: RailwayProvider, primary: bool = False):
        self._providers[provider.name] = provider
        if primary:
            self._primary = provider.name
        elif self._fallback is None:
            self._fallback = provider.name

    def get(self, name: str) -> Optional[RailwayProvider]:
        return self._providers.get(name)

    @property
    def primary(self) -> Optional[RailwayProvider]:
        if self._primary:
            return self._providers.get(self._primary)
        if self._fallback:
            return self._providers.get(self._fallback)
        return None

    async def health_check_all(self) -> list[ProviderHealth]:
        results = []
        for name, provider in self._providers.items():
            try:
                results.append(await provider.health_check())
            except Exception as e:
                results.append(ProviderHealth(
                    name=name, status="unavailable", configured=True, error=str(e)
                ))
        return results


# Global provider registry
_registry = ProviderRegistry()

# Register mock provider as fallback always
_registry.register(MockRailwayProvider(), primary=False)

# Register RailRadar if API key is configured
if settings.RAILRADAR_API_KEY:
    _registry.register(RailRadarProvider(), primary=True)


def get_provider_registry() -> ProviderRegistry:
    return _registry


def get_primary_provider() -> RailwayProvider:
    """Get the primary provider, falling back to mock if unavailable."""
    primary = _registry.primary
    if primary:
        return primary
    return _registry.get("mock")
