import Ajv from 'ajv'
import addFormats from 'ajv-formats'
import schema from '../../../data/contract.schema.json'
import zigzagSchema from '../../../data/zigzag.schema.json'
import experimentSchema from '../../../data/experiments.schema.json'
import surveySchema from '../../../data/survey.schema.json'
import type { CampusSurvey, SurveyItem } from '../types/survey'
import type { DataTable, Manifest, ScenarioCatalog, ScenarioRelease, TableName } from '../types/data'
import type { ZigzagAnalysis, ZigzagBarcodes, ZigzagEvents, ZigzagResolutions, ZigzagSnapshots } from '../types/zigzag'
import { validateManifestTime } from '../utils/time'
import { parseDatasetJson } from './strictJson'
import { experimentDirectory, experimentVersion, type NetworkExperiments, type StaggerExperiments } from '../types/experiments'

const ajv = new Ajv()
addFormats(ajv)
ajv.addSchema(schema, 'canteen')
ajv.addSchema(zigzagSchema, 'zigzag')
ajv.addSchema(experimentSchema, 'experiments')
ajv.addSchema(surveySchema, 'survey')
const fixtures = import.meta.glob<string>('../../../tests/data/fixtures/minimal/*.json', {
  eager: true, query: '?url&no-inline', import: 'default',
})
const studentFixtures = import.meta.glob<string>('./fixtures/student-dining/*.json', {
  eager: true, query: '?url&no-inline', import: 'default',
})
const studentFixtureId = 'fixture-student-dining'

export type LoadResult<T> =
  | { status: 'ready'; data: T }
  | { status: 'empty'; reason: 'missing' | 'no-rows' }
  | { status: 'error'; message: string }

export function dataUrl(path: string, base = import.meta.env.BASE_URL) {
  return `${base}data/${path}`
}

async function load<T>(
  url: string | undefined,
  kind: 'manifest' | 'scenarioCatalog' | TableName | 'catalog' | keyof ZigzagTables | keyof Experiments | 'survey',
  signal?: AbortSignal,
  schemaName = 'canteen',
): Promise<LoadResult<T>> {
  if (!url) return { status: 'empty', reason: 'missing' }
  try {
    const response = await fetch(url, { signal })
    // Vite's development HTML fallback can also answer an absent JSON URL.
    if (response.status === 404 || (response.ok && response.headers.get('content-type')?.includes('text/html'))) {
      return { status: 'empty', reason: 'missing' }
    }
    if (!response.ok) throw new Error(`HTTP ${response.status}`)
    const data = parseDatasetJson(await response.text())
    if (!ajv.validate<T>(`${schemaName}#/definitions/${kind}`, data)) {
      throw new Error(`数据格式有误（${kind}）`)
    }
    return { status: 'ready', data }
  } catch (error) {
    return { status: 'error', message: error instanceof Error ? error.message : '读取数据失败' }
  }
}

export async function loadCampusSurvey(signal?: AbortSignal): Promise<LoadResult<CampusSurvey>> {
  const result = await load<CampusSurvey>(dataUrl('survey/campus_dining_survey_summary.json'), 'survey', signal, 'survey')
  if (result.status !== 'ready') return result
  const { sample_size: n, questions, highlights } = result.data
  const valid = (row: SurveyItem) => row.denominator <= n && row.count <= row.denominator &&
    Math.floor((2000 * row.count + row.denominator) / (2 * row.denominator)) / 10 === row.percent
  const checked = Object.values(questions).every(q => q.items.every(valid) &&
    (q.type === 'applicable_sample' ? q.denominator == null : q.denominator === n &&
    q.items.every(item => item.denominator === n)) &&
    (q.type !== 'single_choice' || q.items.reduce((total, item) => total + item.count, 0) === n))
  if (!checked || !Object.values(highlights).every(row => valid(row) && row.denominator === n)) {
    return { status: 'error', message: '问卷聚合分母或比例不一致' }
  }
  return result
}

function fixtureUrl(filename: string, datasetId?: string) {
  return datasetId === studentFixtureId
    ? studentFixtures[`./fixtures/student-dining/${filename}.json`]
    : fixtures[`../../../tests/data/fixtures/minimal/${filename}.json`]
}

