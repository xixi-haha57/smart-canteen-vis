import type { DataTable, Manifest, ScenarioRelease } from '../types/data'
import type { ZigzagAnalysis } from '../types/zigzag'
import { indexNetwork, trafficSeries } from '../utils/zigzagWorkbench'
import { loadManifest, loadTable, loadZigzagTable, type LoadResult, type ZigzagCollection } from './data'

export function requireData<T>(result: LoadResult<T>, name: string): T {
  if (result.status === 'error') throw new Error(result.message)
  if (result.status === 'empty') throw new Error(`缺少${name}`)
  return result.data
}

const published = new Map<string, Awaited<ReturnType<typeof fetchWorkbench>>>()
type SourceTable = 'students' | 'contacts' | 'spatialFrames' | 'preview'
type SourceCache = Map<SourceTable, LoadResult<DataTable<SourceTable>>>
const sourceCache = new Map<string, SourceCache>()

async function loadSource<K extends SourceTable>(manifest: Manifest, kind: K, signal: AbortSignal) {
  const key = `${manifest.datasetId}:${manifest.datasetVersion}`
  const source: SourceCache = sourceCache.get(key) ?? new Map()
  sourceCache.delete(key)
  if (sourceCache.size >= 2) sourceCache.delete(sourceCache.keys().next().value!)
  sourceCache.set(key, source)
  const cached = source.get(kind)
  if (cached) return cached as LoadResult<DataTable<K>>
  const table = await loadTable(manifest, kind, signal)
  if (!signal.aborted && (table.status === 'ready' || (kind === 'contacts' && table.status === 'empty' && table.reason === 'no-rows'))) {
    source.set(kind, table)
  }
  return table
}

export async function loadWorkbench(analysis: ZigzagAnalysis, release: ScenarioRelease, signal: AbortSignal,
  collection: ZigzagCollection = 'baseline') {
  const key = `${collection}:${analysis.analysisId}:${analysis.resultVersion}`
  const existing = published.get(key)
  if (existing) {
    published.delete(key)
    published.set(key, existing)
    return existing
  }
  const data = await fetchWorkbench(analysis, release, signal, collection)
  if (!signal.aborted) {
    if (published.size >= 4) published.delete(published.keys().next().value!)
    published.set(key, data)
  }
  return data
}

async function fetchWorkbench(analysis: ZigzagAnalysis, release: ScenarioRelease, signal: AbortSignal, collection: ZigzagCollection) {
  const manifest = requireData(await loadManifest('published', signal, release), '场景清单')
  if (analysis.datasetId !== manifest.datasetId || analysis.datasetVersion !== manifest.datasetVersion ||
    analysis.sampleIntervalSeconds !== manifest.sampleIntervalSeconds || analysis.startTime !== manifest.startTime) {
    throw new Error('第三阶段结果与场景清单的版本或时间网格不一致')
  }
  const [barcodes, snapshots, events, scores, preview, students, contacts, spatial] = await Promise.all([
    loadZigzagTable(analysis, 'barcodes', signal, collection),
    loadZigzagTable(analysis, 'snapshots', signal, collection),
    loadZigzagTable(analysis, 'events', signal, collection),
    loadZigzagTable(analysis, 'resolutions', signal, collection),
    loadSource(manifest, 'preview', signal),
    loadSource(manifest, 'students', signal),
    loadSource(manifest, 'contacts', signal),
    analysis.nodeMode === 'presence' ? loadSource(manifest, 'spatialFrames', signal) : undefined,
  ])
  return {
    analysis,
    source: manifest.source,
    barcodes: requireData(barcodes, '条形码'),
    snapshots: requireData(snapshots, '网络快照'),
    events: requireData(events, '结构事件'),
    scores: requireData(scores, '分辨率扫描'),
    traffic: trafficSeries(analysis, requireData(preview, '客流采样').rows),
    network: indexNetwork(analysis, requireData(students, '学生表').rows,
      contacts.status === 'empty' && contacts.reason === 'no-rows' ? [] : requireData(contacts, '接触表').rows,
      spatial ? requireData(spatial, '空间帧').rows : []),
  }
}
