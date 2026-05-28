<template>
  <div class="dashboard-app">
    <header class="topbar">
      <div class="brand">
        <div class="brand-mark">
          <Wifi class="brand-wave" />
          <Truck class="brand-truck" />
        </div>
        <div class="brand-copy">
          <h1>无人矿卡通感算控智一体化仿真平台</h1>
          <p>开放露天矿无人驾驶仿真与验证系统</p>
        </div>
      </div>

      <nav class="top-tabs" aria-label="主导航">
        <button
          v-for="item in topTabs"
          :key="item.id"
          class="top-tab"
          :class="{ active: activeView === item.id }"
          type="button"
          @click="activeView = item.id"
        >
          <span v-if="item.order" class="tab-order">{{ item.order }}</span>
          {{ item.label }}
        </button>
      </nav>

      <div class="top-status">
        <span class="run-dot" :class="{ offline: !backendConnected, paused: backendConnected && !simulationRunning }"></span>
        <span>{{ simulationStatusText }}</span>
        <span class="status-separator"></span>
        <Clock3 size="17" />
        <strong>{{ clock }}</strong>
        <Bell size="18" />
        <span class="badge">3</span>
        <FileText size="18" />
        <span>日志</span>
        <UserCircle size="20" />
        <span>admin</span>
        <ChevronDown size="15" />
      </div>
    </header>

    <main class="workspace" :class="`workspace-${activeView}`">
      <section v-if="activeView === 'dispatch'" class="dispatch-layout">
        <div class="left-stack">
          <section class="panel">
            <div class="panel-heading">
              <h2>矿区运力总览</h2>
            </div>
            <div class="capacity-grid">
              <div v-for="item in capacityStats" :key="item.label" class="metric-box" :class="item.boxTone">
                <span>{{ item.label }}</span>
                <strong :class="item.tone">{{ item.value }}</strong>
              </div>
            </div>
          </section>

          <section class="panel vehicle-panel">
            <div class="panel-heading">
              <h2>车辆状态一览</h2>
              <select class="compact-select" aria-label="车辆筛选">
                <option>全部车辆</option>
                <option>运行中</option>
                <option>预警</option>
              </select>
            </div>
            <div class="vehicle-list">
              <article
                v-for="vehicle in vehicles"
                :key="vehicle.id"
                class="vehicle-card"
                :class="vehicle.tone"
              >
                <Truck class="vehicle-icon" />
                <div class="vehicle-main">
                  <div class="vehicle-row">
                    <strong>{{ vehicle.id }}</strong>
                    <span class="state-chip">{{ vehicle.status }}</span>
                  </div>
                  <div class="vehicle-row">
                    <em>{{ vehicle.speed }}</em>
                    <span><Battery size="13" /> {{ vehicle.battery }}%</span>
                    <span>ETA {{ vehicle.eta }}</span>
                  </div>
                  <div class="progress-line">
                    <span :style="{ width: `${vehicle.battery}%` }"></span>
                  </div>
                  <small>{{ vehicle.from }} → {{ vehicle.to }}</small>
                </div>
              </article>
            </div>
          </section>
        </div>

        <section class="panel dispatch-map-panel">
          <div class="panel-heading wide">
            <div class="panel-title-actions">
              <h2>闭环运行视图（LOOP-01）</h2>
            </div>
            <div class="toolbar">
              <span v-for="item in legendItems" :key="item.label" class="legend-item">
                <i :class="item.tone"></i>{{ item.label }}
              </span>
            </div>
          </div>
          <div class="map-kpi-row" aria-label="关键指标">
            <div v-for="item in keyMetrics" :key="item.label" class="kpi-card">
              <span>{{ item.label }}</span>
              <strong>{{ item.value }}</strong>
              <small>{{ item.unit }}</small>
            </div>
          </div>
          <div class="loop-view" aria-label="闭环运行二维俯视图">
            <div v-if="sceneWeather" class="weather-layer" :class="sceneWeather" aria-hidden="true">
              <span
                v-for="drop in weatherParticles"
                :key="drop.id"
                :style="{
                  left: `${drop.left}%`,
                  animationDelay: `${drop.delay}s`,
                  animationDuration: `${drop.duration}s`,
                  opacity: drop.opacity,
                }"
              ></span>
            </div>
            <svg
              class="loop-svg"
              viewBox="0 35 1000 480"
              role="img"
              aria-label="不规则椭圆固定环形运输路线"
              @wheel.prevent="handleLoopWheel"
              @dblclick="resetLoopZoom"
            >
              <defs>
                <filter id="cyanGlow" x="-50%" y="-50%" width="200%" height="200%">
                  <feGaussianBlur stdDeviation="5" result="blur" />
                  <feMerge>
                    <feMergeNode in="blur" />
                    <feMergeNode in="SourceGraphic" />
                  </feMerge>
                </filter>
                <linearGradient id="routeGradient" x1="0%" x2="100%" y1="0%" y2="100%">
                  <stop offset="0%" stop-color="#25e5ff" />
                  <stop offset="52%" stop-color="#19d5c4" />
                  <stop offset="100%" stop-color="#1688ff" />
                </linearGradient>
                <linearGradient id="rerouteGradient" x1="0%" x2="100%" y1="0%" y2="0%">
                  <stop offset="0%" stop-color="#f6b945" />
                  <stop offset="100%" stop-color="#ff6b45" />
                </linearGradient>
              </defs>

              <g class="loop-zoom-layer" :transform="loopViewportTransform">
              <g class="mine-contours" aria-hidden="true">
                <path d="M120 122 C258 52 686 30 872 152 C985 226 968 420 822 500 C642 598 270 548 108 410 C16 332 28 198 120 122Z" />
                <path d="M190 160 C335 88 628 80 790 172 C910 240 892 376 762 440 C592 524 342 502 204 414 C102 348 100 226 190 160Z" />
                <path d="M292 202 C416 140 606 142 710 205 C784 250 778 344 692 392 C566 462 398 442 296 380 C218 330 224 238 292 202Z" />
                <path d="M380 246 C464 205 590 210 646 254 C698 294 680 354 610 380 C520 418 414 396 362 350 C318 310 326 270 380 246Z" />
              </g>

              <path class="loop-route-outer" :d="loopPath" />
              <path class="loop-route-bed" :d="loopPath" />
              <path class="loop-route-core" :d="loopPath" />
              <path class="loop-route-flow" :d="loopPath" />

              <g class="route-arrows" aria-hidden="true">
                <path
                  v-for="arrow in loopArrows"
                  :key="`${arrow.x}-${arrow.y}`"
                  d="M -6 -4 L 6 0 L -6 4 Z"
                  :transform="`translate(${arrow.x} ${arrow.y}) rotate(${arrow.angle})`"
                />
              </g>

              <g
                v-for="(zone, zoneIndex) in dispatchEventZones"
                :key="`${zone.id}-${zoneIndex}`"
                class="event-zone"
                :class="zone.tone"
                :transform="`translate(${zone.x} ${zone.y})`"
              >
                <circle v-if="zone.shape === 'circle'" :r="zone.radius" />
                <rect v-else x="-60" y="-20" width="120" height="40" rx="8" />
                <path d="M-44 0 L44 0" />
                <text v-if="zone.label" :y="zone.labelY">{{ zone.label }}</text>
              </g>

              <g v-for="node in dispatchLoopNodes" :key="node.name" class="loop-node" :class="node.tone" :transform="`translate(${node.x} ${node.y})`">
                <template v-if="['start', 'load', 'unload'].includes(node.tone)">
                  <circle class="node-point-halo" r="13" />
                  <circle class="node-point" r="6.5" />
                </template>
                <template v-else-if="node.tone === 'park'">
                  <rect class="node-pad" x="-28" y="-18" width="56" height="36" rx="7" />
                  <path class="node-parking" d="M-10 12 V-12 H5 C16 -12 18 3 6 5 H-10" />
                </template>
                <template v-else>
                  <circle class="node-station-ring" r="19" />
                  <path class="node-antenna" d="M0 18 V-18 M-13 -4 A18 18 0 0 1 13 -4 M-22 6 A30 30 0 0 1 22 6" />
                  <circle class="node-core" r="5" />
                </template>
                <text y="-30">{{ node.name }}</text>
                <g v-if="['load', 'unload'].includes(node.tone)" class="station-vehicle-count">
                  <rect x="-26" y="12" width="52" height="21" rx="10.5" />
                  <text x="0" y="27">{{ dispatchStationCounts[node.tone] || 0 }} 辆</text>
                </g>
              </g>

              <g
                v-for="truck in visibleLoopTrucks"
                :key="truck.id"
                class="truck-marker"
                :class="truck.tone"
              >
                <g class="map-truck" :transform="`translate(${truck.displayX} ${truck.displayY}) rotate(${truck.angle}) scale(${loopTruckScale})`">
                  <rect class="truck-shadow" x="-34" y="-21" width="76" height="42" rx="12" />
                  <rect class="truck-wheel" x="-28" y="-22" width="16" height="7" rx="3" />
                  <rect class="truck-wheel" x="-28" y="15" width="16" height="7" rx="3" />
                  <rect class="truck-wheel" x="15" y="-22" width="16" height="7" rx="3" />
                  <rect class="truck-wheel" x="15" y="15" width="16" height="7" rx="3" />
                  <rect class="truck-bed" x="-28" y="-16" width="40" height="32" rx="7" />
                  <path class="truck-dump" d="M-23 -10 H3 L10 11 H-23 Z" />
                  <rect class="truck-cabin" x="9" y="-14" width="28" height="28" rx="8" />
                  <path class="truck-window" d="M15 -8 H30 V7 H15 Z" />
                  <path class="truck-hood" d="M33 -9 L41 -5 V5 L33 9 Z" />
                  <circle class="truck-light" cx="40" cy="-6" r="2.3" />
                  <circle class="truck-light" cx="40" cy="6" r="2.3" />
                </g>
                <g class="truck-callout" :transform="`translate(${truck.labelX} ${truck.labelY})`">
                  <rect width="166" height="74" rx="8" />
                  <text x="10" y="19" class="callout-title">{{ truck.id }} · {{ truck.status }}</text>
                  <text x="10" y="37">{{ truck.speed }} · {{ truck.action }}</text>
                  <text x="10" y="51">{{ truck.next }}</text>
                  <text x="10" y="66">{{ truck.controlText }} · {{ truck.gapText }}</text>
                </g>
              </g>

              </g>
            </svg>

            <div class="loop-control-bar">
              <article v-for="item in loopControlCards" :key="item.label" :title="`${item.label}：${item.value} ${item.desc}`">
                <span>{{ item.label }}</span>
                <strong>{{ item.value }}</strong>
                <small>{{ item.desc }}</small>
              </article>
            </div>
          </div>
        </section>

        <div class="right-stack">
          <section class="panel">
            <div class="panel-heading">
              <h2>风险告警</h2>
              <button class="text-btn" type="button">查看更多</button>
            </div>
            <div class="alert-list">
              <div v-for="alert in alerts" :key="alert.id" class="alert-row" :class="alert.tone">
                <AlertTriangle size="17" />
                <span>{{ alert.object || alert.id }}</span>
                <strong>{{ alert.text }}</strong>
                <time>{{ alert.time }}</time>
              </div>
            </div>
          </section>

          <section class="panel quick-panel">
            <div class="panel-heading">
              <h2>快捷操作</h2>
            </div>
            <div class="quick-grid">
              <button v-for="action in quickActions" :key="action.label" type="button" :class="action.tone" @click="runQuickAction(action)">
                <component :is="action.icon" size="18" />
                {{ action.label }}
              </button>
            </div>
            <p v-if="lastCommandMessage || apiError" class="panel-note" :class="{ 'danger-text': apiError }">
              {{ apiError || lastCommandMessage }}
            </p>
          </section>
        </div>

        <section class="panel event-panel">
          <div class="panel-heading">
            <h2>事件日志</h2>
            <select class="compact-select" aria-label="事件类型">
              <option>全部类型</option>
              <option>风险</option>
              <option>预警</option>
              <option>信息</option>
            </select>
          </div>
          <table class="data-table">
            <thead>
              <tr>
                <th>时间</th>
                <th>级别</th>
                <th>事件类型</th>
                <th>事件内容</th>
                <th>关联对象</th>
                <th>状态</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="(row, rowIndex) in eventRows" :key="`${row.time}-${row.object}-${rowIndex}`">
                <td>{{ row.time }}</td>
                <td><span class="level-pill" :class="row.levelTone">{{ row.level }}</span></td>
                <td>{{ row.type }}</td>
                <td>{{ row.content }}</td>
                <td>{{ row.object }}</td>
                <td :class="row.statusTone">{{ row.status }}</td>
              </tr>
            </tbody>
          </table>
        </section>
      </section>

      <section v-else-if="activeView === 'scene'" class="content-grid scene-grid">
        <section class="panel scene-shell">
          <div class="panel-heading wide scene-heading">
            <div class="scene-title-actions">
              <h2>仿真场景可视化</h2>
              <div class="simulation-controls scene-sim-controls" aria-label="仿真控制">
                <button class="sim-control start" type="button" @click="startSimulation">
                  <Play size="15" /> 开始仿真
                </button>
                <button class="sim-control pause" type="button" @click="pauseSimulation">
                  <Pause size="15" /> 暂停仿真
                </button>
              </div>
            </div>
            <div class="toolbar">
              <span class="status-chip green">系统运行正常</span>
              <button class="icon-btn" type="button" aria-label="刷新"><RefreshCw size="18" /></button>
            </div>
          </div>
          <ThreeMineScene
            class="scene-blank"
            mode="scene"
            :trucks="loopTrucks"
            :route-path="loopPath"
            :nodes="loopNodes"
            :event-zones="sceneEventZones"
            :selected-vehicle-id="selectedMotionVehicle.id"
          />
        </section>
      </section>

      <section v-else-if="activeView === 'motion'" class="content-grid motion-grid">
        <section class="panel selected-vehicle">
          <div class="panel-heading">
            <h2>当前选中车辆</h2>
          </div>
          <div class="selected-card">
            <div class="selected-truck-art">
              <Truck />
            </div>
            <div class="selected-card-main">
              <div class="selected-card-top">
                <strong>{{ selectedMotionVehicle.id }}</strong>
                <span class="motion-mode-chip">自动驾驶</span>
              </div>
              <small>车型类型：宽体自卸矿卡</small>
              <small>载重：{{ selectedMotionVehicle.load }} 吨</small>
            </div>
          </div>
          <div class="speed-gauge" :style="{ '--gauge-progress': motionGaugeAngle }">
            <div class="gauge-dial">
              <span
                v-for="mark in motionGaugeMarks"
                :key="mark"
                class="gauge-mark"
                :style="gaugeMarkStyle(mark)"
              >
                {{ mark }}
              </span>
              <div class="gauge-arc"></div>
              <i class="gauge-needle"></i>
              <strong>{{ selectedMotionVehicle.speedValue }}</strong>
              <span class="gauge-unit">km/h</span>
            </div>
          </div>
          <ul class="detail-list">
            <li>
              <MapPinned size="15" />
              <span class="detail-label">当前位置</span>
              <strong>{{ selectedMotionVehicle.place }}</strong>
            </li>
            <li>
              <Gauge size="15" />
              <span class="detail-label">航向角</span>
              <strong>{{ selectedMotionVehicle.heading }}°</strong>
            </li>
            <li>
              <Activity size="15" />
              <span class="detail-label">加速度</span>
              <strong>{{ selectedMotionVehicle.acceleration }} m/s²</strong>
            </li>
            <li class="battery-detail">
              <Battery size="15" />
              <span class="detail-label">电量</span>
              <div class="detail-meter"><span :style="{ width: `${selectedMotionVehicle.battery}%` }"></span></div>
              <strong>{{ selectedMotionVehicle.battery }}%</strong>
            </li>
            <li>
              <Route size="15" />
              <span class="detail-label">目标站点</span>
              <strong class="danger-text">{{ selectedMotionVehicle.target }}</strong>
            </li>
          </ul>
        </section>

        <section class="panel motion-stage">
          <div class="panel-heading wide">
            <h2>车辆运动显示</h2>
            <div class="toolbar">
              <button class="primary-btn" type="button"><Play size="16" /> 实时监控</button>
              <button class="ghost-btn" type="button"><Clock3 size="16" /> 回放模式</button>
            </div>
          </div>
          <ThreeMineScene
            mode="motion"
            :trucks="loopTrucks"
            :route-path="loopPath"
            :nodes="loopNodes"
            :event-zones="eventZones"
            :selected-vehicle-id="selectedMotionVehicle.id"
            :route-length-km="configForm.route_length_km"
            :time-scale="configForm.acceleration_ratio"
          />
        </section>

        <section class="panel vehicle-table-panel">
          <div class="panel-heading">
            <h2>车辆列表（{{ motionVehicles.length }}）</h2>
          </div>
          <div class="vehicle-table-scroll">
            <table class="data-table compact">
              <thead>
                <tr>
                  <th>车辆</th>
                  <th>速度</th>
                  <th>电量</th>
                  <th>状态</th>
                </tr>
              </thead>
              <tbody>
                <tr
                  v-for="vehicle in motionVehicles"
                  :key="vehicle.id"
                  :class="{ selected: vehicle.id === selectedMotionVehicle.id }"
                  @click="selectedMotionVehicleId = vehicle.id"
                >
                  <td>
                    <div class="motion-vehicle-cell">
                      <Truck class="motion-vehicle-icon" />
                      <strong>{{ vehicle.id }}</strong>
                    </div>
                  </td>
                  <td>{{ vehicle.speed }}</td>
                  <td>
                    <span class="motion-battery-cell"><Battery size="13" /> {{ vehicle.battery }}%</span>
                  </td>
                  <td>
                    <span class="motion-status-pill" :class="vehicle.statusTone"><i></i>{{ vehicle.status }}</span>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </section>

        <section class="panel timeline-panel">
          <div class="panel-heading">
            <h2>{{ selectedMotionVehicle.id }} 轨迹时间线</h2>
            <span>最近10分钟</span>
          </div>
          <table class="data-table compact">
            <thead>
              <tr>
                <th>时间</th>
                <th>位置</th>
                <th>速度 (km/h)</th>
                <th>航向角 (°)</th>
                <th>事件</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="row in timelineRows" :key="row.time">
                <td>{{ row.time }}</td>
                <td>{{ row.place }}</td>
                <td>{{ row.speed }}</td>
                <td>{{ row.heading }}</td>
                <td :class="row.eventTone">{{ row.event }}</td>
              </tr>
            </tbody>
          </table>
          <div class="timeline-footer">
            <button class="text-btn" type="button">查看更多</button>
          </div>
        </section>

        <section class="panel playback-panel">
          <div class="panel-heading">
            <h2>回放控制</h2>
          </div>
          <div class="playback-controls">
            <button class="icon-btn" type="button" aria-label="上一段"><SkipBack /></button>
            <button class="primary-square" type="button" aria-label="播放"><Play /></button>
            <button class="icon-btn" type="button" aria-label="暂停"><Pause /></button>
            <button class="icon-btn" type="button" aria-label="下一段"><SkipForward /></button>
          </div>
          <div class="playback-clock">{{ clock }} / 02:00:00</div>
          <div class="slider-line"><span></span><i class="slider-thumb"></i></div>
          <div class="slider-scale">
            <span v-for="mark in playbackMarks" :key="mark">{{ mark }}</span>
          </div>
          <div class="rate-row">
            <button type="button">0.5x</button>
            <button class="active" type="button">1.0x</button>
            <button type="button">2.0x</button>
            <button type="button">4.0x</button>
          </div>
        </section>

        <section class="panel motion-speed-panel">
          <div class="panel-heading">
            <h2>速度曲线（{{ selectedMotionVehicle.id }}）</h2>
          </div>
          <EChart :option="speedOption" />
        </section>

        <section class="panel progress-card">
          <div class="panel-heading">
            <h2>剩余距离</h2>
            <span>目标：{{ selectedMotionVehicle.target }}</span>
          </div>
          <strong>1.52 <span>km</span></strong>
          <div class="distance-line">
            <i></i><span></span><i class="end"></i>
          </div>
          <small>预计到达时间</small>
          <em>2分14秒</em>
        </section>

        <section class="panel motion-route-panel">
          <div class="panel-heading">
            <h2>路线完成度</h2>
          </div>
          <EChart :option="routeOption" />
          <div class="route-summary">
            <span><i></i>已完成 3.68 km</span>
            <span><b></b>剩余 2.32 km</span>
          </div>
          <div class="route-total">总里程 6.00 km</div>
        </section>

        <section class="panel task-steps">
          <div class="panel-heading">
            <h2>任务进度</h2>
          </div>
          <ol>
            <li class="done">任务接收 <span>10:14:36</span></li>
            <li class="done">从出发点出发 <span>10:17:50</span></li>
            <li class="done">装载中 <span>10:19:45</span></li>
            <li class="active">驶向卸载点 <span>进行中</span></li>
            <li>卸载完成 <span>待执行</span></li>
          </ol>
        </section>
      </section>

      <section v-else-if="activeView === 'monitor'" class="content-grid monitor-grid">
        <section class="panel status-card" :class="monitorSystemCardClass">
          <CircleCheck />
          <span>系统运行状态</span>
          <strong>{{ monitorSystemText }}</strong>
          <small>{{ monitorSystemDescription }}</small>
          <em>{{ monitorUptimeText }}</em>
          <p>服务可用性 <b>{{ monitorServiceAvailability }}</b></p>
        </section>

        <section class="panel status-card">
          <Radio />
          <span>通信状态</span>
          <strong :class="monitorCommunicationOk ? 'success-text' : 'warn-text'">{{ monitorCommunicationText }}</strong>
          <p>平均延迟 <b>{{ monitorAverageLatency }} ms</b></p>
          <p>丢包率 <b>{{ monitorPacketLoss }}</b></p>
          <p>带宽利用率 <b>{{ monitorBandwidthUsage }}</b></p>
        </section>

        <section class="panel">
          <div class="panel-heading">
            <h2>控制模式分布</h2>
          </div>
          <EChart :option="modeOption" />
        </section>

        <section class="panel number-card">
          <Wifi />
          <span>通信在线车辆</span>
          <strong>{{ monitorOnlineCount }} / {{ monitorTotalCount }}</strong>
          <p>通信在线率 <b>{{ monitorOnlineRate }}</b></p>
        </section>

        <section class="panel number-card alarm-card">
          <AlertTriangle />
          <span>告警数量</span>
          <strong>{{ monitorAlarmCount }}</strong>
          <p>当前未恢复 <b>{{ monitorAlarmCount }}</b></p>
        </section>

        <section class="panel resource-card">
          <div class="panel-heading">
            <h2>闭环资源利用率</h2>
          </div>
          <div class="dual-gauge">
            <div v-for="item in monitorResourceGauges" :key="item.label">
              <span :style="{ '--value': item.gauge }"></span>
              <strong>{{ item.value }}</strong>
              <small>{{ item.label }}</small>
            </div>
          </div>
          <div class="resource-kpis">
            <p v-for="item in monitorResourceRows" :key="item.label"><span>{{ item.label }}</span><b :class="item.tone">{{ item.value }}</b></p>
          </div>
        </section>

        <section class="panel api-card">
          <div class="panel-heading">
            <h2>API 服务状态</h2>
          </div>
          <ul>
            <li v-for="api in apiRows" :key="api.path">
              <span>{{ api.path }}</span>
              <strong :class="api.health === 'ok' ? '' : 'warn-text'">{{ api.status }}</strong>
              <em>{{ api.latency }}</em>
            </li>
          </ul>
          <p>成功率（5分钟）<b>{{ monitorApiSuccessRate }}</b></p>
        </section>

        <section class="panel ws-card">
          <div class="panel-heading">
            <h2>WebSocket 连接状态</h2>
          </div>
          <strong>{{ monitorWebsocketConnections }}</strong>
          <span>当前连接数</span>
          <p>连接数峰值 <b>{{ monitorWebsocketPeak }}</b></p>
          <p>推送周期 <b>{{ monitorPushInterval }} ms</b></p>
        </section>

        <section class="panel">
          <div class="panel-heading">
            <h2>网络延迟趋势（ms）</h2>
          </div>
          <EChart :option="latencyOption" />
        </section>

        <section class="panel">
          <div class="panel-heading">
            <h2>丢包率 / 吞吐量趋势</h2>
          </div>
          <EChart :option="networkOption" />
        </section>

        <section class="panel monitor-log">
          <div class="panel-heading">
            <h2>告警 / 日志（最新）</h2>
            <button class="text-btn" type="button">查看全部</button>
          </div>
          <div class="monitor-table-scroll">
            <table class="data-table">
              <tbody>
                <tr v-for="row in monitorLogs" :key="row.time">
                  <td>{{ row.time }}</td>
                  <td><span class="level-pill" :class="row.levelTone">{{ row.level }}</span></td>
                  <td>{{ row.content }}</td>
                  <td>{{ row.object }}</td>
                  <td :class="row.statusTone">{{ row.status }}</td>
                </tr>
              </tbody>
            </table>
          </div>
        </section>

        <section class="panel monitor-table">
          <div class="panel-heading">
            <h2>车辆状态列表（通信在线 {{ monitorOnlineCount }} / {{ monitorTotalCount }}）</h2>
            <div class="toolbar">
              <button class="ghost-btn" type="button"><Filter size="16" /> 筛选</button>
              <button class="ghost-btn" type="button"><Download size="16" /> 导出</button>
            </div>
          </div>
          <div class="monitor-table-scroll">
            <table class="data-table">
              <thead>
                <tr>
                  <th>车辆ID</th>
                  <th>当前模式</th>
                  <th>速度</th>
                  <th>电量</th>
                  <th>连接状态</th>
                  <th>风险等级</th>
                  <th>操作</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="vehicle in monitorVehicles" :key="vehicle.id">
                  <td>{{ vehicle.id }}</td>
                  <td><span class="state-chip">{{ vehicle.mode }}</span></td>
                  <td :class="{ 'danger-text': Number(vehicle.speed) > configForm.max_speed_kmh }">{{ vehicle.speed }}</td>
                  <td>{{ vehicle.battery }}%</td>
                  <td :class="vehicle.connectionTone">{{ vehicle.connection || '在线' }}</td>
                  <td><span class="level-pill" :class="vehicle.riskTone">{{ vehicle.risk }}</span></td>
                  <td><Eye size="15" /></td>
                </tr>
              </tbody>
            </table>
          </div>
        </section>

        <section class="panel sim-preview">
          <div class="panel-heading">
            <h2>状态分布</h2>
          </div>
          <div class="status-distribution" aria-label="车辆状态分布">
            <div class="status-donut" :style="monitorStatusRingStyle">
              <div class="status-donut-center">
                <strong>{{ monitorStatusTotal }}</strong>
                <span>总车辆</span>
              </div>
            </div>
            <ul class="status-distribution-list">
              <li v-for="item in monitorStatusDistribution" :key="item.key">
                <i class="status-distribution-swatch" :style="{ '--swatch-color': item.color }"></i>
                <span>{{ item.label }}</span>
                <div class="status-distribution-metric">
                  <strong>{{ item.count }}</strong>
                  <em>({{ item.percent }}%)</em>
                </div>
              </li>
            </ul>
          </div>
        </section>
      </section>

      <section v-else-if="activeView === 'params'" class="content-grid params-grid">
        <section class="panel params-main">
          <div class="page-title">
            <div class="page-title-copy">
              <Settings />
              <div>
                <h2>参数配置界面</h2>
                <p>仿真基础、矿卡参数、通信参数、控制策略、场景任务集中配置</p>
              </div>
            </div>
            <div class="page-title-actions">
              <button class="ghost-btn" type="button" :disabled="isSavingConfig" @click="applyConfig"><Play size="16" /> 应用参数</button>
              <button class="ghost-btn" type="button" :disabled="isSavingConfig" @click="resetConfig"><RotateCcw size="16" /> 恢复默认</button>
            </div>
          </div>
          <div class="param-tab-body all-param-body">
            <section class="param-category">
              <div class="param-category-heading">
                <span>01</span>
                <div>
                  <h3>仿真基础参数</h3>
                  <p>定义仿真时间尺度、闭环周期和通感算控基础时延。</p>
                </div>
              </div>
              <section class="config-section">
                <h3>基础时间设置</h3>
                <div class="form-grid four">
                  <label>仿真时长<input v-model.number="configForm.duration_seconds" type="number" min="1" /><span>s</span></label>
                  <label>时间步长 Δt<input v-model.number="configForm.time_step_seconds" type="number" step="0.01" min="0.01" /><span>s</span></label>
                  <label>仿真加速比<select v-model.number="configForm.acceleration_ratio"><option :value="1">1.0x</option><option :value="2">2.0x</option><option :value="4">4.0x</option></select></label>
                  <label>常规闭环周期<input v-model.number="configForm.loop_cycle_ms" type="number" min="10" /><span>ms</span></label>
                </div>
              </section>

              <section class="config-section">
                <h3>通感算控闭环基准</h3>
                <div class="form-grid four">
                  <label>应急闭环周期<input v-model.number="configForm.emergency_cycle_ms" type="number" min="10" /><span>ms</span></label>
                  <label>稳定态最大周期<input v-model.number="configForm.adaptive_cycle_max_ms" type="number" min="10" /><span>ms</span></label>
                  <label>感知采样频率<input v-model.number="configForm.sensing_update_hz" type="number" min="1" /><span>Hz</span></label>
                  <label>边缘计算时延<input v-model.number="configForm.edge_compute_latency_ms" type="number" min="0" /><span>ms</span></label>
                </div>
                <p class="config-note">参考论文的核心思想：稳定路段拉长交互周期减少基站访问，异常或弱覆盖时缩短周期保障控制稳定。</p>
              </section>
            </section>

            <section class="param-category">
              <div class="param-category-heading">
                <span>02</span>
                <div>
                  <h3>矿卡参数</h3>
                  <p>配置无人矿卡规模、动力学边界、制动能力和能耗模型。</p>
                </div>
              </div>
              <section class="config-section">
                <h3>矿卡规模与动力参数</h3>
                <div class="form-grid five">
                  <label>矿卡数量<input v-model.number="configForm.truck_count" type="number" min="1" max="80" /><span>辆</span></label>
                  <label>最大速度<input v-model.number="configForm.max_speed_kmh" type="number" min="1" /><span>km/h</span></label>
                  <label>额定载重<input v-model.number="configForm.rated_payload_ton" type="number" min="1" /><span>t</span></label>
                  <label>空载质量<input v-model.number="configForm.empty_weight_ton" type="number" min="1" /><span>t</span></label>
                  <label>载荷系数<input v-model.number="configForm.load_factor_percent" type="number" min="0" max="100" /><span>%</span></label>
                </div>
              </section>

              <section class="config-section">
                <h3>车身、制动与能耗</h3>
                <div class="form-grid five">
                  <label>车长<input v-model.number="configForm.truck_length_m" type="number" min="1" step="0.1" /><span>m</span></label>
                  <label>车宽<input v-model.number="configForm.truck_width_m" type="number" min="1" step="0.1" /><span>m</span></label>
                  <label>最大加速度<input v-model.number="configForm.max_acceleration_mps2" type="number" min="0.1" step="0.1" /><span>m/s²</span></label>
                  <label>制动减速度<input v-model.number="configForm.max_deceleration_mps2" type="number" min="0.1" step="0.1" /><span>m/s²</span></label>
                </div>
                <div class="form-grid two">
                  <label>电池容量<input v-model.number="configForm.battery_capacity_kwh" type="number" min="1" /><span>kWh</span></label>
                  <label>单位里程能耗<input v-model.number="configForm.energy_consumption_kwh_per_km" type="number" min="0.1" step="0.1" /><span>kWh/km</span></label>
                </div>
              </section>
            </section>

            <section class="param-category">
              <div class="param-category-heading">
                <span>03</span>
                <div>
                  <h3>通信参数</h3>
                  <p>配置 5G/MEC 链路、可靠性、弱覆盖阈值和感知融合质量。</p>
                </div>
              </div>
              <section class="config-section">
                <h3>5G / MEC 通信链路</h3>
                <div class="form-grid five">
                  <label>基站数量<input v-model.number="configForm.base_station_count" type="number" min="1" /><span>个</span></label>
                  <label>上行带宽<input v-model.number="configForm.uplink_bandwidth_mbps" type="number" min="1" /><span>Mbps</span></label>
                  <label>下行带宽<input v-model.number="configForm.downlink_bandwidth_mbps" type="number" min="1" /><span>Mbps</span></label>
                  <label>空口时延<input v-model.number="configForm.communication_latency_ms" type="number" min="0" /><span>ms</span></label>
                  <label>时延抖动<input v-model.number="configForm.jitter_ms" type="number" min="0" /><span>ms</span></label>
                </div>
              </section>

              <section class="config-section">
                <h3>可靠性与感知融合</h3>
                <div class="form-grid four">
                  <label>丢包率<input v-model.number="configForm.packet_loss_percent" type="number" min="0" step="0.1" /><span>%</span></label>
                  <label>链路可靠性<input v-model.number="configForm.reliability_percent" type="number" min="0" max="100" step="0.1" /><span>%</span></label>
                  <label>弱覆盖阈值<input v-model.number="configForm.weak_coverage_latency_threshold_ms" type="number" min="1" /><span>ms</span></label>
                  <label>定位误差<input v-model.number="configForm.positioning_error_m" type="number" min="0" step="0.01" /><span>m</span></label>
                </div>
                <div class="form-grid two">
                  <label>融合置信度<input v-model.number="configForm.fusion_confidence_percent" type="number" min="0" max="100" step="0.1" /><span>%</span></label>
                  <label>感知频率<input v-model.number="configForm.sensing_update_hz" type="number" min="1" /><span>Hz</span></label>
                </div>
              </section>
            </section>

            <section class="param-category">
              <div class="param-category-heading">
                <span>04</span>
                <div>
                  <h3>控制策略参数</h3>
                  <p>配置由安全车距派生的跟驰策略和队列放行约束。</p>
                </div>
              </div>
              <section class="config-section">
                <h3>安全跟驰与队列放行</h3>
                <div class="form-grid five">
                  <label>最小时距<input v-model.number="configForm.min_time_headway_seconds" type="number" min="0.1" step="0.1" /><span>s</span></label>
                  <label>最小跟车距离<input v-model.number="configForm.min_follow_distance_m" type="number" min="1" /><span>m</span></label>
                  <label>队列放行间距<input v-model.number="configForm.queue_release_headway_m" type="number" min="1" /><span>m</span></label>
                  <label>碰撞风险阈值<input v-model.number="configForm.collision_risk_threshold_percent" type="number" min="0" max="100" /><span>%</span></label>
                  <label>控制增益 κ<input v-model.number="configForm.controller_gain" type="number" min="0.1" max="3" step="0.05" /></label>
                </div>
                <div class="form-grid two">
                  <label>跟驰触发策略<select v-model="configForm.follow_distance_strategy"><option value="slow_down">减速管控</option><option value="stop">停车管控</option><option value="slow_down_then_stop">先减速后停车</option></select></label>
                </div>
              </section>
            </section>

            <section class="param-category">
              <div class="param-category-heading">
                <span>05</span>
                <div>
                  <h3>场景任务与设置</h3>
                  <p>配置矿区尺度、作业站点、环境条件和固定环线节点。</p>
                </div>
              </div>
              <section class="config-section">
                <h3>矿区场景与任务设置</h3>
                <div class="form-grid five">
                  <label>场景宽度<input v-model.number="configForm.scene_width_m" type="number" min="10" /><span>m</span></label>
                  <label>场景高度<input v-model.number="configForm.scene_height_m" type="number" min="10" /><span>m</span></label>
                  <label>闭环路线长度<input v-model.number="configForm.route_length_km" type="number" min="0.1" step="0.1" /><span>km</span></label>
                </div>
              </section>

              <section class="config-section">
                <h3>作业站点与环境</h3>
                <div class="form-grid five">
                  <label>装载服务时间<input v-model.number="configForm.loading_service_seconds" type="number" min="1" /><span>s</span></label>
                  <label>卸载服务时间<input v-model.number="configForm.unloading_service_seconds" type="number" min="1" /><span>s</span></label>
                  <label>装载位容量<input v-model.number="configForm.loading_station_capacity" type="number" min="1" /><span>位</span></label>
                  <label>卸载位容量<input v-model.number="configForm.unloading_station_capacity" type="number" min="1" /><span>位</span></label>
                  <label>天气<select v-model="configForm.weather"><option value="clear">晴天</option><option value="rain">雨天</option><option value="fog">雾天</option><option value="snow">雪天</option></select></label>
                </div>
                <div class="form-grid two">
                  <label>路面条件<select v-model="configForm.road_condition"><option value="dry">干燥矿区主路</option><option value="wet">湿滑道路</option><option value="gravel">碎石坡道</option><option value="muddy">泥泞重载路段</option></select></label>
                </div>
              </section>

            </section>
          </div>
        </section>

        <aside class="params-side">
          <section class="panel overview-panel">
            <div class="panel-heading">
              <h2>配置概览</h2>
              <span class="status-chip green">已就绪</span>
            </div>
            <div class="overview-section">
              <h3>输入参数摘要</h3>
              <ul class="overview-list">
                <li v-for="row in inputOverviewRows" :key="row.label"><span>{{ row.label }}</span><strong>{{ row.value }}</strong></li>
              </ul>
            </div>
            <div class="overview-section derived">
              <h3>派生预览</h3>
              <ul class="overview-list">
                <li v-for="row in derivedPreviewRows" :key="row.label"><span>{{ row.label }}</span><strong>{{ row.value }}</strong></li>
              </ul>
            </div>
          </section>

        </aside>
      </section>

      <section v-else-if="activeView === 'results'" class="content-grid results-grid">
        <section class="filter-bar panel">
          <label>时间范围<input :value="resultTimeRange" readonly /></label>
          <label>场景选择<select :value="resultScenario"><option>{{ resultScenario }}</option></select></label>
          <label>车辆组别<select :value="configForm.truck_count"><option>{{ configForm.truck_count }} 辆矿卡</option></select></label>
          <button class="ghost-btn" type="button" @click="refreshResults"><RefreshCw size="16" /> 刷新</button>
          <button class="primary-btn" type="button"><Download size="16" /> 导出报告</button>
        </section>

        <section class="summary-strip">
          <article v-for="item in resultSummary" :key="item.label" class="panel summary-card">
            <div>
              <component :is="item.icon" />
              <span>{{ item.label }}</span>
              <small>{{ item.unit }}</small>
            </div>
            <strong>{{ item.value }}</strong>
            <em :class="item.good ? 'success-text' : 'danger-text'">{{ item.change }}</em>
            <Sparkline :values="item.spark" :tone="item.good ? 'green' : 'blue'" />
          </article>
        </section>

        <section class="panel wide-chart">
          <div class="panel-heading">
            <h2>闭环时延趋势（ms）</h2>
          </div>
          <EChart :option="delayOption" />
        </section>

        <section class="panel bar-chart">
          <div class="panel-heading">
            <h2>吞吐量对比（Mbps）</h2>
          </div>
          <EChart :option="throughputOption" />
        </section>

        <section class="panel donut-panel">
          <div class="panel-heading">
            <h2>主动/被动模式占比</h2>
          </div>
          <EChart :option="modeShareOption" />
        </section>

        <section class="panel route-overview">
          <div class="panel-heading">
            <h2>通感算控指标映射</h2>
          </div>
          <div class="iscc-metric-map">
            <article v-for="item in resultInsightCards" :key="item.label">
              <span>{{ item.domain }}</span>
              <strong>{{ item.value }}</strong>
              <small>{{ item.label }}</small>
            </article>
          </div>
        </section>

        <section class="panel">
          <div class="panel-heading">
            <h2>平均速度趋势（km/h）</h2>
          </div>
          <EChart :option="avgSpeedOption" />
        </section>

        <section class="panel">
          <div class="panel-heading">
            <h2>通信成功率趋势（%）</h2>
          </div>
          <EChart :option="successOption" />
        </section>

        <section class="panel">
          <div class="panel-heading">
            <h2>碰撞风险趋势（次/公里）</h2>
          </div>
          <EChart :option="collisionOption" />
        </section>

        <section class="panel task-distribution">
          <div class="panel-heading">
            <h2>任务类型完成率分布</h2>
          </div>
          <EChart :option="taskOption" />
        </section>

        <section class="panel compare-table">
          <div class="panel-heading">
            <h2>方案对比汇总</h2>
          </div>
          <table class="data-table">
            <thead>
              <tr>
                <th>方案</th>
                <th>闭环时延</th>
                <th>吞吐量</th>
                <th>碰撞风险</th>
                <th>平均速度</th>
                <th>任务完成率</th>
                <th>通信成功率</th>
              </tr>
            </thead>
            <tbody>
              <tr
                v-for="(row, index) in comparisonRows"
                :key="row.scheme"
                :class="{ 'highlight-row': index === comparisonRows.length - 1 }"
              >
                <td>{{ row.scheme }}</td>
                <td>{{ row.latency }}</td>
                <td>{{ row.throughput }}</td>
                <td>{{ row.risk }}</td>
                <td>{{ row.speed }}</td>
                <td>{{ row.completion }}</td>
                <td>{{ row.communication }}</td>
              </tr>
            </tbody>
          </table>
        </section>

        <section class="panel conclusion-panel">
          <div class="panel-heading">
            <h2>结果分析与结论</h2>
          </div>
          <ul>
            <li v-for="item in conclusions" :key="item"><CircleCheck size="16" />{{ item }}</li>
          </ul>
        </section>
      </section>
    </main>

    <a
      class="contact-float"
      :href="contactUrl"
      target="_blank"
      rel="noopener noreferrer"
      aria-label="联系作者，打开 B 站主页"
      title="联系我：打开 B 站主页"
    >
      <img :src="qqAvatar" alt="蓝色小企鹅 QQ 头像" />
      <span>联系我</span>
    </a>
  </div>
