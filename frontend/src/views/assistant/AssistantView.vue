<script setup lang="ts">
import { ArrowUpRight, Clock3 } from '@lucide/vue'
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import DataStatus from '../../components/common/DataStatus.vue'
import type { Rows } from '../../types/data'
import { canteenName } from '../../utils/canteenDisplay'
import DiningDataSource from '../dining/DiningDataSource.vue'
import { formatClock, formatDate, formatSample, lastSample, moduleStatus, rowsOf, useDiningData } from '../dining/data'
import '../dining/student.css'

const route = useRoute()
const router = useRouter()
const { manifest, result, tables, dataQuery, scenarios, retry } = useDiningData([
  'canteens', 'recommendations', 'traffic', 'occupancy', 'queues',
])
const canteens = computed(() => rowsOf(tables.value?.canteens))
const canteenId = computed(() => canteens.value.find(item => item.id === route.query.canteen)?.id ?? '')
const periodId = computed(() => manifest.value?.periods.find(item => item.id === route.query.period)?.id ?? '')
const evidenceLabels = { traffic: '客流', occupancy: '座位', queues: '排队' }

function updateFilter(key: 'canteen' | 'period', event: Event) {
  const value = (event.target as HTMLSelectElement).value
  void router.replace({ query: { ...route.query, [key]: value || undefined } })
}

function readEvidence(row: Rows['recommendations'], basis: Rows['recommendations']['basis'][number]) {
  const canteen = canteens.value.find(item => item.id === row.canteenId)
  const floor = canteen?.floors.find(item => item.id === basis.floorId)
  const matches = (item: { canteenId: string; floorId: string | null; timeIndex: number }) =>
    item.canteenId === row.canteenId && item.floorId === basis.floorId && item.timeIndex === basis.timeIndex

  let observation = '暂无对应记录'
  if (basis.table === 'traffic') {
    const point = rowsOf(tables.value?.traffic).find(matches)
    if (point) observation = `${point.presentCount} 人在场`
  } else if (basis.table === 'occupancy') {
    const areas = rowsOf(tables.value?.occupancy).filter(matches)
    if (areas.length) observation = `已记录区域占用 ${areas.reduce((total, item) => total + item.occupiedSeats, 0)} 席`
  } else {
    const windows = rowsOf(tables.value?.queues).filter(matches)
    if (windows.length) observation = `已记录窗口共 ${windows.reduce((total, item) => total + item.queueCount, 0)} 人排队`
  }

  const time = manifest.value && basis.timeIndex <= lastSample(manifest.value)
    ? formatSample(manifest.value, basis.timeIndex)
    : '采样时刻未知'
  return { label: evidenceLabels[basis.table], floor: floor?.label ?? basis.floorId, time, observation }
}

const recommendations = computed(() => rowsOf(tables.value?.recommendations)
  .filter(row => (!canteenId.value || row.canteenId === canteenId.value)
    && (!periodId.value || row.periodId === null || row.periodId === periodId.value))
  .sort((left, right) => Date.parse(left.targetStartTime) - Date.parse(right.targetStartTime))
  .map(row => {
    const start = Date.parse(row.targetStartTime)
    const end = Date.parse(row.targetEndTime)
    const date = formatDate(start)
    const endDate = formatDate(end)
    const basis = row.basis[0]
    return {
      row, date,
      time: `${formatClock(start)}–${endDate === date ? '' : endDate + ' '}${formatClock(end)}`,
      canteen: canteenName(row.canteenId, canteens.value.find(item => item.id === row.canteenId)?.label),
      evidence: row.basis.map(item => readEvidence(row, item)),
      query: { ...dataQuery.value, canteen: row.canteenId, floor: basis?.floorId, at: basis && String(basis.timeIndex) },
    }
  }),
)

const recommendationStatus = computed(() => moduleStatus(tables.value?.recommendations,
  canteenId.value || periodId.value ? '暂无符合所选条件的错峰建议。' : '暂无错峰建议。',
))
</script>

