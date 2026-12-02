
from backend.app.database.database import SessionLocal
from backend.app.models.event import Event

db = SessionLocal()

try:
    sample_event = Event(
        event_type="RESTRICTED_ZONE_ENTRY",
        track_id=101,
        zone_id="zone_1",
        zone_name="MAIN DOOR",
        status="NEW"
    )

    db.add(sample_event)
    db.commit()
    db.refresh(sample_event)

    print("Event inserted successfully!")
    print("Event ID:", sample_event.id)
    print("Event Type:", sample_event.event_type)

except Exception as error:
    db.rollback()
    print("Event insertion failed:", error)

finally:
    db.close()
