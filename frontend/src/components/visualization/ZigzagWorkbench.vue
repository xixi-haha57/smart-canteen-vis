<script setup lang="ts">
import { ArrowLeftRight, Maximize2, Pause, Play, RotateCcw } from '@lucide/vue'
import { computed, ref, shallowRef, watch } from 'vue'
import ColoredBarcode from './ColoredBarcode.vue'
import ContactNetwork, { type NetworkCamera } from './ContactNetwork.vue'
import WorkbenchContext from './WorkbenchContext.vue'
import PeriodComparison from './PeriodComparison.vue'
import DataStatus from '../common/DataStatus.vue'
import { loadScenarioCatalog, loadZigzagCatalog } from '../../services/data'
import { loadWorkbench, requireData } from '../../services/zigzagWorkbench'
import { useAnalysisStore } from '../../stores/analysis'
import type { Grade } from '../../types/data'
import type { ZigzagAnalysis, ZigzagEvent } from '../../types/zigzag'
import { scopeLabels } from '../../types/experiments'
import { canteenName, isSimulatedSource, simulationDataNotice } from '../../utils/canteenDisplay'
import { campusClock, eventFlows, fitRange, gradeColors, gradeLabels, grades, indexedSamples, markerColors,
  type GraphNode, type TimeRange } from '../../utils/zigzagWorkbench'

const props = defineProps<{ comparison?: boolean }>()
const store = useAnalysisStore()
const scope = ref({ dataset: 'class_release', canteen: 'sim-c1', mode: 'paper' })
const filterId = ref('')
const periodsOpen = ref(false)
const root = ref<HTMLElement>()
const options = shallowRef<Awaited<ReturnType<typeof catalog>>>()
const result = shallowRef<Awaited<ReturnType<typeof loadWorkbench>>>()
const status = ref<'loading' | 'ready' | 'empty' | 'error'>('loading')
const message = ref('正在读取第三阶段结果…')
const steps = ref([32, 36])
const markers = ref([190, 200, 210])
const active = ref(props.comparison ? 0 : 1)
const ranges = ref<TimeRange[]>([[0, 540.5], [0, 540.5]])
const cameraHome = () => ({ x: 0, y: 0, scale: 1 })
const cameras = ref<NetworkCamera[]>([cameraHome(), cameraHome(), cameraHome()])
const synchronized = ref(true)
const professional = computed({ get: () => store.mode === 'technical',
  set: value => store.setMode(value ? 'technical' : 'student') })
const playing = ref(false)
const speed = ref(1)
const centered = ref(false)
const showFlows = ref(false)
const mode = ref<'grade' | 'component'>('component')
const selectedGrades = ref<Grade[]>([])
const selection = shallowRef<{ scale: number; bar?: string; memberIds: Set<string>; node?: string; slot?: number }>()

async function catalog(signal: AbortSignal) {
  const [scenarioResult, zigzagResult, experiment] = await Promise.all([
    loadScenarioCatalog(signal), loadZigzagCatalog(signal), loadZigzagCatalog(signal, 'experiment'),
  ])
  if (scenarioResult.status === 'empty' || zigzagResult.status === 'empty') return
  const scenarios = requireData(scenarioResult, '场景目录').scenarios
  const analyses = requireData(zigzagResult, '算法目录').analyses.filter(a =>
    a.grades.length === 0 && scenarios.some(s => s.datasetId === a.datasetId && s.datasetVersion === a.datasetVersion))
  return { scenarios, analyses, experiment: experiment.status === 'ready' ? experiment.data.analyses : [],
    experimentError: experiment.status === 'error' ? experiment.message : '' }
}

const scenarios = computed(() => options.value?.scenarios.filter(s => options.value?.analyses.some(a => a.datasetId === s.datasetId)) ?? [])
const canteens = computed(() => [...new Set((options.value?.analyses ?? [])
  .filter(a => a.datasetId === scope.value.dataset).map(a => a.canteenId))].sort((a, b) => (a ?? '').localeCompare(b ?? '')))
const modes = computed(() => (options.value?.analyses ?? []).filter(a =>
  a.datasetId === scope.value.dataset && (a.canteenId ?? '') === scope.value.canteen).map(a => a.nodeMode))
