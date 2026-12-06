<script setup lang="ts">
import { LineChart, type LineSeriesOption } from 'echarts/charts'
import { GridComponent, TooltipComponent, type GridComponentOption, type TooltipComponentOption } from 'echarts/components'
import { init, use, type ComposeOption, type EChartsType } from 'echarts/core'
import { CanvasRenderer } from 'echarts/renderers'
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import type { TrafficPoint } from '../dining/data'

use([CanvasRenderer, LineChart, GridComponent, TooltipComponent])

const props = defineProps<{
  points: TrafficPoint[]
  selected: number | undefined
  label: (index: number) => string
  locationName: string
}>()
const emit = defineEmits<{ select: [index: number] }>()
const element = ref<HTMLElement>()
let chart: EChartsType | undefined
let resizeObserver: ResizeObserver | undefined

function updateChart() {
  if (!chart) return
  const series: [number, number | null][] = []
  let previous: number | undefined
  for (const point of props.points) {
    if (previous !== undefined && point.timeIndex > previous + 1) series.push([previous + 1, null])
    series.push([point.timeIndex, point.presentCount])
    previous = point.timeIndex
  }

  const options: ComposeOption<LineSeriesOption | GridComponentOption | TooltipComponentOption> = {
    animation: false,
    grid: { left: 55, right: 32, top: 20, bottom: 38 },
    tooltip: { trigger: 'axis', confine: true, textStyle: { fontSize: 16 }, axisPointer: { label: { formatter: ({ value }) => props.label(Number(value)) } } },
    xAxis: {
      type: 'value',
      min: props.points[0]?.timeIndex,
      max: props.points.length > 1 ? props.points.at(-1)?.timeIndex : undefined,
      minInterval: 1,
      splitNumber: 4,
      splitLine: { show: false },
      axisLabel: {
        hideOverlap: true,
        color: '#506359',
        fontSize: 16,
        formatter: value => props.points.length === 1 && value !== props.points[0].timeIndex ? '' : props.label(value),
      },
      axisPointer: { label: { formatter: ({ value }) => props.label(Number(value)) } },
    },
    yAxis: {
      type: 'value', min: 0, minInterval: 1, splitNumber: 4,
      axisLabel: { color: '#506359', fontSize: 16 },
      splitLine: { lineStyle: { color: '#e4ece4' } },
    },
    series: [{
      type: 'line',
      name: `${props.locationName}在场人数（人）`,
      data: series,
      connectNulls: false,
      showSymbol: true,
      symbolSize: value => Array.isArray(value) && value[0] === props.selected ? 13 : props.points.length <= 50 ? 7 : 0,
      lineStyle: { color: '#287050', width: 3 },
      itemStyle: {
        color: ({ value }) => Array.isArray(value) && value[0] === props.selected ? '#ab6031' : '#287050',
        borderWidth: 1,
        borderColor: '#fffefa',
      },
      areaStyle: { color: '#dcece0' },
    }],
  }
  chart.setOption(options, { notMerge: true })
}

onMounted(() => {
  if (!element.value) return
  chart = init(element.value)
  chart.on('click', ({ value }) => {
    if (Array.isArray(value) && typeof value[0] === 'number' && value[1] !== null) emit('select', value[0])
  })
  resizeObserver = new ResizeObserver(() => chart?.resize())
  resizeObserver.observe(element.value)
  updateChart()
})

watch(() => [props.points, props.selected, props.label, props.locationName], updateChart)
onBeforeUnmount(() => {
  resizeObserver?.disconnect()
  chart?.dispose()
})
</script>

<template>
  <div
    ref="element"
    class="traffic-chart"
    role="img"
    :aria-label="`${locationName}在场人数随时间变化的折线图。每个观测值也可通过采样时刻下拉框查看。`"
  />
</template>

<style scoped>
.traffic-chart { width: 100%; height: 16rem; }
</style>
