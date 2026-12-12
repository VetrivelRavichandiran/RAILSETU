"""PNR enquiry endpoint.

A PNR holds personal booking data. RAILSETU returns it only from a configured
railway data provider and never stores the response. The provider logic lives
in `app/services/pnr_service.py` so the AI assistant uses the same code path.

Without a provider the endpoint answers 503. It never invents a result.
"""
from typing import Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.services.pnr_service import PNRError, get_pnr_service

router = APIRouter(prefix="/pnr", tags=["pnr"])


class PnrResponse(BaseModel):
    pnr: str
    configured: bool
    source: str
    message: Optional[str] = None
    data: Optional[dict] = None
    fetched_at: Optional[str] = None


@router.get("/{pnr}", response_model=PnrResponse)
async def get_pnr(pnr: str):
    """Return PNR status when a provider is configured."""
    try:
        result = await get_pnr_service().fetch(pnr)
    except PNRError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message)

    return PnrResponse(
        pnr=result["pnr"],
        configured=True,
        source=result["source"],
        data=result["data"],
        message=result["message"],
    )
