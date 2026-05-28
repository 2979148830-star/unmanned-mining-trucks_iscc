<template>
  <div ref="host" class="three-mine-stage" :class="`three-mine-stage-${mode}`">
    <canvas ref="canvas" />
    <div
      v-if="mode === 'scene' && hoveredTruck"
      class="scene-truck-callout"
      :class="hoveredTruck.tone"
      :style="hoverCardStyle"
    >
      <strong>{{ hoveredTruck.id }} · {{ hoveredTruck.status }}</strong>
      <p>{{ hoveredTruck.speed }} · {{ hoveredTruck.action }}</p>
      <p>{{ hoveredTruck.next }}</p>
      <p>{{ hoveredTruck.controlText }} · {{ hoveredTruck.gapText }}</p>
    </div>
    <div v-if="mode === 'scene'" class="three-stage-readout">
      <span>LOOP-01</span>
      <strong>{{ truckCountText }}</strong>
    </div>
    <div v-if="mode === 'scene'" class="three-scene-compass" aria-hidden="true">
      <span>N</span>
      <i></i>
    </div>
    <div v-if="mode === 'scene'" class="three-scene-scale" aria-hidden="true">
      <i></i>
      <span>100 m</span>
    </div>
    <div v-if="mode === 'scene'" class="three-scene-legend" aria-label="仿真场景图例">
      <span><i class="legend-start"></i>出发点</span>
      <span><i class="legend-load"></i>装载点</span>
      <span><i class="legend-unload"></i>卸载点</span>
      <span><i class="legend-inner"></i>内侧行驶</span>
      <span><i class="legend-outer"></i>外侧避让</span>
    </div>
    <div v-else class="three-stage-readout vehicle-focus">
      <span>{{ selectedVehicleId }}</span>
      <strong>{{ selectedSpeedText }}</strong>
    </div>
  </div>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import * as THREE from 'three'
import { OrbitControls } from 'three/addons/controls/OrbitControls.js'

const props = defineProps({
  mode: {
    type: String,
    default: 'scene',
  },
  trucks: {
    type: Array,
    default: () => [],
  },
  routePath: {
    type: String,
    default: '',
  },
  nodes: {
    type: Array,
    default: () => [],
  },
  eventZones: {
    type: Array,
    default: () => [],
  },
  selectedVehicleId: {
    type: String,
    default: 'MT-01',
  },
  routeLengthKm: {
    type: Number,
    default: 6,
  },
  timeScale: {
    type: Number,
    default: 1,
  },
})

const host = ref(null)
const canvas = ref(null)
const webglReady = ref(true)
const hoveredTruck = ref(null)
const hoverCardStyle = ref({ left: '18px', top: '18px' })
const truckCountText = computed(() => `${props.trucks.length || 0} 辆矿卡`)
const selectedTruck = computed(() => props.trucks.find((truck) => truck.id === props.selectedVehicleId) || props.trucks[0])
const selectedSpeedText = computed(() => selectedTruck.value?.speed?.replace('km/h', ' km/h') || '0.0 km/h')

let renderer
let scene
let camera
let routeCurve
let animationFrame = 0
let resizeObserver
let terrainGroup
let routeGroup
let nodeGroup
let zoneGroup
let fleetGroup
let controls
let startTime = 0
let lastFrameTime = 0
let cameraLookTarget = new THREE.Vector3()
const raycaster = new THREE.Raycaster()
const pointer = new THREE.Vector2(-10, -10)

const sceneRouteScale = { x: 2.26, z: 2.44 }
const laneOffset = 3.15
const laneWidth = 4.4
const roadShoulderWidth = 16.2
const serviceStationTones = new Set(['start', 'load', 'unload'])
const stationHoldRadius = 16.5

const fallbackRoutePoints = [
  [868.3, 324],
  [904.6, 371.7],
  [869.6, 423.5],
  [727.5, 417.7],
  [562.4, 433.1],
  [377.2, 496.3],
  [233.6, 416.6],
  [137.3, 345.9],
  [228.9, 224],
  [303.1, 123.4],
  [412.7, 91.1],
  [615.6, 180.5],
  [793.6, 227.6],
].map(([x, y]) => mapSvgPoint(x, y))

const fallbackSceneNodes = [
  { name: '出发点', x: 178, y: 352, tone: 'start' },
  { name: '装载点', x: 522, y: 134, tone: 'load' },
  { name: '卸载点', x: 848, y: 292, tone: 'unload' },
  { name: '5G基站', x: 452, y: 410, tone: 'station' },
]

onMounted(() => {
  initThree()
  resizeObserver = new ResizeObserver(resize)
  resizeObserver.observe(host.value)
  window.addEventListener('resize', resize)
})

onBeforeUnmount(() => {
  cancelAnimationFrame(animationFrame)
  window.removeEventListener('resize', resize)
  resizeObserver?.disconnect()
  unbindPointerEvents()
  disposeScene()
})

watch(
  () => [props.routePath, props.nodes, props.eventZones],
  () => {
    if (!scene) return
    rebuildSceneLayers()
  },
  { deep: true },
)

watch(
  () => props.selectedVehicleId,
  () => {
    if (!scene) return
    rebuildFleetLayer()
    if (props.mode === 'motion') setCameraForMode(0, 1 / 60, true)
  },
)

watch(
  () => props.trucks,
  () => {
    if (hoveredTruck.value?.id) {
      hoveredTruck.value = props.trucks.find((truck) => truck.id === hoveredTruck.value.id) || null
    }
    if (!scene) return
    if (props.mode === 'motion' && syncMotionFleetSource()) return
    rebuildSceneLayers()
  },
  { deep: true },
)

function initThree() {
  scene = new THREE.Scene()
  scene.background = new THREE.Color(props.mode === 'scene' ? 0x102238 : 0x07101d)
  scene.fog = props.mode === 'scene' ? new THREE.Fog(0x102238, 148, 276) : new THREE.Fog(0x07101d, 72, 156)

  camera = new THREE.PerspectiveCamera(props.mode === 'scene' ? 38 : 44, 1, 0.1, 560)
  if (props.mode === 'motion') {
    camera.position.set(22, 18, 30)
    camera.lookAt(0, 0, 0)
  } else {
    camera.position.set(6, 96, 136)
    camera.lookAt(6, 0, 4)
  }

  try {
    renderer = new THREE.WebGLRenderer({
      canvas: canvas.value,
      antialias: true,
      alpha: true,
    })
  } catch {
    webglReady.value = false
    return
  }
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2))
  renderer.outputColorSpace = THREE.SRGBColorSpace
  renderer.toneMapping = THREE.ACESFilmicToneMapping
  renderer.toneMappingExposure = props.mode === 'scene' ? 1.42 : 1.32
  renderer.shadowMap.enabled = props.mode !== 'scene'
  renderer.shadowMap.type = THREE.PCFShadowMap

  setupControls()
  bindPointerEvents()
  addLights()
  rebuildSceneLayers()
  resize()

  startTime = performance.now()
  lastFrameTime = startTime
  animate(startTime)
}

function rebuildSceneLayers() {
  clearHoveredTruck()
  clearLayer(terrainGroup)
  clearLayer(routeGroup)
  clearLayer(nodeGroup)
  clearLayer(zoneGroup)
  clearLayer(fleetGroup)

  routeCurve = buildRouteCurve()
  terrainGroup = addTerrain()
  routeGroup = addRoute()
  nodeGroup = addNodes()
  zoneGroup = addZones()
  fleetGroup = addFleet()
  if (props.mode === 'motion') setCameraForMode(0, 1 / 60, true)
  controls?.update()
}

function rebuildFleetLayer() {
  clearHoveredTruck()
  clearLayer(fleetGroup)
  fleetGroup = addFleet()
}

function bindPointerEvents() {
  if (props.mode !== 'scene' || !renderer?.domElement) return
  renderer.domElement.addEventListener('pointermove', handlePointerMove)
  renderer.domElement.addEventListener('pointerleave', clearHoveredTruck)
}

function unbindPointerEvents() {
  if (!renderer?.domElement) return
  renderer.domElement.removeEventListener('pointermove', handlePointerMove)
  renderer.domElement.removeEventListener('pointerleave', clearHoveredTruck)
}

