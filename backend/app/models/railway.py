"""RAILSETU SQLAlchemy models - Core railway domain."""
from datetime import datetime, timezone
from typing import Optional
from sqlalchemy import (
    Column, String, Integer, Float, Boolean, DateTime, Text, JSON,
    ForeignKey, Index, UniqueConstraint, Enum as SQLEnum
)
from sqlalchemy.orm import relationship
import enum
from app.models.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class UserRole(str, enum.Enum):
    PASSENGER = "passenger"
    ADMIN = "admin"


class TrainStatus(str, enum.Enum):
    UNKNOWN = "unknown"
    ON_TIME = "on_time"
    MOVING = "moving"
    STOPPED = "stopped"
    DELAYED = "delayed"
    ARRIVED = "arrived"
    CANCELLED = "cancelled"
    RESCHEDULED = "rescheduled"


class DataSource(str, enum.Enum):
    OFFICIAL = "official"
    THIRD_PARTY = "third_party"
    COMMUNITY = "community"
    AI_PREDICTED = "ai_predicted"
    ESTIMATED = "estimated"
    SIMULATED = "simulated"
    UNAVAILABLE = "unavailable"


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String(255), unique=True, index=True, nullable=False)
    username = Column(String(100), unique=True, index=True, nullable=False)
    hashed_password = Column(String(255), nullable=False)
    full_name = Column(String(255), nullable=True)
    role = Column(SQLEnum(UserRole), default=UserRole.PASSENGER, nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)
    last_login = Column(DateTime(timezone=True), nullable=True)

    favorites_trains = relationship("FavoriteTrain", back_populates="user", cascade="all, delete-orphan")
    favorites_stations = relationship("FavoriteStation", back_populates="user", cascade="all, delete-orphan")
    journeys = relationship("Journey", back_populates="user", cascade="all, delete-orphan")
    reports = relationship("CommunityReport", back_populates="author", cascade="all, delete-orphan")
    notifications = relationship("Notification", back_populates="user", cascade="all, delete-orphan")

    __table_args__ = (
        Index("ix_users_email_active", "email", "is_active"),
    )


