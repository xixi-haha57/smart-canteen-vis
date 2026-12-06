<script setup lang="ts">
import { computed, defineAsyncComponent } from 'vue'
import { useRoute, useRouter, type LocationQueryRaw } from 'vue-router'
import { Activity, Armchair, ListOrdered, UsersRound } from '@lucide/vue'
import DataStatus from '../../components/common/DataStatus.vue'
import DiningDataSource from '../dining/DiningDataSource.vue'
import { formatSample, formatWait, lastSample, moduleStatus, rowsOf, trafficByTime, useDiningData } from '../dining/data'
import { canteenName, isSimulatedSource } from '../../utils/canteenDisplay'
import '../dining/student.css'

const TrafficChart = defineAsyncComponent(() => import('./TrafficChart.vue'))

const route = useRoute()
const router = useRouter()
const { manifest, result, tables, scenarios, retry } = useDiningData(['canteens', 'traffic', 'occupancy', 'queues'])
const canteens = computed(() => rowsOf(tables.value?.canteens))
const canteen = computed(() => canteens.value.find(item => item.id === route.query.canteen) ?? canteens.value[0])
const floor = computed(() => canteen.value?.floors.find(item => item.id === route.query.floor))
const locationName = computed(() => [canteenName(canteen.value?.id, canteen.value?.label), floor.value?.label]
  .filter(Boolean).join(' · '))
const period = computed(() => manifest.value?.periods.find(item => item.id === route.query.period))

function updateQuery(changes: LocationQueryRaw) {
  void router.replace({ query: { ...route.query, ...changes } })
}

function controlValue(event: Event) {
  return (event.target as HTMLSelectElement).value || undefined
}

function label(index: number) {
  const dataset = manifest.value
  return dataset && Number.isInteger(index) && index >= 0 && index <= lastSample(dataset)
    ? formatSample(dataset, index)
    : ''
}

function inPeriod(index: number) {
  return manifest.value && index <= lastSample(manifest.value)
    && (!period.value || (index >= period.value.startIndex && index <= period.value.endIndex))
}

const points = computed(() => canteen.value
  ? trafficByTime(rowsOf(tables.value?.traffic), canteen.value, floor.value?.id).filter(point => inPeriod(point.timeIndex))
  : [])
const presentByTime = computed(() => new Map(points.value.map(point => [point.timeIndex, point.presentCount])))
const seatsInScope = computed(() => rowsOf(tables.value?.occupancy).filter(row =>
  row.canteenId === canteen.value?.id && (!floor.value || row.floorId === floor.value.id) && inPeriod(row.timeIndex),
))
const queuesInScope = computed(() => rowsOf(tables.value?.queues).filter(row =>
  row.canteenId === canteen.value?.id && (!floor.value || row.floorId === floor.value.id) && inPeriod(row.timeIndex),
))

const sampleIndexes = computed(() => [...new Set([
  ...points.value.map(point => point.timeIndex),
  ...seatsInScope.value.map(row => row.timeIndex),
  ...queuesInScope.value.map(row => row.timeIndex),
])].sort((left, right) => left - right))

const selected = computed(() => {
  const requested = typeof route.query.at === 'string' ? Number(route.query.at) : undefined
  if (requested !== undefined && sampleIndexes.value.includes(requested)) return requested
  return sampleIndexes.value.at(-1)
})

const observation = computed(() => selected.value === undefined ? undefined : presentByTime.value.get(selected.value))
const capacity = computed(() => floor.value?.capacity ?? canteen.value?.capacity ?? 0)
const density = computed(() => observation.value === undefined || capacity.value <= 0
  ? undefined
  : Math.round((observation.value / capacity.value) * 100))