function setupControls() {
  if (props.mode !== 'scene') return
  controls = new OrbitControls(camera, renderer.domElement)
  controls.enableDamping = true
  controls.dampingFactor = 0.08
  controls.enablePan = true
  controls.panSpeed = 0.72
  controls.rotateSpeed = 0.62
  controls.zoomSpeed = 0.9
  controls.minDistance = 26
  controls.maxDistance = 230
  controls.minPolarAngle = 0.26
  controls.maxPolarAngle = Math.PI * 0.5
  controls.target.set(6, 0, 2)
}

function addLights() {
  scene.add(new THREE.AmbientLight(0xe9f6ff, props.mode === 'scene' ? 0.34 : 0.12))
  scene.add(new THREE.HemisphereLight(0xe6f5ff, 0x405343, props.mode === 'scene' ? 2.0 : 1.4))

  const key = new THREE.DirectionalLight(0xffffff, props.mode === 'scene' ? 1.12 : 1.9)
  key.position.set(-44, 66, 36)
  key.castShadow = props.mode !== 'scene'
  key.shadow.mapSize.set(1024, 1024)
  scene.add(key)

  const rim = new THREE.PointLight(0x55d7ff, props.mode === 'scene' ? 0.92 : 2.3, 140)
  rim.position.set(30, 24, -36)
  scene.add(rim)
}

function addTerrain() {
  const group = new THREE.Group()
  const groundMaterial = new THREE.MeshStandardMaterial({
    color: 0xb1a67f,
    map: createTerrainTexture(),
    roughness: 0.98,
    metalness: 0.02,
  })
  const ground = new THREE.Mesh(
    new THREE.PlaneGeometry(236, 158, 64, 44),
    groundMaterial,
  )
  ground.rotation.x = -Math.PI / 2
  ground.position.y = -0.28
  ground.receiveShadow = props.mode !== 'scene'
  group.add(ground)

  const pitFloor = new THREE.Mesh(
    new THREE.CircleGeometry(56, 128),
    new THREE.MeshStandardMaterial({
      color: 0x365f48,
      map: createPitTexture(),
      roughness: 0.94,
      metalness: 0.02,
    }),
  )
  pitFloor.rotation.x = -Math.PI / 2
  pitFloor.scale.set(1.12, 0.62, 1)
  pitFloor.position.y = -0.16
  pitFloor.receiveShadow = props.mode !== 'scene'
  group.add(pitFloor)

  const benchColors = [0x927f5a, 0x817454, 0x70684e, 0x625d48, 0x565642]
  ;[0.34, 0.48, 0.62, 0.76, 0.9].forEach((scale, index) => {
    const bench = new THREE.Mesh(
      new THREE.TubeGeometry(scaledRouteCurve(scale), 220, 0.15 + index * 0.018, 6, true),
      new THREE.MeshStandardMaterial({
        color: benchColors[index],
        roughness: 0.98,
        metalness: 0.02,
      }),
    )
    bench.position.y = 0.02 + index * 0.15
    bench.receiveShadow = props.mode !== 'scene'
    group.add(bench)
  })

  const contourMaterial = new THREE.LineBasicMaterial({ color: 0xd1c095, transparent: true, opacity: 0.28 })
  ;[0.28, 0.42, 0.56, 0.7, 0.84, 0.96].forEach((scale, index) => {
    const points = routeCurve.getSpacedPoints(150).map((point) => new THREE.Vector3(point.x * scale, 0.2 + index * 0.075, point.z * scale))
    group.add(new THREE.LineLoop(new THREE.BufferGeometry().setFromPoints(points), contourMaterial.clone()))
  })

  addRoadsideBerms(group)
  addPerimeterRidges(group)
  addDrainagePond(group, -26, 6, 6.2, 0x2d6165)
  addDrainagePond(group, 41, -18, 4.8, 0x284d58)

  addRockPile(group, -44, -22, 5.6, 0x826d4e)
  addRockPile(group, 38, 25, 5.0, 0x625640)
  addRockPile(group, 18, -30, 4.0, 0x7d6547)
  addRockPile(group, -12, 27, 3.8, 0x5c523f)
  addRockPile(group, 58, 11, 3.6, 0x735f46)
  addRockPile(group, -62, 18, 3.2, 0x655944)

  scene.add(group)
  return group
}

function createTerrainTexture() {
  const textureCanvas = document.createElement('canvas')
  textureCanvas.width = 1024
  textureCanvas.height = 1024
  const context = textureCanvas.getContext('2d')
  const gradient = context.createLinearGradient(0, 0, 1024, 1024)
  gradient.addColorStop(0, '#b9ac82')
  gradient.addColorStop(0.42, '#998b68')
  gradient.addColorStop(1, '#7e765e')
  context.fillStyle = gradient
  context.fillRect(0, 0, 1024, 1024)

  for (let index = 0; index < 760; index += 1) {
    const x = pseudoRandom(index * 2 + 1) * 1024
    const y = pseudoRandom(index * 2 + 2) * 1024
    const alpha = 0.035 + pseudoRandom(index + 9) * 0.045
    context.fillStyle = `rgba(47, 43, 32, ${alpha})`
    context.fillRect(x, y, 1 + pseudoRandom(index + 13) * 2.5, 1 + pseudoRandom(index + 17) * 2.5)
  }

  context.lineWidth = 2
  for (let index = 0; index < 16; index += 1) {
    context.beginPath()
    const y = 54 + index * 58 + pseudoRandom(index) * 18
    context.moveTo(-20, y)
    for (let x = -20; x <= 1060; x += 80) {
      context.lineTo(x, y + Math.sin((x + index * 91) * 0.015) * (8 + index % 3))
    }
    context.strokeStyle = index % 2 ? 'rgba(255,255,255,0.045)' : 'rgba(62,52,38,0.08)'
    context.stroke()
  }

  const texture = new THREE.CanvasTexture(textureCanvas)
  texture.colorSpace = THREE.SRGBColorSpace
  texture.wrapS = THREE.RepeatWrapping
  texture.wrapT = THREE.RepeatWrapping
  texture.repeat.set(1.35, 1.1)
  return texture
}

function createPitTexture() {
  const textureCanvas = document.createElement('canvas')
  textureCanvas.width = 512
  textureCanvas.height = 512
  const context = textureCanvas.getContext('2d')
  const gradient = context.createRadialGradient(256, 240, 40, 256, 256, 270)
  gradient.addColorStop(0, '#3f7556')
  gradient.addColorStop(0.58, '#345c45')
  gradient.addColorStop(1, '#294436')
  context.fillStyle = gradient
  context.fillRect(0, 0, 512, 512)
  context.strokeStyle = 'rgba(202, 226, 190, 0.08)'
  context.lineWidth = 3
  for (let index = 0; index < 7; index += 1) {
    context.beginPath()
    context.ellipse(256, 256, 70 + index * 30, 34 + index * 16, -0.18, 0, Math.PI * 2)
    context.stroke()
  }
  const texture = new THREE.CanvasTexture(textureCanvas)
  texture.colorSpace = THREE.SRGBColorSpace
  texture.wrapS = THREE.ClampToEdgeWrapping
  texture.wrapT = THREE.ClampToEdgeWrapping
  return texture
}

function addRoadsideBerms(group) {
  const materials = [
    new THREE.MeshStandardMaterial({ color: 0x3d4a39, roughness: 0.96 }),
    new THREE.MeshStandardMaterial({ color: 0x5a6249, roughness: 0.96 }),
  ]
  for (let index = 0; index < 42; index += 1) {
    const phase = index / 42
    const side = index % 2 === 0 ? 9.6 : -9.6
    const point = offsetRoutePoint(routeCurve, phase, side)
    const next = offsetRoutePoint(routeCurve, (phase + 0.01) % 1, side)
    const berm = new THREE.Mesh(new THREE.BoxGeometry(4.5, 0.62, 0.72), materials[index % materials.length])
    berm.position.set(point.x, 0.33, point.z)
    berm.rotation.y = Math.atan2(next.x - point.x, next.z - point.z)
    berm.castShadow = props.mode !== 'scene'
    berm.receiveShadow = props.mode !== 'scene'
    group.add(berm)
  }
}

