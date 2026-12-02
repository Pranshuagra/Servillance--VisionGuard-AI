
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


EventType = Literal[
    "RESTRICTED_ZONE_ENTRY",
    "LINE_CROSSING",
    "LOITERING_DETECTED"
]

EventStatus = Literal["NEW", "REVIEWED", "RESOLVED"]


class EventCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    event_type: EventType
    camera_id: str | None = Field(default=None, min_length=1, max_length=50)
    track_id: int | None = Field(default=None, ge=0)
    zone_id: str | None = Field(default=None, min_length=1, max_length=50)
    zone_name: str | None = Field(default=None, min_length=1, max_length=100)
    status: EventStatus = "NEW"


class EventResponse(BaseModel):
    id: int
    event_type: EventType
    camera_id: str | None
    track_id: int | None
    zone_id: str | None
    zone_name: str | None
    timestamp: datetime
    status: EventStatus

    model_config = ConfigDict(from_attributes=True)


class EventPageResponse(BaseModel):
    items: list[EventResponse]
    total: int
    page: int
    page_size: int
    total_pages: int


class EventStatusUpdate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    status: EventStatus
