"""Pydantic schemas for request/response validation."""
from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, EmailStr, Field, field_validator
import enum
from app.models.railway import UserRole, TrainStatus, DataSource


# ---- Auth ----
class UserRegister(BaseModel):
    email: EmailStr
    username: str = Field(..., min_length=3, max_length=100, pattern=r"^[a-zA-Z0-9_]+$")
    password: str = Field(..., min_length=6, max_length=128)
    full_name: Optional[str] = Field(None, max_length=255)

    @field_validator("username")
    @classmethod
    def username_alnum(cls, v: str) -> str:
        if not v.isalnum() and "_" not in v:
            raise ValueError("username must be alphanumeric with underscores only")
        return v


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class UserResponse(BaseModel):
    id: int
    email: EmailStr
    username: str
    full_name: Optional[str]
    role: UserRole
    is_active: bool
    created_at: datetime
    last_login: Optional[datetime]

    model_config = {"from_attributes": True}


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    user: UserResponse


class TokenRefresh(BaseModel):
    refresh_token: str


class RegisterResponse(BaseModel):
    """Returned after sign-up. Tokens are issued only after verification."""
    email: EmailStr
    username: str
    verification_required: bool
    message: str
    delivery: str  # "email", "console" or "failed"
    dev_code: Optional[str] = None


class VerifyEmailRequest(BaseModel):
    email: EmailStr
    code: str = Field(..., min_length=6, max_length=6, pattern=r"^\d{6}$")


class ResendVerificationRequest(BaseModel):
    email: EmailStr


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    email: EmailStr
    code: str = Field(..., min_length=6, max_length=6, pattern=r"^\d{6}$")
    new_password: str = Field(..., min_length=6, max_length=128)


class MessageResponse(BaseModel):
    message: str
    delivery: str = "none"
    dev_code: Optional[str] = None


class UserProfileUpdate(BaseModel):
    full_name: Optional[str] = Field(None, max_length=255)
    email: Optional[EmailStr] = None


class PasswordChange(BaseModel):
    current_password: str
    new_password: str = Field(..., min_length=6, max_length=128)


# ---- Station ----
class StationBase(BaseModel):
    # Indian station codes can be 2 characters (for example SC), so allow 2-10.
    code: str = Field(..., min_length=2, max_length=10, pattern=r"^[A-Z]{2,10}$")
    name: str = Field(..., min_length=1, max_length=255)
    city: Optional[str] = Field(None, max_length=255)
    state: Optional[str] = Field(None, max_length=100)
    latitude: Optional[float] = Field(None, ge=-90, le=90)
    longitude: Optional[float] = Field(None, ge=-180, le=180)
    platform_count: Optional[int] = Field(None, ge=0)
    is_major: bool = False


class StationCreate(StationBase):
    pass


class StationResponse(StationBase):
    id: int
    source: DataSource
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class StationSearchResponse(BaseModel):
    results: List[StationResponse]
    total: int


# ---- Train ----
class TrainBase(BaseModel):
    number: str = Field(..., min_length=1, max_length=20, pattern=r"^\d{4,7}$")
    name: str = Field(..., min_length=1, max_length=255)
    train_type: Optional[str] = Field(None, max_length=50)
    source_station_code: Optional[str] = None
    destination_station_code: Optional[str] = None
    days_of_operation: Optional[str] = Field(None, max_length=20)
    average_speed: Optional[float] = Field(None, gt=0)


class TrainCreate(TrainBase):
    pass


class RouteStopResponse(BaseModel):
    id: int
    station_code: Optional[str] = None
    station_name: Optional[str] = None
    sequence: int
    arrival_time: Optional[datetime]
    departure_time: Optional[datetime]
    halt_duration_min: Optional[int]
    distance_km: Optional[float]
    platform: Optional[str]

    model_config = {"from_attributes": True}


class TrainResponse(BaseModel):
    id: int
    number: str
    name: str
    train_type: Optional[str]
    source_station: Optional[StationResponse] = None
    destination_station: Optional[StationResponse] = None
    days_of_operation: Optional[str]
    average_speed: Optional[float]
    source: DataSource
    route_stops: List[RouteStopResponse] = []
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class TrainSearchResponse(BaseModel):
    results: List[TrainResponse]
    total: int