const baseline = computed(() => options.value?.analyses.find(a => a.datasetId === scope.value.dataset &&
  (a.canteenId ?? '') === scope.value.canteen && a.nodeMode === scope.value.mode))
const filters = computed(() => {
  const base = baseline.value
  if (!base) return []
  return options.value?.experiment.filter(a => a.datasetId === base.datasetId && a.datasetVersion === base.datasetVersion
    && a.inputHash === base.inputHash && a.canteenId === base.canteenId && a.nodeMode === base.nodeMode
    && a.algorithmVersion === base.algorithmVersion
    && a.startIndex >= base.startIndex && a.endIndex <= base.endIndex) ?? []
})
const filter = computed(() => filters.value.find(a => a.analysisId === filterId.value))
const analysis = computed(() => filter.value ?? baseline.value)
function openPeriod(id: string) {
  filterId.value = id
  root.value?.scrollIntoView()
}
const periodClock = (a: ZigzagAnalysis, index: number) => campusClock(a, index).slice(0, 8)
const filterLabel = (a: ZigzagAnalysis) => a.grades.length
  ? a.grades.map(g => scopeLabels[g]).join('＋')
  : `${scopeLabels[a.startIndex === baseline.value?.startIndex ? 'before' : a.endIndex === baseline.value?.endIndex ? 'after' : 'peak']}
    ${periodClock(a, a.startIndex)} – ${periodClock(a, a.endIndex)}`
const selectable = computed(() => result.value?.snapshots.scales.map(({ steps }) => steps) ?? [])
const verified = (r: number) => result.value?.barcodes.colored.some(s => s.steps === r && s.status === 'verified')
const bounds = computed<TimeRange>(() => analysis.value ? [analysis.value.startIndex, analysis.value.endIndex + 0.5] : [0, 540.5])
const clock = (time: number) => analysis.value ? campusClock(analysis.value, time) : ''
const duration = (r: number) => {
  const seconds = r * (analysis.value?.sampleIntervalSeconds ?? 20)
  const minutes = Math.floor(seconds / 60)
  return `${minutes ? `${minutes} 分` : ''}${seconds % 60 || !minutes ? `${seconds % 60} 秒` : ''}`
}

function initialTime() {
  const traffic = result.value?.traffic ?? []
  return traffic.reduce((best, frame) => frame.present > best.present ? frame : best, traffic[0])?.timeIndex ?? bounds.value[0]
}
const peak = computed(initialTime)
const clamp = (k: number) => Math.round(Math.max(bounds.value[0], Math.min(bounds.value[1] - 0.5, k)))
function around(time: number) {
  markers.value = props.comparison ? [clamp(time)] : [clamp(time - 10), clamp(time), clamp(time + 10)]
  active.value = props.comparison ? 0 : 1
}
function resetCamera() {
  ranges.value = [[...bounds.value], [...bounds.value]]
  cameras.value = [cameraHome(), cameraHome(), cameraHome()]
}
function reset() {
  playing.value = false
  selection.value = undefined
  selectedGrades.value = []
  showFlows.value = false
  resetCamera()
  around(initialTime())
}
watch([playing, speed, status], ([running, rate, state], _, cleanup) => {
  if (!running || state !== 'ready') return
  const timer = window.setInterval(() => {
    const slot = props.comparison ? 0 : active.value
    if (markers.value[slot] >= bounds.value[1] - 0.5) playing.value = false
    else moveMarker(slot, markers.value[slot] + 1, true)
  }, 850 / rate)
  cleanup(() => window.clearInterval(timer))
})

function setScope(dataset: string, canteen: string, nodeMode: string) {
  const list = (options.value?.analyses ?? []).filter(a => a.datasetId === dataset)
  const wanted = list.find(a => (a.canteenId ?? '') === canteen && a.nodeMode === nodeMode)
    ?? list.find(a => (a.canteenId ?? '') === canteen) ?? list[0]
  if (wanted) {
    filterId.value = ''
    scope.value = { dataset, canteen: wanted.canteenId ?? '', mode: wanted.nodeMode }
  }
}

