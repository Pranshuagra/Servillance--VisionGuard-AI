
from sqlalchemy import text
from backend.app.database.database import engine

def add_camera_id_column():
    try:
        with engine.begin() as connection:
            connection.execute(
                text("""
                    ALTER TABLE events
                    ADD COLUMN IF NOT EXISTS camera_id
                    VARCHAR(50);
                """)
            )

            connection.execute(
                text("""
                    CREATE INDEX IF NOT EXISTS
                    ix_events_camera_id
                    ON events (camera_id);
                """)
            )

        print("SUCCESS: camera_id column added!")
        print("SUCCESS: camera_id index created!")

    except Exception as error:
        print("Migration failed:", error)
        raise

if __name__ == "__main__":
    add_camera_id_column()