function addPerimeterRidges(group) {
  const ridgeData = [
    [-106, -64, 10, 4.5, 7, 0.18],
    [-76, -72, 8, 3.6, 5.5, -0.24],
    [102, -62, 12, 5.0, 8, -0.08],
    [108, 44, 9, 4.2, 6, 0.34],
    [-110, 52, 11, 4.8, 8, -0.28],
    [8, 72, 13, 3.2, 6.5, 0.12],
  ]
  ridgeData.forEach(([x, z, rx, height, rz, rotation], index) => {
    const material = new THREE.MeshStandardMaterial({
      color: index % 2 ? 0x75684f : 0x857653,
      roughness: 0.99,
      metalness: 0.01,
    })
    const ridge = new THREE.Mesh(new THREE.CylinderGeometry(0.46, 1, 1, 7), material)
    ridge.scale.set(rx, height, rz)
    ridge.position.set(x, height * 0.5 - 0.28, z)
    ridge.rotation.y = rotation
    ridge.castShadow = props.mode !== 'scene'
    ridge.receiveShadow = props.mode !== 'scene'
    group.add(ridge)
  })
}

function addDrainagePond(group, x, z, size, color) {
  const pond = new THREE.Mesh(
    new THREE.CircleGeometry(size, 40),
    new THREE.MeshBasicMaterial({ color, transparent: true, opacity: 0.62, side: THREE.DoubleSide }),
  )
  pond.rotation.x = -Math.PI / 2
  pond.scale.set(1.65, 0.62, 1)
  pond.position.set(x, -0.1, z)
  group.add(pond)

  const edge = new THREE.Mesh(
    new THREE.TorusGeometry(size, 0.045, 6, 52),
    new THREE.MeshBasicMaterial({ color: 0xb4a77b, transparent: true, opacity: 0.42 }),
  )
  edge.rotation.x = Math.PI / 2
  edge.scale.set(1.65, 0.62, 1)
  edge.position.set(x, -0.075, z)
  group.add(edge)
}

function addRoute() {
  const group = new THREE.Group()
  const innerLaneCurve = offsetRouteCurve(routeCurve, laneOffset)
  const outerLaneCurve = offsetRouteCurve(routeCurve, -laneOffset)
  const shoulder = createRoadRibbon(
    routeCurve,
    roadShoulderWidth,
    0.12,
    new THREE.MeshStandardMaterial({ color: 0x28343a, roughness: 0.9, metalness: 0.02 }),
  )
  const outerLane = createRoadRibbon(
    outerLaneCurve,
    laneWidth,
    0.2,
    new THREE.MeshStandardMaterial({ color: 0x34464d, roughness: 0.8, metalness: 0.04 }),
  )
  const innerLane = createRoadRibbon(
    innerLaneCurve,
    laneWidth,
    0.22,
    new THREE.MeshStandardMaterial({ color: 0x3e565e, roughness: 0.78, metalness: 0.04 }),
  )
  shoulder.receiveShadow = props.mode !== 'scene'
  outerLane.receiveShadow = props.mode !== 'scene'
  innerLane.receiveShadow = props.mode !== 'scene'
  group.add(shoulder, outerLane)
  group.add(innerLane)

  addRouteLine(group, offsetRouteCurve(routeCurve, laneOffset + laneWidth * 0.56), 0xd9edf1, 0.34, 0.025, 0.46)
  addRouteLine(group, offsetRouteCurve(routeCurve, -laneOffset - laneWidth * 0.56), 0xd9edf1, 0.34, 0.025, 0.34)
  addDashMarkers(group, routeCurve, 42, 0, 0xeaf6f8, 0.72, 1.65, 0.18)
  addDashMarkers(group, innerLaneCurve, 22, 0, 0xbde7ef, 0.36, 1.35, 0.12)
  addDashMarkers(group, outerLaneCurve, 18, 0, 0xffc56d, 0.38, 1.18, 0.12)

  scene.add(group)
  return group
}

function addRouteLine(group, curve, color, y, radius, opacity) {
  const points = curve.getSpacedPoints(260).map((point) => new THREE.Vector3(point.x, y, point.z))
  const lineCurve = new THREE.CatmullRomCurve3(points, true, 'catmullrom', 0.42)
  const line = new THREE.Mesh(
    new THREE.TubeGeometry(lineCurve, 260, radius, 5, true),
    new THREE.MeshBasicMaterial({ color, transparent: true, opacity }),
  )
  group.add(line)
}

function addDashMarkers(group, curve, count, offset, color, opacity, length, width) {
  const material = new THREE.MeshBasicMaterial({ color, transparent: true, opacity })
  for (let index = 0; index < count; index += 1) {
    const phase = index / count
    const point = offsetRoutePoint(curve, phase, offset)
    const tangent = curve.getTangentAt(phase)
    const marker = new THREE.Mesh(new THREE.BoxGeometry(width, 0.055, length), material)
    marker.position.set(point.x, 0.38, point.z)
    marker.rotation.y = Math.atan2(tangent.x, tangent.z)
    group.add(marker)
  }
}

function addNodes() {
  const group = new THREE.Group()
  const counts = stationOccupancyCounts()
  const nodes = (props.nodes.length ? props.nodes : [
    { name: '出发点', x: 178, y: 352, tone: 'start' },
    { name: '装载点', x: 522, y: 134, tone: 'load' },
    { name: '卸载点', x: 848, y: 292, tone: 'unload' },
    { name: '5G基站', x: 452, y: 410, tone: 'station' },
  ]).filter((node) => node.tone !== 'park')
  nodes.forEach((node) => {
    const position = mapDisplayPoint(...displayCoordinatesForNode(node))
    group.add(createNodeModel(node, position, counts[node.tone] || 0))
  })
  scene.add(group)
  return group
}

