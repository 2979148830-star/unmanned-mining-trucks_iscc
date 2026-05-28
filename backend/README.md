# 后端接口

当前后端是 FastAPI 原型服务，使用内存数据模拟闭环调度状态，暂未接数据库和真实仿真算法。

## 启动

```powershell
.\.venv\Scripts\python -m uvicorn backend.app.main:app --reload --host 0.0.0.0 --port 8000
```

## 常用入口

- API 文档：http://localhost:8000/docs
- 健康检查：http://localhost:8000/api/health
- 调度总览：http://localhost:8000/api/dashboard
- 闭环视图：http://localhost:8000/api/loop/LOOP-01
- WebSocket：ws://localhost:8000/ws/simulation