</template>

<script setup>
import { computed, h, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import * as echarts from 'echarts/core'
import { BarChart, LineChart, PieChart } from 'echarts/charts'
import { GridComponent, LegendComponent, TooltipComponent } from 'echarts/components'
import { CanvasRenderer } from 'echarts/renderers'
import ThreeMineScene from './components/ThreeMineScene.vue'
import qqAvatar from './assets/qq.jpg'
import {
  createEvent,
  createTask,
  emergencyStop,
  getConfig,
  getDashboard,
  getLoop,
  getMonitor,
  getResults,
  openSimulationSocket,
  pauseControl,
  recoverEvent,
  resumeControl,
  updateConfig,
} from './api/client'
import {
  Activity,
  AlertTriangle,
  Battery,
  Bell,
  ChevronDown,
  CircleCheck,
  Clock3,
  Download,
  Eye,
  FileText,
  Filter,
  Gauge,
  MapPinned,
  Pause,
  Play,
  Radio,
  RefreshCw,
  RotateCcw,
  Route,
  Save,
  Settings,
  ShieldCheck,
  SkipBack,
  SkipForward,
  Truck,
  Upload,
  UserCircle,
  Wifi,
} from 'lucide-vue-next'

echarts.use([BarChart, CanvasRenderer, GridComponent, LegendComponent, LineChart, PieChart, TooltipComponent])

const EChart = {
  props: {
    option: {
      type: Object,
      required: true,
    },
  },
  setup(props) {
    const el = ref(null)
    let chart
    const render = () => {
      if (!chart || !props.option) return
      chart.setOption(props.option, true)
    }

    onMounted(async () => {
      await nextTick()
      chart = echarts.init(el.value)
      render()
      window.addEventListener('resize', resize)
    })

    const resize = () => chart?.resize()

    watch(
      () => props.option,
      () => {
        render()
        nextTick(() => resize())
      },
      { deep: true },
    )

    onBeforeUnmount(() => {
      window.removeEventListener('resize', resize)
      chart?.dispose()
    })

    return () => h('div', { ref: el, class: 'chart-canvas' })
  },
}

const Sparkline = {
  props: {
    values: {
      type: Array,
      required: true,
    },
    tone: {
      type: String,
      default: 'blue',
    },
  },
  setup(props) {
    return () =>
      h(
        'div',
        { class: ['sparkline', props.tone] },
        props.values.map((value, index) => h('span', { key: index, style: { height: `${value}%` } })),
      )
  },
}

const clock = ref('10:24:36')
let clockTimer
let pollTimer
let monitorTimer
let socketReconnectTimer
let simulationSocket
let loopTruckAnimationFrame = 0
let lastLoopTruckAnimationAt = 0
let shouldReconnectSocket = true

const dashboardData = ref(null)
const loopData = ref(null)
const monitorData = ref(null)
const resultsData = ref(null)
const apiError = ref('')
const backendConnected = ref(false)
const webSocketConnected = ref(false)
const lastCommandMessage = ref('')
const isSavingConfig = ref(false)
const weatherMode = ref('')
const communicationEventId = ref('')
const selectedMotionVehicleId = ref('MT-02')

const rainParticles = Array.from({ length: 68 }, (_, index) => ({
  id: `rain-${index}`,
  left: (index * 37) % 100,
  delay: ((index * 11) % 23) / 10,
  duration: 0.85 + ((index * 7) % 8) / 20,
  opacity: 0.34 + ((index * 5) % 6) / 10,
}))

const snowParticles = Array.from({ length: 42 }, (_, index) => ({
  id: `snow-${index}`,
  left: (index * 29) % 100,
  delay: ((index * 13) % 31) / 10,
  duration: 3.4 + ((index * 5) % 12) / 10,
  opacity: 0.42 + ((index * 3) % 5) / 10,
}))

const defaultConfig = () => ({
  duration_seconds: 120,
  time_step_seconds: 0.05,
  acceleration_ratio: 1,
  loop_cycle_ms: 100,
  truck_count: 15,
  max_speed_kmh: 30,
  rated_payload_ton: 90,
  empty_weight_ton: 55,
  truck_length_m: 9.2,
  truck_width_m: 3.4,
  max_acceleration_mps2: 0.8,
  max_deceleration_mps2: 3.5,
  turning_radius_m: 12,
  battery_capacity_kwh: 620,
  energy_consumption_kwh_per_km: 7.5,
  load_factor_percent: 80,
  min_time_headway_seconds: 2,
  min_follow_distance_m: 10,
  communication_latency_ms: 50,
  packet_loss_percent: 1,
  uplink_bandwidth_mbps: 120,
  downlink_bandwidth_mbps: 80,
  jitter_ms: 5,
  reliability_percent: 99.5,
  base_station_count: 3,
  edge_compute_latency_ms: 8,
  sensing_update_hz: 20,
  positioning_error_m: 0.15,
  fusion_confidence_percent: 96,
  loading_service_seconds: 30,
  unloading_service_seconds: 30,
  weak_coverage_latency_threshold_ms: 80,
  emergency_cycle_ms: 50,
  adaptive_cycle_max_ms: 220,
  active_control_ratio_percent: 62,
  passive_control_ratio_percent: 38,
  local_decision_enabled: true,
  collision_risk_threshold_percent: 18,
  queue_release_headway_m: 35,
  follow_distance_strategy: 'slow_down_then_stop',
  controller_gain: 0.65,
  control_strategy: 'hybrid_adaptive',
  active_passive_switch: 'adaptive',
  scene_width_m: 480,
  scene_height_m: 320,
  route_length_km: 6,
  task_count: 12,
  loading_station_capacity: 1,
  unloading_station_capacity: 1,
  weather: 'clear',
  road_condition: 'dry',
  priority_mode: 'safety_first',
})

const configForm = ref(defaultConfig())

onMounted(() => {
  clockTimer = window.setInterval(() => {
    const now = new Date()
    clock.value = now.toLocaleTimeString('zh-CN', {
      hour12: false,
      hour: '2-digit',
      minute: '2-digit',
      second: '2-digit',
    })
  }, 1000)
  loadBackendState()
  monitorTimer = window.setInterval(loadMonitorState, 3000)
  pollTimer = window.setInterval(() => {
    if (!webSocketConnected.value) loadBackendState()
  }, 3000)
  connectSimulationSocket()
  loopTruckAnimationFrame = window.requestAnimationFrame(animateLoopTruckInterpolation)
})

onBeforeUnmount(() => {
  shouldReconnectSocket = false
  window.clearInterval(clockTimer)
  window.clearInterval(pollTimer)
  window.clearInterval(monitorTimer)
  window.clearTimeout(socketReconnectTimer)
  simulationSocket?.close()
  window.cancelAnimationFrame(loopTruckAnimationFrame)
})

const activeView = ref('dispatch')
const contactUrl = 'https://space.bilibili.com/675307549?spm_id_from=333.1007.0.0'

const topTabs = [
  { id: 'dispatch', label: '闭环调度中心' },
  { id: 'scene', label: '仿真场景', order: '1' },
  { id: 'motion', label: '车辆运动', order: '2' },
  { id: 'params', label: '参数配置', order: '3' },
  { id: 'monitor', label: '状态监控', order: '4' },
  { id: 'results', label: '结果分析', order: '5' },
]

const parameterTabs = [
  { id: 'base', label: '仿真基础参数' },
  { id: 'trucks', label: '矿卡参数' },
  { id: 'communication', label: '通信参数' },
  { id: 'control', label: '控制策略参数' },
  { id: 'scenario', label: '场景任务与设置' },
]

const strategyLabels = {
  hybrid_adaptive: '主动-被动协同',
  passive_centralized: '基站集中控制',
  local_active: '车端主动控制',
}

const switchLabels = {
  adaptive: '稳定态自适应',
  fixed: '固定周期',
  emergency_first: '异常优先',
}

const followDistanceStrategyLabels = {
  slow_down: '近距减速管控',
  stop: '近距停车管控',
  slow_down_then_stop: '先减速后停车',
}

const weatherLabels = {
  clear: '晴天',
  rain: '雨天',
  fog: '雾天',
  snow: '雪天',
}

const roadConditionLabels = {
  dry: '干燥矿区主路',
  wet: '湿滑道路',
  gravel: '碎石坡道',
  muddy: '泥泞重载路段',
}

const priorityModeLabels = {
  safety_first: '安全优先',
  throughput_first: '效率优先',
  balanced: '均衡调度',
}

const fallbackCapacityStats = [
  { label: '总车辆', value: 15, tone: 'cyan-text', boxTone: 'total' },
  { label: '运行中', value: 11, tone: 'success-text', boxTone: 'running' },
  { label: '预警', value: 3, tone: 'warn-text', boxTone: 'warning' },
  { label: '停运', value: 1, tone: 'danger-text', boxTone: 'stopped' },
]

const fallbackVehicles = [
  { id: 'MT-01', speed: '26.4 km/h', battery: 83, eta: '2分14秒', status: '运行中', from: '出发点', to: '装载点', tone: 'blue' },
  { id: 'MT-02', speed: '25.0 km/h', battery: 81, eta: '1分52秒', status: '运行中', from: '装载点', to: '卸载点', tone: 'blue' },
  { id: 'MT-03', speed: '18.6 km/h', battery: 72, eta: '1分43秒', status: '预警', from: '卸载点', to: '出发点', tone: 'warn' },
  { id: 'MT-04', speed: '22.6 km/h', battery: 45, eta: '2分08秒', status: '运行中', from: '装载点', to: '卸载点', tone: 'blue' },
  { id: 'MT-05', speed: '27.8 km/h', battery: 86, eta: '1分36秒', status: '运行中', from: '出发点', to: '装载点', tone: 'blue' },
]

const legendItems = [
  { label: '运行中', tone: 'blue' },
  { label: '预警', tone: 'yellow' },
  { label: '风险', tone: 'red' },
  { label: '停运', tone: 'gray' },
  { label: '出发点', tone: 'blue' },
  { label: '装载点', tone: 'orange' },
  { label: '卸载点', tone: 'red' },
  { label: '5G基站', tone: 'green' },
]

const fallbackLoopPath =
  'M 898.3 320.0 L 912.8 337.7 L 925.0 354.9 L 934.1 371.2 L 939.1 386.0 L 939.5 399.0 L 935.1 410.0 L 925.9 418.7 L 912.2 425.2 L 894.6 429.5 L 873.8 431.9 L 850.5 432.6 L 825.5 432.2 L 799.1 431.1 L 771.9 429.8 L 744.2 428.7 L 715.9 428.3 L 687.1 429.1 L 657.9 431.2 L 628.2 434.9 L 598.2 440.1 L 568.2 446.7 L 538.6 454.6 L 509.8 463.4 L 482.4 472.6 L 456.9 481.7 L 433.9 490.3 L 413.3 497.7 L 395.4 503.6 L 379.6 507.4 L 365.7 509.0 L 352.8 507.9 L 340.0 504.3 L 326.6 498.0 L 311.7 489.4 L 294.9 478.6 L 275.9 466.1 L 254.8 452.3 L 232.1 437.6 L 208.6 422.6 L 185.3 407.7 L 163.2 393.3 L 143.6 379.8 L 127.4 367.2 L 115.4 355.8 L 107.9 345.4 L 105.0 336.0 L 106.4 327.3 L 111.5 319.0 L 119.6 310.8 L 129.6 302.2 L 140.7 292.9 L 152.1 282.6 L 163.4 270.9 L 174.1 257.8 L 184.3 243.2 L 194.1 227.2 L 204.0 210.0 L 214.4 191.8 L 225.8 173.2 L 238.5 154.6 L 252.9 136.6 L 268.9 119.6 L 286.4 104.4 L 305.2 91.3 L 325.0 80.9 L 345.3 73.4 L 365.8 69.0 L 386.3 67.7 L 406.8 69.5 L 427.4 74.1 L 448.4 81.3 L 470.1 90.5 L 492.8 101.3 L 516.9 113.0 L 542.5 125.3 L 569.6 137.4 L 598.0 149.1 L 627.1 159.9 L 656.3 169.5 L 684.7 177.9 L 711.7 185.0 L 736.5 191.0 L 758.5 196.0 L 777.6 200.3 L 793.6 204.5 L 807.1 208.8 L 818.5 213.6 L 828.6 219.4 L 838.3 226.4 L 848.2 235.0 L 859.1 245.1 L 871.1 256.9 L 884.4 270.1 L 898.5 284.7 L 912.7 300.1 Z'

const fallbackReroutePath = 'M 398.8 491.7 L 320.9 473.6 L 223.8 410.1 L 153.3 336.4'

const loopArrows = [
  { x: 940, y: 397, angle: 97 },
  { x: 882, y: 431, angle: 175 },
  { x: 622, y: 436, angle: 171 },
  { x: 383, y: 507, angle: 169 },
  { x: 223, y: 432, angle: -148 },
  { x: 112, y: 319, angle: -49 },
  { x: 210, y: 199, angle: -60 },
  { x: 370, y: 68, angle: -5 },
  { x: 592, y: 147, angle: 22 },
  { x: 812, y: 211, angle: 23 },
]

const fallbackLoopNodes = [
  { name: '出发点', x: 139, y: 377, tone: 'start' },
  { name: '停车区', x: 250, y: 432, tone: 'park' },
  { name: '装载点', x: 527, y: 118, tone: 'load' },
  { name: '卸载点', x: 886, y: 272, tone: 'unload' },
  { name: '5G基站', x: 452, y: 410, tone: 'station' },
]

const fallbackLoopTrucks = [
  { id: 'MT-01', x: 318, y: 124, angle: -12, labelX: 218, labelY: 60, tone: 'normal', status: '运行中', speed: '26.4km/h', action: '保持车距', next: '出发点 → 装载点' },
  { id: 'MT-02', x: 496, y: 108, angle: 4, labelX: 536, labelY: 44, tone: 'normal', status: '运行中', speed: '25.0km/h', action: '排队进场', next: '装载点前等待' },
  { id: 'MT-03', x: 664, y: 132, angle: 24, labelX: 704, labelY: 76, tone: 'warn', status: '预警', speed: '18.6km/h', action: '通信降速', next: '重点路段通过' },
  { id: 'MT-04', x: 842, y: 284, angle: 88, labelX: 802, labelY: 318, tone: 'normal', status: '运行中', speed: '22.6km/h', action: '保持车距', next: '装载点 → 卸载点' },
  { id: 'MT-05', x: 770, y: 406, angle: 150, labelX: 632, labelY: 456, tone: 'reroute', status: '绕行', speed: '21.8km/h', action: '重新编队', next: '绕过封闭路段' },
  { id: 'MT-06', x: 596, y: 476, angle: 184, labelX: 436, labelY: 470, tone: 'normal', status: '运行中', speed: '23.1km/h', action: '跟驰控制', next: '回到停车区' },
  { id: 'MT-07', x: 370, y: 462, angle: 202, labelX: 260, labelY: 486, tone: 'stop', status: '停车', speed: '0.0km/h', action: '等待放行', next: '安全距离恢复' },
  { id: 'MT-08', x: 188, y: 384, angle: 232, labelX: 62, labelY: 374, tone: 'warn', status: '预警', speed: '17.3km/h', action: '后车减速', next: '队列间距过近' },
]

const fallbackLoopControlCards = [
  { label: '闭环周期', value: '100 → 50 ms', desc: '异常段动态加密调度' },
  { label: '安全车距', value: '≥ 30 m', desc: '后车减速 / 停车保持' },
  { label: '跟驰策略', value: '先减速', desc: '减速 · 近距触发' },
  { label: '队列控制', value: '装载3 · 卸载2', desc: '站点入口按序放行' },
  { label: '平均时延', value: '96.5 ms', desc: '丢包率 1.0%' },
]

const fallbackAlerts = [
  { id: 'MT-03', text: '预估延迟超过120秒', time: '10:23:58', tone: 'warn' },
  { id: 'MT-08', text: '与前车距离过近', time: '10:23:41', tone: 'warn' },
  { id: '通信', text: '通信延迟偏高（5G基站-北区）', time: '10:23:30', tone: 'warn' },
]

const fallbackKeyMetrics = [
  { label: '平均速度', value: '23.7', unit: 'km/h' },
  { label: '当前安全车距', value: '30.5', unit: 'm' },
  { label: '当前闭环周期', value: '80', unit: 'ms' },
  { label: '在线车辆', value: '7 / 10', unit: '' },
  { label: '运行里程', value: '558.4', unit: 'km' },
  { label: '网络健康度', value: '95.2', unit: '%' },
]

const quickActions = [
  { label: '循环配置', icon: Settings, tone: '', command: 'config' },
  { label: '开始仿真', icon: Play, tone: 'success', command: 'start' },
  { label: '暂停仿真', icon: Pause, tone: 'warn', command: 'pause' },
  { label: '通信干扰', icon: Radio, tone: '', command: 'communication' },
  { label: '车辆召回', icon: ShieldCheck, tone: '', command: 'resume' },
  { label: '导出报告', icon: Download, tone: '', command: 'report' },
]

const fallbackEventRows = [
  { time: '10:23:58', level: '预警', levelTone: 'warn', type: '延迟预警', content: 'MT-03 预计延迟 137 秒，可能影响后续调度', object: 'MT-03', status: '未恢复', statusTone: 'danger-text' },
  { time: '10:23:41', level: '预警', levelTone: 'warn', type: '安全预警', content: 'MT-08 与前车距离 18.6 m，低于安全距离阈值', object: 'MT-08', status: '未恢复', statusTone: 'danger-text' },
  { time: '10:23:30', level: '信息', levelTone: 'info', type: '通信告警', content: '5G基站-北区网络延迟偏高，建议优化网络配置', object: '5G基站-北区', status: '已恢复', statusTone: 'success-text' },
  { time: '10:23:12', level: '信息', levelTone: 'info', type: '任务下发', content: '任务 T002-101 已下发至 MT-06：装载点 → 卸载点', object: 'MT-06', status: '已完成', statusTone: 'success-text' },
]

const fallbackMotionVehicles = [
  { id: 'MT-01', speed: '26.4 km/h', speedValue: '26.4', battery: 83, status: '运行中', statusTone: 'success-text', heading: 128.6, x: 318, y: 124, target: '装载点', place: '出发点 → 装载点', acceleration: '0.18', load: 90 },
  { id: 'MT-02', speed: '25.0 km/h', speedValue: '25.0', battery: 81, status: '运行中', statusTone: 'success-text', heading: 4, x: 496, y: 108, target: '卸载点', place: '装载点 → 卸载点', acceleration: '0.16', load: 90 },
  { id: 'MT-03', speed: '18.6 km/h', speedValue: '18.6', battery: 72, status: '预警', statusTone: 'warn-text', heading: 24, x: 664, y: 132, target: '出发点', place: '管控路段', acceleration: '-0.08', load: 90 },
  { id: 'MT-04', speed: '22.6 km/h', speedValue: '22.6', battery: 45, status: '运行中', statusTone: 'success-text', heading: 88, x: 842, y: 284, target: '卸载点', place: '装载点 → 卸载点', acceleration: '0.10', load: 90 },
]

const fallbackTimelineRows = [
  { time: '10:24:36', place: '矿坑中部西侧道路', speed: '26.4', event: '驶向卸载点' },
  { time: '10:22:36', place: '经过5G基站覆盖区域', speed: '27.8', event: '通过基站覆盖区域' },
  { time: '10:21:12', place: '装载点出口', speed: '18.6', event: '经过装载点' },
  { time: '10:19:45', place: '装载中', speed: '0.0', event: '装载完成' },
]

const fallbackApiRows = [
  { path: '/api/vehicles', latency: '12ms' },
  { path: '/api/status', latency: '9ms' },
  { path: '/api/alarms', latency: '11ms' },
  { path: '/api/control', latency: '13ms' },
  { path: '/api/traffic', latency: '10ms' },
]

const fallbackMonitorLogs = [
  { time: '10:23:58', level: '紧急', levelTone: 'danger', content: '车辆 T003 当前速度 72.8 km/h，超过限速 60 km/h', object: 'T003', status: '未恢复', statusTone: 'danger-text' },
  { time: '10:23:12', level: '重要', levelTone: 'warn', content: '车辆 T001 与边坡节点延迟升高，当前延迟 86 ms', object: 'T001', status: '未恢复', statusTone: 'danger-text' },
  { time: '10:22:41', level: '重要', levelTone: 'warn', content: '车辆 T002 与前车距离 8.6 m，小于安全距离 10 m', object: 'T002', status: '未恢复', statusTone: 'danger-text' },
  { time: '10:21:35', level: '一般', levelTone: 'info', content: '作业区 A 装卸区网络波动，建议调度优化', object: '作业区A', status: '观察中', statusTone: 'warn-text' },
]

const fallbackMonitorVehicles = [
  { id: 'T001', mode: '主动', speed: 28.6, battery: 67, risk: '低', riskTone: 'success' },
  { id: 'T002', mode: '主动', speed: 24.3, battery: 76, risk: '低', riskTone: 'success' },
  { id: 'T003', mode: '被动', speed: 72.8, battery: 92, risk: '高', riskTone: 'danger' },
  { id: 'T004', mode: '主动', speed: 26.7, battery: 68, risk: '中', riskTone: 'warn' },
  { id: 'T005', mode: '被动', speed: 31.2, battery: 54, risk: '中', riskTone: 'warn' },
]

const monitorHealthLabels = {
  ok: '运行正常',
  degraded: '需要关注',
  down: '服务中断',
}

const communicationHealthLabels = {
  ok: '通信良好',
  degraded: '通信波动',
  down: '通信中断',
}

const monitorSnapshot = computed(() => monitorData.value || {})

const monitorSystemOk = computed(() => !monitorSnapshot.value.system_status || monitorSnapshot.value.system_status === 'ok')
const monitorCommunicationOk = computed(() => !monitorSnapshot.value.communication_status || monitorSnapshot.value.communication_status === 'ok')
const monitorSystemCardClass = computed(() => {
  if (!monitorSnapshot.value.system_status || monitorSnapshot.value.system_status === 'ok') return 'ok-card'
  if (monitorSnapshot.value.system_status === 'down') return 'alarm-card'
  return 'warn-card'
})
const monitorSystemText = computed(() => {
  if (monitorSnapshot.value.system_status === 'degraded' && dashboardData.value?.running === false) return '仿真暂停'
  return monitorHealthLabels[monitorSnapshot.value.system_status] || '等待数据'
})
const monitorSystemDescription = computed(() =>
  monitorSystemOk.value ? '系统已稳定运行' : '车辆保持当前闭环状态，可恢复运行',
)
const monitorCommunicationText = computed(
  () => communicationHealthLabels[monitorSnapshot.value.communication_status] || '等待通信数据',
)
const monitorUptimeText = computed(() => formatUptimeSeconds(monitorSnapshot.value.uptime_seconds || 0))
const monitorServiceAvailability = computed(() => formatPercent(monitorSnapshot.value.service_availability_percent, 2))
const monitorAverageLatency = computed(() => formatNumber(monitorSnapshot.value.average_latency_ms, 0))
const monitorPacketLoss = computed(() => formatPercent(monitorSnapshot.value.packet_loss_percent, 2))
const monitorBandwidthUsage = computed(() => formatPercent(monitorSnapshot.value.bandwidth_usage_percent, 0))
const monitorOnlineCount = computed(() => Number(monitorSnapshot.value.online_vehicles ?? vehicles.value.length ?? 0))
const monitorTotalCount = computed(() => Number(monitorSnapshot.value.total_vehicles ?? configForm.value.truck_count ?? 0))
const monitorOnlineRate = computed(() => formatPercent(monitorOnlineCount.value / Math.max(1, monitorTotalCount.value) * 100, 2))
const monitorAlarmCount = computed(() => Number(monitorSnapshot.value.alarm_count ?? alerts.value.length ?? 0))
const monitorApiSuccessRate = computed(() => formatPercent(monitorSnapshot.value.api_success_rate_percent, 2))
const monitorWebsocketConnections = computed(() => Number(monitorSnapshot.value.websocket_connections ?? 0))
const monitorWebsocketPeak = computed(() =>
  Number(monitorSnapshot.value.websocket_peak_connections ?? monitorWebsocketConnections.value),
)
const monitorHeartbeatRate = computed(() =>
  formatPercent(monitorSnapshot.value.websocket_heartbeat_success_percent ?? 100, 2),
)
const monitorPushInterval = computed(() => Number(monitorSnapshot.value.websocket_push_interval_ms ?? 150))

const monitorResourceGauges = computed(() => {
  const bsAccessReduction = Number(monitorSnapshot.value.bs_access_reduction_percent ?? loopSnapshot.value?.control?.bs_access_reduction_percent ?? 0)
  const edgeUsage = Number(monitorSnapshot.value.edge_compute_usage_percent ?? 0)
  return [
    {
      label: '基站访问节省',
      value: formatPercent(bsAccessReduction, 1),
      gauge: clampPercent(bsAccessReduction),
    },
    {
      label: '边缘计算占用',
      value: formatPercent(edgeUsage, 1),
      gauge: clampPercent(edgeUsage),
    },
  ]
})

const monitorResourceRows = computed(() => {
  const activePercent = Number(monitorSnapshot.value.active_control_percent ?? 0)
  const stabilityMargin = Number(monitorSnapshot.value.stability_margin_percent ?? loopSnapshot.value?.control?.stability_margin_percent ?? 0)
  return [
    { label: '主动控制占比', value: formatPercent(activePercent, 1), tone: activePercent > 0 ? 'success-text' : 'warn-text' },
    { label: '稳定裕度', value: formatPercent(stabilityMargin, 1), tone: stabilityTone(stabilityMargin) },
  ]
})

const monitorTrendLabels = computed(() => {
  const length = Math.max(
    monitorSnapshot.value.latency_trend_ms?.length || 0,
    monitorSnapshot.value.packet_loss_trend_percent?.length || 0,
    7,
  )
  return buildTrendLabels(length)
})

const apiRows = computed(() => {
  const services = monitorSnapshot.value.api_services
  if (services?.length) {
    return services.map((service) => ({
      path: service.path,
      status: service.status_code,
      latency: `${formatNumber(service.latency_ms, 0)}ms`,
      health: service.health,
    }))
  }
  const latency = `${monitorAverageLatency.value}ms`
  return fallbackApiRows.map((row) => ({ ...row, status: 200, latency, health: 'ok' }))
})

const monitorLogs = computed(() => {
  const rows = dashboardData.value?.events
  if (!rows?.length) return fallbackMonitorLogs
  return rows.slice(0, 4).map((row) => ({
    time: row.time,
    level: levelLabels[row.level] || row.level,
    levelTone: row.level === 'risk' ? 'danger' : row.level === 'warning' ? 'warn' : 'info',
    content: row.content,
    object: row.object_id,
    status: row.status,
    statusTone: row.status?.includes('恢复') ? 'success-text' : row.level === 'info' ? 'warn-text' : 'danger-text',
  }))
})

const monitorVehicles = computed(() => {
  const rows = dashboardData.value?.vehicles
  if (!rows?.length) return fallbackMonitorVehicles
  return rows.map((vehicle) => {
    const risk = vehicleRiskLevel(vehicle)
    return {
      id: vehicle.id,
      mode: controlModeLabels[vehicle.control_mode] || vehicle.control_mode || '主动本地',
      speed: Number(vehicle.speed_kmh || 0).toFixed(1),
      battery: vehicle.battery_percent,
      connection: vehicle.communication_quality_percent >= 70 ? '在线' : '弱连接',
      connectionTone: vehicle.communication_quality_percent >= 70 ? 'success-text' : 'warn-text',
      risk: risk.label,
      riskTone: risk.tone,
    }
  })
})

const fallbackInputOverviewRows = [
  { label: '矿卡数量', value: '15辆' },
  { label: '最大速度', value: '30 km/h' },
  { label: '最小跟车距离', value: '10 m' },
  { label: '最小时距', value: '2 s' },
  { label: '常规闭环周期', value: '100 ms' },
  { label: '应急闭环周期', value: '50 ms' },
  { label: '稳定态最大周期', value: '220 ms' },
  { label: '空口时延', value: '50 ms' },
  { label: '丢包率', value: '1%' },
  { label: '感知频率', value: '20 Hz' },
]

const fallbackDerivedPreviewRows = [
  { label: '理论安全车距', value: '30.5 m' },
  { label: '感知周期', value: '50 ms' },
  { label: '预计平均闭环时延', value: '96.5 ms' },
  { label: '稳定态闭环周期上限', value: '220 ms' },
  { label: '预计基站访问频率', value: '12.5 次/s' },
]

const fallbackResultSummary = [
  { label: '闭环时延', unit: 'ms', value: '42.7', change: '↓ 23.6%', good: true, icon: Gauge, spark: [54, 68, 58, 62, 49, 61, 45, 42] },
  { label: '吞吐量', unit: 'Mbps', value: '83.6', change: '↑ 28.4%', good: true, icon: Radio, spark: [48, 54, 58, 53, 62, 65, 60, 78] },
  { label: '碰撞率', unit: '次/公里', value: '0.12', change: '↓ 71.4%', good: true, icon: ShieldCheck, spark: [84, 76, 70, 63, 52, 48, 42, 36] },
  { label: '平均速度', unit: 'km/h', value: '27.7', change: '↑ 12.9%', good: true, icon: Activity, spark: [42, 45, 51, 48, 46, 54, 56, 68] },
  { label: '任务完成率', unit: '%', value: '96.8', change: '↑ 8.7%', good: true, icon: CircleCheck, spark: [62, 64, 60, 70, 71, 75, 80, 88] },
  { label: '通信成功率', unit: '%', value: '98.6', change: '↑ 3.1%', good: true, icon: Wifi, spark: [72, 74, 73, 76, 79, 82, 84, 88] },
]

const fallbackConclusions = [
  '自适应方案相比基线方案，闭环时延降低 23.6%，满足 <50ms 的实时性需求。',
  '吞吐量提升 28.4%，通信成功率提升 3.1%，网络资源利用更高效。',
  '碰撞率降低 71.4%，主动安全策略与多源感知融合效果显著。',
  '平均速度提升 12.9%，在保证安全的同时提升了运行效率。',
  '任务完成率达到 96.8%，各类任务执行稳定可靠。',
]

const fallbackComparisonRows = [
  { scheme: '基线方案', latency: '55.8', throughput: '65.1', risk: '0.42', speed: '24.5', completion: '89.1', communication: '95.5' },
  { scheme: '通感算控智一体化方案', latency: '42.7', throughput: '83.6', risk: '0.12', speed: '27.7', completion: '96.8', communication: '98.6' },
]

const actionLabels = {
  keep_distance: '保持车距',
  slow_down: '减速管控',
  stop: '停车管控',
  reroute: '绕行',
  requeue: '重新排队',
  resume: '恢复运行',
  overtake: '外侧超车',
}

const compactActionLabels = {
  keep_distance: '跟驰',
  slow_down: '减速',
  stop: '停车',
  reroute: '绕行',
  requeue: '排队',
  resume: '恢复',
  overtake: '超车',
}

const controlModeLabels = {
  active_local: '主动本地',
  passive_plc: '基站校正',
}

const levelLabels = {
  risk: '风险',
  warning: '预警',
  info: '信息',
}

const resultIconMap = {
  闭环时延: Gauge,
  吞吐量: Radio,
  碰撞风险: ShieldCheck,
  碰撞率: ShieldCheck,
  平均速度: Activity,
  任务完成率: CircleCheck,
  通信成功率: Wifi,
}

const loopSnapshot = computed(() => loopData.value || dashboardData.value?.loop || null)
const simulationRunning = computed(() => Boolean(dashboardData.value?.running ?? loopSnapshot.value?.running ?? false))
const simulationStatusText = computed(() => {
  if (!backendConnected.value) return '等待后端'
  return simulationRunning.value ? '仿真运行中' : '仿真暂停中'
})

const capacityStats = computed(() => {
  const capacity = dashboardData.value?.capacity
  if (!capacity) return fallbackCapacityStats
  return [
    { label: '总车辆', value: capacity.total, tone: 'cyan-text', boxTone: 'total' },
    { label: '运行中', value: capacity.running, tone: 'success-text', boxTone: 'running' },
    { label: '预警', value: capacity.warning, tone: 'warn-text', boxTone: 'warning' },
    { label: '停运', value: capacity.stopped, tone: 'danger-text', boxTone: 'stopped' },
  ]
})

const vehicles = computed(() => {
  const items = dashboardData.value?.vehicles
  if (!items?.length) return fallbackVehicles
  return items.map((vehicle) => ({
    id: vehicle.id,
    speed: `${Number(vehicle.speed_kmh).toFixed(1)} km/h`,
    battery: vehicle.battery_percent,
    eta: formatEta(vehicle.eta_seconds),
    status: vehicle.status_label,
    from: vehicle.from_node,
    to: vehicle.to_node,
    tone: vehicleCardTone(vehicle.state),
  }))
})

const loopPath = computed(() => loopSnapshot.value?.route_path || fallbackLoopPath)
const reroutePath = computed(() => loopSnapshot.value?.reroute_path || fallbackReroutePath)

const loopNodes = computed(() => {
  const nodes = loopSnapshot.value?.nodes
  if (!nodes?.length) return fallbackLoopNodes
  return nodes.map((node) => ({
    name: node.name,
    x: node.x,
    y: node.y,
    tone: nodeTone(node.node_type),
  }))
})

const dispatchLoopNodes = computed(() => loopNodes.value
  .filter((node) => node.tone !== 'park')
  .map((node) => (node.tone === 'station' ? { ...node, x: 500, y: 280 } : node)))

const eventZones = computed(() => {
  const zones = loopSnapshot.value?.event_zones?.filter(
    (zone) => zone.active && zone.zone_type !== 'road_closed' && zone.zone_type !== 'weak_coverage',
  )
  if (!zones?.length) return []
  return zones.map((zone) => {
    const radius = zone.radius_m || 52
    const shape = zone.zone_type === 'loading_congestion' ? 'circle' : 'rect'
    return {
      id: zone.id,
      type: zone.zone_type,
      label: zone.label,
      x: zone.x,
      y: zone.y,
      radius,
      shape,
      tone: eventZoneTone(zone.zone_type),
      labelY: shape === 'circle' ? -radius - 8 : -32,
    }
  })
})

const sceneEventZones = computed(() => eventZones.value.filter((zone) => !isUnloadCongestionZone(zone)))

const dispatchEventZones = computed(() => eventZones.value.filter((zone) => !isUnloadCongestionZone(zone)))

const activeCommunicationInterferenceEvents = computed(() => {
  const zones = loopSnapshot.value?.event_zones || []
  return zones.filter((zone) => zone.active && zone.zone_type === 'weak_coverage' && zone.label.includes('干扰'))
})

const hasCommunicationInterference = computed(
  () => activeCommunicationInterferenceEvents.value.length > 0 || Boolean(communicationEventId.value),
)

const sceneWeather = computed(() => {
  if (weatherMode.value) return weatherMode.value
  return activeCommunicationInterferenceEvents.value.length ? 'rain' : ''
})

const weatherParticles = computed(() => (sceneWeather.value === 'snow' ? snowParticles : rainParticles))
const loopTruckScale = 0.46
const defaultLoopZoom = 1.03
const loopZoom = ref(defaultLoopZoom)
const loopZoomCenter = { x: 500, y: 275 }
const animatedLoopTrucks = ref([])

const loopViewportTransform = computed(() => {
  const zoom = loopZoom.value.toFixed(3)
  return `translate(${loopZoomCenter.x} ${loopZoomCenter.y}) scale(${zoom}) translate(${-loopZoomCenter.x} ${-loopZoomCenter.y})`
})

const loopTrucks = computed(() => {
  const trucks = loopSnapshot.value?.trucks?.length ? loopSnapshot.value.trucks : fallbackLoopTrucks
  const mappedTrucks = trucks.map((truck) => ({
    id: truck.id,
    x: truck.x,
    y: truck.y,
    displayX: truck.display_x ?? truck.x,
    displayY: truck.display_y ?? truck.y,
    angle: truck.heading_deg ?? truck.angle ?? 0,
    labelX: truck.label_x ?? truck.labelX ?? Math.max(20, Math.min(844, truck.x - 72)),
    labelY: truck.label_y ?? truck.labelY ?? Math.max(24, Math.min(490, truck.y - 70)),
    lane: truck.lane || 'inner',
    controlMode: truck.control_mode || 'active_local',
    controlText: controlModeLabels[truck.control_mode] || '主动本地',
    frontDistance: Number(truck.front_distance_m ?? 0),
    collisionProbability: Number(truck.collision_probability_percent ?? 0),
    gapText: `前距 ${Number(truck.front_distance_m ?? 0).toFixed(0)}m`,
    tone: loopTruckTone(truck.state),
    status: truck.status || stateLabel(truck.state),
    speed: truck.speed || `${Number(truck.speed_kmh || 0).toFixed(1)}km/h`,
    action: actionLabels[truck.action] || truck.action,
    next: truck.next_step || truck.next,
  }))
  return calibrateLoopDisplayTrucks(
    mappedTrucks,
    loopPath.value,
    Number(configForm.value.route_length_km || 6),
    Number(loopSnapshot.value?.control?.safe_distance_m || 0),
    loopTruckScale,
  )
})

watch(
  loopTrucks,
  (targets) => {
    const currentById = new Map(animatedLoopTrucks.value.map((truck) => [truck.id, truck]))
    animatedLoopTrucks.value = targets.map((target) => {
      const current = currentById.get(target.id)
      if (!current) return { ...target }
      return {
        ...target,
        displayX: current.displayX,
        displayY: current.displayY,
        labelX: current.labelX,
        labelY: current.labelY,
        angle: current.angle,
      }
    })
  },
  { deep: true, immediate: true },
)

const visibleLoopTrucks = computed(() => animatedLoopTrucks.value.filter((truck) => !dispatchStationForTruck(truck)))

const dispatchStationCounts = computed(() => {
  const counts = { load: 0, unload: 0 }
  loopTrucks.value.forEach((truck) => {
    const stationTone = dispatchStationForTruck(truck)
    if (stationTone) counts[stationTone] += 1
  })
  return counts
})

const motionVehicles = computed(() => {
  const vehicleMap = new Map(vehicles.value.map((vehicle) => [vehicle.id, vehicle]))
  const trucks = loopTrucks.value.length ? loopTrucks.value : fallbackLoopTrucks
  return trucks.map((truck, index) => {
    const vehicle = vehicleMap.get(truck.id)
    const speedValue = parseSpeedValue(truck.speed)
    const statusTone = truck.tone === 'danger'
      ? 'danger-text'
      : truck.tone === 'warn'
        ? 'warn-text'
        : truck.tone === 'stop'
          ? ''
          : 'success-text'
    return {
      id: truck.id,
      speed: `${speedValue} km/h`,
      speedValue,
      battery: vehicle?.battery ?? fallbackMotionVehicles[index % fallbackMotionVehicles.length]?.battery ?? 80,
      status: truck.status,
      statusTone,
      heading: Number(truck.angle || 0).toFixed(1),
      x: truck.x,
      y: truck.y,
      target: vehicle?.to || extractTarget(truck.next),
      place: vehicle ? `${vehicle.from} → ${vehicle.to}` : truck.next,
      acceleration: accelerationForTruck(truck),
      load: truck.tone === 'normal' || truck.tone === 'warn' ? 90 : 0,
    }
  })
})

const selectedMotionVehicle = computed(() => (
  motionVehicles.value.find((vehicle) => vehicle.id === selectedMotionVehicleId.value)
  || motionVehicles.value[0]
  || fallbackMotionVehicles[0]
))

const motionGaugeMarks = [0, 20, 40, 60, 80, 100]

const motionSpeedRatio = computed(() => {
  const speedValue = Number(selectedMotionVehicle.value?.speedValue || 0)
  return Math.max(0, Math.min(1, speedValue / 100))
})

const motionGaugeAngle = computed(() => `${(-120 + motionSpeedRatio.value * 240).toFixed(2)}deg`)

const playbackMarks = computed(() => ['10:14:36', '10:19:36', clock.value, '10:29:36', '10:34:36'])

function gaugeMarkStyle(mark) {
  const angle = -120 + (Number(mark) / 100) * 240
  const radius = 86
  const radians = angle * Math.PI / 180
  return {
    left: `calc(50% + ${(Math.cos(radians) * radius).toFixed(1)}px)`,
    top: `calc(50% + ${(Math.sin(radians) * radius).toFixed(1)}px)`,
  }
}

watch(
  () => motionVehicles.value.map((vehicle) => vehicle.id).join(','),
  () => {
    if (!motionVehicles.value.some((vehicle) => vehicle.id === selectedMotionVehicleId.value)) {
      selectedMotionVehicleId.value = motionVehicles.value[0]?.id || fallbackMotionVehicles[0].id
    }
  },
  { immediate: true },
)

const timelineRows = computed(() => {
  const vehicle = selectedMotionVehicle.value
  if (!vehicle) {
    return fallbackTimelineRows.map((row, index) => ({
      ...row,
      heading: row.heading ?? ['128.6', '112.3', '94.1', '85.0'][index] ?? '90.0',
      eventTone: row.eventTone ?? (index < 2 ? 'success-text' : 'warn-text'),
    }))
  }

  const currentHeading = Number(vehicle.heading || 0)
  const statusTone = vehicle.statusTone || 'success-text'
  return [
    {
      time: clock.value,
      place: vehicle.place,
      speed: vehicle.speedValue,
      heading: currentHeading.toFixed(1),
      event: vehicle.status,
      eventTone: statusTone,
    },
    {
      time: '10:22:36',
      place: vehicle.target === '装载点' ? '接近装载点待装区' : '经过5G基站覆盖区',
      speed: Math.max(0, Number(vehicle.speedValue) - 1.4).toFixed(1),
      heading: Math.max(0, currentHeading - 16.3).toFixed(1),
      event: vehicle.target === '装载点' ? '减速驶入待装区' : '通过5G基站覆盖区',
      eventTone: 'success-text',
    },
    {
      time: '10:21:12',
      place: '装载点出口',
      speed: Math.max(0, Number(vehicle.speedValue) - 7.8).toFixed(1),
      heading: Math.max(0, currentHeading - 34.5).toFixed(1),
      event: Number(vehicle.acceleration) < 0 ? '执行跟驰减速控制' : '保持队形通过弯道',
      eventTone: Number(vehicle.acceleration) < 0 ? 'warn-text' : 'success-text',
    },
    {
      time: '10:19:45',
      place: '出发点',
      speed: '0.0',
      heading: Math.max(0, currentHeading - 43.6).toFixed(1),
      event: '任务接收',
      eventTone: 'success-text',
    },
  ]
})

const monitorStatusDistribution = computed(() => {
  const sourceVehicles = dashboardData.value?.vehicles || []
  const total = Math.max(sourceVehicles.length || fallbackMonitorVehicles.length, 1)
  const counts = {
    running: 0,
    loading: 0,
    unloading: 0,
    stopped: 0,
    alert: 0,
  }

  if (!sourceVehicles.length) {
    fallbackMonitorVehicles.forEach((vehicle) => {
      if (vehicle.riskTone === 'danger') counts.alert += 1
      else if (vehicle.riskTone === 'warn') counts.loading += 1
      else counts.running += 1
    })
  }

  sourceVehicles.forEach((vehicle) => {
    if (vehicle.state === 'stopped') {
      counts.stopped += 1
      return
    }
    if (vehicle.state === 'risk' || vehicle.state === 'warning') {
      counts.alert += 1
      return
    }
    if (vehicle.state === 'loading_queue') {
      counts.loading += 1
      return
    }
    if (vehicle.state === 'unloading_queue') {
      counts.unloading += 1
      return
    }
    counts.running += 1
  })

  return [
    { key: 'running', label: '运行中', count: counts.running, color: '#27d7f3' },
    { key: 'loading', label: '装载中', count: counts.loading, color: '#3b8dff' },
    { key: 'unloading', label: '卸载中', count: counts.unloading, color: '#f3b244' },
    { key: 'stopped', label: '停止中', count: counts.stopped, color: '#8293ad' },
    { key: 'alert', label: '告警中', count: counts.alert, color: '#ff7a45' },
  ].map((item) => ({
    ...item,
    percent: Math.round(item.count / total * 100),
  }))
})

const monitorStatusTotal = computed(() =>
  monitorStatusDistribution.value.reduce((sum, item) => sum + item.count, 0),
)

const monitorStatusRingStyle = computed(() => {
  const total = Math.max(monitorStatusTotal.value, 1)
  let offset = 0
  const segments = monitorStatusDistribution.value.map((item) => {
    const start = (offset / total) * 360
    offset += item.count
    const end = (offset / total) * 360
    return `${item.color} ${start.toFixed(2)}deg ${end.toFixed(2)}deg`
  })
  return {
    background: `conic-gradient(${segments.join(', ')})`,
  }
})

const loopControlCards = computed(() => {
  const control = loopSnapshot.value?.control
  if (!control) return fallbackLoopControlCards
  const queues = control.queue_control || []
  const loading = queues.find((item) => item.node.includes('装载'))
  const unloading = queues.find((item) => item.node.includes('卸载'))
  const interactionFrequency = Number(control.interaction_frequency_hz || 0).toFixed(1)
  const stabilityMargin = Number(control.stability_margin_percent || 0).toFixed(1)
  const currentFollowAction = compactActionLabels[control.current_follow_action] || compactActionLabels.keep_distance
  const emergencyDistance = Number(control.emergency_stop_distance_m ?? configForm.value.min_follow_distance_m ?? 10).toFixed(0)
  const averageLatency = Number(control.communication_latency_ms ?? monitorSnapshot.value.average_latency_ms ?? 0).toFixed(1)
  const packetLoss = Number(configForm.value.packet_loss_percent ?? monitorSnapshot.value.packet_loss_percent ?? 0).toFixed(1)
  return [
    { label: '闭环周期', value: `${control.normal_cycle_ms} → ${control.cycle_ms} ms`, desc: `${interactionFrequency} Hz 交互` },
    { label: '安全车距', value: `≥ ${Number(control.safe_distance_m).toFixed(0)} m`, desc: `裕度 ${stabilityMargin}%` },
    { label: '跟驰策略', value: '近距降速', desc: `${currentFollowAction} · <${emergencyDistance}m停车` },
    { label: '主/被动控制', value: `${control.active_local_count ?? 0} / ${control.passive_plc_count ?? 0} 辆`, desc: '本地决策 / PLC 接管' },
    { label: '队列控制', value: `装载${loading?.queue_length ?? 0} · 卸载${unloading?.queue_length ?? 0}`, desc: '站点入口按序放行' },
    { label: '平均时延', value: `${averageLatency} ms`, desc: `丢包率 ${packetLoss}%` },
  ]
})

const alerts = computed(() => {
  const items = dashboardData.value?.alerts
  if (!items?.length) return fallbackAlerts
  return items.map((alert) => ({
    id: alert.id || `${alert.object_id}-${alert.time}`,
    object: alert.object_id,
    text: alert.message,
    time: alert.time,
    tone: alert.level === 'risk' ? 'danger' : alert.level === 'warning' ? 'warn' : 'info',
  }))
})

const keyMetrics = computed(() => {
  const items = dashboardData.value?.key_metrics
  if (!items?.length) return fallbackKeyMetrics
  return items.map((item) => ({
    label: item.label,
    value: String(item.value),
    unit: item.unit || '',
  }))
})

const eventRows = computed(() => {
  const rows = dashboardData.value?.events
  if (!rows?.length) return fallbackEventRows
  return rows.map((row) => ({
    time: row.time,
    level: levelLabels[row.level] || row.level,
    levelTone: row.level === 'risk' ? 'danger' : row.level === 'warning' ? 'warn' : 'info',
    type: row.event_type,
    content: row.content,
    object: row.object_id,
    status: row.status,
    statusTone: row.status.includes('未') ? 'danger-text' : row.status.includes('执行') ? 'warn-text' : 'success-text',
  }))
})

const inputOverviewRows = computed(() => {
  const config = configForm.value
  if (!config) return fallbackInputOverviewRows
  return [
    { label: '矿卡数量', value: `${config.truck_count}辆` },
    { label: '最大速度', value: `${formatNumber(config.max_speed_kmh, 0)} km/h` },
    { label: '最小跟车距离', value: `${formatNumber(config.min_follow_distance_m, 0)} m` },
    { label: '最小时距', value: `${formatNumber(config.min_time_headway_seconds, 1)} s` },
    { label: '常规闭环周期', value: `${config.loop_cycle_ms} ms` },
    { label: '应急闭环周期', value: `${config.emergency_cycle_ms} ms` },
    { label: '稳定态最大周期', value: `${config.adaptive_cycle_max_ms} ms` },
    { label: '空口时延', value: `${config.communication_latency_ms} ms` },
    { label: '丢包率', value: `${formatNumber(config.packet_loss_percent, 1)}%` },
    { label: '感知频率', value: `${formatNumber(config.sensing_update_hz, 0)} Hz` },
  ]
})

const derivedPreviewRows = computed(() => {
  const control = loopSnapshot.value?.control
  if (!control) return fallbackDerivedPreviewRows
  const stableUpper = Number(control.cycle_upper_bound_ms || configForm.value.adaptive_cycle_max_ms || 0)
  const accessFrequency = Number(control.interaction_frequency_hz || (1000 / Math.max(Number(control.cycle_ms || 1), 1)))
  return [
    { label: '理论安全车距', value: `${formatNumber(control.safe_distance_m, 1)} m` },
    { label: '感知周期', value: `${formatNumber(control.sensing_period_ms, 0)} ms` },
    { label: '预计平均闭环时延', value: `${formatNumber(control.communication_latency_ms, 1)} ms` },
    { label: '稳定态闭环周期上限', value: `${formatNumber(stableUpper, 0)} ms` },
    { label: '预计基站访问频率', value: `${formatNumber(accessFrequency, 1)} 次/s` },
  ]
})

const resultSummary = computed(() => {
  const summaries = resultsData.value?.summaries
  if (!summaries?.length) return fallbackResultSummary
  return summaries.map((item, index) => {
    const change = Number(item.change_percent)
    const icon = resultIconMap[item.label] || Gauge
    const positive = change >= 0
    const arrow = item.better_when === 'down' ? (positive ? '↓' : '↑') : positive ? '↑' : '↓'
    return {
      label: item.label,
      unit: item.unit,
      value: String(item.value),
      change: `${arrow} ${Math.abs(change).toFixed(1)}%`,
      good: positive,
      icon,
      spark: resultSparkValues(item.label, fallbackResultSummary[index % fallbackResultSummary.length].spark),
    }
  })
})

const resultTimeRange = computed(() => resultsData.value?.time_range || '当前运行窗口（最近5分钟滚动统计）')
const resultScenario = computed(() => resultsData.value?.scenario || '无人矿卡闭环运输 LOOP-01')
const resultTrendLabels = computed(() => {
  const labels = resultsData.value?.trend_labels
  if (labels?.length) return labels
  return ['09:00', '09:10', '09:20', '09:30', '09:40', '09:50', '10:00']
})
const comparisonRows = computed(() => {
  const rows = resultsData.value?.comparison
  if (!rows?.length) return fallbackComparisonRows
  return rows.map((row) => ({
    scheme: row['方案'] || row.scheme || '未命名方案',
    latency: String(row['闭环时延'] ?? row.latency ?? ''),
    throughput: String(row['吞吐量'] ?? row.throughput ?? ''),
    risk: String(row['碰撞风险'] ?? row['碰撞率'] ?? row.risk ?? ''),
    speed: String(row['平均速度'] ?? row.speed ?? ''),
    completion: String(row['任务完成率'] ?? row.completion ?? ''),
    communication: String(row['通信成功率'] ?? row.communication ?? ''),
  }))
})
const conclusions = computed(() => resultsData.value?.conclusions?.length ? resultsData.value.conclusions : fallbackConclusions)

const resultInsightCards = computed(() => {
  const control = loopSnapshot.value?.control || {}
  const summaryValue = (label, fallback = '--') => {
    const item = resultSummary.value.find((entry) => entry.label === label)
    return item ? `${item.value}${item.unit ? ` ${item.unit}` : ''}` : fallback
  }
  return [
    {
      domain: '感知',
      label: '最大碰撞概率',
      value: `${formatNumber(control.max_collision_probability_percent ?? 0, 1)}%`,
    },
    {
      domain: '通信',
      label: '闭环平均时延',
      value: summaryValue('闭环时延', `${monitorAverageLatency.value} ms`),
    },
    {
      domain: '控制',
      label: '当前交互周期',
      value: `${control.cycle_ms ?? configForm.value.loop_cycle_ms} ms`,
    },
    {
      domain: '产能',
      label: '任务完成率',
      value: summaryValue('任务完成率', '--'),
    },
  ]
})

function formatEta(seconds) {
  const value = Number(seconds)
  if (!Number.isFinite(value) || value >= 900) return '等待'
  const minutes = Math.floor(value / 60)
  const remain = Math.max(0, Math.round(value % 60))
  return minutes > 0 ? `${minutes}分${remain}秒` : `${remain}秒`
}

function formatNumber(value, digits = 1) {
  const number = Number(value)
  if (!Number.isFinite(number)) return (0).toFixed(digits)
  return number.toFixed(digits)
}

function formatPercent(value, digits = 1) {
  return `${formatNumber(value, digits)}%`
}

function clampPercent(value) {
  const number = Number(value)
  if (!Number.isFinite(number)) return 0
  return Math.max(0, Math.min(100, number))
}

function clampLoopZoom(value) {
  const number = Number(value)
  if (!Number.isFinite(number)) return defaultLoopZoom
  return Math.max(0.86, Math.min(1.36, number))
}

function handleLoopWheel(event) {
  const direction = event.deltaY > 0 ? -1 : 1
  const step = event.ctrlKey ? 0.035 : 0.055
  loopZoom.value = clampLoopZoom(loopZoom.value + direction * step)
}

function resetLoopZoom() {
  loopZoom.value = defaultLoopZoom
}

function formatUptimeSeconds(seconds) {
  const totalSeconds = Math.max(0, Math.floor(Number(seconds) || 0))
  const days = Math.floor(totalSeconds / 86400)
  const hours = Math.floor(totalSeconds % 86400 / 3600)
  const minutes = Math.floor(totalSeconds % 3600 / 60)
  const remain = totalSeconds % 60
  if (days > 0) return `${days} 天 ${String(hours).padStart(2, '0')}:${String(minutes).padStart(2, '0')}:${String(remain).padStart(2, '0')}`
  return `${String(hours).padStart(2, '0')}:${String(minutes).padStart(2, '0')}:${String(remain).padStart(2, '0')}`
}

function vehicleRiskLevel(vehicle) {
  if (vehicle.state === 'stopped') {
    return { label: '低', tone: 'success' }
  }
  if (vehicle.state === 'risk' || vehicle.collision_probability_percent >= configForm.value.collision_risk_threshold_percent) {
    return { label: '高', tone: 'danger' }
  }
  if (
    vehicle.state === 'warning'
    || vehicle.communication_quality_percent < 70
    || vehicle.front_distance_m < configForm.value.min_follow_distance_m
    || vehicle.state?.includes('queue')
  ) {
    return { label: '中', tone: 'warn' }
  }
  return { label: '低', tone: 'success' }
}

function stabilityTone(value) {
  if (value < -15) return 'danger-text'
  if (value < 0) return 'warn-text'
  return 'success-text'
}

function numericSeries(values, fallback) {
  const source = values?.length ? values : fallback
  return source.map((value) => Number(value) || 0)
}

function buildTrendLabels(length) {
  const count = Math.max(1, Number(length) || 7)
  return Array.from({ length: count }, (_, index) => (index === count - 1 ? '当前' : `T-${count - index - 1}`))
}

function trendSeries(key, fallback) {
  return numericSeries(resultsData.value?.trends?.[key], fallback)
}

function baselineTrendSeries(key, fallback) {
  return numericSeries(resultsData.value?.baseline_trends?.[key], fallback)
}

function normalizeSpark(values) {
  const series = values.map((value) => Number(value) || 0)
  const min = Math.min(...series)
  const max = Math.max(...series)
  const span = Math.max(1, max - min)
  return series.map((value) => Math.round(24 + (value - min) / span * 68))
}

function resultSparkValues(label, fallback) {
  const key = label === '碰撞率' ? '碰撞风险' : label
  const series = resultsData.value?.trends?.[key]
  return series?.length ? normalizeSpark(series) : fallback
}

function vehicleCardTone(state) {
  if (state === 'risk') return 'danger'
  if (state === 'stopped') return 'stop'
  if (state === 'warning' || state === 'loading_queue' || state === 'unloading_queue') return 'warn'
  return 'blue'
}

function loopTruckTone(state) {
  if (state === 'risk') return 'danger'
  if (state === 'stopped') return 'stop'
  if (state === 'rerouting') return 'reroute'
  if (state === 'warning' || state === 'loading_queue' || state === 'unloading_queue') return 'warn'
  return 'normal'
}

function nodeTone(type) {
  const tones = {
    start: 'start',
    parking: 'park',
    loading: 'load',
    unloading: 'unload',
    station: 'station',
  }
  return tones[type] || 'start'
}

function eventZoneTone(type) {
  const tones = {
    weak_coverage: 'weak-zone',
    road_closed: 'closure-zone',
    front_fault: 'fault-zone',
    loading_congestion: 'congestion-zone',
  }
  return tones[type] || 'weak-zone'
}

function isUnloadCongestionZone(zone) {
  const marker = `${zone.id || ''}${zone.label || ''}`.toLowerCase()
  return zone.type === 'loading_congestion' && (marker.includes('unload') || marker.includes('卸载点') || Number(zone.x) > 760)
}

function calibrateLoopDisplayTrucks(trucks, routePathValue, routeLengthKm, safeDistanceM, truckScale = 0.46) {
  if (trucks.length < 2) return trucks
  const route = buildLoopRouteMetrics(routePathValue)
  if (!route) return trucks

  const routeLengthM = Math.max(100, routeLengthKm * 1000)
  const truckVisualLengthPx = 76 * Math.max(0.35, truckScale) + 8
  const safeSpacingPx = route.totalLength * Math.max(0, safeDistanceM) / routeLengthM
  const minSpacingPx = Math.max(44, truckVisualLengthPx * 1.35, safeSpacingPx * 1.28)
  const minPhaseSpacing = Math.min(0.16, minSpacingPx / Math.max(route.totalLength, 1))
  const placements = trucks.map((truck) => {
    const placement = nearestLoopPlacement(route, truck.displayX, truck.displayY)
    const labelOffsetX = truck.labelX - truck.displayX
    const labelOffsetY = truck.labelY - truck.displayY
    return {
      ...truck,
      basePhase: placement.phase,
      labelOffsetX,
      labelOffsetY,
      lateralX: truck.displayX - placement.x,
      lateralY: truck.displayY - placement.y,
    }
  })

  const ordered = [...placements].sort((left, right) => left.basePhase - right.basePhase)
  let breakIndex = 0
  let largestGap = -1
  for (let index = 0; index < ordered.length; index += 1) {
    const current = ordered[index].basePhase
    const next = index === ordered.length - 1 ? ordered[0].basePhase + 1 : ordered[index + 1].basePhase
    const gap = next - current
    if (gap > largestGap) {
      largestGap = gap
      breakIndex = (index + 1) % ordered.length
    }
  }

  const rotated = []
  let previousBasePhase = ordered[breakIndex].basePhase
  for (let offset = 0; offset < ordered.length; offset += 1) {
    const item = ordered[(breakIndex + offset) % ordered.length]
    let unwrappedPhase = item.basePhase
    while (offset > 0 && unwrappedPhase < previousBasePhase) unwrappedPhase += 1
    rotated.push({ ...item, unwrappedPhase })
    previousBasePhase = unwrappedPhase
  }

  let previousAdjustedPhase = Number.NEGATIVE_INFINITY
  const adjustedById = new Map()
  rotated.forEach((item) => {
    const adjustedPhase = previousAdjustedPhase === Number.NEGATIVE_INFINITY
      ? item.unwrappedPhase
      : Math.max(item.unwrappedPhase, previousAdjustedPhase + minPhaseSpacing)
    previousAdjustedPhase = adjustedPhase
    const point = pointAtLoopPhase(route, adjustedPhase)
    const lateral = resolveLoopLateralOffset(item, point.tangent)
    adjustedById.set(item.id, {
      displayX: point.x + lateral.x,
      displayY: point.y + lateral.y,
      angle: Math.atan2(point.tangent.y, point.tangent.x) * 180 / Math.PI,
      labelX: Math.max(20, Math.min(844, point.x + lateral.x + item.labelOffsetX)),
      labelY: Math.max(24, Math.min(490, point.y + lateral.y + item.labelOffsetY)),
    })
  })

  return trucks.map((truck) => ({ ...truck, ...(adjustedById.get(truck.id) || {}) }))
}

function buildLoopRouteMetrics(routePathValue) {
  const points = parseLoopRoutePoints(routePathValue)
  if (points.length < 2) return null
  const closedPoints = [...points]
  const first = points[0]
  const last = points[points.length - 1]
  if (Math.hypot(last.x - first.x, last.y - first.y) > 0.01) {
    closedPoints.push({ ...first })
  }

  const cumulative = [0]
  for (let index = 1; index < closedPoints.length; index += 1) {
    const prev = closedPoints[index - 1]
    const next = closedPoints[index]
    cumulative.push(cumulative[index - 1] + Math.hypot(next.x - prev.x, next.y - prev.y))
  }
  const totalLength = cumulative[cumulative.length - 1]
  return totalLength > 0 ? { points: closedPoints, cumulative, totalLength } : null
}

function parseLoopRoutePoints(routePathValue) {
  const values = String(routePathValue || '').match(/-?\d+(?:\.\d+)?/g)?.map(Number) || []
  const points = []
  for (let index = 0; index < values.length - 1; index += 2) {
    points.push({ x: values[index], y: values[index + 1] })
  }
  return points
}

function nearestLoopPlacement(route, x, y) {
  let best = { distance: Number.POSITIVE_INFINITY, phase: 0, x, y, tangent: { x: 1, y: 0 } }
  for (let index = 1; index < route.points.length; index += 1) {
    const start = route.points[index - 1]
    const end = route.points[index]
    const segmentX = end.x - start.x
    const segmentY = end.y - start.y
    const segmentLengthSquared = segmentX ** 2 + segmentY ** 2
    if (!segmentLengthSquared) continue
    const projection = Math.max(0, Math.min(1, ((x - start.x) * segmentX + (y - start.y) * segmentY) / segmentLengthSquared))
    const pointX = start.x + segmentX * projection
    const pointY = start.y + segmentY * projection
    const distance = Math.hypot(x - pointX, y - pointY)
    if (distance < best.distance) {
      const distanceAlongRoute = route.cumulative[index - 1] + Math.sqrt(segmentLengthSquared) * projection
      best = {
        distance,
        phase: distanceAlongRoute / route.totalLength,
        x: pointX,
        y: pointY,
        tangent: normalizeVector(segmentX, segmentY),
      }
    }
  }
  return best
}

function pointAtLoopPhase(route, phase) {
  const normalizedPhase = ((phase % 1) + 1) % 1
  const targetLength = normalizedPhase * route.totalLength
  for (let index = 1; index < route.cumulative.length; index += 1) {
    const segmentStart = route.cumulative[index - 1]
    const segmentEnd = route.cumulative[index]
    if (targetLength > segmentEnd && index < route.cumulative.length - 1) continue
    const span = Math.max(segmentEnd - segmentStart, 0.0001)
    const ratio = Math.max(0, Math.min(1, (targetLength - segmentStart) / span))
    const start = route.points[index - 1]
    const end = route.points[index]
    return {
      x: start.x + (end.x - start.x) * ratio,
      y: start.y + (end.y - start.y) * ratio,
      tangent: normalizeVector(end.x - start.x, end.y - start.y),
    }
  }
  const start = route.points[0]
  const next = route.points[1] || route.points[0]
  return { x: start.x, y: start.y, tangent: normalizeVector(next.x - start.x, next.y - start.y) }
}

function resolveLoopLateralOffset(truck, tangent) {
  const baseLength = Math.hypot(truck.lateralX, truck.lateralY)
  if (baseLength > 0.5) return { x: truck.lateralX, y: truck.lateralY }
  const normal = { x: -tangent.y, y: tangent.x }
  const direction = truck.lane === 'outer' ? -1 : 1
  const offset = 10
  return { x: normal.x * offset * direction, y: normal.y * offset * direction }
}

function normalizeVector(x, y) {
  const length = Math.hypot(x, y) || 1
  return { x: x / length, y: y / length }
}

function dispatchStationForTruck(truck) {
  if (!truck) return ''
  const stations = dispatchLoopNodes.value.filter((node) => node.tone === 'load' || node.tone === 'unload')
  for (const station of stations) {
    const radius = station.tone === 'load' ? 54 : 58
    const dx = Number(truck.x) - Number(station.x)
    const dy = Number(truck.y) - Number(station.y)
    if (Number.isFinite(dx) && Number.isFinite(dy) && Math.hypot(dx, dy) <= radius) return station.tone
  }
  return ''
}

function stateLabel(state) {
  const labels = {
    running: '运行中',
    warning: '预警',
    risk: '风险',
    stopped: '停车',
    rerouting: '绕行',
    loading_queue: '装载排队',
    unloading_queue: '卸载排队',
  }
  return labels[state] || state
}

function parseSpeedValue(speed) {
  const value = Number.parseFloat(String(speed).replace('km/h', ''))
  return Number.isFinite(value) ? value.toFixed(1) : '0.0'
}

function extractTarget(text) {
  if (!text) return '闭环路线'
  const parts = String(text).split('→')
  return (parts[parts.length - 1] || text).trim()
}

function accelerationForTruck(truck) {
  if (truck.tone === 'danger') return '-0.22'
  if (truck.tone === 'stop') return '0.00'
  if (truck.tone === 'warn') return '-0.08'
  if (truck.tone === 'reroute') return '0.12'
  return '0.18'
}

function speedSeriesForVehicle(vehicle) {
  const speed = Number(vehicle?.speedValue) || 0
  return [
    Math.max(0, speed - 16),
    Math.max(0, speed - 6),
    speed + 3,
    Math.max(0, speed - 1),
    Math.max(0, speed - 12),
    speed + 1,
    speed,
  ].map((value) => Number(value.toFixed(1)))
}

function animateLoopTruckInterpolation(timestamp) {
  const deltaSeconds = lastLoopTruckAnimationAt
    ? Math.min(0.08, Math.max(1 / 120, (timestamp - lastLoopTruckAnimationAt) / 1000))
    : 1 / 60
  lastLoopTruckAnimationAt = timestamp
  const alpha = smoothInterpolationAlpha(10.5, deltaSeconds)
  const targets = loopTrucks.value
  const currentById = new Map(animatedLoopTrucks.value.map((truck) => [truck.id, truck]))

  animatedLoopTrucks.value = targets.map((target) => {
    const current = currentById.get(target.id)
    if (!current) return { ...target }
    return {
      ...target,
      displayX: interpolateNumber(current.displayX, target.displayX, alpha),
      displayY: interpolateNumber(current.displayY, target.displayY, alpha),
      labelX: interpolateNumber(current.labelX, target.labelX, alpha),
      labelY: interpolateNumber(current.labelY, target.labelY, alpha),
      angle: interpolateAngle(current.angle, target.angle, alpha),
    }
  })

  loopTruckAnimationFrame = window.requestAnimationFrame(animateLoopTruckInterpolation)
}

function smoothInterpolationAlpha(rate, deltaSeconds) {
  return 1 - Math.exp(-rate * Math.max(deltaSeconds, 0))
}

function interpolateNumber(current, target, alpha) {
  return Number(current) + (Number(target) - Number(current)) * alpha
}

function interpolateAngle(current, target, alpha) {
  const from = Number(current) || 0
  const to = Number(target) || 0
  const delta = ((to - from + 540) % 360) - 180
  return from + delta * alpha
}

async function loadBackendState({ syncConfig = activeView.value !== 'params' } = {}) {
  try {
    const [dashboard, loop, config, results, monitor] = await Promise.all([
      getDashboard(),
      getLoop('LOOP-01'),
      getConfig(),
      getResults(),
      getMonitor(),
    ])
    dashboardData.value = dashboard
    loopData.value = loop
    resultsData.value = results
    monitorData.value = monitor
    if (syncConfig) {
      configForm.value = { ...defaultConfig(), ...config }
    }
    backendConnected.value = true
    apiError.value = ''
  } catch (error) {
    backendConnected.value = false
    apiError.value = `后端未连接：${error.message || error}`
  }
}

async function loadMonitorState() {
  try {
    monitorData.value = await getMonitor()
  } catch {
    // Keep the last monitor snapshot; the main backend error banner is owned by loadBackendState.
  }
}

function connectSimulationSocket() {
  try {
    if (simulationSocket) return
    simulationSocket = openSimulationSocket(
      (payload) => {
        dashboardData.value = payload
        loopData.value = payload.loop
        backendConnected.value = true
        webSocketConnected.value = true
        apiError.value = ''
      },
      () => {
        webSocketConnected.value = false
        if (!backendConnected.value) apiError.value = 'WebSocket 等待后端启动'
      },
    )
    simulationSocket.addEventListener('open', () => {
      webSocketConnected.value = true
      window.clearTimeout(socketReconnectTimer)
    })
    simulationSocket.addEventListener('close', () => {
      simulationSocket = null
      webSocketConnected.value = false
      if (shouldReconnectSocket) {
        window.clearTimeout(socketReconnectTimer)
        socketReconnectTimer = window.setTimeout(connectSimulationSocket, 1200)
      }
    })
  } catch (error) {
    simulationSocket = null
    webSocketConnected.value = false
    apiError.value = `WebSocket 初始化失败：${error.message || error}`
    if (shouldReconnectSocket) {
      window.clearTimeout(socketReconnectTimer)
      socketReconnectTimer = window.setTimeout(connectSimulationSocket, 1200)
    }
  }
}

async function startSimulation() {
  apiError.value = ''
  try {
    const response = await resumeControl({})
    weatherMode.value = ''
    lastCommandMessage.value = response.message || '仿真已开始'
    await loadBackendState()
  } catch (error) {
    apiError.value = `开始仿真失败：${error.message || error}`
  }
}

async function pauseSimulation() {
  apiError.value = ''
  try {
    const response = await pauseControl({ reason: '手动暂停仿真' })
    lastCommandMessage.value = response.message || '仿真已暂停'
    await loadBackendState()
  } catch (error) {
    apiError.value = `暂停仿真失败：${error.message || error}`
  }
}

async function restoreCommunication() {
  apiError.value = ''
  try {
    const eventIds = activeCommunicationInterferenceEvents.value.map((event) => event.id)
    if (eventIds.length) {
      await Promise.all(eventIds.map((eventId) => recoverEvent(eventId)))
    } else if (communicationEventId.value) {
      await recoverEvent(communicationEventId.value)
    }
    weatherMode.value = ''
    communicationEventId.value = ''
    lastCommandMessage.value = '通信已恢复正常'
    await loadBackendState()
  } catch (error) {
    apiError.value = `通信恢复失败：${error.message || error}`
  }
}

async function refreshResults() {
  apiError.value = ''
  try {
    const [results, monitor] = await Promise.all([getResults(), getMonitor()])
    resultsData.value = results
    monitorData.value = monitor
    lastCommandMessage.value = '结果分析数据已刷新'
  } catch (error) {
    apiError.value = `结果刷新失败：${error.message || error}`
  }
}

async function runQuickAction(action) {
  apiError.value = ''
  try {
    let response
    if (action.command === 'start') {
      await startSimulation()
      return
    }
    if (action.command === 'pause') {
      await pauseSimulation()
      return
    }
    if (action.command === 'config') {
      activeView.value = 'params'
      return
    }
    if (action.command === 'report') {
      activeView.value = 'results'
      const results = await getResults()
      resultsData.value = results
      lastCommandMessage.value = '结果报告数据已刷新'
      return
    }
    if (action.command === 'task') {
      response = await createTask({
        target_vehicle_id: 'MT-06',
        from_node: '装载点',
        to_node: '卸载点',
        priority: 'high',
      })
    } else if (action.command === 'stop') {
      response = await emergencyStop({ vehicle_id: 'MT-04', reason: '快捷操作触发' })
    } else if (action.command === 'communication') {
      if (hasCommunicationInterference.value) {
        await restoreCommunication()
        return
      }
      weatherMode.value = 'rain'
      response = await createEvent({
        zone_type: 'weak_coverage',
        label: '通信干扰',
        x: 676,
        y: 184,
        radius_m: 68,
        object_id: '5G基站-北区',
        policy: ['slow_down', 'requeue'],
      })
      communicationEventId.value = response.id
    } else if (action.command === 'resume') {
      weatherMode.value = ''
      communicationEventId.value = ''
      response = await resumeControl({})
    }
    lastCommandMessage.value = response?.message || `${action.label} 已执行`
    await loadBackendState()
  } catch (error) {
    apiError.value = `${action.label} 失败：${error.message || error}`
  }
}

function loadCompetitionTemplate() {
  configForm.value = {
    ...defaultConfig(),
    duration_seconds: 300,
    time_step_seconds: 0.05,
    acceleration_ratio: 2,
    truck_count: 15,
    max_speed_kmh: 32,
    rated_payload_ton: 100,
    load_factor_percent: 86,
    communication_latency_ms: 42,
    packet_loss_percent: 0.8,
    uplink_bandwidth_mbps: 160,
    downlink_bandwidth_mbps: 120,
    reliability_percent: 99.7,
    base_station_count: 4,
    edge_compute_latency_ms: 6,
    sensing_update_hz: 25,
    positioning_error_m: 0.12,
    fusion_confidence_percent: 97.5,
    loop_cycle_ms: 100,
    emergency_cycle_ms: 60,
    adaptive_cycle_max_ms: 220,
    active_control_ratio_percent: 66,
    passive_control_ratio_percent: 34,
    queue_release_headway_m: 38,
    follow_distance_strategy: 'slow_down_then_stop',
    controller_gain: 0.72,
    scene_width_m: 520,
    scene_height_m: 360,
    route_length_km: 6.4,
    task_count: 18,
    priority_mode: 'balanced',
  }
  lastCommandMessage.value = '已加载研究生电赛通感算控一体化演示模板，可继续微调后保存'
}

async function saveConfig() {
  isSavingConfig.value = true
  apiError.value = ''
  try {
    const saved = await updateConfig({ ...configForm.value })
    configForm.value = { ...defaultConfig(), ...saved }
    lastCommandMessage.value = '配置已保存并同步到后端'
    await loadBackendState()
  } catch (error) {
    apiError.value = `配置保存失败：${error.message || error}`
  } finally {
    isSavingConfig.value = false
  }
}

async function applyConfig() {
  try {
    await saveConfig()
    if (!apiError.value) {
      const response = await resumeControl({})
      lastCommandMessage.value = `${lastCommandMessage.value}，${response.message}`
      await loadBackendState()
    }
  } catch (error) {
    apiError.value = `参数应用失败：${error.message || error}`
  }
}

async function resetConfig() {
  configForm.value = defaultConfig()
  await saveConfig()
}

const axisText = '#8da8c8'
const splitLine = 'rgba(64, 164, 255, 0.16)'

const chartBase = {
  grid: { top: 24, right: 18, bottom: 26, left: 42 },
  textStyle: { color: axisText, fontFamily: 'Inter, Microsoft YaHei, sans-serif' },
  tooltip: {
    trigger: 'axis',
    backgroundColor: 'rgba(4, 18, 37, 0.92)',
    borderColor: 'rgba(34, 148, 255, 0.55)',
    textStyle: { color: '#dcecff' },
  },
  xAxis: {
    type: 'category',
    axisLine: { lineStyle: { color: 'rgba(90, 170, 255, 0.35)' } },
    axisLabel: { color: axisText },
    axisTick: { show: false },
  },
  yAxis: {
    type: 'value',
    axisLine: { show: false },
    axisLabel: { color: axisText },
    splitLine: { lineStyle: { color: splitLine } },
  },
}

const lineOption = (series, colors = ['#1688ff', '#25d385'], labels = ['09:00', '09:10', '09:20', '09:30', '09:40', '09:50', '10:00']) => ({
  ...chartBase,
  color: colors,
  xAxis: { ...chartBase.xAxis, data: labels },
  series: series.map((item) => ({
    type: 'line',
    smooth: true,
    symbolSize: 6,
    areaStyle: { opacity: 0.08 },
    ...item,
  })),
})

const speedOption = computed(() =>
  lineOption(
    [{
      name: selectedMotionVehicle.value.id,
      data: speedSeriesForVehicle(selectedMotionVehicle.value),
    }],
    ['#1688ff'],
  ),
)

const routeOption = computed(() => ({
  color: ['#1688ff', '#25395a'],
  tooltip: { show: false },
  series: [
    {
      type: 'pie',
      radius: ['58%', '78%'],
      avoidLabelOverlap: false,
      label: {
        show: true,
        position: 'center',
        formatter: '62%\n已完成',
        color: '#eaf6ff',
        fontSize: 24,
        lineHeight: 30,
        fontWeight: 700,
      },
      data: [
        { value: 62, name: '已完成' },
        { value: 38, name: '剩余' },
      ],
    },
  ],
}))

const modeOption = computed(() => {
  const control = loopSnapshot.value?.control
  const active = Number(control?.active_local_count ?? 0)
  const passive = Number(control?.passive_plc_count ?? 0)
  const total = active + passive || monitorTotalCount.value || configForm.value.truck_count
  const activeValue = active + passive > 0 ? active : Math.round(total * configForm.value.active_control_ratio_percent / 100)
  const passiveValue = Math.max(0, total - activeValue)
  return {
    color: ['#1688ff', '#27c987'],
    tooltip: { trigger: 'item' },
    legend: { right: 8, top: 12, textStyle: { color: axisText } },
    series: [
      {
        type: 'pie',
        radius: ['50%', '74%'],
        center: ['36%', '54%'],
        label: { show: true, position: 'center', formatter: `${total}\n总车辆`, color: '#eaf6ff', fontSize: 24, lineHeight: 28, fontWeight: 700 },
        data: [
          { value: activeValue, name: '主动模式' },
          { value: passiveValue, name: '被动模式' },
        ],
      },
    ],
  }
})

const latencyOption = computed(() =>
  lineOption(
    [
      { name: '平均延迟', data: numericSeries(monitorSnapshot.value.latency_trend_ms, [18, 17, 16, 15, 14, 15, 16]) },
      { name: 'P95 延迟', data: numericSeries(monitorSnapshot.value.p95_latency_trend_ms, [42, 40, 35, 34, 31, 33, 32]) },
    ],
    ['#1688ff', '#25d385'],
    monitorTrendLabels.value,
  ),
)

const networkOption = computed(() => ({
  ...chartBase,
  color: ['#ff4545', '#1688ff'],
  xAxis: { ...chartBase.xAxis, data: monitorTrendLabels.value },
  yAxis: [
    { ...chartBase.yAxis, min: 0, max: 2 },
    { ...chartBase.yAxis, min: 0, max: 200 },
  ],
  series: [
    { type: 'line', smooth: true, name: '丢包率', data: numericSeries(monitorSnapshot.value.packet_loss_trend_percent, [0.2, 0.25, 0.18, 0.35, 0.22, 0.2, 0.24]) },
    { type: 'line', smooth: true, yAxisIndex: 1, name: '吞吐量', data: numericSeries(monitorSnapshot.value.throughput_trend_mbps, [118, 154, 103, 168, 132, 150, 142]) },
  ],
}))

const delayOption = computed(() =>
  lineOption(
    [
      { name: '基线方案', data: baselineTrendSeries('闭环时延', [82, 72, 68, 56, 60, 58, 65]) },
      { name: '通感算控方案', data: trendSeries('闭环时延', [52, 43, 35, 31, 32, 30, 36]) },
    ],
    ['#1688ff', '#25d385'],
    resultTrendLabels.value,
  ),
)

const throughputOption = computed(() => ({
  ...chartBase,
  color: ['#1688ff', '#25d385'],
  legend: { top: 0, right: 6, textStyle: { color: axisText } },
  xAxis: { ...chartBase.xAxis, data: resultTrendLabels.value },
  series: [
    { type: 'bar', name: '基线方案', data: baselineTrendSeries('吞吐量', [72, 64, 63, 61, 55, 53, 58]), barWidth: 12 },
    { type: 'bar', name: '通感算控方案', data: trendSeries('吞吐量', [84, 90, 96, 74, 78, 83, 90]), barWidth: 12 },
  ],
}))

const modeShareOption = computed(() => {
  const control = loopSnapshot.value?.control
  const active = Number(control?.active_local_count ?? configForm.value.active_control_ratio_percent)
  const passive = Number(control?.passive_plc_count ?? configForm.value.passive_control_ratio_percent)
  const total = Math.max(1, active + passive)
  const activePercent = Math.round(active / total * 100)
  return {
    color: ['#1688ff', '#25d385'],
    series: [
      {
        type: 'pie',
        radius: ['54%', '76%'],
        label: { show: true, position: 'center', formatter: `${activePercent}%\n主动模式`, color: '#eaf6ff', fontSize: 22, fontWeight: 700, lineHeight: 28 },
        data: [
          { value: active, name: '主动模式' },
          { value: passive, name: '被动模式' },
        ],
      },
    ],
  }
})

const avgSpeedOption = computed(() =>
  lineOption(
    [
      { name: '基线方案', data: baselineTrendSeries('平均速度', [12, 16, 18, 17, 18, 19, 20]) },
      { name: '通感算控方案', data: trendSeries('平均速度', [22, 26, 28, 27, 28, 29, 30]) },
    ],
    ['#1688ff', '#25d385'],
    resultTrendLabels.value,
  ),
)

const successOption = computed(() =>
  lineOption(
    [
      { name: '基线方案', data: baselineTrendSeries('通信成功率', [95, 95.5, 95.4, 95.2, 95.7, 95.5, 95.6]) },
      { name: '通感算控方案', data: trendSeries('通信成功率', [94, 94.3, 94.6, 94.4, 94.8, 94.5, 94.7]) },
    ],
    ['#1688ff', '#25d385'],
    resultTrendLabels.value,
  ),
)

const collisionOption = computed(() =>
  lineOption(
    [
      { name: '基线方案', data: baselineTrendSeries('碰撞风险', [0.5, 0.8, 0.72, 0.64, 0.58, 0.45, 0.4]) },
      { name: '通感算控方案', data: trendSeries('碰撞风险', [0.32, 0.27, 0.22, 0.2, 0.18, 0.16, 0.12]) },
    ],
    ['#1688ff', '#25d385'],
    resultTrendLabels.value,
  ),
)

const taskOption = computed(() => {
  const data = resultsData.value?.task_distribution?.length
    ? resultsData.value.task_distribution
    : [
        { value: 98.5, name: '道路巡测' },
        { value: 95.2, name: '应急处置' },
        { value: 97.1, name: '物资运输' },
        { value: 96.2, name: '信号优化' },
      ]
  const average = data.reduce((sum, item) => sum + Number(item.value || 0), 0) / Math.max(1, data.length)
  return {
    color: ['#1688ff', '#25d385', '#f6b945', '#ff5555'],
    tooltip: { trigger: 'item' },
    series: [
      {
        type: 'pie',
        radius: ['42%', '70%'],
        center: ['34%', '52%'],
        label: { show: true, position: 'center', formatter: `${average.toFixed(1)}%\n总体完成率`, color: '#eaf6ff', fontSize: 20, fontWeight: 700, lineHeight: 26 },
        data,
      },
    ],
  }
})
</script>