watch(() => props.comparison, (_, _previous, cleanup) => {
  const controller = new AbortController()
  cleanup(() => controller.abort())
  void catalog(controller.signal).then(data => {
    if (controller.signal.aborted) return
    if (!data?.analyses.length) {
      status.value = 'empty'
      message.value = '暂无与当前场景版本匹配的第三阶段结果。'
      return
    }
    options.value = data
    setScope(scope.value.dataset, scope.value.canteen, scope.value.mode)
    if (!analysis.value) setScope(data.analyses[0].datasetId, '', 'presence')
  }).catch(error => {
    if (controller.signal.aborted) return
    status.value = 'error'
    message.value = error.message
  })
}, { immediate: true })

watch(analysis, async (value, _, cleanup) => {
  if (!value || !options.value) return
  const controller = new AbortController()
  cleanup(() => controller.abort())
  status.value = 'loading'
  playing.value = false
  message.value = '正在读取条形码与接触网络…'
  result.value = undefined
  store.setDataset(null)
  try {
    const release = options.value.scenarios.find(s => s.datasetId === value.datasetId && s.datasetVersion === value.datasetVersion)!
    const data = await loadWorkbench(value, release, controller.signal, filter.value ? 'experiment' : 'baseline')
    if (controller.signal.aborted) return
    result.value = data
    store.setDataset({ id: value.datasetId, version: value.datasetVersion })
    store.setCanteen(value.canteenId)
    const scales = data.barcodes.colored.filter(s => s.status === 'verified').map(s => s.steps)
    const recommendation = data.scores.recommendations.find(point => scales.includes(point.rightSteps))?.rightSteps
    const demo = props.comparison && !filter.value && value.datasetId === 'class_release' &&
      value.canteenId === 'sim-c1' && value.nodeMode === 'paper' && scales.includes(10) && scales.includes(32)
    const left = demo ? 10 : (!props.comparison ? recommendation : undefined) ?? (scales.includes(32) ? 32 : scales[0] ?? selectable.value[0])
    const right = demo ? 32 : scales.includes(36) ? 36 : scales.find(r => r !== left) ??
      selectable.value.find(r => r !== left && r > 0) ?? left
    steps.value = [left, right]
    reset()
    status.value = 'ready'
  } catch (error) {
    if (controller.signal.aborted) return
    status.value = 'error'
    message.value = error instanceof Error ? error.message : '工作台数据读取失败'
  }
})

const scaleData = computed(() => steps.value.map(r => {
  const data = result.value
  if (!data) return
  const colored = data.barcodes.colored.find(s => s.steps === r && s.status === 'verified')
  const paths = colored?.paths
  const samples = indexedSamples(paths ?? [])
  const events = data.events.scales.find(s => s.steps === r)?.events ?? []
  const frames = new Map(data.snapshots.scales.find(s => s.steps === r)?.frames.map(f => [f.timeIndex, f]))
  return { paths, samples, events, frames,
    intervals: data.barcodes.mathematical.find(s => s.steps === r)?.intervals,
    flows: paths ? eventFlows(events, samples) : [] }
}))

const graphCache = new Map<string, ReturnType<NonNullable<typeof result.value>['network']>>()
watch(result, () => graphCache.clear(), { flush: 'sync' })
const panels = computed(() => (props.comparison ? [markers.value[0], markers.value[0]] : markers.value).map((time, slot) => {
  const side = props.comparison ? slot : 0
  const scale = scaleData.value[side]
  const frame = scale?.frames.get(time)
  if (!frame || !scale || !result.value) return
  const key = `${steps.value[side]}:${time}`
  try {
    let graph = graphCache.get(key)
    if (!graph) {
      graph = result.value.network(frame, scale.paths ? scale.samples.get(time) ?? [] : undefined)
      if (graphCache.size >= 60) graphCache.delete(graphCache.keys().next().value!)
      graphCache.set(key, graph)
    }
    return { frame, graph }
  } catch (error) {
    return { frame, error: error instanceof Error ? error.message : '窗口网络读取失败' }
  }
}))
watch(() => [status.value, markers.value[active.value], ...steps.value], () => {
  if (status.value !== 'ready' || !analysis.value) return
  const sample = analysis.value.sampleIntervalSeconds
  store.setObservation(markers.value[active.value], steps.value[0] * sample)
  if (props.comparison) store.setComparison(steps.value[0] * sample, steps.value[1] * sample)
})

