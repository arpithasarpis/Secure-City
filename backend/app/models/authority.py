from sqlalchemy import Column, Integer, String, Float, Enum as SQLEnum
from sqlalchemy.orm import relationship
import enum

from app.database import Base


class AuthorityType(str, enum.Enum):
    POLICE = "Police"
    PANCHAYAT = "Panchayat"
    PWD = "PWD"
    MUNICIPAL = "Municipal"


class Authority(Base):
    __tablename__ = "authorities"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(200), nullable=False, index=True)
    authority_type = Column(SQLEnum(AuthorityType), nullable=False, index=True)
    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)
    location = Column(String(255), nullable=False)  # Area / Jurisdiction name
    contact = Column(String(100), nullable=False)   # Phone / Control room number
    service_area = Column(String(255), nullable=True)

    # Relationships
    complaints = relationship("Complaint", back_populates="assigned_authority")

    def __repr__(self):
        return f"<Authority id={self.id} name='{self.name}' type='{self.authority_type}'>"
