"""PNR enquiry service.

A PNR contains personal booking data. RAILSETU returns it only from a configured
provider and never stores the response:

1. PNR_API_URL + PNR_API_KEY - any provider whose URL has a {pnr} placeholder.
   The default documented provider is RailCore:
   PNR_API_URL=https://ir.railcore.tech/v1/pnr/{pnr}
2. RAILRADAR_API_KEY - RailRadar `GET /v1/pnr/{pnr}`.

Without a provider the service raises PNRNotConfigured. It never invents data.
"""
from __future__ import annotations

import asyncio
import re
from typing import Optional

import httpx

from app.core.config import settings


class PNRError(Exception):
    """Base class for PNR failures."""

    status_code = 502

    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


class PNRInvalid(PNRError):
    status_code = 422


class PNRNotConfigured(PNRError):
    status_code = 503


class PNRNotFound(PNRError):
    status_code = 404


class PNRProviderError(PNRError):
    status_code = 502


class PNRRateLimited(PNRError):
    status_code = 503


def get_pnr_provider() -> Optional[dict]:
    """Pick the configured PNR provider, or None."""
    if settings.PNR_API_URL and settings.PNR_API_KEY:
        key = settings.PNR_API_KEY
        return {
            "name": "pnr_provider",
            "url": settings.PNR_API_URL.format(pnr="{pnr}"),
            # The same key goes in both headers, so a provider that reads only
            # one of them still answers. Different keys would clash.
            "headers": {
                "Authorization": f"Bearer {key}",
                "X-RailCore-Key": key,
                "X-Api-Key": key,
                "Accept": "application/json",
            },
        }
    if settings.RAILRADAR_API_KEY:
        base = settings.RAILRADAR_BASE_URL.rstrip("/")
        return {
            "name": "railradar",
            "url": f"{base}/v1/pnr/{{pnr}}",
            "headers": {
                "Authorization": f"Bearer {settings.RAILRADAR_API_KEY}",
                "X-Api-Key": settings.RAILRADAR_API_KEY,
                "Accept": "application/json",
            },
        }
    return None


def _client() -> httpx.AsyncClient:
    """Create the HTTP client. Tests replace this function."""
    return httpx.AsyncClient(timeout=20.0)


# Provider error code -> message shown to the user.
_ERROR_HINTS = {
    "SCOPE_MISSING": (
        "This RailCore key does not include PNR. RailCore PNR needs its Starter "
        "plan. Use a free PNR provider instead: create a key at "
        "https://irctc.dev/dashboard (10,000 free calls), then set "
        "PNR_API_URL=https://api.irctc.dev/api/v1/pnr/{pnr} in backend/.env."
    ),
    "PLAN_UPGRADE_REQUIRED": (
        "Your rail data plan does not include PNR. Use a PNR provider with PNR "
        "access, or upgrade the plan."
    ),
    "SIGNATURE_INVALID": (
        "The PNR key needs request signing. Use a key made without signing, or "
        "add the HMAC signature."
    ),
    "MISSING_API_KEY": "The PNR provider did not receive a valid API key.",
}

_RETRY_STATUS = {502, 503, 504}


def _error_code(resp: httpx.Response) -> str:
    try:
        body = resp.json()
    except ValueError:
        return ""
    if not isinstance(body, dict):
        return ""
    error = body.get("error")
    if isinstance(error, dict):
        return str(error.get("code") or "")
    if isinstance(body.get("code"), str):
        return body["code"]
    return ""


def _error_retryable(resp: httpx.Response) -> bool:
    try:
        body = resp.json()
    except ValueError:
        return False
    if not isinstance(body, dict):
        return False
    error = body.get("error")
    return isinstance(error, dict) and error.get("retryable") is True


def _station(value) -> dict:
    """Read a station from either provider shape."""
    if not isinstance(value, dict):
        return {}
    code = value.get("station_code") or value.get("code")
    name = value.get("station_name") or value.get("name")
    out = {}
    if code:
        out["code"] = code
    if name:
        out["name"] = name
    return out


def _passenger_view(p: dict, index: int) -> dict:
    current = str(
        p.get("current_status")
        or p.get("currentStatus")
        or p.get("raw")
        or p.get("status")
        or ""
    )
    booking = str(
        p.get("booking_status")
        or p.get("bookingStatus")
        or p.get("status")
        or ""
    )
    head = current.split("/")[0].strip().upper()
    state = str(p.get("state") or "").upper()

    cancelled = state in {"CAN", "CANCELLED"} or head in {"CAN", "CANCELLED"}
    confirmed = state in {"CNF", "CONFIRMED"} or head in {"CNF", "CONFIRMED"}
    waitlisted = (
        state in {"WL", "WAITLISTED", "RAC", "WAITLIST"}
        or "WL" in head
        or head.startswith("RAC")
    )

    berth_number = p.get("berth_number")
    if berth_number is None:
        berth_number = p.get("current_berth_number")
    if berth_number is None:
        berth_number = p.get("berthNumber")
    if berth_number is None:
        berth_number = p.get("seat")

    berth_code = p.get("berth_type") or p.get("current_berth_type")
    if not berth_code and isinstance(p.get("raw"), str):
        parts = p["raw"].split("/")
        berth_code = parts[-1] if len(parts) == 4 else None

    return {
        "passengerNumber": p.get("passenger_number")
        or p.get("passengerNumber")
        or p.get("number")
        or index + 1,
        "bookingStatus": booking or None,
        "currentStatus": current or None,
        "coach": p.get("coach") or p.get("current_coach"),
        "berthNumber": berth_number,
        "berthCode": berth_code,
        "berthType": p.get("berth_type_name")
        or p.get("current_berth_type_name")
        or p.get("berth"),
        "isConfirmed": confirmed,
        "isWaitlisted": waitlisted,
        "isCancelled": cancelled,
        "prediction": p.get("prediction"),
    }