class TrainStatusSnapshotResponse(BaseModel):
    id: int
    train_id: int
    status: TrainStatus
    current_station: Optional[StationResponse]
    previous_station: Optional[StationResponse]
    next_station: Optional[StationResponse]
    latitude: Optional[float]
    longitude: Optional[float]
    delay_minutes: int
    speed_kmph: Optional[float]
    source: DataSource
    source_timestamp: Optional[datetime]
    captured_at: datetime

    model_config = {"from_attributes": True}


# ---- Favorites ----
class FavoriteTrainResponse(BaseModel):
    id: int
    train: Optional[TrainResponse] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class FavoriteStationResponse(BaseModel):
    id: int
    station: Optional[StationResponse] = None
    created_at: datetime

    model_config = {"from_attributes": True}


# ---- Journey ----
class JourneyCreate(BaseModel):
    train_number: Optional[str] = None
    from_station_code: Optional[str] = None
    to_station_code: Optional[str] = None
    travel_date: Optional[datetime] = None


class JourneyResponse(BaseModel):
    id: int
    train: Optional[TrainResponse]
    from_station: Optional[StationResponse]
    to_station: Optional[StationResponse]
    travel_date: Optional[datetime]
    is_active: bool
    created_at: datetime

    model_config = {"from_attributes": True}


# ---- Dashboard ----
class DashboardResponse(BaseModel):
    user: UserResponse
    favorite_trains: List[FavoriteTrainResponse]
    favorite_stations: List[FavoriteStationResponse]
    recent_journeys: List[JourneyResponse]
    unread_notifications: int


# ---- Health ----
class HealthResponse(BaseModel):
    status: str
    version: str
    database: str
    timestamp: datetime


class ProviderHealth(BaseModel):
    name: str
    status: str
    configured: bool


# ---- Phase 4: Provider Integration ----
class ProviderTrainInfo(BaseModel):
    number: str
    name: str
    train_type: Optional[str] = None
    source_station_code: Optional[str] = None
    destination_station_code: Optional[str] = None
    days_of_operation: Optional[str] = None
    average_speed: Optional[float] = None
    source_timestamp: Optional[datetime] = None
    provider: str = "unknown"


class ProviderStationInfo(BaseModel):
    code: str
    name: str
    city: Optional[str] = None
    state: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    platform_count: Optional[int] = None
    is_major: bool = False
    source_timestamp: Optional[datetime] = None
    provider: str = "unknown"


class ProviderRouteStop(BaseModel):
    station_code: str
    station_name: str
    sequence: int
    arrival_time: Optional[datetime] = None
    departure_time: Optional[datetime] = None
    halt_duration_min: Optional[int] = None
    distance_km: Optional[float] = None
    platform: Optional[str] = None


class ProviderTrainRoute(BaseModel):
    train_number: str
    train_name: str
    stops: List[ProviderRouteStop] = []
    source_timestamp: Optional[datetime] = None
    provider: str = "unknown"


class ProviderRunningStatus(BaseModel):
    train_number: str
    status: str
    current_station_code: Optional[str] = None
    previous_station_code: Optional[str] = None
    next_station_code: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    delay_minutes: int = 0
    speed_kmph: Optional[float] = None
    source_timestamp: Optional[datetime] = None
    provider: str = "unknown"
    is_live: bool = True


class ProviderHealthDetail(BaseModel):
    name: str
    status: str
    configured: bool
    last_check: Optional[datetime] = None
    latency_ms: Optional[int] = None
    error: Optional[str] = None


class ProviderHealthResponse(BaseModel):
    providers: List[ProviderHealthDetail]
    primary: str
    timestamp: datetime


# ---- Phase 5: Real-Time Tracking ----
class TrackingSnapshot(BaseModel):
    train_number: str
    status: str
    current_station: Optional[StationResponse] = None
    previous_station: Optional[StationResponse] = None
    next_station: Optional[StationResponse] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    delay_minutes: int = 0
    speed_kmph: Optional[float] = None
    source: str
    source_timestamp: Optional[datetime] = None
    captured_at: datetime
    data_freshness: str  # "live", "recent", "stale", "unavailable"


class TrackingTimeline(BaseModel):
    train_number: str
    train_name: str
    current_status: str
    delay_minutes: int
    route_progress: float  # 0-100 percentage
    stations_passed: int
    stations_remaining: int
    next_station: Optional[StationResponse] = None
    eta: Optional[datetime] = None
    total_stops: int = 0
    data_status: str = "unavailable"  # "live" or "unavailable"
    notice: Optional[str] = None
    snapshots: List[TrackingSnapshot] = []


