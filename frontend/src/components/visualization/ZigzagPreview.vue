<script setup lang="ts">
import { computed, ref, watch, watchEffect } from 'vue'
import { loadScenarioCatalog, loadZigzagCatalog, loadZigzagTable } from '../../services/data'
import type { ZigzagAnalysis, ZigzagResolutions, ZigzagSnapshots } from '../../types/zigzag'

const entries = ref<ZigzagAnalysis[]>([])
const labels = ref<Record<string, string>>({})
const selected = ref('')
const scores = ref<ZigzagResolutions>()
const snapshots = ref<ZigzagSnapshots>()
const scale = ref(0)
const time = ref(0)
const catalogStatus = ref('正在读取算法结果索引…')
const bundleError = ref('')
const canvas = ref<HTMLCanvasElement>()
const analysis = computed(() => entries.value.find(a => a.analysisId === selected.value))
const frame = computed(() => snapshots.value?.scales.find(row => row.steps === scale.value)
  ?.frames.find(row => row.timeIndex === time.value))
const series = computed(() => scores.value?.observations.find(row => row.steps === scale.value))
const units = (steps: number) => `${(steps * (analysis.value?.sampleIntervalSeconds ?? 0) / 60).toFixed(2).replace(/\.?0+$/, '')} 分钟`
const clock = new Intl.DateTimeFormat('zh-CN', {
  timeZone: 'Asia/Shanghai', hour: '2-digit', minute: '2-digit', second: '2-digit', hourCycle: 'h23',
})

function timeLabel(index: number) {
  const a = analysis.value
  return a ? clock.format(new Date(Date.parse(a.startTime) + index * a.sampleIntervalSeconds * 1000)) : ''
}

function label(a: ZigzagAnalysis) {
  const scene = labels.value[a.datasetId] ?? a.datasetId
  const facility = a.canteenId ? a.canteenId.replace(/^sim-c/, '模拟食堂 ') : '全部模拟食堂'
  const mode = a.nodeMode === 'paper' ? '接触端点' : '含孤立在场节点'
  return `${scene} · ${facility} · ${mode}`
}

watchEffect(async onCleanup => {
  const control = new AbortController()
  onCleanup(() => control.abort())
  const [catalog, scenes] = await Promise.all([
    loadZigzagCatalog(control.signal), loadScenarioCatalog(control.signal),
  ])
  if (control.signal.aborted) return
  if (catalog.status !== 'ready') {
    catalogStatus.value = catalog.status === 'error' ? '算法索引读取失败。' : '尚未发布算法结果。'
    return
  }
  if (scenes.status !== 'ready') {
    catalogStatus.value = '无法核对当前仿真版本。'
    return
  }
  labels.value = Object.fromEntries(scenes.data.scenarios.map(scene => [scene.datasetId, scene.label]))
  entries.value = catalog.data.analyses.filter(a => scenes.data.scenarios.some(scene =>
    scene.datasetId === a.datasetId && scene.datasetVersion === a.datasetVersion))
    .sort((a, b) => label(a).localeCompare(label(b), 'zh-CN'))
  catalogStatus.value = entries.value.length ? '' : '当前仿真版本的算法结果待计算。'
  selected.value = entries.value.find(a => a.datasetId === 'class_release' && a.canteenId === 'sim-c1'
    && a.nodeMode === 'presence')?.analysisId ?? entries.value[0]?.analysisId ?? ''
})

watch(analysis, async (a, _, onCleanup) => {
  if (!a) return
  const control = new AbortController()
  onCleanup(() => control.abort())
  scores.value = undefined
  snapshots.value = undefined
  bundleError.value = ''
  const [curve, graphs] = await Promise.all([
    loadZigzagTable(a, 'resolutions', control.signal), loadZigzagTable(a, 'snapshots', control.signal),
  ])
  if (control.signal.aborted) return
  if (curve.status !== 'ready' || graphs.status !== 'ready') {
    bundleError.value = '当前分析结果读取失败。'
    return
  }
  scale.value = curve.data.recommendations[0]?.rightSteps ?? curve.data.observations[1]?.steps ?? 0
  time.value = Math.round((a.startIndex + a.endIndex) / 2)
  scores.value = curve.data
  snapshots.value = graphs.data
})

