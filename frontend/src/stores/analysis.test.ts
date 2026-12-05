import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, expect, it } from 'vitest'
import { useAnalysisStore } from './analysis'

beforeEach(() => setActivePinia(createPinia()))

it('keeps highlights separate from the algorithm filter', () => {
  const store = useAnalysisStore()
  store.setCanteen('fixture-canteen')
  store.setFilter({ floorId: 'fixture-floor', periodId: 'lunch', grades: ['year1', 'year1'] })
  store.setHighlight('fixture-node', 'fixture-component')
  expect(store.grades).toEqual(['year1'])
  expect(store.highlightedComponentId).toBe('fixture-component')
  store.setFilter({ floorId: 'fixture-floor', periodId: 'lunch', grades: ['year2'] })
  expect(store.highlightedComponentId).toBeNull()
  expect(store.highlightedNodeId).toBeNull()
})

it('clears selections on a dataset version change and retains display mode', () => {
  const store = useAnalysisStore()
  store.setDataset({ id: 'fixture-minimal', version: '1.0.0' })
  store.setObservation(0, 60)
  store.setComparison(120, 180)
  store.setMode('technical')
  store.setDataset({ id: 'fixture-minimal', version: '1.0.0' })
  expect(store.timeIndex).toBe(0)
  store.setDataset({ id: 'fixture-minimal', version: '1.0.1' })
  expect(store.timeIndex).toBeNull()
  expect(store.leftDurationSeconds).toBeNull()
  expect(store.mode).toBe('technical')
})
