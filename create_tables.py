
from backend.app.database.database import engine, Base
from backend.app.models.event import Event

def create_tables():
    try:
        Base.metadata.create_all(bind=engine)
        print("Database tables created successfully!")
        print("Created table:", Event.__tablename__)

    except Exception as error:
        print("Table creation failed!")
        print("Error:", error)


if __name__ == "__main__":
    create_tables()
