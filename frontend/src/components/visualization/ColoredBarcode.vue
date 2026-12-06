<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref, watchPostEffect } from 'vue'
import type { Grade } from '../../types/data'
import type { ColoredPath, ZigzagAnalysis } from '../../types/zigzag'
import { campusClock, fitRange, flowColors, gradeColors, grades, markerColors, packPaths,
  type Flow, type TimeRange } from '../../utils/zigzagWorkbench'

const props = defineProps<{
  analysis: ZigzagAnalysis
  paths?: ColoredPath[]
  intervals?: [number, number | null][]
  flows: Flow[]
  showFlows: boolean
  range: TimeRange
  times: number[]
  active: number
  selected: Set<string>
  selectedGrades: Grade[]
  centered: boolean
  professional: boolean
}>()
const emit = defineEmits<{
  range: [range: TimeRange]
  marker: [slot: number, time: number]
  pick: [time: number, barId?: string, grade?: Grade]
  recenter: [time: number]
}>()

const canvas = ref<HTMLCanvasElement>()
const width = ref(0)
const height = ref(0)
const hover = ref<{ x: number; y: number; time: number; barId: string; size: number; left: number; right: number }>()
const full = computed<TimeRange>(() => [props.analysis.startIndex, props.analysis.endIndex + 0.5])
const layout = computed(() => packPaths(props.paths ?? [], props.analysis.startIndex, props.analysis.endIndex, props.centered))
const inset = 22
const top = 78
const bottom = 53
const plotWidth = () => Math.max(1, width.value - 2 * inset)
const plotHeight = () => Math.max(1, height.value - top - bottom)
const xAt = (index: number) => inset + (index - props.range[0]) / (props.range[1] - props.range[0]) * plotWidth()
const tAt = (x: number) => props.range[0] + (x - inset) / plotWidth() * (props.range[1] - props.range[0])
const timeAt = (x: number) => Math.max(props.analysis.startIndex, Math.min(props.analysis.endIndex, Math.round(tAt(x))))
const yAt = (value: number) => height.value - bottom - value / layout.value.extent * plotHeight() * 0.94
const visible = (t: number) => t >= props.range[0] && t <= props.range[1]

function bandAt(x: number, y: number) {
  const t = tAt(x)
  const time = timeAt(x)
  for (const bar of layout.value.bars) {
    if (t < bar.left || t >= bar.right) continue
    const nearest = Math.max(bar.points[0].timeIndex, Math.min(bar.points.at(-1)!.timeIndex, time))
    const i = nearest - bar.points[0].timeIndex
    const point = bar.points[i]
    const neighbor = bar.points[i + Math.sign(t - nearest)] ?? point
    const ratio = Math.min(1, Math.abs(t - nearest))
    const interpolate = (a: number, b: number) => a + (b - a) * ratio
    const base = interpolate(point.bottom, neighbor.bottom)
    const height = interpolate(point.size, neighbor.size)
    if (y < yAt(base + height) || y > yAt(base)) continue
    let total = base
    const grade = point.gradeCounts.map((count, index) => interpolate(count, neighbor.gradeCounts[index])).findIndex(count => {
      total += count
      return count > 0 && y >= yAt(total)
    })
    return { barId: bar.barId, size: point.size, grade: grades[grade], left: bar.left, right: bar.right }
  }
}

