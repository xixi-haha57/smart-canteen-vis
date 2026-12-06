<script setup lang="ts">
import { computed, onMounted, onUnmounted, shallowRef } from 'vue'
import ExperimentCurve from './ExperimentCurve.vue'
import DataStatus from '../common/DataStatus.vue'
import { loadExperiments, type LoadResult } from '../../services/data'
import { scopeLabels, type NetworkExperiments } from '../../types/experiments'
import { campusClock } from '../../utils/zigzagWorkbench'
import { canteenName } from '../../utils/canteenDisplay'

const props = defineProps<{ data?: NetworkExperiments; availableIds?: string[] }>()
const emit = defineEmits<{ open: [analysisId: string] }>()
const fetched = shallowRef<LoadResult<NetworkExperiments>>()
const controller = new AbortController()
onMounted(async () => {
  if (!props.data) fetched.value = await loadExperiments('networks', controller.signal)
})
onUnmounted(() => controller.abort())
const data = computed(() => props.data ?? (fetched.value?.status === 'ready' ? fetched.value.data : undefined))
const palette = ['#173e32', '#4d9773', '#975324', '#546b9e']
const series = computed(() => (data.value?.periods ?? []).map((row, i) => ({
  label: scopeLabels[row.label], color: palette[i], points: row.points, peaks: row.recommendations.map(p => p.rightSteps),
})))
const clock = (index: number) => data.value ? campusClock(data.value, index) : ''
const span = (r: number) => data.value ? `${(r * data.value.sampleIntervalSeconds / 60).toFixed(1)} 分` : ''
</script>

<template>
  <div class="period-comparison">
    <template v-if="data">
      <p>集中下课 · {{ canteenName(data.periods[0]?.canteenId) }} · 接触端点。高峰取包含 {{ clock(data.peakRule.peakIndex) }} 峰值的连续区间，
        在场人数至少为峰值的 {{ data.peakRule.percentage }}%（{{ data.peakRule.threshold }} 人）。阶段窗口在各自边界截断。</p>
      <ExperimentCurve :series="series" :interval="data.sampleIntervalSeconds" />
      <ul class="phase-list">
        <li v-for="row in data.periods" :key="row.analysisId">
          <strong>{{ scopeLabels[row.label] }}</strong>
          <span>{{ clock(row.startIndex) }} – {{ clock(row.endIndex) }}</span>
          <span>{{ row.recommendations.length ? row.recommendations.map(p => span(p.rightSteps)).join('、') : '无显著峰值 · 可手选尺度' }}</span>
          <small>{{ row.bars }} 条区间（r={{ row.referenceSteps }}） · 扫描 {{ row.seconds.toFixed(2) }} 秒</small>
          <button v-if="availableIds?.includes(row.analysisId)" type="button" @click="emit('open', row.analysisId)">载入{{ scopeLabels[row.label] }}</button>
        </li>
      </ul>
    </template>
    <DataStatus v-else-if="fetched?.status === 'error'" status="error" :message="fetched.message" />
    <DataStatus v-else-if="fetched?.status === 'empty'" status="empty" message="暂无已发布的分时段实验。" />
    <DataStatus v-else status="loading" message="正在读取分时段实验…" />
  </div>
</template>

<style scoped>
.period-comparison > p { font-size: 16px; margin-block: .4rem; }
.phase-list { display: grid; grid-template-columns: repeat(auto-fit,minmax(min(100%, 11.5rem),1fr)); gap: .55rem;
  list-style: none; padding: 0; margin: .65rem 0 0; }
li { display: grid; align-content: start; gap: .15rem; padding: .6rem .75rem; border-radius: 8px;
  border: 1px solid #dce5db; background: #f5f8f2; font-size: 16px; }
small { color: #52695d; }
button { min-height: 44px; justify-self: start; border: 1px solid #baccbe; background: #fffefa; color: #173e32; border-radius: 5px;
  padding: .2rem .45rem; cursor: pointer; font: inherit; }
</style>
