from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


HealthStatus = Literal["ok", "degraded", "down"]
VehicleState = Literal["running", "warning", "risk", "stopped", "rerouting", "loading_queue", "unloading_queue"]
AlertLevel = Literal["risk", "warning", "info"]
ControlAction = Literal["keep_distance", "slow_down", "stop", "reroute", "requeue", "resume", "overtake"]
LaneType = Literal["inner", "outer"]
ControlMode = Literal["active_local", "passive_plc"]
FollowDistanceStrategy = Literal["slow_down", "stop", "slow_down_then_stop"]
ControlStrategy = Literal["hybrid_adaptive", "passive_centralized", "local_active"]
ActivePassiveSwitch = Literal["adaptive", "fixed", "emergency_first"]
WeatherMode = Literal["clear", "rain", "fog", "snow"]
RoadCondition = Literal["dry", "wet", "gravel", "muddy"]
PriorityMode = Literal["safety_first", "throughput_first", "balanced"]


class CapacityStat(BaseModel):
    total: int
    running: int
    warning: int
    stopped: int


class Vehicle(BaseModel):
    id: str
    state: VehicleState
    status_label: str
    speed_kmh: float
    battery_percent: int
    eta_seconds: int
    from_node: str
    to_node: str
    distance_to_next_m: float
    front_distance_m: float
    raw_front_distance_m: float = 0.0
    action: ControlAction
    task_state: str
    lane: LaneType = "inner"
    control_mode: ControlMode = "active_local"
    collision_probability_percent: float = 0.0
    current_task_id: str | None = None
    communication_quality_percent: float = 100.0
    x: float
    y: float
    heading_deg: float


class Alert(BaseModel):
    id: str
    level: AlertLevel
    object_id: str
    message: str
    time: str
    recovered: bool = False


class EventLog(BaseModel):
    time: str
    level: AlertLevel
    event_type: str
    content: str
    object_id: str
    status: str


class KeyMetric(BaseModel):
    label: str
    value: float | str
    unit: str = ""


class RouteNode(BaseModel):
    name: str
    node_type: Literal["start", "parking", "loading", "unloading", "station"]
    x: float
    y: float


class LoopTruck(BaseModel):
    id: str
    state: VehicleState
    x: float
    y: float
    heading_deg: float
    speed_kmh: float
    action: ControlAction
    next_step: str
    lane: LaneType = "inner"
    control_mode: ControlMode = "active_local"
    front_distance_m: float = 0.0
    collision_probability_percent: float = 0.0
    display_x: float
    display_y: float
    label_x: float
    label_y: float


class EventZone(BaseModel):
    id: str
    zone_type: Literal["road_closed", "weak_coverage", "front_fault", "loading_congestion"]
    label: str
    x: float
    y: float
    radius_m: float | None = None
    object_id: str | None = None
    active: bool = True
    policy: list[ControlAction]
    created_at: datetime | None = None


class QueueStatus(BaseModel):
    node: str
    queue_length: int
    average_wait_seconds: int
    release_policy: str


class LoopControlSummary(BaseModel):
    cycle_ms: int
    normal_cycle_ms: int
    emergency_cycle_ms: int
    safe_distance_m: float
    emergency_stop_distance_m: float = 10.0
    station_release_headway_m: float = 35.0
    communication_latency_ms: float = 0.0
    sensing_period_ms: float = 0.0
    cycle_upper_bound_ms: int = 0
    network_load_percent: float = 0.0
    network_health_percent: float = 0.0
    overtake_hold_seconds: float = 0.0
    active_local_count: int = 0
    passive_plc_count: int = 0
    min_front_distance_m: float = 0.0
    min_raw_front_distance_m: float = 0.0
    max_collision_probability_percent: float = 0.0
    stability_margin_percent: float = 0.0
    traditional_cycle_ms: float = 4.0
    interaction_frequency_hz: float = 0.0
    bs_access_reduction_percent: float = 0.0
    follow_distance_strategy: FollowDistanceStrategy = "slow_down_then_stop"
    current_follow_action: ControlAction = "keep_distance"
    queue_control: list[QueueStatus]
    active_policies: list[ControlAction]


class LoopSnapshot(BaseModel):
    loop_id: str
    running: bool
    route_path: str
    reroute_path: str
    nodes: list[RouteNode]
    trucks: list[LoopTruck]
    event_zones: list[EventZone]
    control: LoopControlSummary
    updated_at: datetime


class DashboardSnapshot(BaseModel):
    running: bool
    capacity: CapacityStat
    vehicles: list[Vehicle]
    alerts: list[Alert]
    key_metrics: list[KeyMetric]
    events: list[EventLog]
    loop: LoopSnapshot