class WebSocketTrackingMessage(BaseModel):
    type: str  # "update", "heartbeat", "error"
    train_number: str
    data: Optional[dict] = None
    timestamp: datetime


# ---- Phase 6: Map Data ----
class MapStationMarker(BaseModel):
    id: int
    code: str
    name: str
    latitude: float
    longitude: float
    is_major: bool
    train_count: int = 0


class MapTrainMarker(BaseModel):
    train_number: str
    train_name: str
    latitude: float
    longitude: float
    status: str
    delay_minutes: int
    direction: Optional[str] = None


class MapRouteLine(BaseModel):
    train_number: str
    coordinates: List[List[float]]  # [lat, lon] pairs
    color: str = "#00d4ff"
    active: bool = True


class MapDataResponse(BaseModel):
    stations: List[MapStationMarker]
    trains: List[MapTrainMarker]
    routes: List[MapRouteLine]
    timestamp: datetime


# ---- Phase 7: Prediction ----
class PredictionResult(BaseModel):
    train_number: str
    station_code: str
    scheduled_arrival: Optional[datetime] = None
    predicted_arrival: Optional[datetime] = None
    scheduled_departure: Optional[datetime] = None
    predicted_departure: Optional[datetime] = None
    delay_minutes: Optional[int] = None
    confidence: float = 0.0
    model_version: str = "v1.0"
    method: str  # "baseline", "ml", "historical"
    features: dict = {}
    uncertainty_minutes: Optional[float] = None
    source: str = "ai_predicted"
    created_at: datetime


class PredictionEvaluation(BaseModel):
    model_version: str
    metric: str
    value: float
    sample_size: int
    description: str


class PredictionReport(BaseModel):
    predictions: List[PredictionResult]
    evaluation: List[PredictionEvaluation]
    model_version: str
    generated_at: datetime


# ---- Phase 8: CrowdSense ----
class CrowdLevel(str, enum.Enum):
    LOW = "low"
    MODERATE = "moderate"
    HIGH = "high"
    VERY_HIGH = "very_high"
    UNKNOWN = "unknown"


class CrowdEstimate(BaseModel):
    entity_type: str  # "train", "station", "route_segment"
    entity_id: str
    entity_name: str
    crowd_level: str
    crowd_score: float  # 0-100
    occupancy_percentage: Optional[float] = None
    is_verified: bool = False
    is_estimated: bool = True
    is_simulated: bool = False
    time_window: Optional[str] = None
    peak_hour: Optional[str] = None
    historical_avg: Optional[float] = None
    trend: str = "stable"  # "increasing", "decreasing", "stable"
    data_source: str
    confidence: float = 0.0
    generated_at: datetime


class CrowdReport(BaseModel):
    id: int
    author_username: str
    train_number: Optional[str] = None
    station_code: Optional[str] = None
    category: str
    title: str
    description: Optional[str] = None
    crowd_level: Optional[str] = None
    upvotes: int = 0
    is_confirmed: bool = False
    is_expired: bool = False
    trust_score: float = 1.0
    created_at: datetime


class CrowdForecast(BaseModel):
    entity_type: str
    entity_id: str
    entity_name: str
    forecast_date: datetime
    forecast_hours: List[dict]  # [{hour, predicted_level, confidence}]
    peak_hours: List[str]
    festival_impact: bool = False
    seasonal_pattern: str = "normal"
    generated_at: datetime


class CrowdHotspot(BaseModel):
    station_code: str
    station_name: str
    crowd_level: str
    crowd_score: float
    affected_trains: int
    time_window: str
    latitude: float
    longitude: float


class CrowdAlert(BaseModel):
    id: int
    type: str  # "crowd", "delay", "disruption"
    title: str
    message: str
    entity_type: str
    entity_id: str
    severity: str  # "low", "medium", "high", "critical"
    crowd_level: Optional[str] = None
    created_at: datetime
    expires_at: Optional[datetime] = None


class CrowdSenseResponse(BaseModel):
    estimates: List[CrowdEstimate]
    reports: List[CrowdReport]
    forecasts: List[CrowdForecast]
    hotspots: List[CrowdHotspot]
    alerts: List[CrowdAlert]
    generated_at: datetime
    data_limitations: List[str]


