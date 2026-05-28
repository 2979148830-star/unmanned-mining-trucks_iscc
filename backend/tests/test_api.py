from __future__ import annotations

import unittest
from time import monotonic

from fastapi.testclient import TestClient

from backend.app import main as api


class SimulationApiTests(unittest.TestCase):
    def setUp(self) -> None:
        api.store.__init__()
        api.active_websockets.clear()
        api.websocket_peak_connections = 0
        self.client = TestClient(api.app)

    def test_core_snapshots_are_available(self) -> None:
        for path in (
            "/api/health",
            "/api/dashboard",
            "/api/loop/LOOP-01",
            "/api/vehicles",
            "/api/monitor",
            "/api/config",
            "/api/results",
        ):
            with self.subTest(path=path):
                response = self.client.get(path)
                self.assertEqual(response.status_code, 200)

    def test_config_update_drives_vehicle_scale_and_control_evidence(self) -> None:
        config = self.client.get("/api/config").json()
        config.update({
            "truck_count": 14,
            "max_speed_kmh": 32,
            "communication_latency_ms": 64,
            "follow_distance_strategy": "slow_down_then_stop",
        })

        response = self.client.put("/api/config", json=config)
        self.assertEqual(response.status_code, 200)

        dashboard = self.client.get("/api/dashboard").json()
        self.assertEqual(dashboard["capacity"]["total"], 14)
        self.assertEqual(len(dashboard["vehicles"]), 14)

        control = self.client.get("/api/loop/LOOP-01").json()["control"]
        self.assertGreaterEqual(control["active_local_count"] + control["passive_plc_count"], 1)
        self.assertGreaterEqual(control["min_front_distance_m"], control["safe_distance_m"])
        self.assertGreater(control["interaction_frequency_hz"], 0)
        self.assertGreaterEqual(control["bs_access_reduction_percent"], 0)
        self.assertEqual(control["follow_distance_strategy"], "slow_down_then_stop")

    def test_config_rejects_invalid_enum_values(self) -> None:
        config = self.client.get("/api/config").json()
        config["weather"] = "sandstorm"

        response = self.client.put("/api/config", json=config)

        self.assertEqual(response.status_code, 422)

    def test_dashboard_reuses_vehicle_frame_for_loop_snapshot(self) -> None:
        api.store.running = True

        dashboard = self.client.get("/api/dashboard").json()
        vehicles = {vehicle["id"]: vehicle for vehicle in dashboard["vehicles"]}

        for truck in dashboard["loop"]["trucks"]:
            with self.subTest(vehicle=truck["id"]):
                vehicle = vehicles[truck["id"]]
                self.assertAlmostEqual(vehicle["x"], truck["x"], places=3)
                self.assertAlmostEqual(vehicle["y"], truck["y"], places=3)
                self.assertAlmostEqual(vehicle["heading_deg"], truck["heading_deg"], places=3)

    def test_mt04_is_running_in_default_dispatch_state(self) -> None:
        self.client.post("/api/control/resume", json={})

        dashboard = self.client.get("/api/dashboard").json()
        vehicle = next(vehicle for vehicle in dashboard["vehicles"] if vehicle["id"] == "MT-04")

        self.assertEqual(vehicle["state"], "running")
        self.assertEqual(vehicle["action"], "keep_distance")
        self.assertGreater(vehicle["speed_kmh"], 0)
        self.assertFalse(
            any(alert["object_id"] == "MT-04" and alert["level"] == "risk" for alert in dashboard["alerts"])
        )

    def test_front_fault_event_changes_and_recovers_state(self) -> None:
        self.client.post("/api/control/resume", json={})
        response = self.client.post(
            "/api/events",
            json={
                "zone_type": "front_fault",
                "label": "前车故障",
                "x": 450,
                "y": 300,
                "radius_m": 40,
                "object_id": "MT-03",
                "policy": ["stop", "requeue"],
            },
        )
        self.assertEqual(response.status_code, 200)
        event_id = response.json()["id"]

        vehicle = self.client.get("/api/vehicles/MT-03").json()
        self.assertIn(vehicle["state"], {"risk", "stopped"})

        recovered = self.client.post(f"/api/events/{event_id}/recover")
        self.assertEqual(recovered.status_code, 200)
        self.assertFalse(recovered.json()["active"])
        self.assertNotIn("MT-03", api.store._forced_stop)

    def test_stop_action_freezes_vehicle_position(self) -> None:
        api.store.running = True
        api.store._sim_elapsed = 12.0
        api.store._last_tick = monotonic()
        first_snapshot = api.store.loop_snapshot("LOOP-01").model_dump(mode="json")
        first_truck = next(truck for truck in first_snapshot["trucks"] if truck["id"] == "MT-07")

        api.store._sim_elapsed = 28.0
        api.store._last_tick = monotonic()
        second_snapshot = api.store.loop_snapshot("LOOP-01").model_dump(mode="json")
        second_truck = next(truck for truck in second_snapshot["trucks"] if truck["id"] == "MT-07")

        self.assertEqual(first_truck["action"], "stop")
        self.assertEqual(second_truck["action"], "stop")
        self.assertEqual(second_truck["speed_kmh"], 0.0)
        self.assertAlmostEqual(first_truck["x"], second_truck["x"], places=2)
        self.assertAlmostEqual(first_truck["y"], second_truck["y"], places=2)

    def test_close_following_slows_down_before_10m_stop_threshold(self) -> None:
        api.store.__init__()
        api.store.running = True
        api.store.base_trucks[0].update({"phase": 0.10, "state": "running", "action": "keep_distance", "speed": 24.0})
        api.store.base_trucks[1].update({"phase": 0.105, "state": "running", "action": "keep_distance", "speed": 22.0})
        api.store.config.truck_count = 2
        api.store.config.follow_distance_strategy = "stop"

        vehicle = api.store.vehicle("MT-01").model_dump(mode="json")
        control = api.store.loop_snapshot("LOOP-01").model_dump(mode="json")["control"]

        self.assertEqual(vehicle["action"], "slow_down")
        self.assertGreater(vehicle["speed_kmh"], 0.0)
        self.assertEqual(vehicle["state"], "warning")
        self.assertAlmostEqual(vehicle["front_distance_m"], 30.0, delta=0.5)
        self.assertAlmostEqual(vehicle["raw_front_distance_m"], vehicle["front_distance_m"], delta=0.1)
        self.assertEqual(control["current_follow_action"], "slow_down")

    def test_following_under_10m_triggers_immediate_stop(self) -> None:
        api.store.__init__()
        api.store.running = True
        api.store.base_trucks[0].update({"phase": 0.10, "state": "running", "action": "keep_distance", "speed": 24.0})
        api.store.base_trucks[1].update({"phase": 0.101, "state": "running", "action": "keep_distance", "speed": 22.0})
        api.store.config.truck_count = 2

        vehicle = api.store.vehicle("MT-01").model_dump(mode="json")
        control = api.store.loop_snapshot("LOOP-01").model_dump(mode="json")["control"]

        self.assertEqual(vehicle["action"], "stop")
        self.assertEqual(vehicle["speed_kmh"], 0.0)
        self.assertEqual(vehicle["state"], "risk")
        self.assertEqual(control["current_follow_action"], "stop")

    def test_long_stopped_front_vehicle_uses_outer_lane_overtake(self) -> None:
        api.store.__init__()
        api.store.running = True
        api.store._sim_elapsed = api.store.long_stop_overtake_seconds + 1
        api.store.base_trucks[0].update({"phase": 0.09, "state": "running", "action": "keep_distance", "speed": 24.0})
        api.store.base_trucks[1].update({"phase": 0.11, "state": "stopped", "action": "stop", "speed": 0.0})
        api.store.config.truck_count = 2
        api.store._stopped_since["MT-02"] = 0.0
        api.store._stopped_phases["MT-02"] = 0.11

        vehicle = api.store.vehicle("MT-01").model_dump(mode="json")

        self.assertEqual(vehicle["action"], "overtake")
        self.assertEqual(vehicle["lane"], "outer")
        self.assertEqual(vehicle["task_state"], "外侧车道超车")

    def test_busy_loading_station_stops_approach_queue(self) -> None:
        api.store.__init__()
        api.store.running = True
        api.store.event_zones.clear()
        api.store.config.truck_count = 3
        api.store.config.loading_station_capacity = 1
        api.store.base_trucks[0].update({"phase": 0.772, "state": "running", "action": "keep_distance", "speed": 18.0})
        api.store.base_trucks[1].update({"phase": 0.765, "state": "running", "action": "keep_distance", "speed": 18.0})
        api.store.base_trucks[2].update({"phase": 0.760, "state": "running", "action": "keep_distance", "speed": 18.0})

        vehicles = {vehicle.id: vehicle.model_dump(mode="json") for vehicle in api.store.vehicles()}

        self.assertEqual(vehicles["MT-02"]["state"], "loading_queue")
        self.assertEqual(vehicles["MT-02"]["action"], "requeue")
        self.assertEqual(vehicles["MT-02"]["speed_kmh"], 0.0)
        self.assertEqual(vehicles["MT-02"]["lane"], "inner")
        self.assertNotEqual(vehicles["MT-03"]["action"], "overtake")

    def test_station_queue_does_not_trigger_overtake(self) -> None:
        api.store.__init__()
        api.store.running = True
        api.store.event_zones.clear()
        api.store._sim_elapsed = 0.0
        api.store.config.truck_count = 2
        api.store.base_trucks[0].update({"phase": 0.10, "state": "running", "action": "keep_distance", "speed": 24.0})
        api.store.base_trucks[1].update({"phase": 0.105, "state": "loading_queue", "action": "requeue", "speed": 0.0})
        api.store._stopped_since["MT-02"] = -api.store.long_stop_overtake_seconds - 5
        api.store._stopped_phases["MT-02"] = 0.105

        vehicle = api.store.vehicle("MT-01").model_dump(mode="json")

        self.assertEqual(vehicle["action"], "slow_down")
        self.assertEqual(vehicle["lane"], "inner")
        self.assertNotEqual(vehicle["task_state"], "外侧车道超车")

    def test_pause_does_not_mark_vehicles_as_emergency_stopped(self) -> None:
        api.store.running = True

        response = self.client.post("/api/control/pause", json={"reason": "unit test"})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["command"], "pause")
        self.assertFalse(api.store.running)
        self.assertEqual(api.store._forced_stop, set())
        self.assertFalse(any(alert.object_id == "全部车辆" and alert.level == "risk" for alert in api.store.alert_log))

    def test_monitor_reports_websocket_counts(self) -> None:
        snapshot = api.store.monitor_snapshot(websocket_connections=3, websocket_peak_connections=5).model_dump()

        self.assertEqual(snapshot["websocket_connections"], 3)
        self.assertEqual(snapshot["websocket_peak_connections"], 5)

    def test_monitor_online_count_tracks_communication_not_motion(self) -> None:
        self.client.post("/api/control/pause", json={"reason": "unit test"})

        snapshot = self.client.get("/api/monitor").json()

        self.assertEqual(snapshot["online_vehicles"], snapshot["total_vehicles"])

    def test_results_use_dynamic_comparison_schema(self) -> None:
        self.client.post("/api/control/resume", json={})
        self.client.get("/api/dashboard")
        results = self.client.get("/api/results").json()

        self.assertEqual(results["scenario"], "无人矿卡闭环运输 LOOP-01")
        self.assertGreaterEqual(len(results["summaries"]), 6)
        self.assertEqual(results["comparison"][0]["方案"], "基线方案")
        self.assertEqual(results["comparison"][1]["方案"], "通感算控智一体化方案")
        self.assertIn("闭环时延", results["comparison"][1])


if __name__ == "__main__":
    unittest.main()
