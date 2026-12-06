<script setup lang="ts">
import { computed, ref } from 'vue'
import type { Score } from '../../types/zigzag'

const props = defineProps<{
  series: { label: string; color: string; points: Score[]; peaks: number[] }[]
  interval: number
}>()
const raw = ref(false)
const points = computed(() => props.series.flatMap(row => row.points))
const xBounds = computed(() => [Math.min(...points.value.map(p => p.rightSteps)), Math.max(...points.value.map(p => p.rightSteps))])
const score = (p: Score) => raw.value ? p.distanceSeconds : p.scoreSeconds
const maximum = computed(() => Math.max(1, ...points.value.map(score)))
const x = (r: number) => 47 + 515 * (r - xBounds.value[0]) / Math.max(1, xBounds.value[1] - xBounds.value[0])
const y = (value: number) => 143 - (132 * value) / maximum.value
const ticks = computed(() => Array.from({ length: 5 }, (_, i) => xBounds.value[0] + (xBounds.value[1] - xBounds.value[0]) * i / 4))
const label = (r: number) => (r * props.interval / 60).toFixed(1)
const line = (data: Score[]) => data.map((p, i) => `${i ? 'L' : 'M'}${x(p.rightSteps)} ${y(score(p))}`).join(' ')
</script>

<template>
  <div v-if="points.length" class="experiment-curve">
    <div class="chart-controls">
      <div class="chart-legend"><span v-for="row in series" :key="row.label"><i :style="{ background: row.color }" />{{ row.label }}</span></div>
      <label><input v-model="raw" type="checkbox">原始瓶颈距离</label>
    </div>
    <svg viewBox="0 0 580 176" role="img" :aria-label="raw ? '原始瓶颈距离曲线' : '归一化推荐曲线'">
      <g v-for="value in [0, maximum / 2, maximum]" :key="value">
        <line x1="47" x2="562" :y1="y(value)" :y2="y(value)" />
        <text x="40" :y="y(value) + 4" text-anchor="end">{{ Math.round(value) }}</text>
      </g>
      <text x="5" y="14">秒</text>
      <text v-for="r in ticks" :key="r" :x="x(r)" y="163" text-anchor="middle">{{ label(r) }}</text>
      <text x="579" y="175" text-anchor="end">观察跨度（分钟）</text>
      <g v-for="(row, index) in series" :key="row.label">
        <path :d="line(row.points)" fill="none" :stroke="row.color" stroke-width="2.3" :stroke-dasharray="index ? `${5 + index * 2} 3` : undefined" />
        <circle v-for="p in row.points.filter(p => row.peaks.includes(p.rightSteps))" :key="p.rightSteps"
          :cx="x(p.rightSteps)" :cy="y(score(p))" r="4" :fill="row.color">
          <title>{{ row.label }} · r={{ p.rightSteps }} · {{ score(p) }} 秒</title>
        </circle>
      </g>
    </svg>
  </div>
</template>

<style scoped>
.chart-controls, .chart-legend { display: flex; flex-wrap: wrap; align-items: center; gap: .35rem .85rem; }
.chart-controls { justify-content: space-between; font-size: .8rem; margin-block: .35rem; }
.chart-legend span { display: inline-flex; align-items: center; gap: .35rem; }
i { inline-size: .8rem; block-size: .22rem; border-radius: 2px; }
svg { display: block; width: 100%; max-height: 265px; }
line { stroke: #dce5db; }
text { font-size: 12px; fill: #52695d; }
input { accent-color: #367558; }
</style>