export function loadScenarioCatalog(signal?: AbortSignal) {
  return load<ScenarioCatalog>(dataUrl('scenarios.json'), 'scenarioCatalog', signal)
}

export type ZigzagCollection = 'baseline' | 'experiment'
const zigzagDirectory = (collection: ZigzagCollection) => collection === 'experiment' ? `${experimentDirectory}/zigzag` : 'zigzag'

export function loadZigzagCatalog(signal?: AbortSignal, collection: ZigzagCollection = 'baseline') {
  return load<{ analyses: ZigzagAnalysis[] }>(dataUrl(`${zigzagDirectory(collection)}/index.json`), 'catalog', signal, 'zigzag')
}

interface ZigzagTables {
  resolutions: ZigzagResolutions
  snapshots: ZigzagSnapshots
  barcodes: ZigzagBarcodes
  events: ZigzagEvents
}

export async function loadZigzagTable<K extends keyof ZigzagTables>(
  analysis: ZigzagAnalysis, kind: K, signal?: AbortSignal, collection: ZigzagCollection = 'baseline',
): Promise<LoadResult<ZigzagTables[K]>> {
  const path = `${zigzagDirectory(collection)}/${encodeURIComponent(analysis.analysisId)}/${encodeURIComponent(analysis.resultVersion)}/${kind}.json`
  const result = await load<ZigzagTables[K]>(dataUrl(path), kind, signal, 'zigzag')
  if (result.status === 'ready' && (result.data.analysisId !== analysis.analysisId ||
      result.data.resultVersion !== analysis.resultVersion)) {
    return { status: 'error', message: '算法文件与结果版本不一致' }
  }
  return result
}

interface Experiments { networks: NetworkExperiments; stagger: StaggerExperiments }

export async function loadExperiments<K extends keyof Experiments>(kind: K, signal?: AbortSignal) {
  const result = await load<Experiments[K]>(dataUrl(`${experimentDirectory}/${kind}.json`), kind, signal, 'experiments')
  if (result.status === 'ready' && result.data.version !== experimentVersion) {
    return { status: 'error', message: '实验文件版本不一致' } as const
  }
  return result
}

export async function loadManifest(mode: 'published' | 'fixture' | 'student-fixture' = 'published', signal?: AbortSignal, release?: ScenarioRelease) {
  const isFixture = mode !== 'published'
  const result = await load<Manifest>(
    isFixture ? fixtureUrl('manifest', mode === 'student-fixture' ? studentFixtureId : undefined) :
      dataUrl(release ? `${encodeURIComponent(release.datasetId)}/${encodeURIComponent(release.datasetVersion)}/manifest.json` : 'manifest.json'),
    'manifest', signal,
  )
  if (result.status !== 'ready') return result
  if (release && (result.data.datasetId !== release.datasetId || result.data.datasetVersion !== release.datasetVersion)) {
    return { status: 'error', message: '场景清单与发布版本不一致' } as const
  }
  if ((result.data.source === 'fixture') !== isFixture || (result.data.generationStatus === 'fixture') !== isFixture) {
    return { status: 'error', message: '数据来源标识与读取入口不一致' } as const
  }
  try {
    validateManifestTime(result.data)
  } catch (error) {
    return { status: 'error', message: error instanceof Error ? error.message : '数据清单时间无效' } as const
  }
  return result
}

export async function loadTable<K extends TableName>(
  manifest: Manifest, kind: K, signal?: AbortSignal,
): Promise<LoadResult<DataTable<K>>> {
  if (!manifest.availableTables.includes(kind)) return { status: 'empty', reason: 'missing' }
  const url = manifest.source === 'fixture' ? fixtureUrl(kind, manifest.datasetId)
    : dataUrl(`${manifest.datasetId}/${manifest.datasetVersion}/${kind}.json`)
  const result = await load<DataTable<K>>(url, kind, signal)
  if (result.status === 'empty') return { status: 'error', message: `缺少已登记的数据文件（${kind}）` }
  if (result.status !== 'ready') return result
  const { data } = result
  if (data.schemaVersion !== manifest.schemaVersion ||
      data.datasetId !== manifest.datasetId || data.datasetVersion !== manifest.datasetVersion) {
    return { status: 'error', message: '数据文件与清单的版本不一致' }
  }
  return data.rows.length ? result : { status: 'empty', reason: 'no-rows' }
}