function highlighted(slot: number) {
  const selected = selection.value
  const step = steps.value[props.comparison ? slot : 0]
  return new Set((panels.value[slot]?.graph?.nodes ?? []).filter(node => {
    if (selectedGrades.value.length) return selectedGrades.value.includes(node.grade)
    if (!selected) return false
    if (selected.node) return selected.node === node.id
    return selected.scale === step && selected.bar ? node.barId === selected.bar : selected.memberIds.has(node.id)
  }).map(node => node.id))
}
function selectedBars(side: number) {
  const selected = selection.value
  if (!selected) return new Set<string>()
  if (selected.bar && selected.scale === steps.value[side]) return new Set([selected.bar])
  const slots = props.comparison ? [markers.value[0]] : markers.value
  return new Set(slots.flatMap(k => (scaleData.value[side]?.samples.get(k) ?? [])
    .filter(sample => sample.memberIds.some(id => selected.memberIds.has(id))).map(sample => sample.barId)))
}
function chooseGrade(grade: Grade) {
  selection.value = undefined
  mode.value = 'grade'
  selectedGrades.value = selectedGrades.value.includes(grade)
    ? selectedGrades.value.filter(g => g !== grade) : [...selectedGrades.value, grade]
}
function clearSelection() {
  selection.value = undefined
  selectedGrades.value = []
}
function moveMarker(slot: number, time: number, follow = false) {
  markers.value[slot] = clamp(time)
  active.value = slot
  if (follow) {
    for (const side of props.comparison && !synchronized.value ? [0, 1] : [0]) {
      const [left, right] = ranges.value[side]
      if (time >= left && time <= right) continue
      const radius = (right - left) / 2
      setRange(side, fitRange([time - radius, time + radius], bounds.value))
    }
  }
}
function goToPeak() {
  playing.value = false
  around(peak.value)
  moveMarker(active.value, peak.value, true)
}
function pickBand(side: number, time: number, bar?: string, grade?: Grade) {
  const samples = scaleData.value[side]?.samples
  let sample = samples?.get(time)?.find(s => s.barId === bar)
  if (!sample && bar) {
    const matched = scaleData.value[side]?.paths?.find(p => p.barId === bar)
    const nearest = matched?.samples.reduce((a, b) => Math.abs(b.timeIndex - time) < Math.abs(a.timeIndex - time) ? b : a)
    if (nearest) {
      time = nearest.timeIndex
      sample = samples?.get(time)?.find(s => s.barId === bar)
    }
  }
  moveMarker(props.comparison ? 0 : active.value, time)
  if (!sample) return
  if (mode.value === 'grade' && grade) {
    chooseGrade(grade)
    return
  }
  selectedGrades.value = []
  selection.value = selection.value?.bar === bar && selection.value?.scale === steps.value[side]
    ? undefined : { scale: steps.value[side], bar, memberIds: new Set(sample.memberIds) }
}
function pickNode(slot: number, node: GraphNode) {
  if (mode.value === 'grade') {
    chooseGrade(node.grade)
    return
  }
  active.value = props.comparison ? 0 : slot
  selectedGrades.value = []
  const scale = steps.value[props.comparison ? slot : 0]
  const nodes = panels.value[slot]?.graph?.nodes ?? []
  selection.value = selection.value?.node === node.id && selection.value?.scale === scale ? undefined
    : { scale, bar: node.barId, node: node.id, slot, memberIds: new Set(nodes.filter(n => n.id === node.id).map(n => n.id)) }
}
function pickComponent() {
  const selected = selection.value
  if (selected?.slot === undefined || !selected.node) return
  const graph = panels.value[selected.slot]?.graph
  const node = graph?.nodes.find(n => n.id === selected.node)
  if (!node) return
  selection.value = { scale: selected.scale, bar: node.barId,
    memberIds: new Set(graph?.nodes.filter(n => n.componentId === node.componentId).map(n => n.id)) }
}

