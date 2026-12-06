import type { Grade, Rows } from '../types/data'
import type { BarSample, ColoredPath, ZigzagAnalysis, ZigzagEvent, ZigzagFrame } from '../types/zigzag'

export const grades: Grade[] = ['year1', 'year2', 'year3', 'year4']
export const gradeLabels = ['一年级', '二年级', '三年级', '四年级']
export const gradeColors = ['#6197BB', '#64AB87', '#D9B363', '#A18BC5']
export const markerColors = ['#a05c38', '#214d3c', '#516e9a']
export const flowColors = { merge: '#a55027', split: '#335f91' }
export type TimeRange = [number, number]
export type GraphNode = { id: string; grade: Grade; componentId: string; barId?: string }
export type WindowGraph = { nodes: GraphNode[]; edges: [string, string][] }
export type MemberSample = BarSample & { barId: string }
export type Flow = { event: ZigzagEvent; from: string; to: string }

export function trafficSeries(analysis: ZigzagAnalysis, rows: Rows['preview'][]) {
  const times = new Map<number, { timeIndex: number; present: number; queue: number; occupied: number; capacity: number }>()
  for (const row of rows) {
    if ((analysis.canteenId && row.canteenId !== analysis.canteenId) ||
      row.timeIndex < analysis.startIndex || row.timeIndex > analysis.endIndex) continue
    const point = times.get(row.timeIndex) ?? { timeIndex: row.timeIndex, present: 0, queue: 0, occupied: 0, capacity: 0 }
    point.present += row.presentCount
    point.queue += row.queueCount
    point.occupied += row.occupiedSeats
    point.capacity += row.seatCapacity
    times.set(row.timeIndex, point)
  }
  return [...times.values()].sort((a, b) => a.timeIndex - b.timeIndex)
}

const clock = new Intl.DateTimeFormat('en-GB', {
  timeZone: 'Asia/Shanghai', hour: '2-digit', minute: '2-digit', second: '2-digit', hourCycle: 'h23',
})

export function campusClock(analysis: Pick<ZigzagAnalysis, 'startTime' | 'sampleIntervalSeconds'>, index: number) {
  return clock.format(Date.parse(analysis.startTime) + index * analysis.sampleIntervalSeconds * 1000)
}

export function indexedSamples(paths: ColoredPath[]) {
  const times = new Map<number, MemberSample[]>()
  for (const path of paths) {
    for (const sample of path.samples) {
      const list = times.get(sample.timeIndex) ?? []
      list.push({ ...sample, barId: path.barId })
      times.set(sample.timeIndex, list)
    }
  }
  for (const list of times.values()) {
    list.sort((a, b) => firstMember(a) < firstMember(b) ? -1 : 1)
  }
  return times
}

const firstMember = (sample: MemberSample) => sample.memberIds.reduce((a, b) => a < b ? a : b)

function components(graph: Map<string, string[]>) {
  const visited = new Set<string>()
  const groups: string[][] = []
  for (const id of [...graph.keys()].sort()) {
    if (visited.has(id)) continue
    const group = [id]
    visited.add(id)
    for (const node of group) {
      for (const neighbor of graph.get(node)!) {
        if (visited.has(neighbor)) continue
        visited.add(neighbor)
        group.push(neighbor)
      }
    }
    groups.push(group)
  }
  return groups
}

export function indexNetwork(
  analysis: Pick<ZigzagAnalysis, 'canteenId' | 'grades' | 'startIndex' | 'endIndex' | 'nodeMode'>,
  students: Rows['students'][], contacts: Rows['contacts'][],
  spatial: Rows['spatialFrames'][],
) {
  const studentGrades = new Map(students.map(({ id, grade }) => [id, grade]))
  const eligible = (id: string) => {
    const grade = studentGrades.get(id)
    if (!grade) throw new Error('网络包含未登记的学生 ID')
    return !analysis.grades.length || analysis.grades.includes(grade)
  }
  const edgeTimes = new Map<number, [string, string][]>()
  const nodeTimes = new Map<number, string[]>()
  const inScope = (row: { canteenId: string; timeIndex: number }) =>
    (!analysis.canteenId || row.canteenId === analysis.canteenId) &&
    row.timeIndex >= analysis.startIndex && row.timeIndex <= analysis.endIndex
  for (const row of contacts) {
    if (!inScope(row) || !eligible(row.sourceId) || !eligible(row.targetId)) continue
    const pair: [string, string] = row.sourceId < row.targetId
      ? [row.sourceId, row.targetId] : [row.targetId, row.sourceId]
    const list = edgeTimes.get(row.timeIndex) ?? []
    list.push(pair)
    edgeTimes.set(row.timeIndex, list)
  }
  if (analysis.nodeMode === 'presence') {
    for (const row of spatial) {
      if (!inScope(row)) continue
      const list = nodeTimes.get(row.timeIndex) ?? []
      for (const [id] of row.nodes) if (eligible(id)) list.push(id)
      nodeTimes.set(row.timeIndex, list)
    }
  }
  return (frame: ZigzagFrame, membership?: MemberSample[]): WindowGraph => {
    const adjacency = new Map<string, string[]>()
    const edgeMap = new Map<string, [string, string]>()
    for (let index = frame.windowStartIndex; index <= frame.windowEndIndex; index++) {
      for (const id of nodeTimes.get(index) ?? []) if (!adjacency.has(id)) adjacency.set(id, [])
      for (const edge of edgeTimes.get(index) ?? []) {
        const [a, b] = edge
        const key = `${a}:${b}`
        if (edgeMap.has(key)) continue
        edgeMap.set(key, edge)
        if (!adjacency.has(a)) adjacency.set(a, [])
        if (!adjacency.has(b)) adjacency.set(b, [])
        adjacency.get(a)!.push(b)
        adjacency.get(b)!.push(a)
      }
    }
    const groups = components(adjacency)
    if (adjacency.size !== frame.nodeCount || edgeMap.size !== frame.edgeCount || groups.length !== frame.componentCount) {
      throw new Error('重建网络与发布的快照统计不一致')
    }
    if (membership && membership.length !== groups.length) throw new Error('已验证条带与重建分量数量不一致')
    const layer = 2 * (frame.timeIndex - analysis.startIndex)
    const nodes = groups.flatMap((group, ordinal) => {
      const sample = membership?.[ordinal]
      if (sample) {
        const expected = new Set(sample.memberIds)
        const counts = grades.map(grade => group.filter(id => studentGrades.get(id) === grade).length)
        if (group.length !== expected.size || group.length !== sample.size || group.some(id => !expected.has(id)) ||
          counts.some((count, index) => count !== sample.gradeCounts[index])) {
          throw new Error('已验证条带与重建分量成员不一致')
        }
      }
      return group.map(id => ({ id, grade: studentGrades.get(id)!, componentId: `c-${layer}-${ordinal}`, barId: sample?.barId }))
    })
    return { nodes, edges: [...edgeMap.values()] }
  }
}