# ---- Phase 9: Community Intelligence ----
class ReportCategory(str, enum.Enum):
    DELAY = "delay"
    CROWD = "crowd"
    CLEANLINESS = "cleanliness"
    SAFETY = "safety"
    FACILITY = "facility"
    STAFF = "staff"
    DISRUPTION = "disruption"
    OTHER = "other"


class ReportCreate(BaseModel):
    train_number: Optional[str] = Field(None, max_length=20)
    station_code: Optional[str] = Field(None, max_length=10)
    category: str = Field(..., min_length=1, max_length=50)
    title: str = Field(..., min_length=5, max_length=255)
    description: Optional[str] = Field(None, max_length=2000)


class ReportUpdate(BaseModel):
    title: Optional[str] = Field(None, min_length=5, max_length=255)
    description: Optional[str] = Field(None, max_length=2000)


class ReportVoteAction(BaseModel):
    vote_type: str = Field(..., pattern="^(upvote|confirm|dispute)$")


class ReportResponse(BaseModel):
    id: int
    author_username: str
    train_number: Optional[str]
    station_code: Optional[str]
    category: str
    title: str
    description: Optional[str]
    upvotes: int
    downvotes: int
    is_confirmed: bool
    is_expired: bool
    is_moderated: bool
    trust_score: float
    source: str
    created_at: datetime
    expires_at: Optional[datetime]
    user_vote: Optional[str] = None

    model_config = {"from_attributes": True}


class ReportListResponse(BaseModel):
    reports: List[ReportResponse]
    total: int
    filters: dict = {}


class ModerationAction(BaseModel):
    action: str = Field(..., pattern="^(approve|reject|edit|remove)$")
    reason: Optional[str] = None


class TrustScoreResponse(BaseModel):
    user_id: int
    username: str
    score: float
    report_count: int
    confirmed_count: int
    disputed_count: int
    updated_at: datetime


# ---- Phase 10: Operations Intelligence ----
class NetworkOverview(BaseModel):
    total_stations: int
    total_trains: int
    active_trains: int
    delayed_trains: int
    on_time_percentage: float
    total_reports: int
    active_reports: int
    total_predictions: int
    avg_delay_minutes: float
    data_freshness: str
    timestamp: datetime


class StationActivity(BaseModel):
    station_code: str
    station_name: str
    trains_passing: int
    avg_delay_minutes: float
    reports_count: int
    crowd_level: str
    is_major: bool


class DelayDistribution(BaseModel):
    range_label: str
    count: int
    percentage: float


class PunctualityTrend(BaseModel):
    date: str
    on_time_percentage: float
    avg_delay_minutes: float
    total_trains: int


class OperationalAlert(BaseModel):
    id: int
    type: str
    title: str
    message: str
    severity: str
    entity_type: str
    entity_id: str
    created_at: datetime


class ProviderHealthSummary(BaseModel):
    name: str
    status: str
    configured: bool
    last_check: Optional[datetime]
    latency_ms: Optional[int]
    error: Optional[str]


class PredictionPerformance(BaseModel):
    model_version: str
    metric: str
    value: float
    sample_size: int
    description: str


class OperationsData(BaseModel):
    overview: NetworkOverview
    delayed_trains: List[dict]
    station_activity: List[StationActivity]
    delay_distribution: List[DelayDistribution]
    punctuality_trends: List[PunctualityTrend]
    crowd_demand: List[dict]
    incident_distribution: List[dict]
    community_analytics: dict
    provider_health: List[ProviderHealthSummary]
    prediction_performance: List[PredictionPerformance]
    data_freshness: dict
    operational_alerts: List[OperationalAlert]
    generated_at: datetime
    data_limitations: List[str]


# ---- Phase 11: Digital Twin ----
class SimulationInput(BaseModel):
    train_number: str
    delay_minutes: int = Field(..., ge=0, le=720)
    disruption_type: Optional[str] = None
    affected_station_index: Optional[int] = None
    name: Optional[str] = None


class RouteStopTimeline(BaseModel):
    sequence: int
    station_code: str
    station_name: str
    scheduled_arrival: Optional[datetime]
    scheduled_departure: Optional[datetime]
    simulated_arrival: Optional[datetime]
    simulated_departure: Optional[datetime]
    original_delay_minutes: int
    simulated_delay_minutes: int
    delay_increase: int
    platform: Optional[str]
    is_affected: bool