function setRange(side: number, range: TimeRange) {
  ranges.value[side] = range
  if (props.comparison && synchronized.value) ranges.value[1 - side] = [...range]
}
function setCamera(slot: number, camera: NetworkCamera) {
  cameras.value[slot] = camera
  if (props.comparison && synchronized.value) cameras.value[1 - slot] = { ...camera }
}
function syncCameras() {
  if (synchronized.value) {
    setRange(0, ranges.value[0])
    setCamera(0, cameras.value[0])
  }
}
function swap() {
  steps.value = [steps.value[1], steps.value[0]]
  ranges.value = [ranges.value[1], ranges.value[0]]
  cameras.value = [cameras.value[1], cameras.value[0]]
}
function changeScale(side: number, value: number) {
  if (!selectable.value.includes(value)) return
  playing.value = false
  steps.value[side] = value
  clearSelection()
}
function nearby(side: number) {
  const time = markers.value[active.value]
  const events = scaleData.value[side]?.events ?? []
  return (['merge', 'split'] as const).flatMap(kind =>
    events.filter(event => event.kind === kind).reduce<ZigzagEvent[]>((best, event) =>
      !best.length || Math.abs(event.rightIndex - time) < Math.abs(best[0].rightIndex - time) ? [event] : best, []))
}
function jump(side: number, event: ZigzagEvent) {
  showFlows.value = true
  clearSelection()
  if (props.comparison) moveMarker(0, event.rightIndex)
  else {
    markers.value = [clamp(event.leftIndex - 4), event.leftIndex, event.rightIndex]
    active.value = 2
  }
  const [left, right] = ranges.value[side]
  if (event.leftIndex < left || event.rightIndex > right) {
    const radius = (right - left) / 2
    setRange(side, fitRange([event.rightIndex - radius, event.rightIndex + radius], bounds.value))
  }
}
async function expand(target: HTMLElement | undefined = root.value) {
  if (!target) return
  if (document.fullscreenElement) await document.exitFullscreen()
  else if (target.requestFullscreen && document.fullscreenEnabled) {
    try { await target.requestFullscreen() } catch { target.classList.toggle('expanded') }
  } else target.classList.toggle('expanded')
}
const eventLabel = (event: ZigzagEvent) => event.kind === 'merge' ? '合并' : '分裂'
const input = (event: Event) => (event.target as HTMLInputElement).value
</script>