watchEffect(() => {
  const ctx = canvas.value?.getContext('2d')
  const points = scores.value?.points
  if (!ctx || !points?.length) return
  const x = (i: number) => 15 + 610 * i / Math.max(1, points.length - 1)
  const max = Math.max(1, ...points.map(row => row.distanceSeconds))
  const y = (v: number) => 140 - 120 * v / max
  ctx.clearRect(0, 0, 640, 155)
  ctx.lineWidth = 2
  for (const [field, color] of [['distanceSeconds', '#8f5327'], ['scoreSeconds', '#226849']] as const) {
    ctx.strokeStyle = color
    ctx.beginPath()
    points.forEach((point, i) => i ? ctx.lineTo(x(i), y(point[field])) : ctx.moveTo(x(i), y(point[field])))
    ctx.stroke()
  }
  ctx.fillStyle = '#226849'
  for (const peak of scores.value?.recommendations ?? []) {
    const i = points.findIndex(p => p.rightSteps === peak.rightSteps)
    ctx.beginPath()
    ctx.arc(x(i), y(peak.scoreSeconds), 4, 0, Math.PI * 2)
    ctx.fill()
  }
}, { flush: 'post' })
</script>

<template>
  <section class="panel zigzag-preview" aria-labelledby="zigzag-heading">
    <h2 id="zigzag-heading">观察时间范围</h2>
    <p v-if="catalogStatus">{{ catalogStatus }}</p>
    <template v-else>
      <label class="control">分析场景与食堂
        <select v-model="selected">
          <option v-for="a in entries" :key="a.analysisId" :value="a.analysisId">{{ label(a) }}</option>
        </select>
      </label>
      <p v-if="bundleError" role="alert">{{ bundleError }}</p>
      <p v-else-if="!scores">正在读取观察尺度…</p>
      <template v-else-if="analysis">
        <p>{{ scores.scales.length }} 个候选观察跨度 · 数据版本 {{ analysis.datasetVersion }}</p>
        <p v-if="scores.recommendations.length">推荐观察跨度：{{ scores.recommendations.map(p => units(p.rightSteps)).join('、') }}</p>
        <p v-else>本次扫描没有显著正峰。</p>
        <figure>
          <figcaption><span class="raw">原始瓶颈距离</span> · <span class="normalized">归一化结构变化</span>（秒）</figcaption>
          <canvas ref="canvas" width="640" height="155" role="img" aria-label="候选观察跨度的瓶颈距离和归一化曲线" />
          <p class="axis"><span>{{ units(scores.points[0]?.rightSteps ?? 0) }}</span>
            <span>{{ units(scores.points.at(-1)?.rightSteps ?? 0) }}</span></p>
        </figure>
        <div class="controls">
          <label class="control">观察跨度
            <select v-model.number="scale">
              <option v-for="row in scores.observations" :key="row.steps" :value="row.steps">
                {{ row.steps === 0 ? '单帧参考' : units(row.steps) }}
              </option>
            </select>
          </label>
          <label class="control timeline">网络时刻 {{ timeLabel(time) }}
            <input v-model.number="time" aria-label="网络时刻" type="range"
              :min="analysis.startIndex" :max="analysis.endIndex">
          </label>
        </div>
        <p v-if="series">数学条形码 {{ series.barCount }} 条 · {{ series.membershipStatus === 'verified' ? '成员归属已校验' : '成员连续性待验证' }}</p>
        <p v-if="frame" data-testid="zigzag-frame">节点 {{ frame.nodeCount }} · 接触边 {{ frame.edgeCount }} · 分量 {{ frame.componentCount }}</p>
        <p>观察跨度用于分析人群网络结构。</p>
      </template>
    </template>
  </section>
</template>

<style scoped>
.zigzag-preview { margin-block: 1rem; }
.control { display: grid; gap: .3rem; margin-block: .7rem; }
.controls { display: flex; flex-wrap: wrap; gap: .5rem 1.2rem; }
.timeline { flex: 1 1 14rem; }
select { width: fit-content; max-width: 100%; min-height: 2.65rem; font: inherit; }
input { min-height: 2.65rem; width: 100%; accent-color: #226849; }
figure { margin: 1rem 0; max-width: 640px; }
canvas { display: block; width: 100%; height: auto; }
.axis { display: flex; justify-content: space-between; }
.raw { color: #8f5327; }
.normalized { color: #226849; }
</style>