class EmailVerification(Base):
    """One row per account that must confirm its email address.

    A code is stored only as a keyed hash. Existing accounts created before
    email verification have no row and are treated as verified.
    """
    __tablename__ = "email_verifications"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False, index=True)
    code_hash = Column(String(128), nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=False)
    attempts = Column(Integer, default=0, nullable=False)
    verified_at = Column(DateTime(timezone=True), nullable=True)
    last_sent_at = Column(DateTime(timezone=True), nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    user = relationship("User", backref="email_verification")


class PasswordReset(Base):
    """A one-time emailed code for resetting a password."""
    __tablename__ = "password_resets"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False, index=True)
    code_hash = Column(String(128), nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=False)
    attempts = Column(Integer, default=0, nullable=False)
    used_at = Column(DateTime(timezone=True), nullable=True)
    last_sent_at = Column(DateTime(timezone=True), nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    user = relationship("User", backref="password_reset")


class RefreshToken(Base):
    __tablename__ = "refresh_tokens"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    token = Column(String(512), unique=True, index=True, nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=False)
    is_revoked = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    last_used_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    user = relationship("User", backref="refresh_tokens")


class Station(Base):
    __tablename__ = "stations"

    id = Column(Integer, primary_key=True, index=True)
    code = Column(String(10), unique=True, nullable=False)  # e.g. NDLS
    name = Column(String(255), nullable=False)
    city = Column(String(255), nullable=True)
    state = Column(String(100), nullable=True)
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)
    platform_count = Column(Integer, nullable=True)
    is_major = Column(Boolean, default=False, nullable=False)
    source = Column(SQLEnum(DataSource), default=DataSource.OFFICIAL, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    __table_args__ = (
        Index("ix_stations_name", "name"),
    )


class Train(Base):
    __tablename__ = "trains"

    id = Column(Integer, primary_key=True, index=True)
    number = Column(String(20), unique=True, nullable=False)  # e.g. 12301
    name = Column(String(255), nullable=False)
    train_type = Column(String(50), nullable=True)  # Rajdhani, Shatabdi, etc.
    source_station_id = Column(Integer, ForeignKey("stations.id"), nullable=True)
    destination_station_id = Column(Integer, ForeignKey("stations.id"), nullable=True)
    departure_time = Column(DateTime(timezone=True), nullable=True)
    arrival_time = Column(DateTime(timezone=True), nullable=True)
    days_of_operation = Column(String(20), nullable=True)  # "MTWTFSS"
    average_speed = Column(Float, nullable=True)
    source = Column(SQLEnum(DataSource), default=DataSource.OFFICIAL, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    source_station = relationship("Station", foreign_keys=[source_station_id], backref="trains_as_source")
    destination_station = relationship("Station", foreign_keys=[destination_station_id], backref="trains_as_dest")
    route_stops = relationship("RouteStop", back_populates="train", cascade="all, delete-orphan", order_by="RouteStop.sequence")
    favorites = relationship("FavoriteTrain", back_populates="train", cascade="all, delete-orphan")

    __table_args__ = (
        Index("ix_trains_number", "number"),
        Index("ix_trains_name", "name"),
    )


class RouteStop(Base):
    __tablename__ = "route_stops"

    id = Column(Integer, primary_key=True, index=True)
    train_id = Column(Integer, ForeignKey("trains.id", ondelete="CASCADE"), nullable=False, index=True)
    station_id = Column(Integer, ForeignKey("stations.id"), nullable=False, index=True)
    sequence = Column(Integer, nullable=False)  # order in route
    arrival_time = Column(DateTime(timezone=True), nullable=True)  # scheduled
    departure_time = Column(DateTime(timezone=True), nullable=True)  # scheduled
    halt_duration_min = Column(Integer, nullable=True)
    distance_km = Column(Float, nullable=True)
    platform = Column(String(20), nullable=True)

    train = relationship("Train", back_populates="route_stops")
    station = relationship("Station", backref="route_stops")

    @property
    def station_code(self) -> str | None:
        return self.station.code if self.station else None

    @property
    def station_name(self) -> str | None:
        return self.station.name if self.station else None

    __table_args__ = (
        UniqueConstraint("train_id", "sequence", name="uq_train_sequence"),
    )


class TrainStatusSnapshot(Base):
    __tablename__ = "train_status_snapshots"

    id = Column(Integer, primary_key=True, index=True)
    train_id = Column(Integer, ForeignKey("trains.id", ondelete="CASCADE"), nullable=False, index=True)
    status = Column(SQLEnum(TrainStatus), default=TrainStatus.UNKNOWN, nullable=False)
    current_station_id = Column(Integer, ForeignKey("stations.id"), nullable=True)
    previous_station_id = Column(Integer, ForeignKey("stations.id"), nullable=True)
    next_station_id = Column(Integer, ForeignKey("stations.id"), nullable=True)
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)
    delay_minutes = Column(Integer, default=0, nullable=False)
    speed_kmph = Column(Float, nullable=True)
    source = Column(SQLEnum(DataSource), default=DataSource.UNAVAILABLE, nullable=False)
    source_timestamp = Column(DateTime(timezone=True), nullable=True)
    captured_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    train = relationship("Train", backref="snapshots")
    current_station = relationship("Station", foreign_keys=[current_station_id], backref="current_snapshots")

    __table_args__ = (
        Index("ix_snapshots_train_time", "train_id", "captured_at"),
    )


class FavoriteTrain(Base):
    __tablename__ = "favorite_trains"
    __table_args__ = (UniqueConstraint("user_id", "train_id", name="uq_user_train"),)

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    train_id = Column(Integer, ForeignKey("trains.id", ondelete="CASCADE"), nullable=False, index=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    user = relationship("User", back_populates="favorites_trains")
    train = relationship("Train", back_populates="favorites")


class FavoriteStation(Base):
    __tablename__ = "favorite_stations"
    __table_args__ = (UniqueConstraint("user_id", "station_id", name="uq_user_station"),)

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    station_id = Column(Integer, ForeignKey("stations.id", ondelete="CASCADE"), nullable=False, index=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    user = relationship("User", back_populates="favorites_stations")
    station = relationship("Station", backref="favorites")


class Journey(Base):
    __tablename__ = "journeys"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    train_id = Column(Integer, ForeignKey("trains.id"), nullable=True)
    from_station_id = Column(Integer, ForeignKey("stations.id"), nullable=True)
    to_station_id = Column(Integer, ForeignKey("stations.id"), nullable=True)
    travel_date = Column(DateTime(timezone=True), nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    user = relationship("User", back_populates="journeys")
    train = relationship("Train", backref="journeys")
    from_station = relationship("Station", foreign_keys=[from_station_id], backref="journeys_from")
    to_station = relationship("Station", foreign_keys=[to_station_id], backref="journeys_to")


class CommunityReport(Base):
    __tablename__ = "community_reports"

    id = Column(Integer, primary_key=True, index=True)
    author_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    train_id = Column(Integer, ForeignKey("trains.id"), nullable=True)
    station_id = Column(Integer, ForeignKey("stations.id"), nullable=True)
    category = Column(String(50), nullable=False)  # delay, crowd, cleanliness, safety, etc.
    title = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    upvotes = Column(Integer, default=0, nullable=False)
    downvotes = Column(Integer, default=0, nullable=False)
    is_confirmed = Column(Boolean, default=False, nullable=False)
    is_expired = Column(Boolean, default=False, nullable=False)
    is_moderated = Column(Boolean, default=False, nullable=False)
    trust_score = Column(Float, default=1.0, nullable=False)
    source = Column(SQLEnum(DataSource), default=DataSource.COMMUNITY, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=True)

    author = relationship("User", back_populates="reports")
    train = relationship("Train", backref="community_reports")
    station = relationship("Station", backref="community_reports")


class Notification(Base):
    __tablename__ = "notifications"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    type = Column(String(50), nullable=False)  # eta, delay, crowd, community, system
    title = Column(String(255), nullable=False)
    message = Column(Text, nullable=True)
    is_read = Column(Boolean, default=False, nullable=False)
    related_train_id = Column(Integer, ForeignKey("trains.id"), nullable=True)
    related_station_id = Column(Integer, ForeignKey("stations.id"), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    user = relationship("User", back_populates="notifications")
    train = relationship("Train", backref="notifications")
    related_station = relationship("Station", foreign_keys=[related_station_id], backref="related_notifications")


class Prediction(Base):
    __tablename__ = "predictions"

    id = Column(Integer, primary_key=True, index=True)
    train_id = Column(Integer, ForeignKey("trains.id", ondelete="CASCADE"), nullable=False, index=True)
    station_id = Column(Integer, ForeignKey("stations.id"), nullable=False, index=True)
    predicted_arrival = Column(DateTime(timezone=True), nullable=True)
    predicted_departure = Column(DateTime(timezone=True), nullable=True)
    delay_minutes = Column(Integer, nullable=True)
    confidence = Column(Float, default=0.0, nullable=True)
    model_version = Column(String(50), nullable=True)
    features = Column(JSON, nullable=True)
    source = Column(SQLEnum(DataSource), default=DataSource.AI_PREDICTED, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    train = relationship("Train", backref="predictions")
    station = relationship("Station", backref="predictions")


class SimulationScenario(Base):
    __tablename__ = "simulation_scenarios"

    id = Column(Integer, primary_key=True, index=True)
    train_id = Column(Integer, ForeignKey("trains.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String(255), nullable=False)
    delay_minutes = Column(Integer, nullable=False)
    disruption_type = Column(String(50), nullable=True)
    result = Column(JSON, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    train = relationship("Train", backref="simulation_scenarios")


class ReportVote(Base):
    """Tracks individual user votes on community reports."""
    __tablename__ = "report_votes"
    __table_args__ = (UniqueConstraint("report_id", "user_id", name="uq_report_user"),)

    id = Column(Integer, primary_key=True, index=True)
    report_id = Column(Integer, ForeignKey("community_reports.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    vote_type = Column(String(20), nullable=False)  # 'upvote' or 'confirm' or 'dispute'
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    report = relationship("CommunityReport", backref="votes")
    user = relationship("User", backref="report_votes")


class CommunityReportVote(Base):
    """Tracks individual user votes on community reports."""
    __tablename__ = "community_report_votes"
    __table_args__ = (UniqueConstraint("report_id", "user_id", name="uq_report_user_vote"),)

    id = Column(Integer, primary_key=True, index=True)
    report_id = Column(Integer, ForeignKey("community_reports.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    vote_type = Column(String(20), nullable=False)  # 'upvote', 'confirm', 'dispute'
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    report = relationship("CommunityReport", backref="report_votes")
    user = relationship("User", backref="community_votes")


class ReportModeration(Base):
    """Tracks moderation actions on community reports."""
    __tablename__ = "report_moderation"

    id = Column(Integer, primary_key=True, index=True)
    report_id = Column(Integer, ForeignKey("community_reports.id", ondelete="CASCADE"), nullable=False, index=True)
    moderator_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    action = Column(String(50), nullable=False)  # 'approved', 'rejected', 'edited', 'removed'
    reason = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    report = relationship("CommunityReport", backref="moderation_log")
    moderator = relationship("User", backref="moderation_actions")


class TrustScore(Base):
    """Tracks user trust scores based on report quality."""
    __tablename__ = "user_trust_scores"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, unique=True, index=True)
    score = Column(Float, default=1.0, nullable=False)
    report_count = Column(Integer, default=0, nullable=False)
    confirmed_count = Column(Integer, default=0, nullable=False)
    disputed_count = Column(Integer, default=0, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    user = relationship("User", backref="trust_score")


# ---- Phase 13: Smart Journeys & Notifications ----

class TrackingSubscription(Base):
    """User's subscription to real-time tracking for a train."""
    __tablename__ = "tracking_subscriptions"
    __table_args__ = (UniqueConstraint("user_id", "train_id", name="uq_user_train_sub"),)

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    train_id = Column(Integer, ForeignKey("trains.id", ondelete="CASCADE"), nullable=False, index=True)
    is_active = Column(Boolean, default=True, nullable=False)
    last_notified_delay = Column(Integer, default=0, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    user = relationship("User", backref="tracking_subscriptions")
    train = relationship("Train", backref="tracking_subscriptions")


class JourneyHistory(Base):
    """Completed journeys for history tracking."""
    __tablename__ = "journey_history"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    train_id = Column(Integer, ForeignKey("trains.id"), nullable=True)
    from_station_id = Column(Integer, ForeignKey("stations.id"), nullable=True)
    to_station_id = Column(Integer, ForeignKey("stations.id"), nullable=True)
    travel_date = Column(DateTime(timezone=True), nullable=True)
    actual_arrival = Column(DateTime(timezone=True), nullable=True)
    actual_delay_minutes = Column(Integer, default=0, nullable=False)
    completed_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    user = relationship("User", backref="journey_history")
    train = relationship("Train", backref="journey_history")
    from_station = relationship("Station", foreign_keys=[from_station_id], backref="journey_history_from")
    to_station = relationship("Station", foreign_keys=[to_station_id], backref="journey_history_to")


class NotificationPreference(Base):
    """User notification preferences for different alert types."""
    __tablename__ = "notification_preferences"
    __table_args__ = (UniqueConstraint("user_id", "notification_type", name="uq_user_notif_type"),)

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    notification_type = Column(String(50), nullable=False)  # eta, delay, crowd, community, system
    is_enabled = Column(Boolean, default=True, nullable=False)
    threshold_minutes = Column(Integer, default=15, nullable=False)  # delay threshold for alerts
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    user = relationship("User", backref="notification_preferences")


class NotificationLog(Base):
    """Log of sent notifications for deduplication and audit."""
    __tablename__ = "notification_log"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    type = Column(String(50), nullable=False)
    title = Column(String(255), nullable=False)
    message = Column(Text, nullable=True)
    related_train_id = Column(Integer, ForeignKey("trains.id"), nullable=True)
    related_station_id = Column(Integer, ForeignKey("stations.id"), nullable=True)
    dedup_key = Column(String(255), nullable=True, index=True)  # for deduplication
    is_sent = Column(Boolean, default=True, nullable=False)
    sent_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    user = relationship("User", backref="notification_log")
    train = relationship("Train", backref="notification_log")
