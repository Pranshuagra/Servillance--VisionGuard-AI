
from backend.app.services.redis_service import (
    test_redis_connection,
    publish_event,
    consume_events
)

print("Redis connected:", test_redis_connection())

event = {
    "event_type": "RESTRICTED_ZONE_ENTRY",
    "track_id": 101,
    "zone_id": "zone_1",
    "zone_name": "MAIN DOOR"
}

# Publish event
message_id = publish_event(event)
print("Published Message ID:", message_id)

# Consume event
if message_id:
    events = consume_events(last_id="0-0", count=10, block=1000)
    print("Consumed Events:", events)
