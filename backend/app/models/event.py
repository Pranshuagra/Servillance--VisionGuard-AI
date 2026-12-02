
from sqlalchemy import Column, Integer, String, DateTime
from sqlalchemy.sql import func

from backend.app.database.database import Base


class Event(Base):
    __tablename__ = "events"

    id = Column(Integer, primary_key=True, index=True)
    event_type = Column(String(100), nullable=False)
    camera_id = Column(String(50),nullable=True,index=True)
    track_id = Column(Integer, nullable=True)
    zone_id = Column(String(50), nullable=True)
    zone_name = Column(String(100), nullable=True)
    

    timestamp = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )

    status = Column(String(50), default="NEW")