function draw() {
  const el = canvas.value
  if (!el || !width.value || !height.value) return
  const ratio = window.devicePixelRatio || 1
  el.width = Math.round(width.value * ratio)
  el.height = Math.round(height.value * ratio)
  const ctx = el.getContext('2d')!
  ctx.scale(ratio, ratio)
  const axisY = height.value - bottom
  ctx.font = '16px system-ui'
  ctx.textBaseline = 'middle'
  ctx.textAlign = 'center'
  const minutes = (props.range[1] - props.range[0]) * props.analysis.sampleIntervalSeconds / 60
  const tickMinutes = [1, 2, 5, 10, 15, 20, 30, 60].find(v => v >= minutes / Math.max(2, Math.floor(plotWidth() / 78))) ?? 60
  const tickSteps = Math.max(1, Math.round(tickMinutes * 60 / props.analysis.sampleIntervalSeconds))
  for (let tick = Math.ceil(props.range[0] / tickSteps) * tickSteps; tick <= props.range[1]; tick += tickSteps) {
    const x = xAt(tick)
    ctx.strokeStyle = '#e6ebe2'
    ctx.beginPath()
    ctx.moveTo(x, top)
    ctx.lineTo(x, axisY)
    ctx.stroke()
    ctx.fillStyle = '#52695d'
    const label = campusClock(props.analysis, tick).slice(0, 5)
    const center = Math.min(width.value - 25, Math.max(25, x))
    ctx.fillText(label, center, axisY + 16)
    if (props.professional) ctx.fillText(`k=${tick}`, Math.min(width.value - 31, Math.max(31, x)), axisY + 37)
  }
  ctx.strokeStyle = '#b8c7bc'
  ctx.beginPath()
  ctx.moveTo(inset, axisY + 0.5)
  ctx.lineTo(width.value - inset, axisY + 0.5)
  ctx.stroke()
  ctx.save()
  ctx.beginPath()
  ctx.rect(inset, top, plotWidth(), plotHeight())
  ctx.clip()
  if (props.paths) {
    for (const bar of layout.value.bars) {
      if (bar.right < props.range[0] || bar.left > props.range[1]) continue
      const points = [{ ...bar.points[0], timeIndex: bar.left }, ...bar.points,
        { ...bar.points.at(-1)!, timeIndex: bar.right }]
      for (const [gradeIndex, color] of gradeColors.entries()) {
        if (!points.some(point => point.gradeCounts[gradeIndex])) continue
        const low = points.map(point => point.bottom + point.gradeCounts.slice(0, gradeIndex).reduce((a, b) => a + b, 0))
        const dim = (props.selected.size && !props.selected.has(bar.barId)) ||
          (props.selectedGrades.length && !props.selectedGrades.includes(grades[gradeIndex]))
        ctx.globalAlpha = dim ? 0.16 : 0.95
        ctx.fillStyle = color
        ctx.beginPath()
        for (const [i, point] of points.entries()) {
          ctx.lineTo(xAt(point.timeIndex), yAt(low[i] + point.gradeCounts[gradeIndex]))
        }
        for (let i = points.length - 1; i >= 0; i--) ctx.lineTo(xAt(points[i].timeIndex), yAt(low[i]))
        ctx.closePath()
        ctx.fill()
      }
    }
    ctx.globalAlpha = 1
    if (props.showFlows) {
      const byId = new Map(layout.value.bars.map(bar => [bar.barId, bar]))
      for (const { event, from, to } of props.flows) {
        if (event.rightIndex < props.range[0] || event.leftIndex > props.range[1] ||
          (props.selected.size && !props.selected.has(from) && !props.selected.has(to))) continue
        const a = byId.get(from)?.points
        const b = byId.get(to)?.points
        const left = a?.find(p => p.timeIndex === event.leftIndex)
        const right = b?.find(p => p.timeIndex === event.rightIndex)
        if (!left || !right) continue
        const x = (xAt(event.leftIndex) + xAt(event.rightIndex)) / 2
        const y0 = yAt(left.bottom + left.size / 2)
        const y1 = yAt(right.bottom + right.size / 2)
        const end = xAt(event.rightIndex) + 4
        ctx.strokeStyle = ctx.fillStyle = flowColors[event.kind]
        ctx.lineWidth = 1.3
        ctx.setLineDash(event.kind === 'split' ? [4, 2] : [])
        ctx.beginPath()
        ctx.moveTo(xAt(event.leftIndex) - 3, y0)
        ctx.lineTo(x, y0)
        ctx.lineTo(x, y1)
        ctx.lineTo(end, y1)
        ctx.stroke()
        ctx.setLineDash([])
        ctx.beginPath()
        ctx.moveTo(end + 3, y1)
        ctx.lineTo(end - 2, y1 - 3)
        ctx.lineTo(end - 2, y1 + 3)
        ctx.fill()
      }
    }
  } else if (props.intervals) {
    const step = plotHeight() / Math.max(1, props.intervals.length + 1)
    ctx.strokeStyle = '#577569'
    ctx.lineWidth = Math.min(1.25, step * 0.8)
    ctx.beginPath()
    for (const [i, [birth, death]] of props.intervals.entries()) {
      const y = top + (i + 1) * step
      ctx.moveTo(xAt(props.analysis.startIndex + birth / 2), y)
      ctx.lineTo(xAt(death === null ? full.value[1] : props.analysis.startIndex + death / 2), y)
    }
    ctx.stroke()
  }
  for (const [slot, time] of props.times.entries()) {
    if (!visible(time)) continue
    const x = xAt(time)
    ctx.strokeStyle = markerColors[props.times.length === 1 ? 1 : slot]
    ctx.lineWidth = slot === props.active ? 1.8 : 1
    ctx.setLineDash(slot === props.active ? [] : [4, 3])
    ctx.beginPath()
    ctx.moveTo(x, top)
    ctx.lineTo(x, axisY)
    ctx.stroke()
  }
  ctx.restore()
}

watchPostEffect(draw)
let observer: ResizeObserver
let pendingMarker = 0
onMounted(() => {
  observer = new ResizeObserver(([entry]) => {
    width.value = entry.contentRect.width
    height.value = entry.contentRect.height
  })
  observer.observe(canvas.value!)
})
onUnmounted(() => {
  observer?.disconnect()
  window.cancelAnimationFrame(pendingMarker)
})

let drag: { x: number; range: TimeRange; moved: boolean; slot?: number } | undefined
const localX = (event: MouseEvent) => event.clientX - canvas.value!.getBoundingClientRect().left

