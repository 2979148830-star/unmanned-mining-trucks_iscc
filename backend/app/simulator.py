from __future__ import annotations

import math
from copy import deepcopy
from datetime import UTC, datetime
from time import monotonic
from uuid import uuid4

from .models import (
    Alert,
    ApiServiceStatus,
    CapacityStat,
    CommandResponse,
    DashboardSnapshot,
    EventCreateRequest,
    EventLog,
    EventZone,
    KeyMetric,
    LoopControlSummary,
    LoopSnapshot,
    LoopTruck,
    MonitorSnapshot,
    QueueStatus,
    ResultSummary,
    ResultsSnapshot,
    RouteNode,
    SimulationConfig,
    TaskRequest,
    TaskResponse,
    Vehicle,
)


class SimulationStore:
    loop_length_km = 6.0
    loop_length_m = 6000.0
    traditional_cycle_ms = 4.0

    @property
    def long_stop_overtake_seconds(self) -> float:
        return self._overtake_hold_seconds()

    def __init__(self) -> None:
        self.started_at = datetime.now(UTC)
        self._sim_elapsed = 0.0
        self._last_tick = monotonic()
        self.running = False
        self.config = SimulationConfig()
        self.loop_path = self._build_route_path()
        self.reroute_path = self._build_reroute_path()
        start_x, start_y, _ = self._route_point(0.44)
        load_x, load_y, _ = self._route_point(0.775)
        unload_x, unload_y, _ = self._route_point(0.97)
        self.nodes = [
            RouteNode(name="出发点", node_type="start", x=start_x, y=start_y),
            RouteNode(name="停车区", node_type="parking", x=250, y=432),
            RouteNode(name="装载点", node_type="loading", x=load_x, y=load_y),
            RouteNode(name="卸载点", node_type="unloading", x=unload_x, y=unload_y),
            RouteNode(name="5G基站", node_type="station", x=452, y=410),
        ]
        self.base_trucks = [
            {"id": "MT-01", "phase": 0.10, "state": "running", "speed": 26.4, "battery": 83, "from": "出发点", "to": "装载点", "action": "keep_distance"},
            {"id": "MT-02", "phase": 0.20, "state": "running", "speed": 25.0, "battery": 81, "from": "装载点", "to": "卸载点", "action": "requeue"},
            {"id": "MT-03", "phase": 0.31, "state": "warning", "speed": 18.6, "battery": 72, "from": "卸载点", "to": "出发点", "action": "slow_down"},
            {"id": "MT-04", "phase": 0.45, "state": "running", "speed": 22.6, "battery": 45, "from": "装载点", "to": "卸载点", "action": "keep_distance"},
            {"id": "MT-05", "phase": 0.58, "state": "running", "speed": 21.8, "battery": 86, "from": "卸载点", "to": "停车区", "action": "keep_distance"},
            {"id": "MT-06", "phase": 0.68, "state": "running", "speed": 23.1, "battery": 79, "from": "卸载点", "to": "停车区", "action": "keep_distance"},
            {"id": "MT-07", "phase": 0.78, "state": "stopped", "speed": 0.0, "battery": 68, "from": "停车区", "to": "出发点", "action": "stop"},
            {"id": "MT-08", "phase": 0.90, "state": "warning", "speed": 17.3, "battery": 74, "from": "出发点", "to": "装载点", "action": "slow_down"},
        ]
        self._forced_stop: set[str] = set()
        self._stopped_phases: dict[str, float] = {}
        self._stopped_since: dict[str, float] = {}
        now = datetime.now(UTC)
        self.event_zones = [
            EventZone(
                id="weak-coverage-north",
                zone_type="weak_coverage",
                label="通信干扰",
                x=660,
                y=145,
                radius_m=52,
                policy=["slow_down", "requeue"],
                created_at=now,
            ),
            EventZone(
                id="unload-congestion",
                zone_type="loading_congestion",
                label="卸载点拥堵",
                x=848,
                y=292,
                radius_m=45,
                policy=["stop", "requeue"],
                created_at=now,
            ),
        ]
        self.event_log = [
            EventLog(time="10:23:58", level="warning", event_type="延迟预警", content="MT-03 预计延迟 137 秒，可能影响后续调度", object_id="MT-03", status="未恢复"),
            EventLog(time="10:23:41", level="warning", event_type="安全预警", content="MT-08 与前车距离 18.6 m，低于安全距离阈值", object_id="MT-08", status="未恢复"),
            EventLog(time="10:23:30", level="info", event_type="通信告警", content="5G基站-北区网络延迟偏高，建议优化网络配置", object_id="5G基站-北区", status="已恢复"),
            EventLog(time="10:23:12", level="info", event_type="任务下发", content="任务 T002-101 已下发至 MT-06：装载点 -> 卸载点", object_id="MT-06", status="已完成"),
        ]
        self.alert_log = [
            Alert(id="A-1002", level="warning", object_id="MT-03", message="预计延迟超过120秒，建议后续调度重排", time="10:23:58"),
            Alert(id="A-1003", level="warning", object_id="MT-08", message="与前车距离过近，后车减速并重新进入队列", time="10:23:41"),
            Alert(id="A-1004", level="warning", object_id="5G基站-北区", message="通信延迟偏高，通信干扰下闭环周期调整为50ms", time="10:23:30", recovered=True),
        ]
        self.task_assignments: dict[str, str] = {}
        self._history: list[dict[str, float]] = []
        self._last_history_at = 0.0
        self._seed_static_stop_phases()

    def _elapsed(self) -> float:
        if not self.running:
            return self._sim_elapsed
        return self._sim_elapsed + monotonic() - self._last_tick

    def _freeze_sim_clock(self) -> None:
        if self.running:
            self._sim_elapsed = self._elapsed()
        self._last_tick = monotonic()

    def _resume_sim_clock(self) -> None:
        self._last_tick = monotonic()

    def _time_text(self) -> str:
        return datetime.now().strftime("%H:%M:%S")

    def _configured_trucks(self) -> list[dict[str, object]]:
        trucks: list[dict[str, object]] = []
        count = max(1, int(self.config.truck_count))
        station_pairs = [
            ("出发点", "装载点"),
            ("装载点", "卸载点"),
            ("卸载点", "停车区"),
            ("停车区", "出发点"),
        ]
        for index in range(count):
            if index < len(self.base_trucks):
                item = deepcopy(self.base_trucks[index])
            else:
                base = deepcopy(self.base_trucks[index % len(self.base_trucks)])
                from_node, to_node = station_pairs[index % len(station_pairs)]
                item = {
                    **base,
                    "id": f"MT-{index + 1:02d}",
                    "phase": (index / count + 0.03 * (index % 3)) % 1.0,
                    "state": "running",
                    "speed": max(12.0, min(float(base["speed"]) + (index % 5 - 2) * 0.8, self.config.max_speed_kmh)),
                    "battery": max(35, min(96, int(base["battery"]) - (index % 7) * 2)),
                    "from": from_node,
                    "to": to_node,
                    "action": "keep_distance",
                }
            trucks.append(item)
        return trucks

    def _sensing_period_ms(self) -> float:
        return 1000.0 / max(float(self.config.sensing_update_hz), 0.1)

    def _network_load_percent(self, online_count: int | None = None) -> float:
        vehicle_count = max(1, int(online_count if online_count is not None else self.config.truck_count))
        bandwidth = max(1.0, float(self.config.uplink_bandwidth_mbps) + float(self.config.downlink_bandwidth_mbps))
        interaction_hz = 1000.0 / max(float(self.config.loop_cycle_ms), 1.0)
        active_ratio = self.config.active_control_ratio_percent / 100 if self.config.local_decision_enabled else 0.0
        bs_request_ratio = max(0.22, 1.0 - active_ratio * 0.62)
        sensing_mbps = vehicle_count * self.config.sensing_update_hz * 0.11
        control_mbps = vehicle_count * interaction_hz * 0.08 * bs_request_ratio
        event_mbps = len(self._active_events()) * 7.5
        return round(max(0.0, min(100.0, (sensing_mbps + control_mbps + event_mbps) / bandwidth * 100)), 1)

    def _communication_latency(self) -> float:
        weak_zone_penalty = 32.0 if self._has_active_zone("weak_coverage") else 0.0
        load_penalty = max(0.0, self._network_load_percent() - 55.0) * 0.35
        station_density = self.config.truck_count / max(1, self.config.base_station_count)
        retransmission_penalty = self.config.packet_loss_percent * (1.2 + station_density * 0.06)
        return round(
            float(self.config.communication_latency_ms)
            + float(self.config.edge_compute_latency_ms)
            + float(self.config.jitter_ms)
            + weak_zone_penalty
            + load_penalty
            + retransmission_penalty,
            1,
        )

    def _network_health_percent(self) -> float:
        latency_overrun = max(0.0, self._communication_latency() - self.config.weak_coverage_latency_threshold_ms)
        load_overrun = max(0.0, self._network_load_percent() - 70.0)
        return round(
            max(
                0.0,
                min(
                    100.0,
                    self.config.reliability_percent
                    - self.config.packet_loss_percent * 1.8
                    - self.config.jitter_ms * 0.28
                    - latency_overrun * 0.42
                    - load_overrun * 0.32
                    + min(4.0, self.config.base_station_count * 0.45),
                ),
            ),
            1,
        )

    def _effective_throughput_mbps(self, online_count: float | None = None) -> float:
        online = max(0.0, float(online_count if online_count is not None else self.config.truck_count))
        capacity = float(self.config.uplink_bandwidth_mbps) + float(self.config.downlink_bandwidth_mbps)
        load = self._network_load_percent(int(max(1, round(online))))
        reliability_factor = max(0.35, self._network_health_percent() / 100.0)
        active_relief = 1.0 + self.config.active_control_ratio_percent / 100.0 * 0.18
        load_factor = max(0.25, 1.0 - load / 100.0 * 0.42)
        return round(max(20.0, min(capacity, capacity * reliability_factor * load_factor * active_relief)), 1)

    def _cycle_upper_bound_ms(self) -> int:
        speed_mps = max(0.1, min(self.config.max_speed_kmh, 45.0) / 3.6)
        safe_distance = max(self._safe_distance_m(), self.config.min_follow_distance_m)
        velocity_slope = max(0.05, min(1.8, speed_mps / safe_distance * (1.0 + self.config.controller_gain)))
        delay_s = max(0.001, self._communication_latency() / 1000.0)
        numerator = (
            1.0
            + delay_s**2 * velocity_slope**2
            - 2.0 * velocity_slope**2 * delay_s
            + 2.0 * velocity_slope * delay_s
        )
        upper_s = numerator / max(2.0 * velocity_slope**2, 0.01)
        return int(max(self.config.emergency_cycle_ms, min(self.config.adaptive_cycle_max_ms, upper_s * 1000.0)))

    def _current_cycle_ms(self, stability_margin_percent: float | None = None) -> int:
        latency = self._communication_latency()
        emergency_cycle = min(self.config.loop_cycle_ms, self.config.emergency_cycle_ms)
        if (
            self._active_events()
            or latency > self.config.weak_coverage_latency_threshold_ms
            or (stability_margin_percent is not None and stability_margin_percent < 0)
        ):
            return int(max(10, emergency_cycle))
        if self.config.control_strategy == "hybrid_adaptive" and self.config.local_decision_enabled:
            load_relief = max(0.0, 55.0 - self._network_load_percent()) / 55.0
            extension = 1.0 + self.config.active_control_ratio_percent / 100.0 * 0.62 + load_relief * 0.18
            target = int(self.config.loop_cycle_ms * extension)
            return int(max(self.config.loop_cycle_ms, min(self._cycle_upper_bound_ms(), target)))
        return self.config.loop_cycle_ms

    def _route_point(self, phase: float) -> tuple[float, float, float]:
        theta = phase * math.tau
        cx = 510
        cy = 300
        rx = 372 + 45 * math.sin(theta * 2.0 + 0.8) + 22 * math.sin(theta * 5.0)
        ry = 192 + 30 * math.cos(theta * 3.0 - 0.4) + 12 * math.sin(theta)
        x = cx + rx * math.cos(theta) + 26 * math.sin(theta * 2.3) - 16 * math.cos(theta * 4.1)
        y = cy + ry * math.sin(theta) + 20 * math.cos(theta * 2.1) + 13 * math.sin(theta * 4.0)

        theta2 = theta + 0.015
        rx2 = 372 + 45 * math.sin(theta2 * 2.0 + 0.8) + 22 * math.sin(theta2 * 5.0)
        ry2 = 192 + 30 * math.cos(theta2 * 3.0 - 0.4) + 12 * math.sin(theta2)
        x2 = cx + rx2 * math.cos(theta2) + 26 * math.sin(theta2 * 2.3) - 16 * math.cos(theta2 * 4.1)
        y2 = cy + ry2 * math.sin(theta2) + 20 * math.cos(theta2 * 2.1) + 13 * math.sin(theta2 * 4.0)
        heading = math.degrees(math.atan2(y2 - y, x2 - x))
        return round(x, 2), round(y, 2), round(heading, 2)

    def _build_route_path(self, samples: int = 96) -> str:
        points = [self._route_point(index / samples) for index in range(samples)]
        commands = [f"M {points[0][0]:.1f} {points[0][1]:.1f}"]
        commands.extend(f"L {x:.1f} {y:.1f}" for x, y, _ in points[1:])
        commands.append("Z")
        return " ".join(commands)

    def _build_reroute_path(self) -> str:
        points = [self._route_point(phase) for phase in (0.55, 0.585, 0.62, 0.655)]
        return " ".join(
            [f"M {points[0][0]:.1f} {points[0][1]:.1f}"]
            + [f"L {x:.1f} {y:.1f}" for x, y, _ in points[1:]]
        )

    def _active_events(self) -> list[EventZone]:
        return [zone for zone in self.event_zones if zone.active]

    def _has_active_zone(self, zone_type: str) -> bool:
        return any(zone.active and zone.zone_type == zone_type for zone in self.event_zones)

    def _front_fault_targets(self) -> set[str]:
        return {
            str(zone.object_id).upper()
            for zone in self._active_events()
            if zone.zone_type == "front_fault" and zone.object_id
        }

    def _distance(self, x1: float, y1: float, x2: float, y2: float) -> float:
        return math.hypot(x1 - x2, y1 - y2)

    def _is_near_zone(self, x: float, y: float, zone_type: str) -> bool:
        for zone in self._active_events():
            if zone.zone_type != zone_type or zone.radius_m is None:
                continue
            if self._distance(x, y, zone.x, zone.y) <= zone.radius_m:
                return True
        return False

    def _safe_distance_m(self) -> float:
        speed_mps = min(self.config.max_speed_kmh, 45.0) / 3.6
        iscc_distance = self._iscc_safe_distance_m(self.config.max_speed_kmh)
        braking_distance = speed_mps**2 / (2 * max(self.config.max_deceleration_mps2, 0.1))
        reaction_time_s = (
            self.config.min_time_headway_seconds
            + (self._communication_latency() + self._sensing_period_ms() * 0.5) / 1000.0
        )
        reaction_distance = speed_mps * reaction_time_s
        braking_margin = braking_distance * 0.25
        fusion_loss = max(0.0, 100.0 - self.config.fusion_confidence_percent) / 100.0
        sensing_margin = self.config.positioning_error_m * (2.0 + 6.0 * fusion_loss)
        vehicle_margin = self._vehicle_projection_radius_m() + self.config.truck_length_m * 0.55
        engineering_distance = reaction_distance + braking_margin + sensing_margin + vehicle_margin
        return round(max(self.config.min_follow_distance_m, iscc_distance, engineering_distance), 1)

    def _vehicle_projection_radius_m(self) -> float:
        return math.hypot(self.config.truck_length_m, self.config.truck_width_m) / 2

    def _iscc_safe_distance_m(self, speed_kmh: float | None = None) -> float:
        speed_mps = min(float(speed_kmh if speed_kmh is not None else self.config.max_speed_kmh), 45.0) / 3.6
        braking_distance = speed_mps**2 / (2 * max(self.config.max_deceleration_mps2, 0.1))
        communication_margin = self._communication_latency() / 1000 * speed_mps
        sensing_margin = max(0.0, self.config.positioning_error_m * (3.0 + self._sensing_period_ms() / 50.0))
        contour_radius = self._vehicle_projection_radius_m()
        warning_ratio = self._iscc_warning_ratio()
        return round(max(self.config.min_follow_distance_m, (braking_distance + communication_margin + sensing_margin + contour_radius) / warning_ratio), 1)

    def _iscc_warning_ratio(self) -> float:
        return max(0.55, min(0.9, 1.0 - self.config.collision_risk_threshold_percent / 100.0))

    def _emergency_stop_distance_m(self) -> float:
        return float(self.config.min_follow_distance_m)

    def _overtake_hold_seconds(self) -> float:
        speed_mps = max(0.1, min(self.config.max_speed_kmh, 45.0) / 3.6)
        follow_window = max(self.config.min_time_headway_seconds * 5.0, self._safe_distance_m() / speed_mps)
        service_window = (
            self.config.loading_service_seconds + self.config.unloading_service_seconds
        ) / max(1, self.config.loading_station_capacity + self.config.unloading_station_capacity) * 0.35
        return round(max(follow_window, service_window), 1)

    def _collision_probability_percent(self, front_distance_m: float) -> float:
        radius = max(self._vehicle_projection_radius_m(), 0.1)
        if front_distance_m >= self._safe_distance_m():
            return 0.0
        if front_distance_m <= radius:
            return 100.0
        probability = math.exp(1 - front_distance_m / radius)
        return round(max(0.0, min(100.0, probability * 100)), 1)

    def _iscc_optimal_speed_kmh(self, front_distance_m: float, base_speed_kmh: float, safe_distance_m: float) -> float:
        if base_speed_kmh <= 0:
            return 0.0
        ratio = (front_distance_m - safe_distance_m) / max(safe_distance_m, 1.0)
        target = self.config.max_speed_kmh * (math.tanh(2.2 * ratio) + 1.0) / 2.0
        if front_distance_m >= safe_distance_m * 1.35:
            target = max(target, base_speed_kmh)
        return round(max(0.0, min(base_speed_kmh, target)), 1)

    def _follow_distance_strategy(self) -> str:
        return str(getattr(self.config, "follow_distance_strategy", "slow_down_then_stop"))

    def _current_follow_action(self, front_distance_m: float, safe_distance_m: float) -> str:
        if front_distance_m < self._emergency_stop_distance_m():
            return "stop"
        if front_distance_m < safe_distance_m:
            return "slow_down"
        return "keep_distance"

    def _control_mode_for_vehicle(self, phase: float, state: str, action: str, front_distance_m: float, safe_distance_m: float) -> str:
        station_phases = (0.44, 0.775, 0.97)
        near_station = any(min(abs((phase - station) % 1.0), abs((station - phase) % 1.0)) < 0.035 for station in station_phases)
        if state in {"risk", "stopped", "loading_queue", "unloading_queue", "rerouting"}:
            return "passive_plc"
        if action in {"stop", "requeue", "reroute", "overtake"}:
            return "passive_plc"
        if near_station or front_distance_m < safe_distance_m * self._iscc_warning_ratio():
            return "passive_plc"
        return "active_local"

    def _task_state_for_phase(self, phase: float) -> str:
        _, _, task_state = self._route_segment_for_phase(phase)
        return task_state

    def _is_phase_between(self, phase: float, start: float, end: float) -> bool:
        phase %= 1.0
        start %= 1.0
        end %= 1.0
        if start <= end:
            return start <= phase < end
        return phase >= start or phase < end

    def _route_segment_for_phase(self, phase: float) -> tuple[str, str, str]:
        start_phase = 0.44
        load_phase = 0.775
        unload_phase = 0.97
        if self._is_phase_between(phase, start_phase, load_phase):
            return "出发点", "装载点", "驶向装载点"
        if self._is_phase_between(phase, load_phase, unload_phase):
            return "装载点", "卸载点", "驶向卸载点"
        return "卸载点", "出发点", "返回出发点"

    def _distance_to_station_ahead_m(self, phase: float, station_phase: float, loop_length_m: float) -> float:
        return ((station_phase - phase) % 1.0) * loop_length_m

    def _apply_station_queue_control(self, records: list[dict[str, object]], loop_length_m: float) -> None:
        station_specs = [
            {
                "name": "装载点",
                "phase": 0.775,
                "capacity": max(1, int(self.config.loading_station_capacity)),
                "state": "loading_queue",
                "task_state": "装载点排队等待",
            },
            {
                "name": "卸载点",
                "phase": 0.97,
                "capacity": max(1, int(self.config.unloading_station_capacity)),
                "state": "unloading_queue",
                "task_state": "卸载点排队等待",
            },
        ]
        queue_entry_m = max(180.0, self.config.queue_release_headway_m * 3.2)
        for spec in station_specs:
            candidates: list[tuple[float, dict[str, object]]] = []
            for record in records:
                if str(record["to"]) != spec["name"]:
                    continue
                if str(record["state"]) in {"risk", "stopped", "rerouting"}:
                    continue
                distance_to_station = self._distance_to_station_ahead_m(float(record["phase"]), float(spec["phase"]), loop_length_m)
                if 0 < distance_to_station <= queue_entry_m:
                    candidates.append((distance_to_station, record))

            if len(candidates) <= int(spec["capacity"]):
                continue

            candidates.sort(key=lambda item: item[0])
            for _, record in candidates[int(spec["capacity"]):]:
                record["state"] = spec["state"]
                record["action"] = "requeue"
                record["speed"] = 0.0
                record["task_state"] = spec["task_state"]
                record["stop_reason"] = "station_queue"

    def _lane_for_vehicle(self, state: str, action: str, task_state: str) -> str:
        lane_text = f"{state}{action}{task_state}"
        if action == "overtake" or "超车" in task_state:
            return "outer"
        if state == "rerouting" or action == "reroute" or any(marker in lane_text for marker in ("绕行", "避让", "超车")):
            return "outer"
        if state == "risk" and action == "stop" and "故障" in task_state:
            return "outer"
        return "inner"

    def _lane_display_point(self, x: float, y: float, heading: float, lane: str) -> tuple[float, float]:
        radians = math.radians(heading)
        normal_x = -math.sin(radians)
        normal_y = math.cos(radians)
        to_center_x = 510 - x
        to_center_y = 300 - y
        if normal_x * to_center_x + normal_y * to_center_y < 0:
            normal_x = -normal_x
            normal_y = -normal_y
        offset = 12.0 if lane == "inner" else -12.0
        return round(x + normal_x * offset, 2), round(y + normal_y * offset, 2)

    def _legacy_task_state_for_phase(self, phase: float) -> str:
        if phase < 0.24:
            return "驶向装载点"
        if phase < 0.31:
            return "装载排队"
        if phase < 0.56:
            return "驶向卸载点"
        if phase < 0.64:
            return "卸载排队"
        return "返回停车区"

    def _phase_for_item(self, item: dict[str, object], elapsed: float | None = None, *, use_stopped_phase: bool = True) -> float:
        vehicle_id = str(item["id"])
        if use_stopped_phase and vehicle_id in self._stopped_phases:
            return self._stopped_phases[vehicle_id]

        phase = float(item["phase"])
        if str(item["state"]) != "stopped":
            sim_elapsed = self._elapsed() * self.config.acceleration_ratio if elapsed is None else elapsed
            speed = min(float(item["speed"]), self.config.max_speed_kmh)
            phase = (phase + (sim_elapsed * speed / 3600.0) / self.loop_length_km) % 1.0
        return phase

    def _freeze_current_phases(self, vehicle_ids: set[str] | None = None) -> None:
        elapsed = self._elapsed() * self.config.acceleration_ratio
        for item in self._configured_trucks():
            vehicle_id = str(item["id"])
            if vehicle_ids is not None and vehicle_id not in vehicle_ids:
                continue
            self._stopped_phases[vehicle_id] = self._phase_for_item(item, elapsed, use_stopped_phase=False)

    def _set_stopped_phase(self, vehicle_id: str, phase: float) -> None:
        self._stopped_phases[vehicle_id] = phase % 1.0

    def _control_elapsed(self) -> float:
        return self._elapsed() * self.config.acceleration_ratio

    def _sync_stopped_durations(self, records: list[dict[str, object]], elapsed: float) -> None:
        queue_states = {"loading_queue", "unloading_queue"}
        for record in records:
            vehicle_id = str(record["id"])
            is_stopped = str(record["action"]) == "stop" or str(record["state"]) in {"stopped", "risk", *queue_states}
            if is_stopped:
                self._stopped_since.setdefault(vehicle_id, elapsed)
                record["stopped_duration"] = max(0.0, elapsed - self._stopped_since[vehicle_id])
            else:
                if vehicle_id not in self._forced_stop:
                    self._stopped_since.pop(vehicle_id, None)
                record["stopped_duration"] = 0.0

    def _seed_static_stop_phases(self, vehicle_ids: set[str] | None = None) -> None:
        elapsed = self._control_elapsed()
        for item in self._configured_trucks():
            vehicle_id = str(item["id"])
            if vehicle_ids is not None and vehicle_id not in vehicle_ids:
                continue
            if vehicle_id in self._forced_stop or str(item["action"]) == "stop" or str(item["state"]) == "stopped":
                self._set_stopped_phase(vehicle_id, float(item["phase"]))
                self._stopped_since.setdefault(vehicle_id, elapsed)

    def _apply_iscc_following_control(self, records: list[dict[str, object]], loop_length_m: float, safe_distance_m: float) -> None:
        if len(records) < 2:
            for record in records:
                record["front_distance"] = loop_length_m
                record["collision_probability"] = 0.0
                record["control_mode"] = self._control_mode_for_vehicle(float(record["phase"]), str(record["state"]), str(record["action"]), loop_length_m, safe_distance_m)
                record["lane"] = self._lane_for_vehicle(str(record["state"]), str(record["action"]), str(record["task_state"]))
            return

        self._apply_station_queue_control(records, loop_length_m)
        control_elapsed = self._control_elapsed()
        self._sync_stopped_durations(records, control_elapsed)
        ordered = sorted(records, key=lambda record: float(record["phase"]))
        queue_states = {"loading_queue", "unloading_queue"}

        for position, record in enumerate(ordered):
            front = ordered[(position + 1) % len(ordered)]
            raw_gap = (float(front["phase"]) - float(record["phase"])) % 1.0
            raw_front_distance = raw_gap * loop_length_m
            record["raw_front_distance"] = raw_front_distance
            if str(record["state"]) in queue_states:
                continue
            front_long_stopped = (
                str(front["action"]) == "stop"
                and float(front.get("stopped_duration", 0.0)) >= self.long_stop_overtake_seconds
            )

            if raw_front_distance < self._emergency_stop_distance_m() and record["state"] not in {"stopped", "risk"}:
                record["state"] = "risk"
                record["action"] = "stop"
                record["speed"] = 0.0
                record["task_state"] = f"{self._emergency_stop_distance_m():.0f}m紧急停车"
            elif (
                front_long_stopped
                and raw_front_distance < safe_distance_m * 1.8
                and record["state"] in {"running", "warning"}
                and str(record["action"]) != "stop"
            ):
                record["state"] = "running"
                record["action"] = "overtake"
                record["speed"] = round(max(8.0, min(float(record["speed"]), 16.0)), 1)
                record["task_state"] = "外侧车道超车"
                record["lane"] = "outer"
            elif raw_front_distance < safe_distance_m and record["state"] not in {"stopped", "risk"}:
                record["state"] = "warning"
                record["action"] = "slow_down"
                record["speed"] = self._iscc_optimal_speed_kmh(raw_front_distance, float(record["speed"]), safe_distance_m)
                record["task_state"] = "近距降速跟驰"
            elif record["state"] == "running" and str(record["action"]) in {"slow_down", "overtake"}:
                record["action"] = "keep_distance"

        self._sync_stopped_durations(records, control_elapsed)
        ordered = sorted(records, key=lambda record: float(record["phase"]))
        for position, record in enumerate(ordered):
            front = ordered[(position + 1) % len(ordered)]
            gap = (float(front["phase"]) - float(record["phase"])) % 1.0
            front_distance = round(float(record.get("raw_front_distance", gap * loop_length_m)), 1)
            record["front_distance"] = front_distance
            record["collision_probability"] = self._collision_probability_percent(min(float(record.get("raw_front_distance", front_distance)), front_distance))
            record["control_mode"] = self._control_mode_for_vehicle(float(record["phase"]), str(record["state"]), str(record["action"]), front_distance, safe_distance_m)
            record["lane"] = self._lane_for_vehicle(str(record["state"]), str(record["action"]), str(record["task_state"]))
            if str(record["action"]) == "stop":
                record["speed"] = 0.0

            x, y, heading = self._route_point(float(record["phase"]))
            from_node, to_node, segment_task = self._route_segment_for_phase(float(record["phase"]))
            record["x"] = x
            record["y"] = y
            record["heading"] = heading
            record["from"] = from_node
            record["to"] = to_node
            if str(record["task_state"]) in {"驶向装载点", "驶向卸载点", "返回出发点"}:
                record["task_state"] = segment_task

            vehicle_id = str(record["id"])
            should_hold_phase = str(record["action"]) == "stop" or str(record["state"]) in {"stopped", *queue_states}
            if should_hold_phase:
                self._set_stopped_phase(vehicle_id, float(record["phase"]))
                self._stopped_since.setdefault(vehicle_id, control_elapsed)
            elif self.running and vehicle_id not in self._forced_stop:
                self._stopped_phases.pop(vehicle_id, None)
                self._stopped_since.pop(vehicle_id, None)

    def _vehicle_snapshots(self) -> list[Vehicle]:
        elapsed = self._elapsed() * self.config.acceleration_ratio
        safe_distance = self._safe_distance_m()
        configured_trucks = self._configured_trucks()
        loop_length_km = self.config.route_length_km
        loop_length_m = loop_length_km * 1000
        fault_targets = self._front_fault_targets()
        records: list[dict[str, object]] = []

        for index, item in enumerate(configured_trucks):
            base_state = str(item["state"])
            vehicle_id = str(item["id"])
            is_fault_stop = self.running and vehicle_id in fault_targets
            state = "risk" if is_fault_stop else ("stopped" if vehicle_id in self._forced_stop or not self.running else base_state)
            action = "stop" if state == "stopped" else str(item["action"])
            speed = 0.0 if state == "stopped" else min(float(item["speed"]), self.config.max_speed_kmh)
            phase = self._phase_for_item(item, elapsed)

            x, y, heading = self._route_point(phase)
            from_node, to_node, task_state = self._route_segment_for_phase(phase)
            communication_quality = min(
                100.0,
                max(
                    0.0,
                    self._network_health_percent()
                    - min(8.0, self.config.positioning_error_m * 8)
                    + min(3.0, self.config.base_station_count * 0.35),
                ),
            )

            if state != "stopped" and self._has_active_zone("road_closed") and vehicle_id == "MT-05":
                state = "rerouting"
                action = "reroute"
                speed = min(speed, 16.0)
                task_state = "异常路段绕行"

            if state != "stopped" and self._has_active_zone("loading_congestion") and vehicle_id in {"MT-02", "MT-08"}:
                state = "loading_queue" if vehicle_id == "MT-08" else "unloading_queue"
                action = "requeue"
                speed = 0.0
                task_state = "装卸点排队"

            if state != "stopped" and (self._is_near_zone(x, y, "weak_coverage") or (self._has_active_zone("weak_coverage") and vehicle_id == "MT-03")):
                communication_quality = min(communication_quality, 68.0)
                if state == "running":
                    state = "warning"
                if action == "keep_distance":
                    action = "slow_down"
                speed = min(speed, 18.0)

            if is_fault_stop or (state != "stopped" and self._has_active_zone("front_fault") and vehicle_id == "MT-04"):
                state = "risk"
                action = "stop"
                speed = 0.0
                task_state = "前车故障停车"

            records.append(
                {
                    "index": index,
                    "id": vehicle_id,
                    "phase": phase,
                    "state": state,
                    "action": action,
                    "speed": speed,
                    "battery": int(item["battery"]),
                    "from": from_node,
                    "to": to_node,
                    "task_state": task_state,
                    "communication_quality": communication_quality,
                    "x": x,
                    "y": y,
                    "heading": heading,
                    "stop_reason": "station_queue" if state in {"loading_queue", "unloading_queue"} else "",
                }
            )

        self._apply_iscc_following_control(records, loop_length_m, safe_distance)

        vehicles: list[Vehicle] = []
        for record in sorted(records, key=lambda item: int(item["index"])):
            state = str(record["state"])
            speed = round(float(record["speed"]), 1)
            station_penalty = (self.config.loading_service_seconds + self.config.unloading_service_seconds) / max(1, self.config.loading_station_capacity + self.config.unloading_station_capacity)
            eta = 999 if speed <= 0 else max(45, int(210 - int(record["index"]) * 4 + station_penalty))
            vehicles.append(
                Vehicle(
                    id=str(record["id"]),
                    state=state,
                    status_label=self._state_label(state),
                    speed_kmh=speed,
                    battery_percent=int(record["battery"]),
                    eta_seconds=eta,
                    from_node=str(record["from"]),
                    to_node=str(record["to"]),
                    distance_to_next_m=round(28 + int(record["index"]) * 7.4, 1),
                    front_distance_m=float(record["front_distance"]),
                    raw_front_distance_m=round(float(record.get("raw_front_distance", record["front_distance"])), 1),
                    action=str(record["action"]),
                    task_state=str(record["task_state"]),
                    lane=str(record["lane"]),
                    control_mode=str(record["control_mode"]),
                    collision_probability_percent=float(record["collision_probability"]),
                    current_task_id=self.task_assignments.get(str(record["id"])),
                    communication_quality_percent=round(float(record["communication_quality"]), 1),
                    x=float(record["x"]),
                    y=float(record["y"]),
                    heading_deg=float(record["heading"]),
                )
            )
        return vehicles

    def _state_label(self, state: str) -> str:
        labels = {
            "running": "运行中",
            "warning": "预警",
            "risk": "风险",
            "stopped": "停车",
            "rerouting": "绕行",
            "loading_queue": "装载排队",
            "unloading_queue": "卸载排队",
        }
        return labels.get(state, state)

    def _dynamic_alerts(self, vehicles: list[Vehicle]) -> list[Alert]:
        alerts: list[Alert] = []
        safe_distance = self._safe_distance_m()
        now = self._time_text()
        for vehicle in vehicles:
            if vehicle.state == "risk":
                alerts.append(
                    Alert(
                        id=f"DYN-{vehicle.id}-STOP",
                        level="risk",
                        object_id=vehicle.id,
                        message=f"{vehicle.id} 触发停车/风险管控，当前任务：{vehicle.task_state}",
                        time=now,
                    )
                )
            elif vehicle.action == "overtake":
                alerts.append(
                    Alert(
                        id=f"DYN-{vehicle.id}-OVERTAKE",
                        level="warning",
                        object_id=vehicle.id,
                        message=f"{vehicle.id} 前车长时间停止，切换外侧车道超车",
                        time=now,
                    )
                )
            elif vehicle.front_distance_m < safe_distance:
                alerts.append(
                    Alert(
                        id=f"DYN-{vehicle.id}-DIST",
                        level="warning",
                        object_id=vehicle.id,
                        message=f"与前车距离 {vehicle.front_distance_m:.1f} m，低于安全阈值 {safe_distance:.1f} m",
                        time=now,
                    )
                )
            elif vehicle.communication_quality_percent < 75:
                alerts.append(
                    Alert(
                        id=f"DYN-{vehicle.id}-COMM",
                        level="warning",
                        object_id=vehicle.id,
                        message=f"通信质量 {vehicle.communication_quality_percent:.1f}%，闭环控制周期进入应急档",
                        time=now,
                    )
                )
        return alerts[:4]

    def _record_history(self, vehicles: list[Vehicle], alerts: list[Alert]) -> None:
        now = monotonic()
        if now - self._last_history_at < 1.0:
            return
        moving = [vehicle for vehicle in vehicles if vehicle.speed_kmh > 0]
        avg_speed = sum(vehicle.speed_kmh for vehicle in moving) / max(1, len(moving))
        min_gap = min((vehicle.front_distance_m for vehicle in vehicles), default=self._safe_distance_m())
        active_alerts = len([alert for alert in alerts if not alert.recovered])
        latency = self._communication_latency()
        self._history.append(
            {
                "avg_speed": avg_speed,
                "min_gap": min_gap,
                "active_alerts": float(active_alerts),
                "latency": float(latency),
                "online": float(len([vehicle for vehicle in vehicles if vehicle.communication_quality_percent >= 70])),
            }
        )
        self._history = self._history[-300:]
        self._last_history_at = now

    def loop_snapshot(self, loop_id: str = "LOOP-01", vehicles: list[Vehicle] | None = None) -> LoopSnapshot:
        if vehicles is None:
            vehicles = self._vehicle_snapshots()
        label_offsets = {
            "MT-01": (-58, -96),
            "MT-02": (38, -96),
            "MT-03": (-124, -34),
            "MT-04": (-104, -92),
            "MT-05": (48, -50),
            "MT-06": (48, -54),
            "MT-07": (-54, 30),
            "MT-08": (-132, -48),
        }
        trucks = []
        for vehicle in vehicles:
            display_x, display_y = self._lane_display_point(vehicle.x, vehicle.y, vehicle.heading_deg, vehicle.lane)
            offset_x, offset_y = label_offsets.get(vehicle.id, (-72, -70))
            trucks.append(LoopTruck(
                id=vehicle.id,
                state=vehicle.state,
                x=vehicle.x,
                y=vehicle.y,
                heading_deg=vehicle.heading_deg,
                speed_kmh=vehicle.speed_kmh,
                action=vehicle.action,
                next_step=f"{vehicle.from_node} -> {vehicle.to_node}",
                lane=vehicle.lane,
                control_mode=vehicle.control_mode,
                front_distance_m=vehicle.front_distance_m,
                collision_probability_percent=vehicle.collision_probability_percent,
                display_x=display_x,
                display_y=display_y,
                label_x=max(20, min(844, display_x + offset_x)),
                label_y=max(24, min(490, display_y + offset_y)),
            ))
        active_events = self._active_events()
        active_local_count = len([vehicle for vehicle in vehicles if vehicle.control_mode == "active_local"])
        passive_plc_count = len(vehicles) - active_local_count
        min_front_distance = min((vehicle.front_distance_m for vehicle in vehicles), default=self._safe_distance_m())
        min_raw_front_distance = min((vehicle.raw_front_distance_m for vehicle in vehicles), default=min_front_distance)
        max_collision_probability = max((vehicle.collision_probability_percent for vehicle in vehicles), default=0.0)
        safe_distance = self._safe_distance_m()
        stability_margin = max(-100.0, min(100.0, (min_front_distance - safe_distance) / max(safe_distance, 1.0) * 100))
        cycle_ms = self._current_cycle_ms(stability_margin)
        traditional_cycle_ms = self.traditional_cycle_ms
        interaction_frequency_hz = round(1000 / max(cycle_ms, 1), 1)
        bs_access_reduction = max(0.0, 1 - traditional_cycle_ms / max(cycle_ms, traditional_cycle_ms)) * 100
        queue_scale = 1 if self._has_active_zone("loading_congestion") else 0
        density_queue = max(0, int(self.config.truck_count / max(1, self.config.loading_station_capacity + self.config.unloading_station_capacity) / 4))
        station_wait = (
            self.config.loading_service_seconds + self.config.unloading_service_seconds
        ) / max(1, self.config.loading_station_capacity + self.config.unloading_station_capacity)
        return LoopSnapshot(
            loop_id=loop_id,
            running=self.running,
            route_path=self.loop_path,
            reroute_path=self.reroute_path,
            nodes=deepcopy(self.nodes),
            trucks=trucks,
            event_zones=deepcopy(self.event_zones),
            control=LoopControlSummary(
                cycle_ms=cycle_ms,
                normal_cycle_ms=self.config.loop_cycle_ms,
                emergency_cycle_ms=self.config.emergency_cycle_ms,
                safe_distance_m=safe_distance,
                emergency_stop_distance_m=round(self._emergency_stop_distance_m(), 1),
                station_release_headway_m=round(self.config.queue_release_headway_m, 1),
                communication_latency_ms=round(self._communication_latency(), 1),
                sensing_period_ms=round(self._sensing_period_ms(), 1),
                cycle_upper_bound_ms=self._cycle_upper_bound_ms(),
                network_load_percent=self._network_load_percent(),
                network_health_percent=self._network_health_percent(),
                overtake_hold_seconds=self.long_stop_overtake_seconds,
                active_local_count=active_local_count,
                passive_plc_count=passive_plc_count,
                min_front_distance_m=round(min_front_distance, 1),
                min_raw_front_distance_m=round(min_raw_front_distance, 1),
                max_collision_probability_percent=round(max_collision_probability, 1),
                stability_margin_percent=round(stability_margin, 1),
                traditional_cycle_ms=traditional_cycle_ms,
                interaction_frequency_hz=interaction_frequency_hz,
                bs_access_reduction_percent=round(bs_access_reduction, 1),
                follow_distance_strategy=self._follow_distance_strategy(),
                current_follow_action=self._current_follow_action(min_raw_front_distance, safe_distance),
                queue_control=[
                    QueueStatus(node="装载点", queue_length=max(0, density_queue + queue_scale + 1 - self.config.loading_station_capacity), average_wait_seconds=int(self.config.loading_service_seconds + station_wait * queue_scale * 0.4), release_policy="按站点容量和放行间距放行"),
                    QueueStatus(node="卸载点", queue_length=max(0, density_queue + queue_scale - self.config.unloading_station_capacity), average_wait_seconds=int(self.config.unloading_service_seconds + station_wait * queue_scale * 0.9), release_policy="站点完成后按序放行"),
                ],
                active_policies=sorted({policy for zone in active_events for policy in zone.policy}) or ["keep_distance"],
            ),
            updated_at=datetime.now(UTC),
        )

    def dashboard_snapshot(self) -> DashboardSnapshot:
        vehicles = self._vehicle_snapshots()
        stopped = len([vehicle for vehicle in vehicles if vehicle.state == "stopped"])
        warning = len([vehicle for vehicle in vehicles if vehicle.state in {"warning", "loading_queue", "unloading_queue"}])
        running = len([vehicle for vehicle in vehicles if vehicle.state in {"running", "rerouting"}])
        alerts = self.alerts(vehicles)
        self._record_history(vehicles, alerts)
        online = len([vehicle for vehicle in vehicles if vehicle.communication_quality_percent >= 70])
        avg_speed = round(sum(vehicle.speed_kmh for vehicle in vehicles) / max(1, len(vehicles)), 1)
        network_health = self._network_health_percent()
        loop = self.loop_snapshot(vehicles=vehicles)
        return DashboardSnapshot(
            running=self.running,
            capacity=CapacityStat(total=self.config.truck_count, running=running, warning=warning, stopped=stopped),
            vehicles=vehicles,
            alerts=alerts,
            key_metrics=[
                KeyMetric(label="平均速度", value=avg_speed, unit="km/h"),
                KeyMetric(label="当前安全车距", value=loop.control.safe_distance_m, unit="m"),
                KeyMetric(label="当前闭环周期", value=loop.control.cycle_ms, unit="ms"),
                KeyMetric(label="在线车辆", value=f"{online} / {self.config.truck_count}"),
                KeyMetric(label="运行里程", value=round(558.4 + self._elapsed() * avg_speed / 3600.0, 1), unit="km"),
                KeyMetric(label="网络健康度", value=round(network_health, 1), unit="%"),
            ],
            events=self.events(),
            loop=loop,
        )

    def alerts(self, vehicles: list[Vehicle] | None = None) -> list[Alert]:
        current_vehicles = vehicles or self._vehicle_snapshots()
        dynamic = self._dynamic_alerts(current_vehicles)
        merged = dynamic + self.alert_log
        deduped: list[Alert] = []
        seen: set[str] = set()
        for alert in merged:
            key = f"{alert.object_id}-{alert.message}"
            if key in seen:
                continue
            deduped.append(alert)
            seen.add(key)
        return deduped[:6]

    def events(self) -> list[EventLog]:
        return self.event_log[:8]

    def active_events(self) -> list[EventZone]:
        return self._active_events()

    def vehicles(self) -> list[Vehicle]:
        return self._vehicle_snapshots()

    def vehicle(self, vehicle_id: str) -> Vehicle | None:
        return next((vehicle for vehicle in self._vehicle_snapshots() if vehicle.id == vehicle_id), None)

    def monitor_snapshot(
        self,
        websocket_connections: int = 0,
        websocket_peak_connections: int | None = None,
    ) -> MonitorSnapshot:
        vehicles = self._vehicle_snapshots()
        online = len([vehicle for vehicle in vehicles if vehicle.communication_quality_percent >= 70])
        active_alerts = len([alert for alert in self.alerts(vehicles) if not alert.recovered])
        latency = round(self._communication_latency(), 1)
        network_health = self._network_health_percent()
        network_ok = network_health >= 85.0 and self.config.packet_loss_percent < 5
        safe_distance = self._safe_distance_m()
        history = self._history[-7:] or [
            {
                "avg_speed": max(0.0, 12 + index * 1.7),
                "min_gap": max(safe_distance, safe_distance + (3 - index) * 1.2),
                "active_alerts": float(active_alerts),
                "latency": max(1.0, latency + (3 - index) * 1.8),
                "online": float(online),
            }
            for index in range(7)
        ]
        latency_trend = [round(item["latency"], 1) for item in history]
        p95_latency_trend = [round(item["latency"] * (1.25 + min(0.18, self.config.packet_loss_percent / 100)), 1) for item in history]
        packet_loss_trend = [
            round(min(15.0, self.config.packet_loss_percent + item["active_alerts"] * 0.05 + index * 0.02), 2)
            for index, item in enumerate(history)
        ]
        throughput_trend = [
            self._effective_throughput_mbps(item["online"])
            for item in history
        ]
        active_local_count = len([vehicle for vehicle in vehicles if vehicle.control_mode == "active_local"])
        passive_plc_count = len(vehicles) - active_local_count
        active_control_percent = active_local_count / max(1, len(vehicles)) * 100
        min_front_distance = min((vehicle.front_distance_m for vehicle in vehicles), default=safe_distance)
        stability_margin = max(-100.0, min(100.0, (min_front_distance - safe_distance) / max(safe_distance, 1.0) * 100))
        cycle_ms = self._current_cycle_ms(stability_margin)
        traditional_cycle_ms = self.traditional_cycle_ms
        bs_access_reduction = max(0.0, 1 - traditional_cycle_ms / max(cycle_ms, traditional_cycle_ms)) * 100
        edge_compute_usage = min(
            96.0,
            24.0
            + passive_plc_count * 5.5
            + len(self._active_events()) * 8.0
            + self.config.edge_compute_latency_ms * 1.2,
        )
        api_success_rate = min(99.95, max(92.0, network_health + (2.0 if self.running else -1.5)))
        api_services = [
            ApiServiceStatus(path="/api/dashboard", status_code=200, latency_ms=round(latency + 2.0, 1)),
            ApiServiceStatus(path="/api/loop/LOOP-01", status_code=200, latency_ms=round(latency * 0.8 + 1.0, 1)),
            ApiServiceStatus(path="/api/monitor", status_code=200, latency_ms=round(latency * 0.6 + 2.0, 1)),
            ApiServiceStatus(path="/api/control", status_code=200 if self.running else 202, latency_ms=round(latency * 0.7 + 3.0, 1), health="ok" if self.running else "degraded"),
            ApiServiceStatus(path="/api/results", status_code=200, latency_ms=round(latency * 0.9 + 4.0, 1)),
        ]
        uptime_seconds = int((datetime.now(UTC) - self.started_at).total_seconds())
        system_ok = self.running and network_ok and active_alerts == 0
        return MonitorSnapshot(
            system_status="ok" if system_ok else "degraded",
            communication_status="ok" if network_ok else "degraded",
            uptime_seconds=uptime_seconds,
            service_availability_percent=min(99.95, max(90.0, network_health + (1.2 if self.running else -2.0))),
            average_latency_ms=latency,
            packet_loss_percent=self.config.packet_loss_percent,
            bandwidth_usage_percent=self._network_load_percent(online),
            online_vehicles=online,
            total_vehicles=len(vehicles),
            alarm_count=active_alerts,
            api_success_rate_percent=api_success_rate,
            websocket_connections=websocket_connections,
            websocket_peak_connections=websocket_peak_connections
            if websocket_peak_connections is not None
            else websocket_connections,
            websocket_heartbeat_success_percent=99.9 if websocket_connections else 100.0,
            websocket_push_interval_ms=150,
            api_services=api_services,
            latency_trend_ms=latency_trend,
            p95_latency_trend_ms=p95_latency_trend,
            packet_loss_trend_percent=packet_loss_trend,
            throughput_trend_mbps=throughput_trend,
            active_control_percent=round(active_control_percent, 1),
            bs_access_reduction_percent=round(bs_access_reduction, 1),
            edge_compute_usage_percent=round(edge_compute_usage, 1),
            stability_margin_percent=round(stability_margin, 1),
        )

    def results_snapshot(self) -> ResultsSnapshot:
        history = self._history or [
            {"avg_speed": 23.7, "min_gap": 18.6, "active_alerts": 3.0, "latency": 82.0, "online": 7.0}
        ]
        avg_speed = sum(item["avg_speed"] for item in history) / len(history)
        avg_latency = sum(item["latency"] for item in history) / len(history)
        min_gap = min(item["min_gap"] for item in history)
        safe_distance = self._safe_distance_m()
        risk_rate = max(0.01, (safe_distance - min_gap) / max(safe_distance, 1.0))
        communication_success = max(80.0, min(99.9, self._network_health_percent() - len(self._active_events()) * 0.4))
        station_service = (
            self.config.loading_service_seconds + self.config.unloading_service_seconds
        ) / max(1, self.config.loading_station_capacity + self.config.unloading_station_capacity)
        completion_rate = max(
            70.0,
            min(
                99.0,
                88.0
                + avg_speed / 8
                + min(4, self.config.task_count / 12)
                - station_service / 120
                - len(self._forced_stop) * 3,
            ),
        )
        throughput = self._effective_throughput_mbps(online_average(history))
        trend_history = history[-7:]
        if len(trend_history) < 7:
            latest_alerts = float(history[-1].get("active_alerts", 1.0))
            trend_history = [
                {
                    "avg_speed": max(0.0, avg_speed * (0.82 + index * 0.035)),
                    "min_gap": max(0.0, min_gap + (3 - index) * 1.2),
                    "active_alerts": latest_alerts,
                    "latency": max(1.0, avg_latency * (1.18 - index * 0.035)),
                    "online": float(online_average(history)),
                }
                for index in range(7)
            ]
        trend_labels = ["T-6", "T-5", "T-4", "T-3", "T-2", "T-1", "当前"]

        def throughput_for(item: dict[str, float]) -> float:
            return self._effective_throughput_mbps(item["online"])

        def collision_for(item: dict[str, float]) -> float:
            return max(0.01, (safe_distance - item["min_gap"]) / max(safe_distance, 1.0))

        adaptive_trends = {
            "闭环时延": [round(item["latency"], 1) for item in trend_history],
            "吞吐量": [round(throughput_for(item), 1) for item in trend_history],
            "碰撞风险": [round(collision_for(item), 2) for item in trend_history],
            "平均速度": [round(item["avg_speed"], 1) for item in trend_history],
            "任务完成率": [
                round(max(70.0, min(99.0, 88.0 + item["avg_speed"] / 8 + min(4, self.config.task_count / 12) - len(self._forced_stop) * 3)), 1)
                for item in trend_history
            ],
            "通信成功率": [
                round(max(80.0, min(99.9, self._network_health_percent() - item["active_alerts"] * 0.5)), 1)
                for item in trend_history
            ],
        }
        baseline_trends = {
            "闭环时延": [round(max(55.8, value * 1.28 + len(self._active_events()) * 4.5), 1) for value in adaptive_trends["闭环时延"]],
            "吞吐量": [round(max(40.0, value / 1.28), 1) for value in adaptive_trends["吞吐量"]],
            "碰撞风险": [round(max(0.42, value * 2.8), 2) for value in adaptive_trends["碰撞风险"]],
            "平均速度": [round(max(12.0, value * 0.88), 1) for value in adaptive_trends["平均速度"]],
            "任务完成率": [round(max(70.0, value - 7.5), 1) for value in adaptive_trends["任务完成率"]],
            "通信成功率": [round(max(80.0, value - 3.1), 1) for value in adaptive_trends["通信成功率"]],
        }
        active_event_count = len(self._active_events())
        baseline_latency = round(max(55.8, avg_latency * 1.28 + active_event_count * 4.5), 1)
        baseline_throughput = round(max(40.0, throughput / 1.28), 1)
        baseline_risk = round(max(0.42, risk_rate * 2.8), 2)
        baseline_speed = round(max(12.0, avg_speed * 0.88), 1)
        baseline_completion = round(max(70.0, completion_rate - 7.5), 1)
        baseline_communication = round(max(80.0, communication_success - 3.1), 1)
        latency_change = round((baseline_latency - avg_latency) / max(baseline_latency, 1.0) * 100, 1)
        throughput_change = round((throughput - baseline_throughput) / max(baseline_throughput, 1.0) * 100, 1)
        collision_change = round((baseline_risk - risk_rate) / max(baseline_risk, 0.01) * 100, 1)
        speed_change = round((avg_speed - baseline_speed) / max(baseline_speed, 1.0) * 100, 1)
        completion_change = round((completion_rate - baseline_completion) / max(baseline_completion, 1.0) * 100, 1)
        communication_change = round((communication_success - baseline_communication) / max(baseline_communication, 1.0) * 100, 1)
        return ResultsSnapshot(
            time_range="当前运行窗口（最近5分钟滚动统计）",
            scenario="无人矿卡闭环运输 LOOP-01",
            summaries=[
                ResultSummary(label="闭环时延", value=round(avg_latency, 1), unit="ms", change_percent=latency_change, better_when="down"),
                ResultSummary(label="吞吐量", value=round(throughput, 1), unit="Mbps", change_percent=throughput_change, better_when="up"),
                ResultSummary(label="碰撞风险", value=round(risk_rate, 2), unit="次/公里", change_percent=collision_change, better_when="down"),
                ResultSummary(label="平均速度", value=round(avg_speed, 1), unit="km/h", change_percent=speed_change, better_when="up"),
                ResultSummary(label="任务完成率", value=round(completion_rate, 1), unit="%", change_percent=completion_change, better_when="up"),
                ResultSummary(label="通信成功率", value=round(communication_success, 1), unit="%", change_percent=communication_change, better_when="up"),
            ],
            comparison=[
                {"方案": "基线方案", "闭环时延": baseline_latency, "吞吐量": baseline_throughput, "碰撞风险": baseline_risk, "平均速度": baseline_speed, "任务完成率": baseline_completion, "通信成功率": baseline_communication},
                {"方案": "通感算控智一体化方案", "闭环时延": round(avg_latency, 1), "吞吐量": round(throughput, 1), "碰撞风险": round(risk_rate, 2), "平均速度": round(avg_speed, 1), "任务完成率": round(completion_rate, 1), "通信成功率": round(communication_success, 1)},
            ],
            conclusions=[
                f"闭环调度周期根据事件和通信质量动态切换，当前周期为 {self._current_cycle_ms()} ms，安全距离阈值为 {self._safe_distance_m():.1f} m。",
                "弱覆盖、前车故障和装卸点拥堵会触发减速、停车、绕行或重新编队。",
                f"主动/被动协同控制比例为 {self.config.active_control_ratio_percent:.0f}% / {self.config.passive_control_ratio_percent:.0f}%，稳定路段减少不必要基站交互。",
                "结果对比使用同一工况下的传统固定周期基线估计，避免正常工况和异常工况混比。",
                "当前版本已形成前端展示、控制命令、事件日志和指标分析的闭环链路。",
            ],
            trend_labels=trend_labels,
            trends=adaptive_trends,
            baseline_trends=baseline_trends,
            task_distribution=[
                {"name": "装载运输", "value": round(completion_rate, 1)},
                {"name": "卸载运输", "value": round(max(70.0, completion_rate - active_event_count * 1.2), 1)},
                {"name": "通信避障", "value": round(communication_success, 1)},
                {"name": "队列调度", "value": round(max(70.0, completion_rate - max(0, self.config.truck_count - 8) * 0.4), 1)},
            ],
        )

    def update_config(self, config: SimulationConfig) -> SimulationConfig:
        self.config = config
        self.loop_length_km = config.route_length_km
        self.loop_length_m = config.route_length_km * 1000
        configured_ids = {str(item["id"]) for item in self._configured_trucks()}
        self._stopped_phases = {
            vehicle_id: phase
            for vehicle_id, phase in self._stopped_phases.items()
            if vehicle_id in configured_ids and vehicle_id in self._forced_stop
        }
        self._stopped_since = {
            vehicle_id: since
            for vehicle_id, since in self._stopped_since.items()
            if vehicle_id in configured_ids and vehicle_id in self._forced_stop
        }
        self._seed_static_stop_phases()
        self._append_event(
            "info",
            "参数配置",
            f"矿卡 {config.truck_count} 辆，闭环周期 {config.loop_cycle_ms}/{config.emergency_cycle_ms} ms，最大车速 {config.max_speed_kmh} km/h",
            "系统配置",
            "已生效",
        )
        return self.config

    def emergency_stop(self, vehicle_id: str | None, reason: str | None = None) -> CommandResponse:
        if vehicle_id:
            self._freeze_current_phases({vehicle_id})
            self._forced_stop.add(vehicle_id)
            message = f"{vehicle_id} 已进入紧急停车状态"
            object_id = vehicle_id
        else:
            self._freeze_sim_clock()
            self._freeze_current_phases()
            self.running = False
            self._forced_stop.update(str(item["id"]) for item in self._configured_trucks())
            message = "全部车辆已进入紧急停车状态"
            object_id = "全部车辆"
        if reason:
            message = f"{message}，原因：{reason}"
        self._append_alert("risk", object_id, message)
        self._append_event("risk", "紧急停车", message, object_id, "未恢复")
        return CommandResponse(accepted=True, command="emergency_stop", message=message, updated_at=datetime.now(UTC))

    def pause(self, reason: str | None = None) -> CommandResponse:
        self._freeze_sim_clock()
        self.running = False
        message = "仿真时钟已暂停，车辆保持当前闭环状态"
        if reason:
            message = f"{message}，原因：{reason}"
        self._append_event("info", "暂停仿真", message, "全部车辆", "已生效")
        return CommandResponse(accepted=True, command="pause", message=message, updated_at=datetime.now(UTC))

    def resume(self, vehicle_id: str | None) -> CommandResponse:
        if vehicle_id:
            self._forced_stop.discard(vehicle_id)
            self._stopped_phases.pop(vehicle_id, None)
            self._stopped_since.pop(vehicle_id, None)
            self._seed_static_stop_phases({vehicle_id})
            message = f"{vehicle_id} 已恢复闭环调度"
            object_id = vehicle_id
        else:
            self._resume_sim_clock()
            self.running = True
            self._forced_stop.clear()
            self._stopped_phases.clear()
            self._stopped_since.clear()
            self._seed_static_stop_phases()
            message = "全部车辆已恢复闭环调度"
            object_id = "全部车辆"
        self._append_event("info", "恢复运行", message, object_id, "已恢复")
        return CommandResponse(accepted=True, command="resume", message=message, updated_at=datetime.now(UTC))

    def replan(self, vehicle_id: str | None) -> CommandResponse:
        targets = [vehicle_id] if vehicle_id else ["MT-05", "MT-08"]
        for item in self.base_trucks:
            if item["id"] in targets:
                item["state"] = "rerouting"
                item["action"] = "reroute"
                item["from"] = "异常路段"
                item["to"] = "停车区"
        object_id = vehicle_id or "多车队列"
        message = f"{object_id} 已触发路径优化与重新编队"
        self._append_alert("warning", object_id, message)
        self._append_event("warning", "路径优化", message, object_id, "执行中")
        return CommandResponse(accepted=True, command="replan", message=message, updated_at=datetime.now(UTC))

    def create_task(self, request: TaskRequest) -> TaskResponse:
        vehicle_id = request.target_vehicle_id.upper()
        task_id = f"TASK-{int(monotonic() * 1000) % 100000}"
        self.task_assignments[vehicle_id] = task_id
        for item in self.base_trucks:
            if item["id"] == vehicle_id:
                item["from"] = request.from_node
                item["to"] = request.to_node
                if vehicle_id not in self._forced_stop:
                    item["state"] = "running"
                    item["action"] = "keep_distance"
        message = f"{vehicle_id} 任务已下发：{request.from_node} -> {request.to_node}"
        self._append_event("info", "任务下发", message, vehicle_id, "已下发")
        return TaskResponse(accepted=True, task_id=task_id, message=message, created_at=datetime.now(UTC))

    def create_event(self, request: EventCreateRequest) -> EventZone:
        event_id = f"{request.zone_type}-{uuid4().hex[:8]}"
        zone = EventZone(
            id=event_id,
            zone_type=request.zone_type,
            label=request.label,
            x=request.x,
            y=request.y,
            radius_m=request.radius_m,
            object_id=request.object_id,
            policy=request.policy,
            created_at=datetime.now(UTC),
        )
        self.event_zones.insert(0, zone)
        object_id = request.object_id or request.label
        if request.zone_type == "front_fault" and request.object_id:
            target_id = request.object_id.upper()
            self._freeze_current_phases({target_id})
            self._forced_stop.add(target_id)
        self._append_alert("warning", object_id, f"{request.label} 已触发闭环管控策略")
        self._append_event("warning", "异常事件", f"{request.label} 触发策略：{'、'.join(request.policy)}", object_id, "执行中")
        return zone

    def recover_event(self, event_id: str) -> EventZone | None:
        recovered: EventZone | None = None
        for zone in self.event_zones:
            if zone.id == event_id:
                zone.active = False
                recovered = zone
        if recovered is not None:
            if recovered.zone_type == "front_fault" and recovered.object_id:
                target_id = recovered.object_id.upper()
                if not any(
                    zone.active
                    and zone.zone_type == "front_fault"
                    and (zone.object_id or "").upper() == target_id
                    for zone in self.event_zones
                ):
                    self._forced_stop.discard(target_id)
                    self._stopped_phases.pop(target_id, None)
                    self._stopped_since.pop(target_id, None)
                    self._seed_static_stop_phases({target_id})
            self._append_event("info", "事件恢复", f"{recovered.label} 已恢复，车辆重新进入常规队列", recovered.label, "已恢复")
        return recovered

    def _append_alert(self, level: str, object_id: str, message: str) -> None:
        self.alert_log.insert(
            0,
            Alert(
                id=f"A-{int(monotonic() * 1000) % 100000}",
                level=level,
                object_id=object_id,
                message=message,
                time=self._time_text(),
            ),
        )
        self.alert_log = self.alert_log[:20]

    def _append_event(self, level: str, event_type: str, content: str, object_id: str, status: str) -> None:
        self.event_log.insert(
            0,
            EventLog(
                time=self._time_text(),
                level=level,
                event_type=event_type,
                content=content,
                object_id=object_id,
                status=status,
            ),
        )
        self.event_log = self.event_log[:50]


def online_average(history: list[dict[str, float]]) -> float:
    return sum(item["online"] for item in history) / max(1, len(history))


store = SimulationStore()