const seats = computed(() => seatsInScope.value.filter(row => row.timeIndex === selected.value).map(row => {
  const location = canteen.value?.floors.find(item => item.id === row.floorId)
  const area = location?.areas.find(item => item.id === row.areaId)
  const capacity = area?.capacity
  const rate = typeof row.seatOccupancyRate === 'number' ? row.seatOccupancyRate
    : capacity ? row.occupiedSeats / capacity : undefined
  return {
    id: row.areaId, label: area?.label ?? row.areaId, floor: location?.label,
    occupied: row.occupiedSeats, capacity,
    free: capacity === undefined ? undefined : Math.max(0, capacity - row.occupiedSeats),
    rate: rate === undefined ? undefined : Math.round(rate * 100),
  }
}))

const queues = computed(() => queuesInScope.value.filter(row => row.timeIndex === selected.value).map(row => {
  const location = canteen.value?.floors.find(item => item.id === row.floorId)
  const window = location?.windows.find(item => item.id === row.windowId)
  return {
    id: row.windowId, label: window?.label ?? row.windowId, floor: location?.label,
    count: row.queueCount, wait: formatWait(row.estimatedWaitSeconds),
    closed: 'open' in row && row.open === false,
  }
}))
</script>

<template>
  <header class="page-heading">
    <h1>食堂探索</h1>
  </header>

  <DiningDataSource :result="result" :scenarios="scenarios" @retry="retry" />

  <div v-if="canteens.length" class="dining-toolbar" aria-label="观测筛选">
    <div class="dining-control">
      <label for="canteen">食堂</label>
      <select id="canteen" :value="canteen?.id" @change="updateQuery({ canteen: controlValue($event), floor: undefined, at: undefined })">
        <option v-for="item in canteens" :key="item.id" :value="item.id">{{ canteenName(item.id, item.label) }}</option>
      </select>
    </div>
    <div v-if="canteen?.floors.length" class="dining-control">
      <label for="floor">楼层</label>
      <select id="floor" :value="floor?.id ?? ''" @change="updateQuery({ floor: controlValue($event), at: undefined })">
        <option value="">整座食堂</option>
        <option v-for="item in canteen.floors" :key="item.id" :value="item.id">{{ item.label }}</option>
      </select>
    </div>
    <div v-if="manifest?.periods.length" class="dining-control">
      <label for="period">时段</label>
      <select id="period" :value="period?.id ?? ''" @change="updateQuery({ period: controlValue($event), at: undefined })">
        <option value="">全部时段</option>
        <option v-for="item in manifest.periods" :key="item.id" :value="item.id">{{ item.label }}</option>
      </select>
    </div>
    <div class="dining-control">
      <label for="sample">采样时刻</label>
      <select id="sample" :value="selected ?? ''" :disabled="!sampleIndexes.length" @change="updateQuery({ at: controlValue($event) })">
        <option v-if="!sampleIndexes.length" value="">暂无观测</option>
        <option v-for="index in sampleIndexes" :key="index" :value="index">
          {{ label(index) }}<template v-if="presentByTime.has(index)"> · {{ presentByTime.get(index) }} 人</template>
        </option>
      </select>
    </div>
  </div>
  <DataStatus
    v-else-if="manifest"
    class="canteen-directory-status"
    v-bind="moduleStatus(tables?.canteens, '暂无食堂资料。')"
  />

  <div class="canteen-grid">
    <section class="panel chart-panel" aria-labelledby="traffic-heading">
      <h2 id="traffic-heading"><Activity :size="19" aria-hidden="true" />客流趋势</h2>
      <template v-if="points.length">
        <p class="card-note">{{ locationName }} · 在场人数（人）</p>
        <TrafficChart :points="points" :selected="selected" :label="label" :location-name="locationName"
          @select="updateQuery({ at: String($event) })" />
      </template>
      <DataStatus v-else-if="manifest" v-bind="moduleStatus(tables?.traffic, '暂无所选范围的客流记录。')" />
    </section>

    <section class="panel observation" aria-labelledby="crowding-heading">
      <h2 id="crowding-heading"><UsersRound :size="19" aria-hidden="true" />拥挤情况</h2>
      <div v-if="observation !== undefined" class="observation-content" aria-live="polite">
        <p class="card-note">{{ locationName }} · {{ selected === undefined ? '' : label(selected) }}</p>
        <p class="observation-number"><strong>{{ observation }}</strong> 人在场</p>
        <template v-if="density !== undefined">
          <p class="card-note">{{ isSimulatedSource(manifest?.source) ? '仿真容量' : '容量' }} {{ capacity }} 人 · 在场人数占容量 {{ density }}%</p>
          <progress :value="Math.min(density, 100)" max="100" aria-label="在场人数占容量比例" />
        </template>
        <p v-else class="card-note">暂无容量资料</p>
      </div>
      <DataStatus v-else-if="manifest" v-bind="moduleStatus(tables?.traffic, '暂无这个时刻的在场人数。')" />
    </section>

    <section class="panel" aria-labelledby="seats-heading">
      <h2 id="seats-heading"><Armchair :size="19" aria-hidden="true" />座位占用</h2>
      <ul v-if="seats.length" class="observations">
        <li v-for="seat in seats" :key="seat.id">
          <div class="observation-row">
            <span><strong>{{ seat.label }}</strong><small v-if="seat.floor">{{ seat.floor }}</small></span>
            <span class="observation-value">{{ seat.free === undefined ? '余座未知' : `余 ${seat.free} 席` }}</span>
          </div>
          <p class="card-note">
            已占 {{ seat.occupied }}{{ seat.capacity === undefined ? ' 席' : ` / ${seat.capacity} 席` }}
            <template v-if="seat.rate !== undefined"> · 占用 {{ seat.rate }}%</template>
          </p>
          <progress v-if="seat.rate !== undefined" :value="seat.rate" max="100" :aria-label="`${seat.label}座位占用率`" />
        </li>
      </ul>
      <DataStatus v-else-if="manifest" v-bind="moduleStatus(tables?.occupancy, '暂无这个时刻的座位记录。')" />
    </section>

    <section class="panel" aria-labelledby="queues-heading">
      <h2 id="queues-heading"><ListOrdered :size="19" aria-hidden="true" />窗口排队</h2>
      <ul v-if="queues.length" class="observations">
        <li v-for="queue in queues" :key="queue.id">
          <div class="observation-row">
            <span><strong>{{ queue.label }}</strong><small v-if="queue.floor">{{ queue.floor }}</small></span>
            <span class="observation-value">{{ queue.closed ? '已关闭' : `${queue.count} 人排队` }}</span>
          </div>
          <p v-if="!queue.closed" class="card-note">预计等待 · {{ queue.wait }}</p>
        </li>
      </ul>
      <DataStatus v-else-if="manifest" v-bind="moduleStatus(tables?.queues, '暂无这个时刻的排队记录。')" />
    </section>
  </div>
