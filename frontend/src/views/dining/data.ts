import { computed, ref, shallowRef, watch } from 'vue'
import { useRoute } from 'vue-router'
import { loadManifest, loadScenarioCatalog, loadTable, type LoadResult } from '../../services/data'
import type { DataSource, DataTable, Manifest, Rows, ScenarioRelease, TableName } from '../../types/data'
import { durationInMinutes, timeAt } from '../../utils/time'

type Tables<K extends TableName> = { [P in K]: LoadResult<DataTable<P>> }
type ManifestResult = LoadResult<Manifest> | { status: 'loading' }
export type Canteen = Rows['canteens']
export type TrafficPoint = { timeIndex: number; presentCount: number }

export const sourceLabels: Record<DataSource, string> = {
  fixture: '提案演示数据',
  synthetic: '校园场景仿真数据',
  'survey-informed-synthetic': '问卷引导仿真',
  'anonymous-statistics': '真实匿名统计',
}

export function useDiningData<K extends TableName>(kinds: readonly K[]) {
  const route = useRoute()
  const requestedSample = computed(() => route.query.data === 'fixture')
  const sceneId = computed(() => typeof route.query.scene === 'string' ? route.query.scene : '')
  const dataQuery = computed(() => requestedSample.value ? { data: 'fixture' } : sceneId.value ? { scene: sceneId.value } : {})
  const scenarios = shallowRef<ScenarioRelease[]>([])
  const result = shallowRef<ManifestResult>({ status: 'loading' })
  const tables = shallowRef<Tables<K>>()
  const attempt = ref(0)

  watch([requestedSample, sceneId, attempt], async ([useSample, scene], _, onCleanup) => {
    const controller = new AbortController()
    const { signal } = controller
    onCleanup(() => controller.abort())
    result.value = { status: 'loading' }
    tables.value = undefined

    const catalog = !useSample ? await loadScenarioCatalog(signal) : undefined
    if (signal.aborted) return
    scenarios.value = catalog?.status === 'ready' ? catalog.data.scenarios : []
    const release = scenarios.value.find(row => row.datasetId === scene)
    const published = useSample ? undefined : scene && !release
      ? { status: 'error' as const, message: catalog?.status === 'error' ? catalog.message : '所选场景未发布' }
      : await loadManifest('published', signal, release)
    if (signal.aborted) return
    const response = !published || published.status === 'empty'
      ? await loadManifest('student-fixture', signal)
      : published
    if (signal.aborted) return
    result.value = response
    if (response.status !== 'ready') return

    const loaded = await Promise.all(kinds.map(async kind => [kind, await loadTable(response.data, kind, signal)] as const))
    if (!signal.aborted) tables.value = Object.fromEntries(loaded) as Tables<K>
  }, { immediate: true })

  const manifest = computed(() => result.value.status === 'ready' ? result.value.data : undefined)
  return { manifest, result, tables, dataQuery, scenarios, retry: () => { attempt.value += 1 } }
}

export function rowsOf<K extends TableName>(result: LoadResult<DataTable<K>> | undefined): Rows[K][] {
  return result?.status === 'ready' ? result.data.rows : []
}

export function moduleStatus(result: LoadResult<unknown> | undefined, emptyMessage: string) {
  if (!result) return { status: 'loading' as const, message: '正在读取数据…' }
  if (result.status === 'error') return { status: 'error' as const, message: result.message }
  return { status: 'empty' as const, message: emptyMessage }
}

export function lastSample(manifest: Manifest) {
  return (Date.parse(manifest.endTime) - Date.parse(manifest.startTime)) / 1000 / manifest.sampleIntervalSeconds
}

const campusTime = new Intl.DateTimeFormat('zh-CN', {
  timeZone: 'Asia/Shanghai', hour: '2-digit', minute: '2-digit', hourCycle: 'h23',
})
const campusSeconds = new Intl.DateTimeFormat('zh-CN', {
  timeZone: 'Asia/Shanghai', hour: '2-digit', minute: '2-digit', second: '2-digit', hourCycle: 'h23',
})
const campusDate = new Intl.DateTimeFormat('zh-CN', {
  timeZone: 'Asia/Shanghai', year: 'numeric', month: 'long', day: 'numeric',
})

export function formatDate(date: Date | number) {
  return campusDate.format(date)
}

export function formatClock(date: Date | number, seconds = false) {
  return (seconds ? campusSeconds : campusTime).format(date)
}

export function formatSample(manifest: Manifest, index: number) {
  const date = timeAt(manifest, index)
  const clock = formatClock(date, manifest.sampleIntervalSeconds % 60 !== 0 || date.getUTCSeconds() !== 0)
  if (manifest.startTime.slice(0, 10) === manifest.endTime.slice(0, 10)) return clock
  return `${formatDate(date)} ${clock}`
}

export function trafficByTime(rows: Rows['traffic'][], canteen: Canteen, floorId = ''): TrafficPoint[] {
  const samples = new Map<number, { total?: number; floors: Map<string, number> }>()
  for (const row of rows) {
    if (row.canteenId !== canteen.id || (floorId && row.floorId !== floorId)) continue
    const sample = samples.get(row.timeIndex) ?? { floors: new Map<string, number>() }
    if (row.floorId === null) sample.total = row.presentCount
    else sample.floors.set(row.floorId, row.presentCount)
    samples.set(row.timeIndex, sample)
  }

  const points: TrafficPoint[] = []
  for (const [timeIndex, sample] of samples) {
    let presentCount = floorId ? sample.floors.get(floorId) : sample.total
    if (presentCount === undefined && canteen.floors.length && canteen.floors.every(floor => sample.floors.has(floor.id))) {
      presentCount = canteen.floors.reduce((total, floor) => total + (sample.floors.get(floor.id) ?? 0), 0)
    }
    if (presentCount !== undefined) points.push({ timeIndex, presentCount })
  }
  return points.sort((left, right) => left.timeIndex - right.timeIndex)
}

export function formatWait(seconds: number | null) {
  if (seconds === null) return '暂无估计'
  if (seconds > 0 && seconds < 60) return '不足 1 分钟'
  return `${new Intl.NumberFormat('zh-CN', { maximumFractionDigits: 1 }).format(durationInMinutes(seconds))} 分钟`
}
