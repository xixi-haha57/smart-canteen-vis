import { expect, test } from 'vitest'
import type { ColoredPath, ZigzagEvent } from '../types/zigzag'
import { eventFlows, indexedSamples, indexNetwork, packPaths } from './zigzagWorkbench'

const path = (barId: string, birthStep: number, deathStepExclusive: number | null,
  samples: [number, ...string[]][]): ColoredPath => ({
  barId, birthStep, deathStepExclusive, samples: samples.map(([timeIndex, ...memberIds]) => ({
    timeIndex, memberIds, size: memberIds.length, gradeCounts: [memberIds.length, 0, 0, 0],
  })),
})

test('projects a split and a merge through their published union component', () => {
  const paths = [path('first', 0, null, [[0, 'a', 'b'], [1, 'a'], [2, 'a', 'b']]), path('branch', 2, 3, [[1, 'b']])]
  const split: ZigzagEvent = { step: 2, leftIndex: 0, rightIndex: 1, kind: 'split',
    fromComponentIds: ['c-1-0'], toComponentIds: ['c-2-0', 'c-2-1'] }
  const merge: ZigzagEvent = { step: 3, leftIndex: 1, rightIndex: 2, kind: 'merge',
    fromComponentIds: ['c-2-0', 'c-2-1'], toComponentIds: ['c-3-0'] }
  expect(eventFlows([split, merge], indexedSamples(paths))).toEqual([
    { event: split, from: 'first', to: 'branch' }, { event: merge, from: 'branch', to: 'first' },
  ])
})

test('keeps interval boundaries and fits short bars beside the local width of a long bar', () => {
  const paths = [path('long', 0, null, [[0, 'a', 'b', 'c', 'd'], [1, 'a'], [2, 'a']]),
    path('short', 4, null, [[2, 'b']])]
  const { bars } = packPaths(paths, 0, 2, false)
  expect(bars[0].points.map(point => point.bottom)).toEqual([0, 0, 0])
  expect(bars[1]).toMatchObject({ left: 2, right: 2.5, bottom: 2.35 })
})

test('deduplicates contacts within a closed window, retains isolated nodes and verifies plotted membership', () => {
  const scope = { canteenId: 'c', grades: [], startIndex: 0, endIndex: 2, nodeMode: 'presence' as const }
  const build = indexNetwork(scope, ['a', 'b', 'z'].map(id => ({ id, grade: 'year1' })), [
    { canteenId: 'c', floorId: 'f', timeIndex: 0, sourceId: 'a', targetId: 'b' },
    { canteenId: 'c', floorId: 'f', timeIndex: 1, sourceId: 'b', targetId: 'a' },
    { canteenId: 'other', floorId: 'f', timeIndex: 1, sourceId: 'a', targetId: 'z' },
  ], [{ canteenId: 'c', floorId: 'f', timeIndex: 1, nodes: [['z', 0, 0, 'present']] }])
  const samples = indexedSamples([path('pair', 0, null, [[1, 'b', 'a']]), path('isolated', 0, null, [[1, 'z']])]).get(1)!
  const frame = { timeIndex: 1, windowStartIndex: 0, windowEndIndex: 2, nodeCount: 3, edgeCount: 1, componentCount: 2 }
  expect(build(frame, samples)).toEqual({
    edges: [['a', 'b']], nodes: [
      { id: 'a', grade: 'year1', componentId: 'c-2-0', barId: 'pair' },
      { id: 'b', grade: 'year1', componentId: 'c-2-0', barId: 'pair' },
      { id: 'z', grade: 'year1', componentId: 'c-2-1', barId: 'isolated' },
    ],
  })
  expect(() => build(frame, [{ ...samples[0], memberIds: ['a', 'z'] }, samples[1]])).toThrow('成员不一致')
})