function createNodeModel(node, position, stationCount = 0) {
  const group = new THREE.Group()
  const material = nodeMaterial(node.tone)
  const dark = new THREE.MeshStandardMaterial({ color: 0x18212a, roughness: 0.72 })
  const concrete = new THREE.MeshStandardMaterial({ color: 0x9da690, roughness: 0.88, metalness: 0.02 })
  const hazard = new THREE.MeshStandardMaterial({ color: 0xf6b945, roughness: 0.58, metalness: 0.08 })
  const pad = new THREE.Mesh(new THREE.CylinderGeometry(4.8, 5.2, 0.28, 42), concrete)
  pad.scale.z = 0.72
  pad.position.y = 0.14
  pad.receiveShadow = props.mode !== 'scene'
  const padEdge = new THREE.Mesh(
    new THREE.TorusGeometry(4.95, 0.055, 6, 64),
    new THREE.MeshBasicMaterial({ color: 0xe8dfbd, transparent: true, opacity: 0.36 }),
  )
  padEdge.rotation.x = Math.PI / 2
  padEdge.scale.z = 0.72
  padEdge.position.y = 0.34
  group.add(pad, padEdge)

  if (node.tone === 'station') {
    const cabin = new THREE.Mesh(new THREE.BoxGeometry(3.6, 2.0, 3.2), material)
    cabin.position.set(-2.4, 1.2, 0.4)
    const pole = new THREE.Mesh(new THREE.CylinderGeometry(0.22, 0.32, 10.6, 14), material)
    pole.position.set(1.2, 5.2, 0)
    const beacon = new THREE.Mesh(
      new THREE.SphereGeometry(0.72, 18, 12),
      new THREE.MeshStandardMaterial({ color: 0x8af5d2, emissive: 0x2ae6a0, emissiveIntensity: 1.4, roughness: 0.35 }),
    )
    beacon.position.set(1.2, 10.75, 0)
    ;[2.2, 3.2].forEach((radius, index) => {
      const ring = new THREE.Mesh(
        new THREE.TorusGeometry(radius, 0.035, 8, 42, Math.PI * 1.12),
        new THREE.MeshBasicMaterial({ color: 0x6fffd2, transparent: true, opacity: 0.48 - index * 0.12 }),
      )
      ring.position.set(1.2, 8.4 + index * 0.82, 0)
      ring.rotation.x = Math.PI / 2
      group.add(ring)
    })
    group.add(cabin, pole, beacon)
  } else if (node.tone === 'load') {
    const bin = new THREE.Mesh(new THREE.BoxGeometry(4.8, 2.4, 3.6), material)
    bin.position.set(-2.0, 1.7, 0)
    const canopy = new THREE.Mesh(new THREE.BoxGeometry(6.6, 0.35, 4.4), hazard)
    canopy.position.set(-1.5, 3.05, 0)
    const conveyor = new THREE.Mesh(new THREE.BoxGeometry(7.4, 0.38, 0.58), hazard)
    conveyor.position.set(3.2, 2.55, -0.6)
    conveyor.rotation.z = -0.32
    const bucket = new THREE.Mesh(new THREE.BoxGeometry(1.9, 1.0, 1.4), dark)
    bucket.position.set(6.1, 1.45, -1.0)
    addRockPile(group, 3.5, 3.1, 2.2, 0x9a7442)
    group.add(bin, canopy, conveyor, bucket)
  } else if (node.tone === 'unload') {
    const dock = new THREE.Mesh(new THREE.BoxGeometry(5.8, 0.24, 3.3), dark)
    dock.position.set(0, 0.55, 0.2)
    const pointBase = new THREE.Mesh(new THREE.CylinderGeometry(0.82, 1.08, 0.42, 30), material)
    pointBase.position.set(0, 0.86, 0)
    const beacon = new THREE.Mesh(
      new THREE.SphereGeometry(0.54, 22, 14),
      new THREE.MeshStandardMaterial({ color: 0xff6f76, emissive: 0xff2530, emissiveIntensity: 0.62, roughness: 0.34 }),
    )
    beacon.position.set(0, 1.38, 0)
    beacon.userData.pulseLight = true
    const guideA = new THREE.Mesh(new THREE.BoxGeometry(4.6, 0.12, 0.14), material)
    guideA.position.set(0, 0.72, -1.35)
    const guideB = guideA.clone()
    guideB.position.z = 1.35
    group.add(dock, pointBase, beacon, guideA, guideB)
  } else if (node.tone === 'start') {
    const gateMaterial = new THREE.MeshStandardMaterial({ color: 0x2f97ff, emissive: 0x0c5ca2, emissiveIntensity: 0.36, roughness: 0.5 })
    const leftPost = new THREE.Mesh(new THREE.BoxGeometry(0.55, 3.8, 0.55), gateMaterial)
    leftPost.position.set(-3.1, 2.1, -1.4)
    const rightPost = leftPost.clone()
    rightPost.position.x = 3.1
    const cross = new THREE.Mesh(new THREE.BoxGeometry(6.8, 0.52, 0.52), gateMaterial)
    cross.position.set(0, 4.0, -1.4)
    const flag = new THREE.Mesh(new THREE.BoxGeometry(2.2, 1.05, 0.08), hazard)
    flag.position.set(2.1, 4.9, -1.4)
    const laneBar = new THREE.Mesh(new THREE.BoxGeometry(8.0, 0.18, 0.28), new THREE.MeshBasicMaterial({ color: 0x9bd7ff }))
    laneBar.position.set(0, 0.52, 2.1)
    group.add(leftPost, rightPost, cross, flag, laneBar)
  } else if (node.tone === 'park') {
    const shelter = new THREE.Mesh(new THREE.BoxGeometry(6.8, 0.45, 5.4), material)
    shelter.position.y = 3.2
    const postA = new THREE.Mesh(new THREE.BoxGeometry(0.35, 3.1, 0.35), dark)
    postA.position.set(-2.7, 1.7, -2)
    const postB = postA.clone()
    postB.position.set(2.7, 1.7, 2)
    group.add(shelter, postA, postB)
  }

  addStationLandmark(group, node.tone, node.name, stationCount)

  group.position.set(position.x, 0, position.z)
  group.traverse((child) => {
    child.castShadow = props.mode !== 'scene'
  })
  return group
}

function addStationLandmark(group, tone, name, stationCount = 0) {
  const meta = {
    start: { text: '出发点', color: 0x2f97ff, css: '#45b9ff' },
    load: { text: '装载点', color: 0xf2a13b, css: '#f7b24b' },
    unload: { text: '卸载点', color: 0xff5a62, css: '#ff686f' },
    station: { text: '5G基站', color: 0x3de0a0, css: '#42e3a5' },
  }[tone]
  if (!meta) return

  const ringMaterial = new THREE.MeshBasicMaterial({ color: meta.color, transparent: true, opacity: 0.42, side: THREE.DoubleSide })
  const ring = new THREE.Mesh(new THREE.TorusGeometry(5.4, 0.08, 8, 80), ringMaterial)
  ring.rotation.x = Math.PI / 2
  ring.position.y = 0.55
  ring.userData.pulseRing = true
  ring.userData.baseOpacity = 0.42
  const outerRing = new THREE.Mesh(
    new THREE.TorusGeometry(6.8, 0.045, 8, 90),
    new THREE.MeshBasicMaterial({ color: meta.color, transparent: true, opacity: 0.22, side: THREE.DoubleSide }),
  )
  outerRing.rotation.x = Math.PI / 2
  outerRing.position.y = 0.58
  outerRing.userData.pulseRing = true
  outerRing.userData.baseOpacity = 0.22
  outerRing.userData.pulseOffset = 0.85
  group.add(ring, outerRing)

  if (tone !== 'station') {
    const cap = new THREE.Mesh(
      new THREE.CylinderGeometry(0.62, 0.82, 0.3, 32),
      new THREE.MeshStandardMaterial({ color: meta.color, emissive: meta.color, emissiveIntensity: 0.28, roughness: 0.44 }),
    )
    cap.position.set(0, 0.84, 0)
    const pylon = new THREE.Mesh(
      new THREE.CylinderGeometry(0.18, 0.26, 4.4, 14),
      new THREE.MeshStandardMaterial({ color: meta.color, emissive: meta.color, emissiveIntensity: 0.34, roughness: 0.44 }),
    )
    pylon.position.set(-4.2, 2.35, 3.0)
    const beacon = new THREE.Mesh(
      new THREE.SphereGeometry(0.42, 18, 12),
      new THREE.MeshBasicMaterial({ color: meta.color }),
    )
    beacon.position.set(-4.2, 4.7, 3.0)
    beacon.userData.pulseLight = true
    group.add(cap, pylon, beacon)
  }

  const label = createLabelSprite(meta.text || name, meta.css)
  label.position.set(0, tone === 'station' ? 13.2 : 6.2, 0)
  group.add(label)

  if (props.mode === 'scene' && serviceStationTones.has(tone)) {
    const countBadge = createStationCountSprite(stationCount, meta.css)
    countBadge.position.set(0, 9.5, 0)
    group.add(countBadge)
  }
}

function createLabelSprite(text, color) {
  const labelCanvas = document.createElement('canvas')
  labelCanvas.width = 256
  labelCanvas.height = 92
  const context = labelCanvas.getContext('2d')
  context.clearRect(0, 0, labelCanvas.width, labelCanvas.height)
  roundRect(context, 14, 14, 228, 54, 12)
  const panelGradient = context.createLinearGradient(14, 14, 242, 68)
  panelGradient.addColorStop(0, 'rgba(8, 24, 42, 0.9)')
  panelGradient.addColorStop(1, 'rgba(12, 38, 54, 0.78)')
  context.fillStyle = panelGradient
  context.fill()
  context.strokeStyle = color
  context.lineWidth = 3
  context.stroke()
  context.beginPath()
  context.moveTo(28, 24)
  context.lineTo(228, 24)
  context.strokeStyle = 'rgba(255, 255, 255, 0.16)'
  context.lineWidth = 2
  context.stroke()
  context.fillStyle = color
  context.font = '700 30px Microsoft YaHei, sans-serif'
  context.textAlign = 'center'
  context.textBaseline = 'middle'
  context.fillText(text, 128, 42)
  const texture = new THREE.CanvasTexture(labelCanvas)
  texture.colorSpace = THREE.SRGBColorSpace
  const sprite = new THREE.Sprite(new THREE.SpriteMaterial({ map: texture, transparent: true, depthTest: false }))
  sprite.scale.set(10.4, 3.7, 1)
  sprite.userData.isLabel = true
  return sprite
}

function createStationCountSprite(count, color) {
  const labelCanvas = document.createElement('canvas')
  labelCanvas.width = 224
  labelCanvas.height = 84
  const context = labelCanvas.getContext('2d')
  context.clearRect(0, 0, labelCanvas.width, labelCanvas.height)
  roundRect(context, 16, 14, 192, 50, 12)
  context.fillStyle = 'rgba(5, 18, 32, 0.9)'
  context.fill()
  context.strokeStyle = color
  context.lineWidth = 3
  context.stroke()
  context.fillStyle = color
  context.font = '800 26px Microsoft YaHei, sans-serif'
  context.textAlign = 'center'
  context.textBaseline = 'middle'
  context.fillText(`站内 ${count} 辆`, 112, 39)
  const texture = new THREE.CanvasTexture(labelCanvas)
  texture.colorSpace = THREE.SRGBColorSpace
  const sprite = new THREE.Sprite(new THREE.SpriteMaterial({ map: texture, transparent: true, depthTest: false }))
  sprite.scale.set(8.4, 3.1, 1)
  sprite.userData.isLabel = true
  return sprite
}

