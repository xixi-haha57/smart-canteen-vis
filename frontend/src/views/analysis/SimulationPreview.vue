<script setup lang="ts">
import { computed, ref, watch, watchEffect } from 'vue'
import DataStatus from '../../components/common/DataStatus.vue'
import { loadManifest, loadScenarioCatalog, loadTable } from '../../services/data'
import { useAnalysisStore } from '../../stores/analysis'
import { timeAt } from '../../utils/time'
import type { Manifest, Rows, ScenarioRelease } from '../../types/data'

const props = defineProps<{ initial: Manifest }>()
const store = useAnalysisStore()
const scenarios = ref<ScenarioRelease[]>([props.initial])
const selected = ref(props.initial.datasetId)
const active = ref<Manifest>()
const canteens = ref<Rows['canteens'][]>([])
const samples = ref<Rows['preview'][]>([])
const status = ref<'loading' | 'ready' | 'empty' | 'error'>('loading')
const message = ref('')
const canvas = ref<HTMLCanvasElement>()
const timeFormat = new Intl.DateTimeFormat('zh-CN', {
  timeZone: 'Asia/Shanghai', hour: '2-digit', minute: '2-digit', second: '2-digit', hourCycle: 'h23',
})

watchEffect(async onCleanup => {
  const controller = new AbortController()
  onCleanup(() => controller.abort())
  const result = await loadScenarioCatalog(controller.signal)
  if (controller.signal.aborted) return
  if (result.status === 'ready' && result.data.scenarios.length) {
    scenarios.value = result.data.scenarios
    if (!scenarios.value.some(row => row.datasetId === selected.value)) scenarios.value = [props.initial, ...scenarios.value]
  }
})

watch(selected, async (id, _old, onCleanup) => {
  const controller = new AbortController()
  const { signal } = controller
  onCleanup(() => controller.abort())
  store.setDataset(null)
  active.value = undefined
  status.value = 'loading'
  message.value = '正在读取仿真场景…'
  const release = scenarios.value.find(row => row.datasetId === id)
  const result = id === props.initial.datasetId ? { status: 'ready' as const, data: props.initial }
    : await loadManifest('published', signal, release)
  if (signal.aborted) return
  if (result.status !== 'ready' || !result.data.simulation) {
    status.value = 'error'
    message.value = result.status === 'error' ? result.message : '场景清单不可用。'
    return
  }
  const [spaces, preview] = await Promise.all([
    loadTable(result.data, 'canteens', signal), loadTable(result.data, 'preview', signal),
  ])
  if (signal.aborted) return
  if (spaces.status === 'error' || preview.status === 'error') {
    status.value = 'error'
    message.value = '场景数据读取失败，请检查发布版本。'
    return
  }
  if (spaces.status !== 'ready' || preview.status !== 'ready') {
    status.value = 'empty'
    message.value = '该场景暂无仿真采样。'
    return
  }
  active.value = result.data
  canteens.value = spaces.data.rows
  samples.value = preview.data.rows
  store.setDataset({ id: active.value.datasetId, version: active.value.datasetVersion })
  const first = canteens.value.find(canteen => samples.value.some(row => row.canteenId === canteen.id))
  store.setCanteen(first?.id ?? null)
  store.setObservation(0, null)
  status.value = first ? 'ready' : 'empty'
  message.value = '该场景暂无仿真采样。'
}, { immediate: true })

const series = computed(() => samples.value.filter(row => row.canteenId === store.canteenId)
  .sort((a, b) => a.timeIndex - b.timeIndex))
const last = computed(() => series.value.at(-1)?.timeIndex ?? 0)
const frame = computed(() => series.value.find(row => row.timeIndex === store.timeIndex))
const timeLabel = (index: number) => active.value ? timeFormat.format(timeAt(active.value, index)) : ''
const seatRate = computed(() => frame.value?.seatCapacity
  ? new Intl.NumberFormat('zh-CN', { style: 'percent', maximumFractionDigits: 1 })
    .format(frame.value.occupiedSeats / frame.value.seatCapacity) : '—')

