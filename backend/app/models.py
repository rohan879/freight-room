from sqlalchemy.orm import Mapped, mapped_column
from .database import Base
import datetime

# This is where Vraj will define the core models.
# Placeholder for shared models.

class Vessel(Base):
    __tablename__ = "vessels"
    
    mmsi: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(nullable=True)
    last_position_lat: Mapped[float] = mapped_column(nullable=True)
    last_position_lon: Mapped[float] = mapped_column(nullable=True)
    updated_at: Mapped[datetime.datetime] = mapped_column(default=datetime.datetime.utcnow)