function start(event: PointerEvent, slot?: number) {
  if (event.button !== 0) return
  drag = { x: localX(event), range: props.range, moved: false, slot }
  if (slot !== undefined) (event.currentTarget as HTMLElement).setPointerCapture(event.pointerId)
}

function move(event: PointerEvent) {
  const x = localX(event)
  if (drag) {
    if (Math.abs(x - drag.x) > 4 && !drag.moved) {
      drag.moved = true
      const target = event.currentTarget as HTMLElement
      target.setPointerCapture(event.pointerId)
    }
    if (drag.slot !== undefined && drag.moved) {
      const slot = drag.slot
      window.cancelAnimationFrame(pendingMarker)
      pendingMarker = window.requestAnimationFrame(() => emit('marker', slot, timeAt(x)))
    }
    else if (drag.moved) {
      const delta = (drag.x - x) * (drag.range[1] - drag.range[0]) / plotWidth()
      emit('range', fitRange([drag.range[0] + delta, drag.range[1] + delta], full.value))
    }
    hover.value = undefined
  } else {
    const band = bandAt(x, event.offsetY)
    hover.value = band && { ...band, x, y: event.offsetY, time: timeAt(x) }
  }
}

function end(event: PointerEvent) {
  const gesture = drag
  drag = undefined
  if (!gesture || gesture.moved) return
  const x = localX(event)
  if (gesture.slot !== undefined) {
    emit('marker', gesture.slot, props.times[gesture.slot])
    return
  }
  const hit = bandAt(x, event.offsetY)
  emit('pick', timeAt(x), hit?.barId, hit?.grade)
}

function zoom(event: WheelEvent) {
  const [left, right] = props.range
  const span = Math.max(6, Math.min(full.value[1] - full.value[0], (right - left) * Math.exp(event.deltaY * 0.0017)))
  const pivot = Math.min(right, Math.max(left, tAt(localX(event))))
  const next = pivot - (pivot - left) / (right - left) * span
  emit('range', fitRange([next, next + span], full.value))
}
</script>

<template>
  <div class="barcode-plot" @pointerleave="hover = undefined" @pointercancel="drag = undefined"
    @wheel.prevent="zoom" @contextmenu.prevent="emit('range', full)">
    <canvas ref="canvas" role="img" :aria-label="paths ? '彩色条形码' : intervals ? '数学条形码' : '快照时间轴'" data-testid="barcode"
      :data-flow-count="showFlows ? flows.length : 0" :data-range="range.join(',')"
      @pointerdown="start($event)" @pointermove="move" @pointerup="end"
      @dblclick="emit('recenter', timeAt(localX($event)))" />
    <button v-for="(time, slot) in times" v-show="width && visible(time)" :key="slot"
      class="time-marker" :class="{ active: active === slot }"
      :style="{ left: `${Math.min(width - 62, Math.max(62, xAt(time)))}px`, '--marker': markerColors[times.length === 1 ? 1 : slot],
        top: `${times.length === 1 ? 3 : slot * 25}px` }"
      type="button" :aria-label="`拖动时间标记 ${slot + 1}`" :data-index="time"
      @pointerdown="start($event, slot)" @pointermove="move" @pointerup="end"
      @keydown.left.prevent="emit('marker', slot, time - 1)" @keydown.right.prevent="emit('marker', slot, time + 1)"
      @click="($event.detail === 0) && emit('marker', slot, time)">
      {{ times.length > 1 ? `T${slot + 1} ` : '' }}{{ campusClock(analysis, time) }}
    </button>
    <output v-if="hover" class="band-tooltip"
      :style="{ left: `${Math.min(hover.x + 10, width - 148)}px`, top: `${Math.max(0, hover.y - 52)}px` }">
      {{ campusClock(analysis, hover.time) }} · {{ hover.size }} 人<br>
      {{ campusClock(analysis, hover.left) }} – {{ campusClock(analysis, Math.min(hover.right, analysis.endIndex)) }} · {{ hover.barId }}
    </output>
  </div>
</template>

<style scoped>
.barcode-plot { position: relative; min-width: 0; height: 100%; touch-action: none; }
canvas { width: 100%; height: 100%; display: block; cursor: crosshair; }
.time-marker { position: absolute; transform: translateX(-50%); cursor: ew-resize; touch-action: none; white-space: nowrap;
  border: 1px solid var(--marker); background: #fffefa; color: var(--marker); border-radius: 4px; font-size: 15px;
  line-height: 21px; padding: 0 5px; font-variant-numeric: tabular-nums; z-index: 1; }
.time-marker.active { background: var(--marker); color: white; z-index: 2; }
.band-tooltip { position: absolute; pointer-events: none; z-index: 3; padding: 5px 9px;
  border-radius: 6px; color: white; background: #173e32ed; font-size: 14px; white-space: nowrap; }
</style>