watchEffect(() => {
  const ctx = canvas.value?.getContext('2d')
  if (!ctx || !series.value.length) return
  const max = Math.max(1, ...series.value.map(row => row.diningCount))
  ctx.clearRect(0, 0, 640, 165)
  const x = (index: number) => 16 + 608 * index / Math.max(1, last.value)
  const y = (count: number) => 146 - 125 * count / max
  ctx.strokeStyle = '#d4dfd6'
  ctx.beginPath()
  ctx.moveTo(16, 146)
  ctx.lineTo(624, 146)
  ctx.stroke()
  ctx.strokeStyle = '#326b52'
  ctx.lineWidth = 2
  ctx.beginPath()
  series.value.forEach((row, i) => i ? ctx.lineTo(x(row.timeIndex), y(row.diningCount))
    : ctx.moveTo(x(row.timeIndex), y(row.diningCount)))
  ctx.stroke()
  const current = frame.value
  if (current) {
    ctx.fillStyle = '#a74c26'
    ctx.beginPath()
    ctx.arc(x(current.timeIndex), y(current.diningCount), 5, 0, 2 * Math.PI)
    ctx.fill()
  }
}, { flush: 'post' })
</script>

<template>
  <section class="panel simulation" aria-labelledby="simulation-heading">
    <h2 id="simulation-heading">校园食堂仿真预览</h2>
    <p>校园场景仿真数据，非学校实时监测数据。</p>
    <div class="filters">
      <label>仿真场景
        <select v-model="selected">
          <option v-for="scenario in scenarios" :key="scenario.datasetId" :value="scenario.datasetId">{{ scenario.label }}</option>
        </select>
      </label>
      <label v-if="status === 'ready'">模拟食堂
        <select :value="store.canteenId" @change="store.setCanteen(($event.target as HTMLSelectElement).value)">
          <option v-for="canteen in canteens" :key="canteen.id" :value="canteen.id">{{ canteen.label }}</option>
        </select>
      </label>
    </div>
    <DataStatus v-if="status !== 'ready'" :status="status" :message="message" />
    <template v-else>
      <label class="time-control">仿真时间 <output>{{ timeLabel(store.timeIndex ?? 0) }}</output>
        <input aria-label="仿真时间" type="range" min="0" :max="last" :value="store.timeIndex"
          @input="store.setObservation(Number(($event.target as HTMLInputElement).value), null)">
      </label>
      <dl v-if="frame" class="metrics">
        <div><dt>在场人数</dt><dd data-testid="present-count">{{ frame.presentCount }}</dd></div>
        <div><dt>排队人数</dt><dd>{{ frame.queueCount }}</dd></div>
        <div><dt>就餐人数</dt><dd>{{ frame.diningCount }}</dd></div>
        <div><dt>座位占用率</dt><dd>{{ seatRate }}</dd></div>
        <div><dt>接触节点</dt><dd>{{ frame.contactNodes }}</dd></div>
        <div><dt>接触边</dt><dd>{{ frame.contactEdges }}</dd></div>
      </dl>
      <p v-else>这个时刻暂无采样。</p>
      <h3>就餐人数趋势</h3>
      <canvas ref="canvas" width="640" height="165" role="img" aria-label="当前食堂就餐人数随仿真时间变化" />
      <div class="axis"><span>{{ timeLabel(0) }}</span><span>{{ timeLabel(last) }}</span></div>
    </template>
  </section>
</template>

<style scoped>
.simulation { margin-bottom: 1rem; }
.filters, .metrics { display: flex; flex-wrap: wrap; gap: .75rem 1.5rem; margin-block: 1rem; }
.filters label { display: grid; gap: .25rem; }
select { min-height: 2.75rem; padding: .4rem .6rem; font: inherit; }
.time-control { display: block; }
.time-control input { display: block; width: 100%; min-height: 2.75rem; accent-color: #326b52; }
.metrics div { min-width: 6rem; }
dd { margin: 0; font-size: 1.4rem; font-weight: 600; }
canvas { display: block; width: 100%; height: auto; }
.axis { display: flex; justify-content: space-between; font-size: .875rem; }
</style>
