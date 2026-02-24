from fastapi import APIRouter, HTTPException
from models.hotel_schemas import HotelSuggestRequest, CheckInRequest, CheckOutRequest
from services.hotel_service import suggest_hotels
import logging

logger = logging.getLogger(__name__)
router = APIRouter()


@router.post("/suggest")
async def suggest_hotels_endpoint(req: HotelSuggestRequest):
    try:
        phases = await suggest_hotels(
            destination = req.destination,
            days        = req.days,
            budget      = req.budget,
            itinerary   = req.itinerary,
        )
        return {"success": True, "stay_phases": phases}
    except Exception as e:
        logger.error(f"[hotel/suggest] {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/checkin")
async def checkin_endpoint(req: CheckInRequest):
    try:
        return {
            "success":      True,
            "message":      f"Check-in at {req.checkin_time} recorded for "
                            f"Phase {req.phase}, Day {req.current_day}.",
            "itinerary_id": req.itinerary_id,
            "phase":        req.phase,
            "current_day":  req.current_day,
            "checkin_time": req.checkin_time,
        }
    except Exception as e:
        logger.error(f"[hotel/checkin] {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/checkout")
async def checkout_endpoint(req: CheckOutRequest):
    try:
        return {
            "success":       True,
            "message":       f"Checkout at {req.checkout_time} recorded for "
                             f"Phase {req.phase}, Day {req.current_day}.",
            "itinerary_id":  req.itinerary_id,
            "phase":         req.phase,
            "current_day":   req.current_day,
            "checkout_time": req.checkout_time,
        }
    except Exception as e:
        logger.error(f"[hotel/checkout] {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))