<template>
  <header class="page-heading">
    <h1>错峰就餐</h1>
  </header>

  <DiningDataSource :result="result" :scenarios="scenarios" @retry="retry" />
  <RouterLink v-if="manifest?.source === 'fixture'" class="dining-secondary" :to="{ query: {} }">返回活动数据</RouterLink>

  <div v-if="canteens.length || manifest?.periods.length" class="dining-toolbar" aria-label="推荐筛选">
    <div v-if="canteens.length" class="dining-control">
      <label for="recommendation-canteen">食堂</label>
      <select id="recommendation-canteen" :value="canteenId" @change="updateFilter('canteen', $event)">
        <option value="">{{ canteenName(null) }}</option>
        <option v-for="item in canteens" :key="item.id" :value="item.id">{{ canteenName(item.id, item.label) }}</option>
      </select>
    </div>
    <div v-if="manifest?.periods.length" class="dining-control">
      <label for="recommendation-period">时段</label>
      <select id="recommendation-period" :value="periodId" @change="updateFilter('period', $event)">
        <option value="">全部时段</option>
        <option v-for="item in manifest.periods" :key="item.id" :value="item.id">{{ item.label }}</option>
      </select>
    </div>
  </div>

  <section class="recommendations" aria-labelledby="recommendation-heading">
    <h2 id="recommendation-heading">推荐就餐时段</h2>
    <div v-if="recommendations.length" class="recommendation-grid">
      <article v-for="item in recommendations" :key="`${item.row.canteenId}-${item.row.periodId}-${item.row.generatedAt}-${item.row.targetStartTime}-${item.row.targetEndTime}`" class="panel recommendation">
        <header>
          <span class="date"><Clock3 :size="18" aria-hidden="true" />{{ item.date }}</span>
          <h3>{{ item.time }}</h3>
          <strong>{{ item.canteen }}</strong>
        </header>
        <p class="reason">{{ item.row.message }}</p>
        <details v-if="item.evidence.length">
          <summary>查看推荐依据</summary>
          <ul>
            <li v-for="(basis, index) in item.evidence" :key="index">
              <strong>{{ basis.label }} · {{ basis.floor }} · {{ basis.time }}</strong>
              <span>{{ basis.observation }}</span>
            </li>
          </ul>
        </details>
        <RouterLink class="evidence-link" :to="{ path: '/canteen', query: item.query }">
          查看食堂客流 <ArrowUpRight :size="17" aria-hidden="true" />
        </RouterLink>
      </article>
    </div>
    <div v-else class="panel recommendation-empty">
      <DataStatus
        v-bind="manifest ? recommendationStatus : { status: 'empty' as const, message: '暂无错峰建议。' }"
      />
      <RouterLink class="button" :to="{ path: '/canteen', query: { ...dataQuery, canteen: canteenId || undefined } }">
        查看食堂客流
      </RouterLink>
      <RouterLink v-if="manifest && manifest.source !== 'fixture'" class="dining-secondary" :to="{ query: { data: 'fixture' } }">
        查看推荐功能演示
      </RouterLink>
    </div>
  </section>
</template>

<style scoped>
.recommendations { margin-top: var(--space-3); }
.recommendations > h2 { margin-bottom: var(--space-1); }
.recommendation-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: var(--space-2); }
.recommendation { border-top: 4px solid var(--orange); }
.date { display: flex; align-items: center; gap: .45rem; color: var(--muted); font-size: var(--text-caption); }
.recommendation h3 { margin: .3rem 0 .15rem; font-size: clamp(1.5rem, 4vw, 2.15rem); line-height: 1.2; }
.reason { margin-top: var(--space-2); }
details { margin-top: var(--space-2); border-top: 1px solid var(--line); padding-top: .3rem; }
summary { min-height: var(--control-height); align-content: center; cursor: pointer; font-size: var(--text-control); font-weight: 650; }
details ul { margin: 0; padding-inline-start: 1.2rem; font-size: var(--text-caption); }
details li { margin-bottom: .45rem; }
details li span { display: block; color: var(--muted); }
.evidence-link { display: inline-flex; align-items: center; gap: .4rem; min-height: var(--control-height); margin-top: .3rem; font-size: var(--text-control); text-underline-offset: .2em; }
.recommendation-empty .data-status { margin: 0; }

@media (max-width: 700px) {
  .recommendation-grid { grid-template-columns: minmax(0, 1fr); }
}
</style>