</template>

<style scoped>
.canteen-directory-status { margin-top: var(--space-2); }
.canteen-grid {
  display: grid;
  grid-template-columns: minmax(0, 1.28fr) minmax(0, 1fr);
  gap: var(--space-2);
  margin-top: var(--space-2);
}
.canteen-grid h2 { display: flex; align-items: center; gap: var(--space-1); }
.canteen-grid h2 svg { color: var(--leaf); flex: none; }
.data-status { margin-top: var(--space-2); }
.card-note, .observations small { font-size: var(--text-caption); color: var(--muted); }
.observation { background: #edf3e9; }
.observation-content { margin-top: var(--space-2); }
.observation-number { color: var(--forest); margin-block: .25rem; }
.observation-number strong { font-size: clamp(2.25rem, 6vw, 3.2rem); line-height: 1.1; }
progress { display: block; width: 100%; height: .5rem; margin-block: .6rem .15rem; accent-color: var(--leaf); }
.observations { list-style: none; padding: 0; margin: var(--space-1) 0 0; }
.observations li { padding-block: .7rem; }
.observations li + li { border-top: 1px solid var(--line); }
.observation-row { display: flex; justify-content: space-between; flex-wrap: wrap; gap: .2rem .8rem; }
.observations small { margin-inline-start: .5rem; }
.observation-value { font-weight: 700; }

@media (max-width: 700px) {
  .canteen-grid { grid-template-columns: minmax(0, 1fr); }
}
</style>