function roundRect(context, x, y, width, height, radius) {
  context.beginPath()
  context.moveTo(x + radius, y)
  context.lineTo(x + width - radius, y)
  context.quadraticCurveTo(x + width, y, x + width, y + radius)
  context.lineTo(x + width, y + height - radius)
  context.quadraticCurveTo(x + width, y + height, x + width - radius, y + height)
  context.lineTo(x + radius, y + height)
  context.quadraticCurveTo(x, y + height, x, y + height - radius)
  context.lineTo(x, y + radius)
  context.quadraticCurveTo(x, y, x + radius, y)
  context.closePath()
}

function addZones() {
  const group = new THREE.Group()
  props.eventZones.forEach((zone) => {
    if (zone.type !== 'weak_coverage' && zone.type !== 'loading_congestion') return
    const point = mapDisplayPoint(zone.x, zone.y)
    const radius = Math.max(3, (zone.radius || 42) / 560 * 62)
    const color = zone.type === 'weak_coverage' ? 0x5cd6ff : 0xffc04d
    const ring = new THREE.Mesh(
      new THREE.RingGeometry(radius * 0.62, radius, 48),
      new THREE.MeshBasicMaterial({
        color,
        transparent: true,
        opacity: zone.type === 'weak_coverage' ? 0.28 : 0.22,
        side: THREE.DoubleSide,
      }),
    )
    ring.rotation.x = -Math.PI / 2
    ring.position.set(point.x, 0.82, point.z)
    ring.userData.pulseRing = true
    ring.userData.baseOpacity = zone.type === 'weak_coverage' ? 0.28 : 0.22
    ring.userData.pulseOffset = zone.type === 'weak_coverage' ? 0.2 : 1.2
    group.add(ring)

    if (zone.label) {
      const label = createLabelSprite(zone.label, zone.type === 'weak_coverage' ? '#71dfff' : '#ffc04d')
      const labelOffset = zone.type === 'loading_congestion'
        ? new THREE.Vector3(-radius * 0.95, 0, radius * 0.72)
        : new THREE.Vector3(radius * 0.42, 0, -radius * 0.72)
      label.position.set(point.x + labelOffset.x, zone.type === 'loading_congestion' ? 4.1 : 4.8, point.z + labelOffset.z)
      label.scale.set(zone.type === 'loading_congestion' ? 9.2 : 10.4, zone.type === 'loading_congestion' ? 2.85 : 3.25, 1)
      group.add(label)
    }
  })
  scene.add(group)
  return group
}

function addFleet() {
  const group = new THREE.Group()
  const trucks = props.mode === 'motion'
    ? props.trucks.filter((truck) => truck.id === props.selectedVehicleId || (!props.trucks.some((item) => item.id === props.selectedVehicleId) && truck === props.trucks[0]))
    : props.trucks
  const visibleTrucks = props.mode === 'scene'
    ? trucks.filter((source) => !stationForTruck(source))
    : trucks

  visibleTrucks.forEach((source) => {
    const highlighted = props.mode === 'motion' || source.id === props.selectedVehicleId
    const loaded = hasTruckOreLoad(source)
    const truck = createTruck(props.mode === 'motion' ? 1.28 : 0.82, highlighted, source.tone, loaded)
    truck.userData.source = source
    truck.userData.isTruck = true
    truck.userData.truckId = source.id
    truck.userData.tone = source.tone
    truck.userData.loaded = loaded
    truck.userData.safetyKey = safetyKeyForSource(source)
    truck.userData.phase = routePhaseForSource(source)
    truck.userData.targetPhase = truck.userData.phase
    truck.userData.sourceUpdatedAt = performance.now()
    placeTruck(truck, source, true)
    addTruckSafetyRing(truck, source)
    group.add(truck)
  })
  if (props.mode === 'scene') addCommunicationLinks(group, visibleTrucks)

  scene.add(group)
  return group
}

function handlePointerMove(event) {
  if (props.mode !== 'scene' || !renderer || !camera || !fleetGroup?.children?.length || !host.value) return
  const rect = renderer.domElement.getBoundingClientRect()
  if (!rect.width || !rect.height) return

  pointer.x = ((event.clientX - rect.left) / rect.width) * 2 - 1
  pointer.y = -((event.clientY - rect.top) / rect.height) * 2 + 1
  raycaster.setFromCamera(pointer, camera)

  const intersections = raycaster.intersectObjects(fleetGroup.children, true)
  const truck = intersections
    .map(({ object }) => truckRootForObject(object))
    .find(Boolean)

  if (!truck?.userData?.source) {
    clearHoveredTruck()
    return
  }

  hoveredTruck.value = truck.userData.source
  updateHoverCardPosition(event.clientX - rect.left, event.clientY - rect.top)
}

function truckRootForObject(object) {
  let current = object
  while (current) {
    if (current.userData?.isTruck) return current
    if (current === fleetGroup) break
    current = current.parent
  }
  return null
}

function updateHoverCardPosition(localX, localY) {
  if (!host.value) return
  const cardWidth = 176
  const cardHeight = 88
  const padding = 14
  const x = clampValue(localX + 18, padding, Math.max(padding, host.value.clientWidth - cardWidth - padding))
  const y = clampValue(localY - cardHeight - 12, padding, Math.max(padding, host.value.clientHeight - cardHeight - padding))
  hoverCardStyle.value = {
    left: `${x}px`,
    top: `${y}px`,
  }
}

function clearHoveredTruck() {
  hoveredTruck.value = null
}

function addTruckSafetyRing(truck, source) {
  const probability = Number(source?.collisionProbability || source?.collision_probability_percent || 0)
  const passive = source?.controlMode === 'passive_plc' || source?.control_mode === 'passive_plc'
  if (probability <= 0 && !passive) return
  const color = probability > 70 ? 0xff5a62 : probability > 25 ? 0xf6b945 : 0x45d7ff
  const ring = new THREE.Mesh(
    new THREE.RingGeometry(5.8, 6.25, 64),
    new THREE.MeshBasicMaterial({
      color,
      transparent: true,
      opacity: probability > 0 ? 0.24 : 0.13,
      depthWrite: false,
      side: THREE.DoubleSide,
    }),
  )
  ring.rotation.x = -Math.PI / 2
  ring.position.y = 0.1
  ring.userData.pulseRing = true
  ring.userData.baseOpacity = ring.material.opacity
  ring.userData.pulseOffset = pseudoRandom(Number.parseInt(String(source?.id || '1').replace(/\D/g, ''), 10) || 1)
  truck.add(ring)
}

function syncMotionFleetSource() {
  if (props.mode !== 'motion' || !fleetGroup) return false
  const source = selectedTruck.value
  const truck = fleetGroup.children.find((child) => child.userData.isTruck)
  if (!source || !truck) return false

  const loaded = hasTruckOreLoad(source)
  if (
    truck.userData.truckId !== source.id
    || truck.userData.tone !== source.tone
    || truck.userData.loaded !== loaded
    || truck.userData.safetyKey !== safetyKeyForSource(source)
  ) {
    return false
  }

  truck.userData.source = source
  truck.userData.targetPhase = routePhaseForSource(source)
  truck.userData.sourceUpdatedAt = performance.now()
  return true
}

function safetyKeyForSource(source) {
  const probability = Math.round(Number(source?.collisionProbability || source?.collision_probability_percent || 0) / 10)
  const mode = source?.controlMode || source?.control_mode || ''
  return `${mode}-${probability}`
}

