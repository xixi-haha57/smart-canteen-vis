<script setup lang="ts">
import { computed } from 'vue'
import { ArrowRight, Clock, Utensils } from '@lucide/vue'
import DataStatus from '../../components/common/DataStatus.vue'
import DiningDataSource from '../dining/DiningDataSource.vue'
import { formatSample, lastSample, moduleStatus, rowsOf, trafficByTime, useDiningData } from '../dining/data'
import { canteenName } from '../../utils/canteenDisplay'
import '../dining/student.css'

const { manifest, result, tables, dataQuery, scenarios, retry } = useDiningData(['canteens', 'traffic'])
const summaries = computed(() => {
  const dataset = manifest.value
  if (!dataset || !tables.value) return []
  const traffic = rowsOf(tables.value.traffic)
  return rowsOf(tables.value.canteens).map(canteen => {
    const points = trafficByTime(traffic, canteen).filter(item => item.timeIndex <= lastSample(dataset))
    const point = dataset.simulation && points.length
      ? points.reduce((peak, item) => item.presentCount > peak.presentCount ? item : peak)
      : points.at(-1)
    return { canteen, name: canteenName(canteen.id, canteen.label), point, time: point && formatSample(dataset, point.timeIndex) }
  })
})
</script>

<template>
  <header class="home-hero">
    <div>
      <h1>智慧首页</h1>
      <p>查看食堂客流、排队和座位情况，选择合适的就餐时段。</p>
    </div>
    <div class="home-hero-mark" aria-hidden="true"><Utensils :size="58" :stroke-width="1.3" /></div>
  </header>

  <nav class="student-links" aria-label="学生服务">
    <RouterLink :to="{ path: '/canteen', query: dataQuery }" class="panel student-link">
      <Utensils class="link-icon" :size="22" aria-hidden="true" />
      <h2>食堂探索</h2>
      <ArrowRight :size="18" aria-hidden="true" />
    </RouterLink>
    <RouterLink :to="{ path: '/assistant', query: dataQuery }" class="panel student-link">
      <Clock class="link-icon warm-icon" :size="22" aria-hidden="true" />
      <h2>错峰就餐</h2>
      <ArrowRight :size="18" aria-hidden="true" />
    </RouterLink>
  </nav>

  <section class="home-summary" aria-labelledby="summary-heading">
    <h2 id="summary-heading">食堂概况</h2>
    <DiningDataSource :result="result" :scenarios="scenarios" @retry="retry" />
    <div v-if="summaries.length" class="summary-grid">
      <article v-for="item in summaries" :key="item.canteen.id" class="panel summary-card">
        <h3>{{ item.name }}</h3>
        <template v-if="item.point">
          <p class="summary-number"><strong>{{ item.point.presentCount }}</strong> 人在场</p>
          <p class="summary-time">{{ item.time }} {{ manifest?.simulation ? '仿真峰值' : '观测' }}</p>
        </template>
        <DataStatus v-else v-bind="moduleStatus(tables?.traffic, '暂无食堂级客流记录。')" />
        <RouterLink
          class="summary-link"
          :to="{ path: '/canteen', query: { ...dataQuery, canteen: item.canteen.id, at: item.point && String(item.point.timeIndex) } }"
        >
          查看详情 <span class="sr-only">（{{ item.name }}）</span><ArrowRight :size="17" aria-hidden="true" />
        </RouterLink>
      </article>
    </div>
    <DataStatus v-else-if="manifest" class="summary-status" v-bind="moduleStatus(tables?.canteens, '暂无食堂资料。')" />
  </section>
</template>

<style scoped>
.home-hero {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  align-items: center;
  gap: var(--space-3);
  margin-block: .625rem var(--space-2);
  padding: clamp(1.25rem, 2.5vw, 2.5rem);
  color: var(--surface);
  background: linear-gradient(125deg, var(--forest), #285742);
  border-radius: var(--radius);
}

.home-hero p { margin-top: var(--space-1); color: #e3eee4; font-size: var(--text-subtitle); }

.home-hero-mark {
  display: grid;
  place-items: center;
  width: 6rem;
  aspect-ratio: 1;
  color: #f3d6b2;
  border-radius: 50%;
  border: 1px solid #80a18b;
  background: #ffffff12;
}

.student-links, .summary-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: var(--space-2); }
.student-link { display: grid; grid-template-columns: auto minmax(0, 1fr) auto; align-items: center; gap: var(--space-2); text-decoration: none; }
.student-link:hover, .summary-card:hover { border-color: var(--leaf); }
.student-link:hover h2 { text-decoration: underline; text-underline-offset: .2em; }
.link-icon { box-sizing: content-box; padding: .55rem; border-radius: 10px; background: var(--selected); }
.warm-icon { background: var(--orange); }
.summary-time { margin-top: .25rem; font-size: var(--text-caption); }

.home-summary { margin-top: var(--space-3); }
.home-summary > h2 { margin-bottom: var(--space-1); }
.summary-grid, .summary-status { margin-top: var(--space-2); }
.summary-card h3 { font-size: var(--text-section); margin: 0; }
.summary-card .summary-number { margin-top: .25rem; color: var(--forest); }
.summary-number strong { font-size: clamp(2rem, 3vw, 2.6rem); line-height: 1.2; font-variant-numeric: tabular-nums; }
.summary-link { display: inline-flex; align-items: center; gap: .45rem; min-height: var(--control-height); font-size: var(--text-control); text-underline-offset: .2em; }
.sr-only { position: absolute; width: 1px; height: 1px; clip-path: inset(50%); overflow: hidden; white-space: nowrap; }

@media (min-width: 1000px) {
  .summary-card { display: grid; grid-template-columns: minmax(0, 1fr) auto; column-gap: var(--space-2); }
  .summary-card > :not(.summary-link) { grid-column: 1; }
  .summary-link { grid-column: 2; grid-row: 1 / span 3; align-self: center; }
}

@media (max-width: 700px) {
  .student-links, .summary-grid, .home-hero { grid-template-columns: minmax(0, 1fr); }
  .home-hero-mark { display: none; }
}
</style>
