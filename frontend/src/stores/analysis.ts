import { defineStore } from 'pinia'
import type { Grade } from '../types/data'

export const useAnalysisStore = defineStore('analysis', {
  state: () => ({
    dataset: null as { id: string; version: string } | null,
    canteenId: null as string | null,
    floorId: null as string | null,
    periodId: null as string | null,
    grades: [] as Grade[],
    timeIndex: null as number | null,
    durationSeconds: null as number | null,
    highlightedNodeId: null as string | null,
    highlightedComponentId: null as string | null,
    leftDurationSeconds: null as number | null,
    rightDurationSeconds: null as number | null,
    mode: 'student' as 'student' | 'technical',
  }),
  actions: {
    setDataset(dataset: { id: string; version: string } | null) {
      if (this.dataset?.id === dataset?.id && this.dataset?.version === dataset?.version) return
      const mode = this.mode
      this.$reset()
      this.$patch({ dataset, mode })
    },
    setCanteen(canteenId: string | null) {
      if (this.canteenId === canteenId) return
      this.$patch({ canteenId, floorId: null, highlightedNodeId: null, highlightedComponentId: null })
    },
    setFilter(filter: { floorId: string | null; periodId: string | null; grades: Grade[] }) {
      this.$patch({
        ...filter,
        grades: [...new Set(filter.grades)],
        highlightedNodeId: null,
        highlightedComponentId: null,
      })
    },
    setHighlight(highlightedNodeId: string | null, highlightedComponentId: string | null) {
      this.$patch({ highlightedNodeId, highlightedComponentId })
    },
    setObservation(timeIndex: number | null, durationSeconds: number | null) {
      if (this.timeIndex === timeIndex && this.durationSeconds === durationSeconds) return
      this.$patch({ timeIndex, durationSeconds, highlightedNodeId: null, highlightedComponentId: null })
    },
    setComparison(leftDurationSeconds: number | null, rightDurationSeconds: number | null) {
      this.$patch({ leftDurationSeconds, rightDurationSeconds })
    },
    setMode(mode: 'student' | 'technical') {
      this.mode = mode
    },
  },
})