def _normalise(data: dict) -> dict:
    """Add the flat view the RAILSETU frontend reads, for any provider shape."""
    train_in = data.get("train") if isinstance(data.get("train"), dict) else {}
    journey_in = data.get("journey") if isinstance(data.get("journey"), dict) else {}
    chart_in = data.get("charting") if isinstance(data.get("charting"), dict) else {}

    source = (
        _station(train_in.get("source"))
        or _station(data.get("from_station"))
        or _station(data.get("train_source_station"))
        or _station(data.get("from"))
    )
    destination = (
        _station(train_in.get("destination"))
        or _station(data.get("to_station"))
        or _station(data.get("train_destination_station"))
        or _station(data.get("to"))
    )
    boarding = _station(train_in.get("boardingPoint")) or _station(
        data.get("boarding_station")
    )

    train = {
        "number": train_in.get("number")
        or data.get("train_number")
        or data.get("trainNumber"),
        "name": train_in.get("name")
        or data.get("train_name")
        or data.get("trainName"),
        "source": source,
        "destination": destination,
        "boardingPoint": boarding,
    }
    journey = {
        "date": journey_in.get("date")
        or data.get("boarding_date")
        or data.get("journey_date")
        or data.get("journeyDate"),
        "class": journey_in.get("class")
        or data.get("class_code")
        or data.get("class_code_raw")
        or data.get("class"),
        "quota": journey_in.get("quota") or data.get("quota"),
    }
    chart_prepared = chart_in.get("isPrepared")
    if chart_prepared is None:
        chart_prepared = data.get("chart_prepared")
    charting = {
        "status": chart_in.get("status")
        or data.get("chart_status")
        or data.get("chartStatus"),
        "isPrepared": chart_prepared,
    }

    passengers = data.get("passengers")
    passengers = (
        [_passenger_view(p, i) for i, p in enumerate(passengers) if isinstance(p, dict)]
        if isinstance(passengers, list)
        else []
    )

    out = dict(data)
    out["pnrNumber"] = (
        data.get("pnrNumber") or data.get("pnr_number") or data.get("pnr")
    )
    if train["number"] or train["name"]:
        out["train"] = train
    out["journey"] = journey
    out["charting"] = charting
    out["passengers"] = passengers
    return out


class PNRService:
    async def fetch(self, pnr: str) -> dict:
        """Return the provider payload for a PNR or raise a typed error."""
        if not re.fullmatch(r"\d{10}", pnr or ""):
            raise PNRInvalid("PNR must be exactly 10 digits")

        provider = get_pnr_provider()
        if provider is None:
            raise PNRNotConfigured(
                "PNR enquiry is not configured. Set PNR_API_URL and PNR_API_KEY "
                "(or RAILRADAR_API_KEY) in the backend .env. RAILSETU does not "
                "invent passenger or booking data."
            )

        resp: Optional[httpx.Response] = None
        for attempt in range(2):
            try:
                async with _client() as client:
                    resp = await client.get(
                        provider["url"].format(pnr=pnr),
                        headers=provider["headers"],
                    )
            except httpx.TimeoutException:
                raise PNRProviderError("PNR provider timed out")
            except httpx.HTTPError:
                raise PNRProviderError("PNR provider is unreachable")

            # A temporary provider fault gets one more try.
            if resp.status_code in _RETRY_STATUS and (
                attempt == 0
            ) and (_error_retryable(resp) or resp.status_code in (502, 504)):
                await asyncio.sleep(2.0)
                continue
            break

        assert resp is not None

        if resp.status_code in (401, 403):
            code = _error_code(resp)
            raise PNRProviderError(
                _ERROR_HINTS.get(code, "PNR provider rejected the API key")
            )
        if resp.status_code == 404:
            raise PNRNotFound("PNR not found")
        if resp.status_code == 400:
            # Some providers call an unknown or flushed PNR a bad request.
            if _error_code(resp) in {"PNR_NOT_FOUND", "INVALID_PNR"}:
                raise PNRInvalid(
                    "This PNR is not a valid booking number. Check the 10 digits "
                    "on the ticket."
                )
            raise PNRProviderError("PNR provider rejected the request")
        if resp.status_code == 429:
            raise PNRRateLimited("PNR provider rate limit reached. Try again later.")
        if resp.status_code >= 500:
            code = _error_code(resp)
            raise PNRProviderError(
                _ERROR_HINTS.get(
                    code, "The PNR provider could not read this PNR now. Try again."
                )
            )
        if resp.status_code >= 400:
            raise PNRProviderError("PNR provider returned an error")

        try:
            payload = resp.json()
        except ValueError:
            raise PNRProviderError("PNR provider returned invalid data")

        if not isinstance(payload, dict):
            raise PNRProviderError("PNR provider returned invalid data")

        # Providers wrap results in {success, data, meta}; a custom provider may
        # return the payload directly.
        if "success" in payload and "data" in payload:
            if payload.get("success") is False:
                raise PNRProviderError(
                    "PNR provider reported an unsuccessful response"
                )
            data = payload.get("data")
        else:
            data = payload

        if not isinstance(data, dict) or not data:
            raise PNRNotFound("PNR not found")

        return {
            "pnr": pnr,
            "source": provider["name"],
            "data": _normalise(data),
            "message": (
                "PNR data comes from an external provider. "
                "Confirm critical details on IRCTC."
            ),
        }


_service: Optional[PNRService] = None


def get_pnr_service() -> PNRService:
    global _service
    if _service is None:
        _service = PNRService()
    return _service
