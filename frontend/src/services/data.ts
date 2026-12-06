import Ajv from 'ajv'
import addFormats from 'ajv-formats'
import schema from '../../../data/contract.schema.json'
import type { DataTable, Manifest, TableName } from '../types/data'
import { validateManifestTime } from '../utils/time'
import { parseDatasetJson } from './strictJson'

const ajv = new Ajv()
addFormats(ajv)
ajv.addSchema(schema, 'canteen')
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
  kind: 'manifest' | TableName,
  signal?: AbortSignal,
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
    if (!ajv.validate<T>(`canteen#/definitions/${kind}`, data)) {
      throw new Error(`数据格式有误（${kind}）`)
    }
    return { status: 'ready', data }
  } catch (error) {
    return { status: 'error', message: error instanceof Error ? error.message : '读取数据失败' }
  }
}

function fixtureUrl(filename: string, datasetId?: string) {
  return datasetId === studentFixtureId
    ? studentFixtures[`./fixtures/student-dining/${filename}.json`]
    : fixtures[`../../../tests/data/fixtures/minimal/${filename}.json`]
}

export async function loadManifest(mode: 'published' | 'fixture' | 'student-fixture' = 'published', signal?: AbortSignal) {
  const isFixture = mode !== 'published'
  const result = await load<Manifest>(
    isFixture ? fixtureUrl('manifest', mode === 'student-fixture' ? studentFixtureId : undefined) : dataUrl('manifest.json'),
    'manifest', signal,
  )
  if (result.status !== 'ready') return result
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