class SimulationConfig(BaseModel):
    duration_seconds: int = Field(default=120, ge=1)
    time_step_seconds: float = Field(default=0.05, gt=0)
    acceleration_ratio: float = Field(default=1.0, gt=0)
    loop_cycle_ms: int = Field(default=100, ge=10)
    truck_count: int = Field(default=15, ge=1, le=80)
    max_speed_kmh: float = Field(default=30.0, gt=0)
    rated_payload_ton: float = Field(default=90.0, gt=0)
    empty_weight_ton: float = Field(default=55.0, gt=0)
    truck_length_m: float = Field(default=9.2, gt=0)
    truck_width_m: float = Field(default=3.4, gt=0)
    max_acceleration_mps2: float = Field(default=0.8, gt=0)
    max_deceleration_mps2: float = Field(default=3.5, gt=0)
    turning_radius_m: float = Field(default=12.0, gt=0)
    battery_capacity_kwh: float = Field(default=620.0, gt=0)
    energy_consumption_kwh_per_km: float = Field(default=7.5, gt=0)
    load_factor_percent: float = Field(default=80.0, ge=0, le=100)
    min_time_headway_seconds: float = Field(default=2.0, gt=0)
    min_follow_distance_m: float = Field(default=10.0, gt=0)
    communication_latency_ms: int = Field(default=50, ge=0)
    packet_loss_percent: float = Field(default=1.0, ge=0)
    uplink_bandwidth_mbps: float = Field(default=120.0, gt=0)
    downlink_bandwidth_mbps: float = Field(default=80.0, gt=0)
    jitter_ms: float = Field(default=5.0, ge=0)
    reliability_percent: float = Field(default=99.5, ge=0, le=100)
    base_station_count: int = Field(default=3, ge=1)
    edge_compute_latency_ms: float = Field(default=8.0, ge=0)
    sensing_update_hz: float = Field(default=20.0, gt=0)
    positioning_error_m: float = Field(default=0.15, ge=0)
    fusion_confidence_percent: float = Field(default=96.0, ge=0, le=100)
    loading_service_seconds: int = Field(default=30, ge=1)
    unloading_service_seconds: int = Field(default=30, ge=1)
    weak_coverage_latency_threshold_ms: int = Field(default=80, ge=1)
    emergency_cycle_ms: int = Field(default=50, ge=10)
    adaptive_cycle_max_ms: int = Field(default=220, ge=10)
    active_control_ratio_percent: float = Field(default=62.0, ge=0, le=100)
    passive_control_ratio_percent: float = Field(default=38.0, ge=0, le=100)
    local_decision_enabled: bool = True
    collision_risk_threshold_percent: float = Field(default=18.0, ge=0, le=100)
    queue_release_headway_m: float = Field(default=35.0, gt=0)
    follow_distance_strategy: FollowDistanceStrategy = "slow_down_then_stop"
    controller_gain: float = Field(default=0.65, gt=0)
    control_strategy: ControlStrategy = "hybrid_adaptive"
    active_passive_switch: ActivePassiveSwitch = "adaptive"
    scene_width_m: float = Field(default=480.0, gt=0)
    scene_height_m: float = Field(default=320.0, gt=0)
    route_length_km: float = Field(default=6.0, gt=0)
    task_count: int = Field(default=12, ge=1)
    loading_station_capacity: int = Field(default=1, ge=1)
    unloading_station_capacity: int = Field(default=1, ge=1)
    weather: WeatherMode = "clear"
    road_condition: RoadCondition = "dry"
    priority_mode: PriorityMode = "safety_first"


class ApiServiceStatus(BaseModel):
    path: str
    status_code: int
    latency_ms: float
    health: HealthStatus = "ok"


class MonitorSnapshot(BaseModel):
    system_status: HealthStatus
    communication_status: HealthStatus
    uptime_seconds: int
    service_availability_percent: float
    average_latency_ms: float
    packet_loss_percent: float
    bandwidth_usage_percent: float
    online_vehicles: int
    total_vehicles: int
    alarm_count: int
    api_success_rate_percent: float
    websocket_connections: int
    websocket_peak_connections: int = 0
    websocket_heartbeat_success_percent: float = 100.0
    websocket_push_interval_ms: int = 150
    api_services: list[ApiServiceStatus] = Field(default_factory=list)
    latency_trend_ms: list[float] = Field(default_factory=list)
    p95_latency_trend_ms: list[float] = Field(default_factory=list)
    packet_loss_trend_percent: list[float] = Field(default_factory=list)
    throughput_trend_mbps: list[float] = Field(default_factory=list)
    active_control_percent: float = 0.0
    bs_access_reduction_percent: float = 0.0
    edge_compute_usage_percent: float = 0.0
    stability_margin_percent: float = 0.0
class ResultSummary(BaseModel):
    label: str
    value: float
    unit: str
    change_percent: float
    better_when: Literal["up", "down"]


class ResultsSnapshot(BaseModel):
    time_range: str
    scenario: str
    summaries: list[ResultSummary]
    comparison: list[dict[str, float | str]]
    conclusions: list[str]
    trend_labels: list[str] = Field(default_factory=list)
    trends: dict[str, list[float]] = Field(default_factory=dict)
    baseline_trends: dict[str, list[float]] = Field(default_factory=dict)
    task_distribution: list[dict[str, float | str]] = Field(default_factory=list)


class CommandRequest(BaseModel):
    vehicle_id: str | None = None
    reason: str | None = None


class CommandResponse(BaseModel):
    accepted: bool
    command: str
    message: str
    updated_at: datetime


class TaskRequest(BaseModel):
    target_vehicle_id: str
    from_node: str
    to_node: str
    priority: Literal["normal", "high", "emergency"] = "normal"


class TaskResponse(BaseModel):
    accepted: bool
    task_id: str
    message: str
    created_at: datetime


class EventCreateRequest(BaseModel):
    zone_type: Literal["road_closed", "weak_coverage", "front_fault", "loading_congestion"]
    label: str
    x: float = 500
    y: float = 300
    radius_m: float | None = 50
    object_id: str | None = None
    policy: list[ControlAction] = Field(default_factory=lambda: ["slow_down", "requeue"])
