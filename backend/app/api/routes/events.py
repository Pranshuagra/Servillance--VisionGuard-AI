
from datetime import date, datetime, time, timedelta
from sqlalchemy import func
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from backend.app.schemas.event import (EventCreate, EventResponse,EventStatusUpdate,EventPageResponse)
from backend.app.database.database import SessionLocal
from backend.app.models.event import Event
from sqlalchemy.exc import SQLAlchemyError

router = APIRouter(
    prefix="/api/v1/events",
    tags=["Events"]
)


# Database dependency
def get_db():
    db = SessionLocal()

    try:
        yield db
    finally:
        db.close()

# Create a new event
@router.post(
    "/",
    response_model=EventResponse,
    status_code=201
)
def create_event(
    event_data: EventCreate,
    db: Session = Depends(get_db)
):

    try:
        new_event = Event(
            event_type=event_data.event_type,
            camera_id=event_data.camera_id,
            track_id=event_data.track_id,
            zone_id=event_data.zone_id,
            zone_name=event_data.zone_name,
            status=event_data.status
        )

        db.add(new_event)
        db.commit()
        db.refresh(new_event)

        return new_event

    except SQLAlchemyError:
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Failed to create event due to a database error"
        )


# Get all events with filters and pagination

@router.get("/", response_model=EventPageResponse)
def get_all_events(
    event_type: str | None = Query(default=None),
    camera_id: str | None = Query(default=None),
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    status: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=100),
    db: Session = Depends(get_db)
):
    if start_date and end_date and start_date > end_date:
        raise HTTPException(
            status_code=400,
            detail="start_date cannot be greater than end_date"
        )

    try:
        query = db.query(Event)
        if event_type:
            query = query.filter(
                Event.event_type == event_type.strip().upper()
            )
        if camera_id:
            query = query.filter(Event.camera_id == camera_id.strip().upper())

        if status:
            allowed_statuses = ["NEW", "REVIEWED", "RESOLVED"]
            status = status.strip().upper()

            if status not in allowed_statuses:
                raise HTTPException(
                    status_code=400,
                    detail="Invalid status. Allowed statuses: NEW, REVIEWED, RESOLVED"
                )

            query = query.filter(Event.status == status)

        if start_date:
            start_datetime = datetime.combine(start_date, time.min)
            query = query.filter(Event.timestamp >= start_datetime)

        if end_date:
            end_datetime = datetime.combine(
                end_date + timedelta(days=1), time.min
            )
            query = query.filter(Event.timestamp < end_datetime)

        total = query.count()
        total_pages = (total + page_size - 1) // page_size

        events = (
            query.order_by(Event.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
            .all()
        )

        return {
            "items": events,
            "total": total,
            "page": page,
            "page_size": page_size,
            "total_pages": total_pages
        }

    except SQLAlchemyError:
        raise HTTPException(
            status_code=500,
            detail="Failed to retrieve events due to a database error"
        )


# Get event statistics

@router.get("/stats")
def get_event_stats(db: Session = Depends(get_db)):
    try:
        total_events = db.query(func.count(Event.id)).scalar()

        new_events = db.query(func.count(Event.id)).filter(
            Event.status == "NEW"
        ).scalar()

        reviewed_events = db.query(func.count(Event.id)).filter(
            Event.status == "REVIEWED"
        ).scalar()

        resolved_events = db.query(func.count(Event.id)).filter(
            Event.status == "RESOLVED"
        ).scalar()

        event_types = (
            db.query(Event.event_type, func.count(Event.id))
            .group_by(Event.event_type)
            .all()
        )

        event_type_counts = {
            event_type: count
            for event_type, count in event_types
        }

        return {
            "total_events": total_events,
            "new_events": new_events,
            "reviewed_events": reviewed_events,
            "resolved_events": resolved_events,
            "event_types": event_type_counts
        }

    except SQLAlchemyError:
        raise HTTPException(
            status_code=500,
            detail="Failed to retrieve event statistics due to a database error"
        )

    
# Get daily event summary

@router.get("/daily-summary")
def get_daily_event_summary(db: Session = Depends(get_db)):
    try:
        daily_summary = (
            db.query(
                func.date(Event.timestamp).label("event_date"),
                func.count(Event.id).label("total_events")
            )
            .group_by(func.date(Event.timestamp))
            .order_by(func.date(Event.timestamp).desc())
            .all()
        )

        return {
            "daily_summary": [
                {
                    "date": str(event_date),
                    "total_events": total_events
                }
                for event_date, total_events in daily_summary
            ]
        }

    except SQLAlchemyError:
        raise HTTPException(
            status_code=500,
            detail="Failed to retrieve daily event summary due to a database error"
        )
 
# Get event by ID

@router.get("/{event_id}", response_model=EventResponse)
def get_event_by_id(
    event_id: int,
    db: Session = Depends(get_db)
):
    try:
        event = db.query(Event).filter(
            Event.id == event_id
        ).first()

        if event is None:
            raise HTTPException(
                status_code=404,
                detail="Event not found"
            )

        return event

    except SQLAlchemyError:
        raise HTTPException(
            status_code=500,
            detail="Failed to retrieve event due to a database error"
        )

# Update event status

@router.put("/{event_id}/status", response_model=EventResponse)
def update_event_status(
    event_id: int,
    status_data: EventStatusUpdate,
    db: Session = Depends(get_db)
):
    try:
        event = db.query(Event).filter(
            Event.id == event_id
        ).first()

        if event is None:
            raise HTTPException(
                status_code=404,
                detail="Event not found"
            )

        allowed_statuses = ["NEW", "REVIEWED", "RESOLVED"]
        new_status = status_data.status.strip().upper()

        if new_status not in allowed_statuses:
            raise HTTPException(
                status_code=400,
                detail="Invalid status. Allowed statuses: NEW, REVIEWED, RESOLVED"
            )

        event.status = new_status

        db.commit()
        db.refresh(event)

        return event

    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Failed to update event status due to a database error"
        )