function addCommunicationLinks(group, trucks) {
  const station = props.nodes.find((node) => node.tone === 'station') || { x: 452, y: 410 }
  const stationPoint = mapDisplayPoint(...displayCoordinatesForNode(station))
  const start = new THREE.Vector3(stationPoint.x, 10.8, stationPoint.z)
  trucks.slice(0, 10).forEach((source, index) => {
    const pose = routePoseForSource(source)
    const end = new THREE.Vector3(pose.position.x, 3.0, pose.position.z)
    const mid = new THREE.Vector3(
      (start.x + end.x) / 2,
      7.2 + pseudoRandom(index + 31) * 3.6,
      (start.z + end.z) / 2,
    )
    const linkCurve = new THREE.CatmullRomCurve3([start, mid, end], false, 'catmullrom', 0.24)
    const material = new THREE.MeshBasicMaterial({
      color: communicationColorForTone(source.tone),
      transparent: true,
      opacity: source.tone === 'danger' || source.tone === 'stop' ? 0.34 : 0.22,
      depthWrite: false,
    })
    const link = new THREE.Mesh(new THREE.TubeGeometry(linkCurve, 28, 0.018, 4, false), material)
    link.userData.commLink = true
    link.userData.baseOpacity = material.opacity
    link.userData.pulseOffset = index * 0.31
    group.add(link)
  })
}

function displayCoordinatesForNode(node) {
  if (node?.tone === 'station') return [500, 280]
  return [node?.x, node?.y]
}

function displayNodes() {
  return (props.nodes.length ? props.nodes : fallbackSceneNodes).filter((node) => node.tone !== 'park')
}

function serviceStationNodes() {
  return displayNodes().filter((node) => serviceStationTones.has(node.tone))
}

function stationOccupancyCounts() {
  const counts = { start: 0, load: 0, unload: 0 }
  props.trucks.forEach((source) => {
    const station = stationForTruck(source)
    if (station) counts[station.tone] += 1
  })
  return counts
}

function stationForTruck(source) {
  if (!source) return null
  const pose = routePoseForSource(source)
  let nearestStation = null
  let nearestDistance = Infinity

  serviceStationNodes().forEach((node) => {
    const center = mapDisplayPoint(...displayCoordinatesForNode(node))
    const distance = Math.hypot(pose.position.x - center.x, pose.position.z - center.z)
    if (distance <= stationHoldRadius && distance < nearestDistance) {
      nearestStation = node
      nearestDistance = distance
    }
  })

  return nearestStation
}

function hasTruckOreLoad(source) {
  const explicitLoad = Number(source?.load)
  if (Number.isFinite(explicitLoad)) return explicitLoad > 0
  if (source?.loaded === true || source?.loadState === 'loaded') return true
  if (source?.loaded === false || source?.loadState === 'empty') return false

  const taskText = `${source?.next || ''}${source?.status || ''}${source?.action || ''}`
  if (/卸载点\s*(->|→)|出发点\s*(->|→)\s*装载点|装载点前|装载排队|驶向装载点|返回|回到|停车区/.test(taskText)) return false
  if (/装载点\s*(->|→)\s*卸载点|驶向卸载点|卸载点|卸载排队/.test(taskText)) return true

  const loadPhase = stationPhase('load')
  const unloadPhase = stationPhase('unload')
  const truckPhase = routePhaseForSource(source)
  return isPhaseBetween(truckPhase, loadPhase, unloadPhase)
}

function stationPhase(tone) {
  const node = serviceStationNodes().find((item) => item.tone === tone)
  if (!node) return Number.NaN
  return routePhaseForPoint(mapDisplayPoint(...displayCoordinatesForNode(node)))
}

function routePhaseForSource(source) {
  if (!source) return Number.NaN
  return routePhaseForPoint(mapDisplayPoint(source.x, source.y))
}

function routePhaseForPoint(point) {
  if (!routeCurve) return Number.NaN
  return nearestCurvePhase(point)
}

function isPhaseBetween(phase, start, end) {
  if (![phase, start, end].every(Number.isFinite)) return false
  if (start <= end) return phase >= start && phase < end
  return phase >= start || phase < end
}

function createTruck(scale = 1, highlighted = false, tone = 'normal', loaded = true) {
  const group = new THREE.Group()
  group.scale.setScalar(scale)

  const palette = truckPalette(tone, highlighted)
  const bodyMaterial = new THREE.MeshStandardMaterial({
    color: palette.body,
    roughness: 0.48,
    metalness: 0.18,
  })
  const bedMaterial = new THREE.MeshStandardMaterial({ color: palette.bed, roughness: 0.56, metalness: 0.12 })
  const darkMaterial = new THREE.MeshStandardMaterial({ color: 0x060b10, roughness: 0.78 })
  const rubberMaterial = new THREE.MeshStandardMaterial({ color: 0x030609, roughness: 0.86 })
  const rimMaterial = new THREE.MeshStandardMaterial({ color: 0x7a8792, roughness: 0.44, metalness: 0.36 })
  const sensorMaterial = new THREE.MeshStandardMaterial({ color: 0x9af4ff, emissive: 0x1f9fcc, emissiveIntensity: highlighted ? 1.2 : 0.72, roughness: 0.28 })
  const lampMaterial = new THREE.MeshStandardMaterial({ color: 0xfff7bf, emissive: 0xffdc73, emissiveIntensity: highlighted ? 1.9 : 1.25 })

  const chassis = new THREE.Mesh(new THREE.BoxGeometry(4.7, 0.72, 8.8), darkMaterial)
  chassis.position.y = 0.92
  const bed = new THREE.Mesh(new THREE.BoxGeometry(4.5, 1.3, 4.9), bedMaterial)
  bed.position.set(0, 1.82, 1.55)
  const bedLeft = new THREE.Mesh(new THREE.BoxGeometry(0.22, 1.0, 4.9), bedMaterial)
  bedLeft.position.set(-2.36, 2.24, 1.55)
  const bedRight = bedLeft.clone()
  bedRight.position.x = 2.36
  const bedBack = new THREE.Mesh(new THREE.BoxGeometry(4.5, 1.0, 0.24), bedMaterial)
  bedBack.position.set(0, 2.24, 4.05)
  const cabin = new THREE.Mesh(new THREE.BoxGeometry(3.55, 1.9, 2.35), bodyMaterial)
  cabin.position.set(0, 1.95, -2.9)
  const hood = new THREE.Mesh(new THREE.BoxGeometry(4.1, 1.05, 1.15), bodyMaterial)
  hood.position.set(0, 1.52, -4.42)
  const grille = new THREE.Mesh(new THREE.BoxGeometry(3.2, 0.62, 0.08), darkMaterial)
  grille.position.set(0, 1.54, -5.04)
  const windshield = new THREE.Mesh(
    new THREE.BoxGeometry(2.55, 0.72, 0.08),
    sensorMaterial,
  )
  windshield.position.set(0, 2.4, -4.12)
  const lidar = new THREE.Mesh(new THREE.CylinderGeometry(0.36, 0.42, 0.34, 18), sensorMaterial)
  lidar.position.set(0, 3.08, -2.92)

  const lampLeft = new THREE.Mesh(new THREE.SphereGeometry(0.22, 12, 8), lampMaterial)
  lampLeft.position.set(-1.55, 1.43, -5.12)
  const lampRight = lampLeft.clone()
  lampRight.position.x = 1.25
  lampRight.position.x = 1.55

  const bumper = new THREE.Mesh(new THREE.BoxGeometry(4.8, 0.42, 0.34), darkMaterial)
  bumper.position.set(0, 1.02, -5.28)
  group.add(chassis, bed, bedLeft, bedRight, bedBack, cabin, hood, grille, windshield, lidar, lampLeft, lampRight, bumper)
  addBedInterior(group, loaded)
  if (loaded) addOreLoad(group)

  const dust = new THREE.Mesh(
    new THREE.CircleGeometry(1.45, 24),
    new THREE.MeshBasicMaterial({ color: 0xd6c79b, transparent: true, opacity: highlighted ? 0.16 : 0.1, depthWrite: false }),
  )
  dust.rotation.x = -Math.PI / 2
  dust.position.set(0, 0.08, 5.05)
  dust.scale.set(1.75, 0.48, 1)
  dust.userData.isDust = true
  dust.userData.baseOpacity = highlighted ? 0.16 : 0.1
  group.add(dust)

  for (const x of [-2.55, 2.55]) {
    for (const z of [-3.5, -0.35, 2.85]) {
      const wheel = new THREE.Mesh(new THREE.CylinderGeometry(0.74, 0.74, 0.54, 22), rubberMaterial)
      wheel.position.set(x, 0.72, z)
      wheel.rotation.z = Math.PI / 2
      wheel.userData.isWheel = true
      group.add(wheel)
      const rim = new THREE.Mesh(new THREE.CylinderGeometry(0.34, 0.34, 0.58, 18), rimMaterial)
      rim.position.copy(wheel.position)
      rim.rotation.z = Math.PI / 2
      group.add(rim)
    }
  }

  ;[-2.58, 2.58].forEach((x) => {
    const rail = new THREE.Mesh(new THREE.BoxGeometry(0.18, 0.18, 7.2), darkMaterial)
    rail.position.set(x, 1.42, 0.25)
    group.add(rail)
  })

  group.traverse((child) => {
    if (child.isMesh) {
      child.castShadow = props.mode !== 'scene'
      child.receiveShadow = props.mode !== 'scene'
    }
  })

  return group
}

