<script setup lang="ts">
import { computed, ref } from 'vue'
import { usePlotSize } from '../../utils/plotSize'
import type { ZigzagAnalysis, ZigzagResolutions } from '../../types/zigzag'
import { campusClock, type trafficSeries } from '../../utils/zigzagWorkbench'

const props = defineProps<{
  analysis: ZigzagAnalysis
  traffic: ReturnType<typeof trafficSeries>
  scores: ZigzagResolutions
  time: number
  peak: number
  steps: number
  professional: boolean
  comparison?: boolean
}>()
const emit = defineEmits<{ time: [time: number]; scale: [steps: number] }>()
const frame = computed(() => props.traffic.find(row => row.timeIndex === props.time))
const seatRate = computed(() => frame.value?.capacity ? `${(frame.value.occupied / frame.value.capacity * 100).toFixed(1)}%` : '—')
const maxPeople = computed(() => Math.max(1, ...props.traffic.map(row => row.present)))
const { element: trafficPlot, size: trafficSize } = usePlotSize<SVGSVGElement>()
const { element: scorePlot, size: scoreSize } = usePlotSize<SVGSVGElement>()
const x0 = 51, y0 = 156, y1 = 18
const trafficRight = computed(() => trafficSize.value.width - 25)
const scoreRight = computed(() => scoreSize.value.width - 29)
const position = (value: number, max: number) => y0 - value / max * (y0 - y1)
const frameX = (time: number) => x0 + (time - props.analysis.startIndex) / Math.max(1, props.analysis.endIndex - props.analysis.startIndex) * (trafficRight.value - x0)
const label = (time: number) => campusClock(props.analysis, time)
const timeTicks = computed(() => [0, 0.25, 0.5, 0.75, 1].map(r =>
  Math.round(props.analysis.startIndex + r * (props.analysis.endIndex - props.analysis.startIndex))))
const pointX = (index: number) => x0 + index / Math.max(1, props.scores.points.length - 1) * (scoreRight.value - x0)
const maxDistance = computed(() => Math.max(1, ...props.scores.points.flatMap(p => [p.distanceSeconds, p.scoreSeconds])))
const scoreHover = ref<number>()
const score = computed(() => scoreHover.value === undefined ? undefined : props.scores.points[scoreHover.value])
const selected = computed(() => props.scores.points.findIndex(point => point.rightSteps === props.steps))
const peopleLine = (key: 'present' | 'queue') => props.traffic.map((row, index) =>
  `${index ? 'L' : 'M'}${frameX(row.timeIndex)} ${position(row[key], maxPeople.value)}`).join(' ')
const scoreLine = (key: 'distanceSeconds' | 'scoreSeconds') => props.scores.points.map((row, index) =>
  `${index ? 'L' : 'M'}${pointX(index)} ${position(row[key], maxDistance.value)}`).join(' ')
const ticks = computed(() => [...new Set([0, 0.25, 0.5, 0.75, 1].map(part =>
  Math.round(part * Math.max(0, props.scores.points.length - 1))))])
const recommendations = computed(() => props.scores.recommendations.map(point => ({
  ...point, index: props.scores.points.findIndex(p => p.rightSteps === point.rightSteps),
})).filter(point => point.index >= 0))
const scoreMinutes = (r: number) => `${Number((r * props.analysis.sampleIntervalSeconds / 60).toFixed(1))} 分`

function fraction(event: MouseEvent | PointerEvent, right: number) {
  const svg = event.currentTarget as SVGSVGElement
  const point = new DOMPoint(event.clientX, event.clientY).matrixTransform(svg.getScreenCTM()!.inverse())
  return Math.max(0, Math.min(1, (point.x - x0) / (right - x0)))
}
</script>

