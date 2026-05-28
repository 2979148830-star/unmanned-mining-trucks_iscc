# 无人矿卡通感算控智一体化仿真平台

这是一个面向开放露天矿无人驾驶矿卡调度的仿真与验证系统。项目围绕“通信、感知、计算、控制、智能”一体化闭环，展示无人矿卡在装载点、卸载点、5G 基站和环线道路之间的协同运行过程，可用于课程设计、软件类竞赛、计算机类竞赛、挑战杯等项目展示和二次开发。

> 需要项目讲解、参赛材料整理或二次开发的同学，可以通过项目右下角蓝色小企鹅入口联系我。点击后会进入我的 B 站主页：[https://space.bilibili.com/675307549](https://space.bilibili.com/675307549?spm_id_from=333.1007.0.0)

## 项目亮点

- 闭环调度中心：展示矿区运力总览、车辆状态、风险告警、事件日志和闭环调度关键指标。
- 3D 仿真场景：基于 Three.js 构建露天矿环线、矿卡、装载点、卸载点和 5G 基站等可视化对象。
- 车辆运动分析：支持选中车辆查看速度、电量、航向角、轨迹时间线、任务进度和路线完成度。
- 参数配置：集中配置矿卡规模、通信链路、闭环周期、控制策略、天气和道路条件。
- 状态监控：展示通信状态、API 状态、WebSocket 连接、资源利用率、告警日志和车辆在线情况。
- 结果分析：对闭环时延、吞吐量、碰撞风险、任务完成率和通信成功率进行图表化对比。
- 前后端联动：前端使用 Vue 3 + Vite，后端使用 FastAPI，支持 REST API 和 WebSocket 数据推送。
- 一键启动与关闭：提供 Windows `.bat` 脚本，方便演示时快速打开项目，也能一键释放端口。

## 界面预览

### 闭环调度中心

闭环调度中心用于总览矿区车辆、站点、事件和调度状态，适合作为答辩演示的主页面。

![闭环调度中心](docs/images/dispatch-center.png)

### 仿真场景

仿真场景展示 3D 露天矿道路、矿卡运动、装卸站点和 5G 基站，突出项目的可视化表达能力。

![仿真场景](docs/images/simulation-scene.png)

### 车辆运动

车辆运动页面面向单车状态追踪，包含速度仪表、当前位置、剩余距离、速度曲线和任务进度。

![车辆运动](docs/images/vehicle-motion.png)

### 参数配置

参数配置页面用于修改仿真时长、矿卡数量、通信参数、控制策略、场景任务等核心输入。

![参数配置](docs/images/parameter-config.png)

### 状态监控

状态监控页面展示系统运行、通信质量、API 健康度、告警日志和车辆在线状态。

![状态监控](docs/images/status-monitor.png)

### 结果分析

结果分析页面用于对比基线方案与通感算控智一体化方案的时延、吞吐量、风险和任务完成率。

![结果分析](docs/images/result-analysis.png)

## 技术栈

前端：

- Vue 3
- Vite
- ECharts
- Three.js
- Lucide Vue Next

后端：

- Python
- FastAPI
- Uvicorn
- Pydantic
- WebSocket

工程化：

- npm 管理前端依赖
- Python 虚拟环境管理后端依赖
- `.bat` 脚本支持 Windows 一键演示
- GitHub 公开托管，便于参赛协作与展示

## 目录结构

```text
.
├── backend/                 # FastAPI 后端服务
│   ├── app/
│   │   ├── main.py          # API 和 WebSocket 入口
│   │   ├── models.py        # 数据模型
│   │   └── simulator.py     # 仿真数据与派生指标逻辑
│   └── tests/               # 后端接口测试
├── docs/                    # 项目说明与截图
│   └── images/              # README 使用的界面截图
├── src/                     # Vue 前端源码
│   ├── api/                 # 前端 API 客户端
│   ├── assets/              # 前端静态资源
│   ├── components/          # 3D 场景组件
│   ├── App.vue              # 主界面
│   └── styles.css           # 全局样式
├── scripts/                 # 一键启动/关闭脚本的 PowerShell helper
├── index.html
├── package.json
├── requirements.txt
├── vite.config.js
├── 一键打开项目网站.bat
└── 一键关闭项目网站.bat
```

## 快速运行

### 方式一：一键启动

Windows 用户可以直接双击：

```text
一键打开项目网站.bat
```

脚本会启动：

- 前端页面：http://127.0.0.1:5173/
- 后端接口：http://127.0.0.1:8000/

启动脚本会自动检查本地环境：如果没有 Python 虚拟环境会创建 `.venv`，如果后端依赖缺失会安装 `requirements.txt`，如果没有 `node_modules` 会执行 `npm install`。

如果演示结束后端口仍被占用，直接双击：

```text
一键关闭项目网站.bat
```

该脚本会释放项目常用端口 `5173` 和 `8000`，避免下次启动时出现端口被占用的问题。

### 方式二：手动启动

安装前端依赖：

```bash
npm install
```

安装后端依赖：

```bash
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
```

启动后端：

```bash
.venv\Scripts\python -m uvicorn backend.app.main:app --reload --host 0.0.0.0 --port 8000
```

启动前端：

```bash
npm run dev
```

浏览器打开：

```text
http://127.0.0.1:5173/
```

## 常用命令

构建前端：

```bash
npm run build
```

启动前端预览：

```bash
npm run preview
```

运行后端测试：

```bash
.venv\Scripts\python -m pip install pytest
.venv\Scripts\python -m pytest
```

查看后端接口文档：

```text
http://127.0.0.1:8000/docs
```

## 端口说明

| 服务 | 默认端口 | 说明 |
| --- | --- | --- |
| 前端 Vite | 5173 | 项目主界面 |
| 后端 FastAPI | 8000 | REST API 和 WebSocket |

如果端口被占用，可以运行 `一键关闭项目网站.bat`，也可以手动结束占用端口的进程。

## 适合的参赛方向

本项目可以包装为以下方向的参赛作品：

- 软件设计类竞赛：突出系统完整性、交互体验、前后端架构和数据可视化。
- 计算机设计类竞赛：突出仿真建模、智能调度、通信感知控制融合和工程实现。
- 挑战杯 / 创新创业类项目：突出智慧矿山、无人驾驶、工业互联网和安全生产场景价值。
- 课程设计 / 毕设原型：可继续扩展算法、数据库、登录权限、报告导出和真实数据接入。

## 可继续扩展的方向

- 接入数据库，保存仿真任务、车辆轨迹和告警事件。
- 增加登录权限、角色管理和项目演示账号。
- 增加报告导出功能，将结果分析自动生成 PDF 或 Word。
- 将调度策略替换为真实算法，例如 MPC、强化学习、遗传算法或多智能体协同。
- 接入真实矿卡或 AGV 数据集，提高仿真可信度。
- 将 3D 场景扩展为更完整的矿区地图、坡道、路权和避障逻辑。

## 联系方式

项目右下角的蓝色小企鹅按钮会跳转到我的 B 站主页。需要项目讲解、参赛文档、答辩 PPT、功能扩展或二次开发的同学，可以通过该主页联系我。

主页链接：[https://space.bilibili.com/675307549](https://space.bilibili.com/675307549?spm_id_from=333.1007.0.0)
