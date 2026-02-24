from pydantic import BaseModel, Field
from typing import List, Any


class HotelSuggestRequest(BaseModel):
    destination: str       = Field(..., example="Chennai")
    days:        int       = Field(..., ge=1, le=14, example=3)
    budget:      str       = Field(default="medium", example="medium")
    itinerary:   List[Any] = Field(default=[])


class CheckInRequest(BaseModel):
    itinerary_id: str = Field(..., example="abc123")
    phase:        int = Field(default=1, ge=1)
    current_day:  int = Field(default=1, ge=1)
    checkin_time: str = Field(default="14:00", example="14:30")


class CheckOutRequest(BaseModel):
    itinerary_id:  str = Field(..., example="abc123")
    phase:         int = Field(default=1, ge=1)
    current_day:   int = Field(default=1, ge=1)
    checkout_time: str = Field(default="11:00", example="11:00")