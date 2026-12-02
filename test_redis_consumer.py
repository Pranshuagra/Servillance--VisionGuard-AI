
from backend.app.services.redis_service import consume_events
import logging

logging.basicConfig(level=logging.INFO)

STREAM_NAME = "visionguard:events"


def start_consumer():
    print("VisionGuard Redis Consumer Started...")
    print("Waiting for new events...\n")

    # Start listening only for new events
    last_id = "$"

    try:
        while True:
            messages = consume_events(
                last_id=last_id,
                count=10,
                block=5000
            )

            if not messages:
                continue

            for stream_name, stream_messages in messages:

                for message_id, event_data in stream_messages:

                    print("\nNew Event Received!")
                    print("Stream:", stream_name)
                    print("Message ID:", message_id)
                    print("Event Data:", event_data)

                    # Move cursor forward
                    last_id = message_id

    except KeyboardInterrupt:
        print("\nRedis Consumer Stopped.")


if __name__ == "__main__":
    start_consumer()
