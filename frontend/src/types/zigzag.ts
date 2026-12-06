export interface ZigzagAnalysis {
  analysisId: string
  resultVersion: string
  datasetId: string
  datasetVersion: string
  algorithmVersion: string
  inputHash: string
  sampleIntervalSeconds: number
  startTime: string
  canteenId: string | null
  grades: string[]
  nodeMode: 'paper' | 'presence'
  startIndex: number
  endIndex: number
  candidates: number[]
  maxRecommendations: number
  snapshotIndices: number[]
}

interface ResultIdentity {
  analysisId: string
  resultVersion: string
}

export interface Score {
  leftSteps: number
  rightSteps: number
  distanceSeconds: number
  shiftSeconds: number
  scoreSeconds: number
}

export interface ZigzagResolutions extends ResultIdentity {
  kind: 'resolutions'
  points: Score[]
  recommendations: (Score & { prominenceSeconds: number })[]
  scales: { steps: number; barCount: number }[]
  observations: { steps: number; barCount: number; membershipStatus: 'verified' | 'unavailable' }[]
}

export interface ZigzagFrame {
  timeIndex: number
  windowStartIndex: number
  windowEndIndex: number
  nodeCount: number
  edgeCount: number
  componentCount: number
}

export interface ZigzagSnapshots extends ResultIdentity {
  kind: 'snapshots'
  scales: {
    steps: number
    frames: ZigzagFrame[]
    details: { timeIndex: number; windowStartIndex: number; windowEndIndex: number
      nodes: { id: string; grade: string; componentId: string; barId: string | null }[]
      edges: [string, string][] }[]
  }[]
}
