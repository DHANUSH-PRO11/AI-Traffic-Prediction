import datetime
from sqlalchemy import Column, Integer, String, Float, DateTime, Boolean, Text, ForeignKey, JSON
from sqlalchemy.orm import relationship
from app.database.database import Base

def utc_now() -> datetime.datetime:
    return datetime.datetime.now(datetime.timezone.utc)

class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)
    email = Column(String(150), unique=True, index=True, nullable=False)
    password_hash = Column(String(255), nullable=False)
    is_admin = Column(Boolean, default=False)
    created_at = Column(DateTime, default=utc_now)

    trips = relationship("UserTrip", back_populates="user")

class RoadSegment(Base):
    __tablename__ = "road_segments"

    id = Column(Integer, primary_key=True, index=True)
    road_id = Column(String(50), unique=True, index=True, nullable=False)
    road_name = Column(String(150), nullable=False)
    road_type = Column(String(50), nullable=False)
    length = Column(Float, nullable=False)
    geometry = Column(JSON, nullable=False)
    max_speed = Column(Float, nullable=False)
    start_node = Column(String(50), index=True, nullable=False)
    end_node = Column(String(50), index=True, nullable=False)
    base_lanes = Column(Integer, default=2)

    observations = relationship("TrafficObservation", back_populates="segment")
    accidents = relationship("Accident", back_populates="segment")
    predictions = relationship("Prediction", back_populates="segment")

class TrafficObservation(Base):
    __tablename__ = "traffic_observations"

    id = Column(Integer, primary_key=True, index=True)
    road_id = Column(String(50), ForeignKey("road_segments.road_id"), index=True, nullable=False)
    timestamp = Column(DateTime, index=True, default=utc_now)
    traffic_volume = Column(Float, nullable=False)
    average_speed = Column(Float, nullable=False)
    vehicle_count = Column(Integer, nullable=False)
    source = Column(String(50), default="sensor")

    segment = relationship("RoadSegment", back_populates="observations")

class WeatherObservation(Base):
    __tablename__ = "weather_observations"

    id = Column(Integer, primary_key=True, index=True)
    timestamp = Column(DateTime, index=True, default=utc_now)
    temperature = Column(Float, nullable=False)
    rainfall = Column(Float, default=0.0)
    humidity = Column(Float, default=50.0)
    weather_condition = Column(String(50), default="Clear")
    wind_speed = Column(Float, default=10.0)

class Accident(Base):
    __tablename__ = "accidents"

    id = Column(Integer, primary_key=True, index=True)
    road_id = Column(String(50), ForeignKey("road_segments.road_id"), index=True, nullable=False)
    timestamp = Column(DateTime, default=utc_now)
    severity = Column(String(50), default="MEDIUM")
    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)
    description = Column(String(255), nullable=True)
    active = Column(Boolean, default=True)

    segment = relationship("RoadSegment", back_populates="accidents")

class Prediction(Base):
    __tablename__ = "predictions"

    id = Column(Integer, primary_key=True, index=True)
    road_id = Column(String(50), ForeignKey("road_segments.road_id"), index=True, nullable=False)
    timestamp = Column(DateTime, default=utc_now)
    predicted_speed = Column(Float, nullable=False)
    predicted_travel_time = Column(Float, nullable=False)
    traffic_level = Column(String(20), nullable=False)
    model_version = Column(String(50), default="v1.0")

    segment = relationship("RoadSegment", back_populates="predictions")

class UserTrip(Base):
    __tablename__ = "user_trips"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    source = Column(String(100), nullable=False)
    destination = Column(String(100), nullable=False)
    route_geometry = Column(JSON, nullable=False)
    predicted_time = Column(Float, nullable=False)
    actual_time = Column(Float, nullable=True)
    distance = Column(Float, nullable=False)
    algorithm = Column(String(50), default="A*")
    created_at = Column(DateTime, default=utc_now)

    user = relationship("User", back_populates="trips")

class ModelVersion(Base):
    __tablename__ = "model_versions"

    id = Column(Integer, primary_key=True, index=True)
    model_name = Column(String(100), nullable=False)
    version = Column(String(50), unique=True, nullable=False)
    training_dataset = Column(String(150), nullable=False)
    training_date = Column(DateTime, default=utc_now)
    metrics = Column(JSON, nullable=False)
    model_path = Column(String(255), nullable=False)
    is_active = Column(Boolean, default=False)