function addBedInterior(group, loaded) {
  const floor = new THREE.Mesh(
    new THREE.BoxGeometry(3.8, 0.08, 4.05),
    new THREE.MeshStandardMaterial({
      color: loaded ? 0x604d37 : 0x15191d,
      roughness: 0.92,
      metalness: 0.08,
    }),
  )
  floor.position.set(0, 2.52, 1.55)
  group.add(floor)

  if (loaded) return

  const innerLeft = new THREE.Mesh(
    new THREE.BoxGeometry(0.08, 0.12, 3.8),
    new THREE.MeshBasicMaterial({ color: 0x232b32, transparent: true, opacity: 0.75 }),
  )
  innerLeft.position.set(-1.92, 2.6, 1.55)
  const innerRight = innerLeft.clone()
  innerRight.position.x = 1.92
  const innerBack = new THREE.Mesh(
    new THREE.BoxGeometry(3.78, 0.12, 0.08),
    new THREE.MeshBasicMaterial({ color: 0x232b32, transparent: true, opacity: 0.75 }),
  )
  innerBack.position.set(0, 2.6, 3.42)
  group.add(innerLeft, innerRight, innerBack)
}

function addOreLoad(group) {
  const material = new THREE.MeshStandardMaterial({ color: 0x8c724f, roughness: 0.96, metalness: 0.02 })
  for (let index = 0; index < 7; index += 1) {
    const rock = new THREE.Mesh(new THREE.DodecahedronGeometry(0.32 + pseudoRandom(index + 41) * 0.18, 0), material)
    rock.position.set(
      -1.55 + pseudoRandom(index + 51) * 3.1,
      2.58 + pseudoRandom(index + 61) * 0.28,
      0.15 + pseudoRandom(index + 71) * 2.45,
    )
    rock.rotation.set(pseudoRandom(index + 81) * Math.PI, pseudoRandom(index + 91) * Math.PI, 0)
    group.add(rock)
  }
}

function animate(now) {
  if (!renderer) return
  const elapsed = (now - startTime) / 1000
  const deltaSeconds = Math.min(0.08, Math.max(0, (now - lastFrameTime) / 1000 || 1 / 60))
  lastFrameTime = now
  updateFleet(elapsed, deltaSeconds)
  updateSceneDynamics(elapsed)
  if (props.mode === 'motion') setCameraForMode(elapsed, deltaSeconds)
  controls?.update()
  renderer.render(scene, camera)
  animationFrame = requestAnimationFrame(animate)
}

function updateSceneDynamics(elapsed) {
  if (props.mode !== 'scene' || !scene) return
  scene.traverse((child) => {
    if (child.userData.pulseRing) {
      const wave = (Math.sin(elapsed * 1.45 + (child.userData.pulseOffset || 0)) + 1) / 2
      const scale = 1 + wave * 0.035
      child.scale.setScalar(scale)
      if (child.material?.opacity !== undefined) {
        child.material.opacity = (child.userData.baseOpacity || 0.24) + wave * 0.08
      }
    }
    if (child.userData.commLink && child.material?.opacity !== undefined) {
      const wave = (Math.sin(elapsed * 2.1 + (child.userData.pulseOffset || 0)) + 1) / 2
      child.material.opacity = (child.userData.baseOpacity || 0.2) * (0.68 + wave * 0.52)
    }
    if (child.userData.pulseLight && child.material?.emissiveIntensity !== undefined) {
      child.material.emissiveIntensity = 0.52 + Math.sin(elapsed * 2.6) * 0.16
    }
    if (child.userData.isDust && child.material?.opacity !== undefined) {
      child.material.opacity = (child.userData.baseOpacity || 0.1) * (0.72 + Math.sin(elapsed * 1.8) * 0.16)
    }
  })
}

function updateFleet(elapsed, deltaSeconds) {
  if (!fleetGroup) return
  fleetGroup.children.forEach((truck) => {
    if (!truck.userData.isTruck) return
    placeTruck(truck, truck.userData.source, false, deltaSeconds)
    const speed = parseFloat(truck.userData.source?.speed) || 0
    truck.traverse((child) => {
      if (child.userData.isWheel) child.rotation.x = elapsed * Math.max(1.2, speed / 4)
    })
  })
}

function placeTruck(truck, source, instant = false, deltaSeconds = 1 / 60) {
  if (!source) return
  const pose = props.mode === 'motion'
    ? motionPoseForTruck(truck, source, instant, deltaSeconds)
    : routePoseForSource(source)
  const target = new THREE.Vector3(pose.position.x, 0.08, pose.position.z)
  if (instant) truck.position.copy(target)
  else truck.position.lerp(target, smoothAlpha(props.mode === 'motion' ? 5.6 : 9.0, deltaSeconds))
  truck.rotation.y = instant
    ? pose.rotation
    : lerpAngle(truck.rotation.y, pose.rotation, smoothAlpha(7.2, deltaSeconds))
}

function setCameraForMode(elapsed, deltaSeconds = 1 / 60, instant = false) {
  if (props.mode !== 'motion') return
  const source = selectedTruck.value
  if (!source) return
  const trackedTruck = fleetGroup?.children.find((child) => child.userData.isTruck && child.userData.truckId === source.id)
  const pose = trackedTruck
    ? { position: trackedTruck.position, rotation: trackedTruck.rotation.y }
    : routePoseForSource(source)
  const point = pose.position
  const heading = pose.rotation
  const forward = new THREE.Vector3(-Math.sin(heading), 0, -Math.cos(heading)).normalize()
  const side = new THREE.Vector3(Math.cos(heading), 0, -Math.sin(heading)).normalize()
  const target = point.clone().addScaledVector(forward, 10)
  target.y = 2.6
  const cameraTarget = point.clone()
    .addScaledVector(forward, -18)
    .addScaledVector(side, 9)
  cameraTarget.y = 12.5 + Math.sin(elapsed * 0.7) * 0.35
  const alpha = smoothAlpha(4.8, deltaSeconds)
  if (instant) {
    camera.position.copy(cameraTarget)
    cameraLookTarget.copy(target)
  } else {
    camera.position.lerp(cameraTarget, alpha)
    cameraLookTarget.lerp(target, smoothAlpha(5.8, deltaSeconds))
  }
  camera.lookAt(cameraLookTarget)
}

function routePoseForSource(source) {
  const raw = mapDisplayPoint(source.x, source.y)
  if (!routeCurve) {
    return {
      position: raw,
      rotation: degToRad(source.angle || 0) + Math.PI / 2,
    }
  }
  const phase = nearestCurvePhase(raw)
  const position = offsetRoutePoint(routeCurve, phase, laneOffsetForSource(source))
  const tangent = routeCurve.getTangentAt(phase).normalize()
  return {
    position,
    rotation: Math.atan2(-tangent.x, -tangent.z),
  }
}

function motionPoseForTruck(truck, source, instant, deltaSeconds) {
  if (!routeCurve) return routePoseForSource(source)

  const sourcePhase = Number.isFinite(truck.userData.targetPhase)
    ? truck.userData.targetPhase
    : routePhaseForSource(source)
  if (!Number.isFinite(truck.userData.phase) || instant) {
    truck.userData.phase = sourcePhase
  }

  const speedKmh = parseFloat(source?.speed) || 0
  const updateAgeSeconds = Math.max(0, (performance.now() - (truck.userData.sourceUpdatedAt || performance.now())) / 1000)
  const predictedPhase = wrapPhase(sourcePhase + phaseRateForSpeed(speedKmh) * updateAgeSeconds)
  const deltaPhase = shortestPhaseDelta(truck.userData.phase, predictedPhase)
  truck.userData.phase = wrapPhase(
    truck.userData.phase + deltaPhase * smoothAlpha(4.2, deltaSeconds),
  )
  return routePoseAtPhase(truck.userData.phase, source)
}