<template>
  <section ref="root" class="workbench" :class="{ comparison }" :aria-label="comparison ? '多尺度工作台' : '人群演化工作台'">
    <header class="workbench-toolbar">
      <div class="toolbar scope-controls">
        <label>场景<select :value="scope.dataset" :disabled="!options"
          @change="setScope(input($event), scope.canteen, scope.mode)">
          <option v-for="item in scenarios" :key="item.datasetId" :value="item.datasetId">{{ item.label }}</option>
        </select></label>
        <label>食堂<select :value="scope.canteen" :disabled="!options"
          @change="setScope(scope.dataset, input($event), scope.mode)">
          <option v-for="id in canteens" :key="id ?? ''" :value="id ?? ''">{{ canteenName(id) }}</option>
        </select></label>
        <label>{{ professional ? '节点处理模式' : '分析对象' }}<select :value="scope.mode" :disabled="!options"
          @change="setScope(scope.dataset, scope.canteen, input($event))">
          <option v-for="item in ['paper', 'presence']" :key="item" :value="item" :disabled="!modes.includes(item)">
            {{ item === 'paper' ? (professional ? '接触端点' : '接触关系') : (professional ? '含孤立在场节点' : '完整在场人群') }}
            {{ modes.includes(item) ? '' : ' · 未发布' }}
          </option>
        </select></label>
        <label v-if="!comparison">时间分辨率<select :value="steps[0]" :disabled="status !== 'ready'"
          @change="changeScale(0, Number(input($event)))">
          <option v-for="r in selectable" :key="r" :value="r">{{ duration(r) }}{{ professional ? ` · r=${r}` : '' }}{{ verified(r) ? '' : r ? ' · 数学' : ' · 快照' }}</option>
        </select></label>
        <span class="toolbar-spacer" />
        <div class="mode-toggle" role="group" aria-label="展示模式">
          <button type="button" :aria-pressed="!professional" @click="professional = false">普通模式</button>
          <button type="button" :aria-pressed="professional" @click="professional = true">专业模式</button>
        </div>
        <button type="button" class="tool" @click="reset"><RotateCcw :size="15" />重置</button>
        <button type="button" class="tool primary" @click="expand()"><Maximize2 :size="15" />全屏</button>
      </div>
      <div class="toolbar selection-controls">
        <label>选择方式<select v-model="mode" @change="clearSelection">
          <option value="component">连通分量</option><option value="grade">年级</option>
        </select></label>
        <div class="legend" aria-label="年级图例">
          <button v-for="(grade, i) in grades" :key="grade" type="button" :aria-pressed="selectedGrades.includes(grade)"
            :class="{ faded: selectedGrades.length && !selectedGrades.includes(grade) }" @click="chooseGrade(grade)">
            <span :style="{ background: gradeColors[i] }" />{{ gradeLabels[i] }}
          </button>
        </div>
        <label class="check"><input v-model="showFlows" type="checkbox">合并与分裂流向</label>
        <label v-if="professional">布局<select v-model="centered">
          <option :value="false">底部对齐</option><option :value="true">中心对齐</option>
        </select></label>
        <button v-if="selection || selectedGrades.length" type="button" class="tool" @click="clearSelection">清除选择</button>
        <button v-if="selection?.node" type="button" class="tool" @click="pickComponent">选中所在分量</button>
      </div>
      <div class="workbench-disclosures">
      <details class="scope-filter">
        <summary>数据预筛选 <span v-if="filter">· {{ filterLabel(filter) }}</span></summary>
        <div class="toolbar filter-content">
          <label>预计算范围<select v-model="filterId" :disabled="!filters.length">
            <option value="">全部年级 · 完整午餐时段</option>
            <optgroup v-if="filters.some(a => a.grades.length)" label="按年级">
              <option v-for="a in filters.filter(a => a.grades.length)" :key="a.analysisId" :value="a.analysisId">{{ filterLabel(a) }}</option>
            </optgroup>
            <optgroup v-if="filters.some(a => !a.grades.length)" label="按就餐时段">
              <option v-for="a in filters.filter(a => !a.grades.length).sort((a,b) => a.startIndex - b.startIndex)"
                :key="a.analysisId" :value="a.analysisId">{{ filterLabel(a) }}</option>
            </optgroup>
          </select></label>
          <p v-if="options?.experimentError">筛选目录读取失败 · {{ options.experimentError }}</p>
          <p v-else-if="!filters.length">此场景和食堂范围尚未计算额外筛选组合。</p>
          <p v-else>筛选会载入重新计算的网络和持续条形码。年级高亮仅改变显示。</p>
        </div>
      </details>
      <details class="scope-filter">
        <summary>使用帮助</summary>
        <div class="filter-content">
          <p>先选择场景、食堂和观察跨度。条带越长，结构持续越久；越厚，成员越多；颜色代表年级。</p>
          <p>拖动时间标记查看对应网络，点击条带或节点可联动高亮。多尺度页可在同一时刻对比两种观察跨度。</p>
          <p>年级高亮只改变显示。数据预筛选会载入针对所选范围重新计算的结果。观察尺度表示用多长的时间窗口看接触关系，与何时去食堂是两个问题。</p>
        </div>
      </details>
      <p v-if="isSimulatedSource(result?.source)" class="workbench-source-notice">{{ simulationDataNotice }}</p>
      </div>
    </header>

    <DataStatus v-if="status !== 'ready'" class="workbench-status" :status="status" :message="message" />
    <template v-else-if="analysis">
      <div class="toolbar shared-time">
        <button class="tool play" type="button" @click="playing = !playing">
          <Pause v-if="playing" :size="14" /><Play v-else :size="14" />{{ playing ? '暂停' : '播放' }}
        </button>
        <label>倍速<select v-model.number="speed">
          <option :value="0.5">0.5×</option><option :value="1">1×</option><option :value="2">2×</option><option :value="4">4×</option>
        </select></label>
        <label class="time-slider">
          <span>{{ comparison ? '共同观察时刻' : `观察时刻 T${active + 1}` }} <strong>{{ clock(markers[active]) }}</strong>
            <small v-if="professional"> k={{ markers[active] }}</small></span>
          <input :aria-label="comparison ? '共同观察时刻' : '观察时刻'" type="range" :min="bounds[0]" :max="bounds[1] - 0.5" :value="markers[active]"
            @input="moveMarker(active, Number(input($event)), true)">
        </label>
        <button class="tool" type="button" @click="goToPeak">跳转客流峰值</button>
        <label v-if="comparison" class="check"><input v-model="synchronized" type="checkbox" @change="syncCameras">同步缩放</label>
        <button v-if="comparison" class="tool" type="button" @click="swap"><ArrowLeftRight :size="16" />交换尺度</button>
      </div>

      <div class="workbench-grid">
        <article v-for="side in comparison ? [0, 1] : [0]" :key="side" class="barcode-panel">
          <div class="chart-heading">
            <div>
              <h2>{{ professional ? (scaleData[side]?.paths ? '彩色条形码' : scaleData[side]?.intervals ? '数学条形码' : '单帧参考') : '人群演化图' }}</h2>
              <p v-if="scaleData[side]?.paths">{{ professional ? `${scaleData[side]?.paths?.length} 条持久区间 · 成员已验证` : '彩色条形码' }}
                <span>·</span> 厚度为人数，色带为年级构成</p>
              <p v-else-if="scaleData[side]?.intervals">此尺度的条带成员尚未验证，成员联动不可用。</p>
              <p v-else>此尺度只发布了网络快照。</p>
            </div>
            <label v-if="comparison">{{ side === 0 ? '左侧' : '右侧' }}分辨率
              <select :value="steps[side]" @change="changeScale(side, Number(input($event)))">
                <option v-for="r in selectable" :key="r" :value="r">{{ duration(r) }}{{ verified(r) ? '' : r ? ' · 数学' : ' · 快照' }}</option>
              </select>
            </label>
            <span v-if="professional" class="parameter">r={{ steps[side] }}</span>
            <button class="tool icon" type="button" aria-label="放大条形码"
              @click="expand(($event.currentTarget as HTMLElement).closest('article') as HTMLElement)"><Maximize2 :size="15" /></button>
          </div>
          <ColoredBarcode class="barcode-canvas" :analysis="analysis" :paths="scaleData[side]?.paths"
            :intervals="scaleData[side]?.intervals" :flows="scaleData[side]?.flows ?? []" :show-flows="showFlows"
            :range="ranges[side]" :times="markers" :active="active" :selected="selectedBars(side)"
            :professional="professional" :selected-grades="selectedGrades" :centered="centered"
            @range="setRange(side, $event)" @marker="moveMarker" @pick="(time, bar, grade) => pickBand(side, time, bar, grade)"
            @recenter="around" />
          <footer class="barcode-footer">
            <div class="events" :aria-label="side ? '右侧结构事件' : '结构事件'">
              <button v-for="event in nearby(side)" :key="`${event.kind}:${event.step}`" type="button"
                class="event" :class="event.kind" @click="jump(side, event)">
                <span aria-hidden="true">{{ event.kind === 'merge' ? '↘' : '↗' }}</span>
                {{ eventLabel(event) }} {{ clock(event.rightIndex) }}
                <small>{{ event.fromComponentIds.length }} → {{ event.toComponentIds.length }}</small>
              </button>
              <span v-if="!nearby(side).length">当前尺度无合并或分裂事件</span>
            </div>
            <span v-if="!comparison" class="chart-hint">滚轮缩放 · 拖动画布平移 · 双击定位三个时刻</span>
            <button class="tool" type="button" @click="resetCamera">恢复视图</button>
          </footer>
          <template v-if="comparison && panels[side]">
            <section class="network-card comparison-network" :aria-label="`${side ? '右' : '左'}侧网络`">
              <div class="network-heading">
                <div>
                  <h3>人群关系图 <span>{{ clock(markers[0]) }}</span></h3>
                  <p>观察窗口 {{ clock(panels[side]!.frame.windowStartIndex) }} – {{ clock(panels[side]!.frame.windowEndIndex) }}</p>
                </div>
                <button class="tool icon" type="button" aria-label="放大网络"
                  @click="expand(($event.currentTarget as HTMLElement).closest('section') as HTMLElement)"><Maximize2 :size="15" /></button>
              </div>
              <div class="network-stats" data-testid="network-stats">
                <span><b>{{ panels[side]!.frame.nodeCount }}</b> 节点</span>
                <span><b>{{ panels[side]!.frame.edgeCount }}</b> 接触边</span>
                <span><b>{{ panels[side]!.frame.componentCount }}</b> 连通分量</span>
              </div>
              <ContactNetwork v-if="panels[side]!.graph" class="network-canvas" :graph="panels[side]!.graph!"
                :highlighted="highlighted(side)" :dim="!!selection || !!selectedGrades.length" :camera="cameras[side]"
                @select="pickNode(side, $event)" @camera="setCamera(side, $event)" />
              <p v-else role="alert">{{ panels[side]!.error }}</p>
            </section>
          </template>
        </article>

        <aside v-if="!comparison" class="network-stack" aria-label="三个观察窗口">
          <section v-for="(time, slot) in markers" :key="slot" class="network-card"
            :class="{ current: active === slot }" :style="{ '--slot': markerColors[slot] }"
            :aria-label="`观察窗口 ${slot + 1}`">
            <div class="network-heading">
              <div>
                <h3><button type="button" class="slot" :aria-pressed="active === slot" @click="active = slot">T{{ slot + 1 }}</button>
                  {{ clock(time) }} <small v-if="professional">k={{ time }}</small></h3>
              <p v-if="panels[slot]">{{ professional ? '滑动窗口' : '观察范围' }} {{ clock(panels[slot]!.frame.windowStartIndex) }} – {{ clock(panels[slot]!.frame.windowEndIndex) }}</p>
              </div>
              <button class="tool icon" type="button" aria-label="放大网络"
                @click="expand(($event.currentTarget as HTMLElement).closest('section') as HTMLElement)"><Maximize2 :size="15" /></button>
            </div>
            <div v-if="panels[slot]" class="network-stats" data-testid="network-stats">
              <span><b>{{ panels[slot]!.frame.nodeCount }}</b> 节点</span>
              <span><b>{{ panels[slot]!.frame.edgeCount }}</b> 边</span>
              <span><b>{{ panels[slot]!.frame.componentCount }}</b> 分量</span>
            </div>
            <ContactNetwork v-if="panels[slot]?.graph" class="network-canvas" :graph="panels[slot]!.graph!"
              :highlighted="highlighted(slot)" :dim="!!selection || !!selectedGrades.length" :camera="cameras[slot]"
              @select="pickNode(slot, $event)" @camera="setCamera(slot, $event)" />
            <p v-else-if="panels[slot]?.error" role="alert">{{ panels[slot]!.error }}</p>
          </section>
        </aside>
      </div>
      <div class="workbench-footnote">
        <span>{{ result?.source === 'survey-informed-synthetic' ? '问卷引导仿真 · 合成学生与设施' : '仿真数据' }}
          {{ analysis.datasetVersion }} · ZigzagNetVis {{ analysis.algorithmVersion }} · {{ analysis.sampleIntervalSeconds }} 秒基础采样</span>
        <span v-if="selection" role="status" data-testid="selection">已选 {{ selection.node ?? selection.bar ?? '节点' }} · {{ selection.memberIds.size }} 人</span>
        <span v-else>校园时间 · UTC+08:00</span>
      </div>
      <p v-if="comparison" class="comparison-guide">观察跨度越长，越多不同时刻的接触会累计在同一张图中。比较两侧的节点和分量，可以观察原本分开的人群是否因这些联系连在一起。</p>
    </template>
  </section>
  <WorkbenchContext v-if="status === 'ready' && result" :analysis="result.analysis" :traffic="result.traffic"
    :scores="result.scores" :time="markers[active]" :peak="peak" :steps="steps[0]" :professional="professional"
    :comparison="comparison" @time="moveMarker(active, $event, true)" @scale="changeScale(0, $event)" />
  <details v-if="comparison" class="panel period-disclosure" @toggle="periodsOpen = ($event.currentTarget as HTMLDetailsElement).open">
    <summary>全局与分时段尺度推荐</summary>
    <PeriodComparison v-if="periodsOpen" :available-ids="filters.filter(a => !a.grades.length).map(a => a.analysisId)"
      @open="openPeriod" />
  </details>
</template>

<style scoped src="./zigzagWorkbench.css"></style>