<template>
  <section class="context-grid" aria-label="观察时段解读">
    <article class="panel traffic-panel">
      <header><h2>客流趋势</h2><span v-if="analysis.grades.length">食堂整体 · 全部年级</span><span>观察时刻 <b>{{ label(time) }}</b></span></header>
      <dl class="summary-metrics">
        <div><dt>在场人数</dt><dd data-testid="linked-present">{{ frame?.present ?? '—' }}<small> 人</small></dd></div>
        <div><dt>排队人数</dt><dd>{{ frame?.queue ?? '—' }}<small> 人</small></dd></div>
        <div><dt>座位占用率</dt><dd>{{ seatRate }}</dd></div>
      </dl>
      <div class="axis-legend"><span><i class="present" />在场</span><span><i class="queue" />排队</span><span>点选曲线跳转观察时刻</span></div>
      <svg ref="trafficPlot" :viewBox="`0 0 ${trafficSize.width} 190`" role="img" aria-label="在场与排队人数趋势" class="context-chart"
        @click="emit('time', Math.round(analysis.startIndex + fraction($event, trafficRight) * (analysis.endIndex - analysis.startIndex)))">
        <g v-for="tick in [0, 0.5, 1]" :key="tick">
          <line :x1="x0" :x2="trafficRight" :y1="position(tick, 1)" :y2="position(tick, 1)" />
          <text :x="x0 - 6" :y="position(tick, 1) + 4" text-anchor="end">{{ Math.round(tick * maxPeople) }}</text>
        </g>
        <text x="8" y="14">人</text>
        <text v-for="tick in timeTicks" :key="tick" :x="frameX(tick)" y="181" text-anchor="middle">{{ label(tick).slice(0, 5) }}</text>
        <path :d="peopleLine('present')" class="present-line" />
        <path :d="peopleLine('queue')" class="queue-line" />
        <line :x1="frameX(time)" :x2="frameX(time)" :y1="y1" :y2="y0" class="observation" />
        <circle v-if="frame" :cx="frameX(time)" :cy="position(frame.present, maxPeople)" r="4" fill="#a55027" />
      </svg>
      <p>客流峰值出现在 {{ label(peak) }}。条形码追踪一段时间里持续相连的人群，右侧关系图显示观察窗口内累计出现的接触。</p>
    </article>
    <article v-if="professional" class="panel recommendation-panel">
      <header><h2>时间分辨率推荐曲线</h2><span>H₀ Zigzag Persistent Homology</span></header>
      <div class="axis-legend"><span><i class="raw" />原始瓶颈距离</span><span><i class="score" />归一化结构变化</span><span><i class="peak" />推荐峰值</span></div>
      <svg ref="scorePlot" :viewBox="`0 0 ${scoreSize.width} 190`" role="img" aria-label="原始瓶颈距离与归一化推荐曲线" class="context-chart"
        @pointermove="scoreHover = Math.round(fraction($event, scoreRight) * (scores.points.length - 1))"
        @pointerleave="scoreHover = undefined">
        <g v-for="tick in [0, 0.5, 1]" :key="tick">
          <line :x1="x0" :x2="scoreRight" :y1="position(tick, 1)" :y2="position(tick, 1)" />
          <text :x="x0 - 6" :y="position(tick, 1) + 4" text-anchor="end">{{ Math.round(tick * maxDistance) }}</text>
        </g>
        <text x="8" y="14">秒</text>
        <text v-for="index in ticks" :key="index" :x="pointX(index)" y="181" text-anchor="middle">
          {{ scores.points[index] ? scoreMinutes(scores.points[index].rightSteps) : '' }}
        </text>
        <path :d="scoreLine('distanceSeconds')" class="raw-line" />
        <path :d="scoreLine('scoreSeconds')" class="score-line" />
        <line v-if="selected >= 0" :x1="pointX(selected)" :x2="pointX(selected)" :y1="y1" :y2="y0" class="observation" />
        <circle v-for="point in recommendations" :key="point.rightSteps" :cx="pointX(point.index)"
          :cy="position(point.scoreSeconds, maxDistance)" r="5" fill="#98502a" stroke="white"
          role="button" tabindex="0" :aria-label="`选择推荐尺度 r=${point.rightSteps}`"
          @click="emit('scale', point.rightSteps)" @keydown.enter.prevent="emit('scale', point.rightSteps)">
          <title>{{ scoreMinutes(point.rightSteps) }} · 归一化 {{ point.scoreSeconds }} 秒</title>
        </circle>
        <line v-if="scoreHover !== undefined" :x1="pointX(scoreHover)" :x2="pointX(scoreHover)" :y1="y1" :y2="y0" class="hover-line" />
      </svg>
      <p v-if="score" role="status" data-testid="score-tooltip">r={{ score.rightSteps }} · {{ scoreMinutes(score.rightSteps) }} · 原始 {{ score.distanceSeconds }} 秒 · 归一化 {{ score.scoreSeconds }} 秒</p>
      <p v-else-if="!recommendations.length" data-testid="no-peak">此范围没有显著推荐峰值。可以手动选择已发布的观察尺度。</p>
      <p v-else>标记表示已发布的显著峰值。选择峰值可切换{{ comparison ? '左侧' : '当前' }}尺度。</p>
      <p>{{ scores.scales.length }} 个扫描尺度 · 数据结果 {{ analysis.resultVersion }} · 算法 {{ analysis.algorithmVersion }}</p>
    </article>
  </section>
</template>

<style scoped>
.context-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 29rem), 1fr)); gap: .85rem; margin-block: .9rem; }
.context-grid .panel { padding: .9rem 1rem; min-width: 0; }
header, .axis-legend { display: flex; justify-content: space-between; flex-wrap: wrap; align-items: baseline; gap: .3rem .8rem; }
header span, .axis-legend, p { font-size: 16px; }
.summary-metrics { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: .45rem; margin: .7rem 0; }
.summary-metrics div { padding: .45rem .6rem; border-radius: 8px; background: #eef5eb; }
.summary-metrics div:nth-child(2) { background: #fbf1e5; }
dt { font-size: 16px; } dd { font-size: clamp(1.15rem, 2vw, 1.75rem); font-weight: 750; margin: 0; font-variant-numeric: tabular-nums; }
dd small { font-size: 16px; font-weight: 500; }
.axis-legend { justify-content: flex-start; color: #506359; }
.axis-legend i { display: inline-block; vertical-align: .12em; margin-right: .35rem; height: 3px; width: 14px; }
.present, .score { background: #387b5d; } .queue, .raw, .peak { background: #a55027; } .peak { width: 7px !important; height: 7px !important; border-radius: 50%; }
.context-chart { display: block; width: 100%; height: 190px; }
.traffic-panel svg, circle[role="button"] { cursor: pointer; }
line { stroke: #dae5db; } text { fill: #52695d; font-size: 16px; }
path { fill: none; stroke-width: 2; stroke-linejoin: round; } .present-line, .score-line { stroke: #387b5d; }
.queue-line, .raw-line, .observation { stroke: #a55027; }
.observation, .hover-line { stroke-dasharray: 3 2; } .hover-line { stroke: #29533e; pointer-events: none; }
</style>