// The odd layer is the union of adjacent windows. Rebuild its component ordering
// from the published partition memberships, then project each event onto real bars.
export function eventFlows(events: ZigzagEvent[], samples: Map<number, MemberSample[]>) {
  const links: Flow[] = []
  for (const event of events) {
    const left = samples.get(event.leftIndex) ?? []
    const right = samples.get(event.rightIndex) ?? []
    const owner = new Map<string, number>()
    const graph = new Map<string, string[]>()
    const key = (i: number) => String(i).padStart(10, '0')
    for (const [i, sample] of [...left, ...right].entries()) {
      const adjacent: string[] = []
      graph.set(key(i), adjacent)
      for (const id of sample.memberIds) {
        const other = owner.get(id)
        if (other === undefined) owner.set(id, i)
        else if (!adjacent.includes(key(other))) {
          adjacent.push(key(other))
          graph.get(key(other))!.push(key(i))
        }
      }
    }
    const ordinal = (id: string) => Number(id.split('-')[2])
    const merge = event.kind === 'merge'
    const union = components(graph)[ordinal((merge ? event.toComponentIds : event.fromComponentIds)[0])] ?? []
    const from = merge ? event.fromComponentIds.map(ordinal) : union.map(Number).filter(i => i < left.length)
    const to = merge ? union.map(Number).filter(i => i >= left.length).map(i => i - left.length) : event.toComponentIds.map(ordinal)
    for (const a of from) {
      for (const b of to) {
        if (left[a] && right[b] && left[a].barId !== right[b].barId) {
          links.push({ event, from: left[a].barId, to: right[b].barId })
        }
      }
    }
  }
  return links
}

export function packPaths(paths: ColoredPath[], start: number, end: number, centered: boolean) {
  const bars = paths.filter(path => path.samples.length).map(path => ({
    ...path,
    left: start + path.birthStep / 2,
    right: path.deathStepExclusive === null ? end + 0.5 : start + path.deathStepExclusive / 2,
    size: Math.max(...path.samples.map(sample => sample.size)),
    bottom: 0,
  }))
  bars.sort((a, b) => (b.right - b.left) - (a.right - a.left) || a.left - b.left || b.size - a.size)
  const placed: typeof bars = []
  const gap = 1.35
  const heightDuring = (bar: typeof bars[number], left: number, right: number) => {
    if (centered) return bar.size
    const first = bar.samples[0].timeIndex
    const from = Math.max(0, Math.min(bar.samples.length - 1, Math.floor(left) - first))
    const to = Math.min(bar.samples.length, Math.ceil(right) - first + 1)
    return Math.max(bar.samples[from].size, ...bar.samples.slice(from, to).map(sample => sample.size))
  }
  for (const bar of bars) {
    const occupied = placed.filter(other => other.left < bar.right && bar.left < other.right).map(other => {
      const left = Math.max(other.left, bar.left)
      const right = Math.min(other.right, bar.right)
      return { low: other.bottom - heightDuring(bar, left, right) - gap,
        high: other.bottom + heightDuring(other, left, right) + gap }
    }).sort((a, b) => a.low - b.low)
    for (const { low, high } of occupied) {
      if (bar.bottom <= low) break
      bar.bottom = Math.max(bar.bottom, high)
    }
    placed.push(bar)
  }
  return {
    extent: Math.max(1, ...bars.map(bar => bar.bottom + bar.size)),
    bars: bars.map(bar => ({
      ...bar,
      points: bar.samples.map(sample => ({
        ...sample,
        bottom: bar.bottom + (centered ? (bar.size - sample.size) / 2 : 0),
      })),
    })),
  }
}

export function fitRange(range: TimeRange, full: TimeRange): TimeRange {
  const length = Math.min(range[1] - range[0], full[1] - full[0])
  const left = Math.max(full[0], Math.min(range[0], full[1] - length))
  return [left, left + length]
}
