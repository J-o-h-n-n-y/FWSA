from sqlalchemy import (
    Column, Integer, String, Boolean, DateTime, ForeignKey, create_engine
)

from sqlalchemy.orm import declarative_base, relationship, sessionmaker, DeclarativeBase
from datetime import datetime

class Base(DeclarativeBase):
    pass

class Switch(Base):
    __tablename__ = "switches"

    id = Column(Integer, primary_key=True)
    name = Column(String, nullable=True)
    ip_address = Column(String, nullable=False, unique=True)
    model = Column(String)
    location = Column(String)
    is_online = Column(Boolean)
    last_online = Column(Boolean, default=True)
    last_checked = Column(DateTime, default=datetime.utcnow)

    ports = relationship("Port", back_populates="switch", cascade="all, delete")
    logs = relationship("SwitchLog", back_populates="switch", cascade="all, delete")
     
class Port(Base):
    __tablename__ = 'ports'

    id = Column(Integer, primary_key=True)
    switch_id = Column(Integer, ForeignKey("switches.id"))
    port_number = Column(String, nullable=False)
    status = Column(String, default="down")
    speed = Column(String)
    is_connected = Column(Boolean, default=False)

    switch = relationship("Switch", back_populates="ports")

class SwitchLog(Base):
    __tablename__ = "switch_logs"

    id = Column(Integer, primary_key=True)
    switch_id = Column(Integer, ForeignKey("switches.id"))
    timestamp = Column(DateTime, default=datetime.utcnow)
    severity = Column(String)
    message = Column(String)

    switch = relationship("Switch", back_populates="logs")