function routePoseAtPhase(phase, source) {
  const safePhase = wrapPhase(phase)
  const position = offsetRoutePoint(routeCurve, safePhase, laneOffsetForSource(source))
  const tangent = routeCurve.getTangentAt(safePhase).normalize()
  return {
    position,
    rotation: Math.atan2(-tangent.x, -tangent.z),
  }
}

function phaseRateForSpeed(speedKmh) {
  const routeLength = Math.max(0.1, Number(props.routeLengthKm) || 6)
  const timeScale = Math.max(0, Number(props.timeScale) || 1)
  return (Math.max(0, speedKmh) / 3600 / routeLength) * timeScale
}

function wrapPhase(phase) {
  return ((phase % 1) + 1) % 1
}

function shortestPhaseDelta(current, target) {
  return ((target - current + 1.5) % 1) - 0.5
}

function smoothAlpha(rate, deltaSeconds) {
  return 1 - Math.exp(-rate * Math.max(0, deltaSeconds))
}

function lerpAngle(current, target, alpha) {
  return current + Math.atan2(Math.sin(target - current), Math.cos(target - current)) * alpha
}

function nearestCurvePhase(point) {
  let bestPhase = 0
  let bestDistance = Infinity
  const samples = 160
  for (let index = 0; index < samples; index += 1) {
    const phase = index / samples
    const sample = routeCurve.getPointAt(phase)
    const distance = sample.distanceToSquared(point)
    if (distance < bestDistance) {
      bestDistance = distance
      bestPhase = phase
    }
  }
  return bestPhase
}

function buildRouteCurve() {
  const points = parseRoutePath(props.routePath)
  const sourcePoints = points.length >= 4 ? points : fallbackRoutePoints
  const routePoints = sourcePoints.map(scaleScenePoint)
  return new THREE.CatmullRomCurve3(routePoints, true, 'catmullrom', 0.42)
}

function scaledRouteCurve(scale) {
  const points = routeCurve.getSpacedPoints(120).map((point) => new THREE.Vector3(point.x * scale, point.y, point.z * scale))
  return new THREE.CatmullRomCurve3(points, true, 'catmullrom', 0.42)
}

function offsetRouteCurve(curve, offset, segments = 220) {
  const points = []
  for (let index = 0; index < segments; index += 1) {
    points.push(offsetRoutePoint(curve, index / segments, offset))
  }
  return new THREE.CatmullRomCurve3(points, true, 'catmullrom', 0.42)
}

function offsetRoutePoint(curve, phase, offset) {
  const point = curve.getPointAt(phase)
  if (!offset) return point
  const tangent = curve.getTangentAt(phase).normalize()
  const inward = new THREE.Vector3(tangent.z, 0, -tangent.x).normalize()
  if (inward.dot(point.clone().multiplyScalar(-1)) < 0) inward.negate()
  return point.clone().addScaledVector(inward, offset)
}

function laneOffsetForSource(source) {
  if (source?.lane === 'outer') return -laneOffset
  if (source?.lane === 'inner') return laneOffset
  const tone = source?.tone || ''
  const action = `${source?.action || ''}${source?.status || ''}${source?.next || ''}`
  const shouldAvoid = ['reroute', 'danger'].includes(tone) || /绕行|避让|超车|故障/.test(action)
  return shouldAvoid ? -laneOffset : laneOffset
}

function createRoadRibbon(curve, width, y, material, segments = 260) {
  const vertices = []
  const indices = []
  for (let index = 0; index <= segments; index += 1) {
    const phase = index / segments
    const point = curve.getPointAt(phase)
    const tangent = curve.getTangentAt(phase).normalize()
    const normal = new THREE.Vector3(tangent.z, 0, -tangent.x).normalize()
    const left = point.clone().addScaledVector(normal, width / 2)
    const right = point.clone().addScaledVector(normal, -width / 2)
    vertices.push(left.x, y, left.z, right.x, y, right.z)
  }
  for (let index = 0; index < segments; index += 1) {
    const a = index * 2
    indices.push(a, a + 1, a + 2, a + 1, a + 3, a + 2)
  }
  const geometry = new THREE.BufferGeometry()
  geometry.setAttribute('position', new THREE.Float32BufferAttribute(vertices, 3))
  geometry.setIndex(indices)
  geometry.computeVertexNormals()
  return new THREE.Mesh(geometry, material)
}

function addRockPile(group, x, z, size, color) {
  const material = new THREE.MeshStandardMaterial({ color, roughness: 0.98, metalness: 0.02 })
  for (let index = 0; index < 5; index += 1) {
    const cone = new THREE.Mesh(
      new THREE.ConeGeometry(size * (0.38 + index * 0.055), size * (0.36 + index * 0.04), 7),
      material,
    )
    cone.position.set(
      x + Math.cos(index * 1.7) * size * 0.28,
      size * 0.18,
      z + Math.sin(index * 1.3) * size * 0.22,
    )
    cone.rotation.y = index * 0.6
    cone.castShadow = true
    cone.receiveShadow = true
    group.add(cone)
  }
}

function parseRoutePath(path) {
  if (!path) return []
  const values = path.match(/-?\d+(?:\.\d+)?/g)?.map(Number) || []
  const points = []
  for (let index = 0; index < values.length - 1; index += 2) {
    points.push(mapSvgPoint(values[index], values[index + 1]))
  }
  return points
}

function mapDisplayPoint(x, y) {
  const point = mapSvgPoint(x, y)
  return scaleScenePoint(point)
}

function mapSvgPoint(x, y) {
  return new THREE.Vector3(((Number(x) || 0) - 500) / 1000 * 108, 0, ((Number(y) || 0) - 280) / 560 * 62)
}

function scaleScenePoint(point) {
  return new THREE.Vector3(point.x * sceneRouteScale.x, point.y, point.z * sceneRouteScale.z)
}

function nodeMaterial(tone) {
  const colors = {
    start: 0x2f97ff,
    park: 0x2377d8,
    load: 0xf2a13b,
    unload: 0xff5a62,
    station: 0x3de0a0,
  }
  const color = colors[tone] || 0x2f97ff
  return new THREE.MeshStandardMaterial({ color, emissive: color, emissiveIntensity: tone === 'station' ? 0.65 : 0.22, roughness: 0.56 })
}

function truckPalette(tone, highlighted) {
  if (highlighted) return { body: 0x39bdf6, bed: 0xffc54f }
  if (tone === 'danger') return { body: 0xff5a62, bed: 0x3a4250 }
  if (tone === 'stop') return { body: 0x8da8c8, bed: 0x3a4250 }
  if (tone === 'warn') return { body: 0xffb238, bed: 0x2f8fd0 }
  if (tone === 'reroute') return { body: 0x35c4ff, bed: 0xf3a13b }
  return { body: 0x1688ff, bed: 0x1f6fea }
}

function communicationColorForTone(tone) {
  if (tone === 'danger') return 0xff6b72
  if (tone === 'stop') return 0x9fb2ca
  if (tone === 'warn') return 0xffc24a
  if (tone === 'reroute') return 0x55d7ff
  return 0x65cfff
}

function clampValue(value, min, max) {
  return Math.min(Math.max(value, min), max)
}

function pseudoRandom(seed) {
  const value = Math.sin(seed * 12.9898) * 43758.5453
  return value - Math.floor(value)
}

function degToRad(value) {
  return (Number(value) || 0) * Math.PI / 180
}

function resize() {
  if (!host.value || !renderer || !camera) return
  const width = Math.max(host.value.clientWidth, 1)
  const height = Math.max(host.value.clientHeight, 1)
  renderer.setSize(width, height, false)
  camera.aspect = width / height
  camera.updateProjectionMatrix()
}

function clearLayer(layer) {
  if (!layer) return
  scene.remove(layer)
  disposeObject(layer)
}

function disposeScene() {
  if (!scene) return
  disposeObject(scene)
  controls?.dispose()
  controls = null
  renderer?.dispose()
  renderer = null
  scene = null
  camera = null
}

function disposeObject(object) {
  object.traverse((child) => {
    child.geometry?.dispose()
    if (Array.isArray(child.material)) {
      child.material.forEach((material) => {
        material.map?.dispose()
        material.dispose()
      })
    } else {
      child.material?.map?.dispose()
      child.material?.dispose()
    }
  })
}
</script>
