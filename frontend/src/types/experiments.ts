import type { Score, ZigzagResolutions } from './zigzag'

export const experimentVersion = '1.0.0'
export const experimentDirectory = `experiments/${experimentVersion}`

export const metrics = [
  ['peakPresent', '峰值在场', '人'],
  ['queueMeanSeconds', '平均排队', '秒'],
  ['queueMedianSeconds', '排队中位数', '秒'],
  ['queueP90Seconds', '排队 P90', '秒'],
  ['queueTotalSeconds', '累计排队', '人·秒'],
  ['seatSearchMeanSeconds', '平均找座至就座', '秒'],
  ['seatQueueStudentSeconds', '累计座位排队', '人·秒'],
  ['fullSeatSeconds', '满座累计时长', '食堂·秒'],
  ['maxSeatRate', '最高座位占用率', '%'],
  ['contacts', '接触记录', '条'],
] as const
export type Metric = typeof metrics[number][0]
type MetricValues = Record<Metric, number>
type Statistics = { mean: number; sd: number | null }
export type PairGroup = 'classRelease' | 'staggered' | 'difference'

export interface StaggerExperiments {
  kind: 'stagger'
  version: string
  generatorVersion: string
  pairs: (Record<PairGroup, MetricValues> & {
    seed: number; shiftedStudents: number; commonCompletedService: number; changedWindows: number; changedServiceSeconds: number
  })[]
  summary: Record<Metric, Record<PairGroup, Statistics>>
  references: { datasetId: string; seed: number; metrics: MetricValues }[]
}

export type WindowStats = Record<'nodes' | 'edges' | 'isolated' | 'components', { mean: number; max: number; min: number }>
export interface ExperimentScope {
  canteenId?: string | null
  label: string
  analysisId: string
  resultVersion: string
  startIndex: number
  endIndex: number
  referenceSteps: number
  seconds: number
  instantNodes: number
  contactRecords: number
  bars: number
  durations: { medianSeconds: number | null; bins: number[] }
  windowStats: WindowStats
  points: Score[]
  recommendations: ZigzagResolutions['recommendations']
  observations: ZigzagResolutions['observations']
}

export interface NetworkExperiments {
  kind: 'networks'
  version: string
  datasetId: string
  datasetVersion: string
  algorithmVersion: string
  seed: number
  startTime: string
  sampleIntervalSeconds: number
  candidates: number[]
  peakRule: { percentage: number; threshold: number; peakIndex: number; peakPresent: number }
  grades: ExperimentScope[]
  periods: ExperimentScope[]
  nodeModes: ExperimentScope[]
  zeroScoreAudit: {
    datasetId: string
    canteenId: string | null
    peakScoreSeconds: number
    sampledLifetimeSeconds: number
    rawSeconds: number[]
    shiftSeconds: number[]
    windows: { steps: number; bars: number; stats: WindowStats }[]
  }[]
}

export const scopeLabels: Record<string, string> = {
  global: '全天 · 全部年级', before: '高峰前', peak: '高峰期', after: '高峰后',
  year1: '大一', year2: '大二', year3: '大三', year4: '大四',
  'year1+year2': '大一＋大二', 'year3+year4': '大三＋大四',
  presence: '完整在场', paper: '接触端点',
}
