from __future__ import annotations

import asyncio
from datetime import UTC, datetime

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .models import CommandRequest, EventCreateRequest, SimulationConfig, TaskRequest
from .simulator import store

active_websockets: set[int] = set()
websocket_peak_connections = 0


class Utf8JSONResponse(JSONResponse):
    media_type = "application/json; charset=utf-8"


app = FastAPI(
    title="无人矿卡通感算智一体化仿真平台 API",
    version="0.1.0",
    description="闭环调度、车辆状态、系统监控、参数配置和结果分析的后端接口原型。",
    default_response_class=Utf8JSONResponse,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:4173",
        "http://127.0.0.1:4173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
def root() -> dict[str, str]:
    return {
        "name": "无人矿卡通感算智一体化仿真平台 API",
        "version": "0.1.0",
        "docs": "/docs",
        "health": "/api/health",
    }


@app.get("/api/health")
def health() -> dict[str, str]:
    return {
        "status": "ok",
        "time": datetime.now(UTC).isoformat(),
    }


@app.get("/api/dashboard")
def dashboard():
    return store.dashboard_snapshot()


@app.get("/api/sim/state")
def simulation_state():
    return store.dashboard_snapshot()


@app.get("/api/loop/{loop_id}")
def loop(loop_id: str):
    if loop_id.upper() != "LOOP-01":
        raise HTTPException(status_code=404, detail="loop not found")
    return store.loop_snapshot(loop_id.upper())


@app.get("/api/vehicles")
def vehicles():
    return store.vehicles()


@app.get("/api/vehicles/{vehicle_id}")
def vehicle(vehicle_id: str):
    current = store.vehicle(vehicle_id.upper())
    if current is None:
        raise HTTPException(status_code=404, detail="vehicle not found")
    return current


@app.get("/api/alerts")
def alerts():
    return store.alerts()


@app.get("/api/events")
def events():
    return store.events()


@app.get("/api/events/active")
def active_events():
    return store.active_events()


@app.post("/api/events")
def create_event(request: EventCreateRequest):
    return store.create_event(request)


@app.post("/api/events/{event_id}/recover")
def recover_event(event_id: str):
    recovered = store.recover_event(event_id)
    if recovered is None:
        raise HTTPException(status_code=404, detail="event not found")
    return recovered


@app.get("/api/monitor")
def monitor():
    return store.monitor_snapshot(
        websocket_connections=len(active_websockets),
        websocket_peak_connections=websocket_peak_connections,
    )


@app.get("/api/config")
def config():
    return store.config


@app.put("/api/config")
def update_config(config_payload: SimulationConfig):
    return store.update_config(config_payload)


@app.get("/api/results")
def results():
    return store.results_snapshot()


@app.post("/api/control/emergency-stop")
def emergency_stop(request: CommandRequest):
    return store.emergency_stop(request.vehicle_id.upper() if request.vehicle_id else None, request.reason)


@app.post("/api/control/pause")
def pause(request: CommandRequest):
    return store.pause(request.reason)


@app.post("/api/control/resume")
def resume(request: CommandRequest):
    return store.resume(request.vehicle_id.upper() if request.vehicle_id else None)


@app.post("/api/control/replan")
def replan(request: CommandRequest):
    return store.replan(request.vehicle_id.upper() if request.vehicle_id else None)


@app.post("/api/tasks")
def create_task(request: TaskRequest):
    return store.create_task(request)


@app.websocket("/ws/simulation")
async def simulation_ws(websocket: WebSocket) -> None:
    global websocket_peak_connections
    await websocket.accept()
    socket_id = id(websocket)
    active_websockets.add(socket_id)
    websocket_peak_connections = max(websocket_peak_connections, len(active_websockets))
    try:
        while True:
            payload = store.dashboard_snapshot().model_dump(mode="json")
            await websocket.send_json(payload)
            await asyncio.sleep(0.15)
    except WebSocketDisconnect:
        return
    finally:
        active_websockets.discard(socket_id)