class SimulationResult(BaseModel):
    train_number: str
    train_name: str
    scenario_name: str
    disruption_type: str
    input_delay_minutes: int
    baseline_timeline: List[RouteStopTimeline]
    simulated_timeline: List[RouteStopTimeline]
    affected_stations: List[dict]
    max_delay_minutes: int
    total_delay_propagation: int
    downstream_impact: str
    uncertainty_note: str
    assumptions: List[str]
    source: str
    created_at: datetime


class SimulationHistoryItem(BaseModel):
    id: int
    train_number: str
    name: str
    delay_minutes: int
    disruption_type: Optional[str]
    max_delay_minutes: Optional[int]
    created_at: datetime


# ---- Phase 12: AI Assistant ----
class AssistantMessage(BaseModel):
    role: str  # "user" or "assistant"
    content: str
    timestamp: Optional[datetime] = None
    source_info: Optional[dict] = None


class AssistantConversation(BaseModel):
    conversation_id: str
    messages: List[AssistantMessage]
    created_at: datetime
    updated_at: datetime


class AssistantRequest(BaseModel):
    message: str
    conversation_id: Optional[str] = None
    context: Optional[dict] = None


class AssistantResponse(BaseModel):
    conversation_id: str
    message: str
    tools_used: List[dict] = []
    source_info: Optional[dict] = None
    timestamp: datetime
    error: Optional[str] = None


# ---- Phase 13: Smart Journeys & Notifications ----

class TrackingSubscriptionCreate(BaseModel):
    train_number: str


class TrackingSubscriptionResponse(BaseModel):
    id: int
    train: TrainResponse
    is_active: bool
    last_notified_delay: int
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class JourneyHistoryItem(BaseModel):
    id: int
    train: Optional[TrainResponse]
    from_station: Optional[StationResponse]
    to_station: Optional[StationResponse]
    travel_date: Optional[datetime]
    actual_arrival: Optional[datetime]
    actual_delay_minutes: int
    completed_at: datetime

    model_config = {"from_attributes": True}


class NotificationPreferenceUpdate(BaseModel):
    is_enabled: Optional[bool] = None
    threshold_minutes: Optional[int] = Field(None, ge=0, le=120)


class NotificationPreferenceResponse(BaseModel):
    id: int
    notification_type: str
    is_enabled: bool
    threshold_minutes: int
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class NotificationCreate(BaseModel):
    type: str = Field(..., pattern="^(eta|delay|crowd|community|system)$")
    title: str = Field(..., min_length=1, max_length=255)
    message: Optional[str] = Field(None, max_length=2000)
    train_number: Optional[str] = Field(None, max_length=20)
    station_code: Optional[str] = Field(None, max_length=10)


class NotificationResponse(BaseModel):
    id: int
    type: str
    title: str
    message: Optional[str]
    is_read: bool
    related_train: Optional[TrainResponse]
    related_station: Optional[StationResponse]
    created_at: datetime

    model_config = {"from_attributes": True}


class NotificationListResponse(BaseModel):
    notifications: List[NotificationResponse]
    total: int
    unread_count: int


class NotificationBatchMarkRead(BaseModel):
    ids: List[int]


class JourneyAlertCreate(BaseModel):
    journey_id: int
    alert_types: List[str] = Field(..., min_length=1)
    eta_threshold_minutes: Optional[int] = Field(15, ge=0, le=120)
    delay_threshold_minutes: Optional[int] = Field(15, ge=0, le=120)


class JourneyAlertResponse(BaseModel):
    journey_id: int
    alert_types: List[str]
    eta_threshold_minutes: int
    delay_threshold_minutes: int
    is_active: bool
    created_at: datetime


class JourneyWithAlertsResponse(BaseModel):
    journey: JourneyResponse
    tracking_subscription: Optional[TrackingSubscriptionResponse] = None
    alerts_enabled: bool = False
    alert_types: List[str] = []


class NotificationCentreResponse(BaseModel):
    notifications: List[NotificationResponse]
    total: int
    unread_count: int
    preferences: List[NotificationPreferenceResponse]
    tracking_subscriptions: List[TrackingSubscriptionResponse]
    recent_journeys: List[JourneyHistoryItem]
