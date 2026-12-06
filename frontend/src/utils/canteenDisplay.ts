import type { DataSource } from '../types/data'

const canteenLabels = new Map([
  ['sim-c1', '聚雅'],
  ['sim-c2', '荟贤'],
  ['juya', '聚雅'],
  ['huixian', '荟贤'],
])

// Display only. The supplied ID is still used for routing and data joins.
export function canteenName(id: string | null | undefined, sourceLabel?: string) {
  return id ? canteenLabels.get(id) ?? (sourceLabel || id) : '全部食堂'
}

export const simulationDataNotice = '当前就餐数据为场景仿真数据，非食堂实时监测数据。'

export function isSimulatedSource(source: DataSource | undefined) {
  return source === 'synthetic' || source === 'survey-informed-synthetic'
}
