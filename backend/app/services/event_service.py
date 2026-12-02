
import logging

from backend.app.database.database import SessionLocal
from backend.app.models.event import Event

logger = logging.getLogger(__name__)

def save_events(events):
    if not events:
        return 0
    db = SessionLocal()
    try:
        saved_count = 0
        for event_data in events:
            new_event = Event(
                event_type=event_data["event_type"],
                camera_id=event_data.get("camera_id"),
                track_id=event_data.get("track_id"),
                zone_id=event_data.get("zone_id"),
                zone_name=event_data.get("zone_name"),
                status="NEW"
            )
            db.add(new_event)
            saved_count += 1
        db.commit()

        logger.info("Successfully saved %s events to PostgreSQL",saved_count)
        return saved_count

    except Exception:
        db.rollback()
        logger.exception("Failed to save events to PostgreSQL")
        return 0
    finally:
        db.close()
