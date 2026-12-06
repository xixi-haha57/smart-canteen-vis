export type Grade = 'year1' | 'year2' | 'year3' | 'year4'
export type DataSource = 'synthetic' | 'survey-informed-synthetic' | 'anonymous-statistics' | 'fixture'
export type Alignment = 'centered' | 'trailing'

interface Identity {
  schemaVersion: '1.0.0' | '1.1.0' | '1.2.0'
  datasetId: string
  datasetVersion: string
}

export interface Period {
  id: string
  label: string
  startIndex: number
  endIndex: number
}

export interface Manifest extends Identity {
  source: DataSource
  label: string
  seed: number | null
  timeZone: 'Asia/Shanghai'
  sampleIntervalSeconds: number
  startTime: string
  endTime: string
  generationStatus: 'fixture' | 'generated' | 'validated'
  periods: Period[]
  availableTables: TableName[]
  simulation?: {
    configVersion: string; generatorVersion: string; studentCount: number; configHash: string
    parameters: Record<string, unknown>; algorithmStatus: 'pending'; recommendationStatus: 'pending'
  }
}

export interface ScenarioRelease { datasetId: string; datasetVersion: string; label: string }
export interface ScenarioCatalog { scenarios: ScenarioRelease[] }

export interface Scope {
  canteenId: string | null
  floorId: string | null
  periodId: string | null
  grades: Grade[]
  startIndex: number
  endIndex: number
}

interface WindowProvenance {
  scope: Scope
  window: { durationSeconds: number; alignment: Alignment }
  algorithmVersion: string
}

interface Edge { sourceId: string; targetId: string }
interface FloorSample { canteenId: string; floorId: string; timeIndex: number }
interface Space { id: string; label: string; capacity: number }
interface Floor extends Space {
  areas: Space[]
  windows: { id: string; label: string; serviceCapacityPerMinute: number }[]
}

export type DiningState = 'present' | 'window-selected' | 'queuing' | 'serving' | 'searching' | 'dining' | 'finished'
export type DiningEvent = 'initial' | 'enter' | 'choose-window' | 'start-queue' | 'start-service'
  | 'seek-seat' | 'start-dining' | 'end-dining' | 'move-floor' | 'exit' | 'cancel-queue'

type Point = [number, number]
type Bounds = [number, number, number, number]
export type SpatialState = DiningState | 'waiting-seat'

export interface Rows {
  canteens: Space & { floors: Floor[] }
  students: {
    id: string; grade: Grade; canteenId?: string; arrivalSecond?: number; windowPreference?: string
    areaPreference?: string; diningSeconds?: number; walkingMetresPerSecond?: number
    staggerSeconds?: number; finalStatus?: 'departed' | 'unfinished' | 'not-arrived'
  }
  contacts: FloorSample & Edge
  occupancy: FloorSample & {
    areaId: string; presentCount: number; diningCount: number; occupiedSeats: number
    seatOccupancyRate?: number | null
  }
  queues: FloorSample & {
    windowId: string; queueCount: number; serviceCapacityPerMinute: number; estimatedWaitSeconds: number | null
    open?: boolean; servingCount?: number; serviceCompleted?: number; waitSamples?: number; actualWaitTotalSeconds?: number
  }
  traffic: Omit<FloorSample, 'floorId'> & { floorId: string | null; entries: number; exits: number; presentCount: number }
  diningEvents: FloorSample & {
    studentId: string; order: number; event: DiningEvent
    windowId: string | null; areaId: string | null; initialState: DiningState | null
    atSecond?: number; seatId?: string | null
  }
  layouts: Omit<FloorSample, 'timeIndex'> & {
    bounds: Bounds; entrance: Point; exit: Point; mainAisle: Bounds
    windows: { id: string; type: string; position: Point; queueEntry: Point; queuePoints: Point[]
      serviceSeconds: Point; popularity: number }[]
    areas: { id: string; bounds: Bounds; tables: { id: string; bounds: Bounds
      seats: { id: string; position: Point; access: Point }[] }[] }[]
  }
  spatialFrames: FloorSample & { nodes: [studentId: string, x: number, y: number, state: SpatialState][] }
  preview: FloorSample & {
    entries: number; exits: number; presentCount: number; cumulativeEntries: number; cumulativeExits: number
    grades: [number, number, number, number]; queueCount: number; diningCount: number
    seatCapacity: number; occupiedSeats: number; contactNodes: number; contactEdges: number
  }
  resolutions: {
    scope: Scope
    algorithmVersion: string
    alignment: Alignment
    candidates: {
      durationSeconds: number; bottleneckDistance: number | null; normalizedScore: number | null
    }[]
    recommendedDurationSeconds: number | null
  }
  barcodes: WindowProvenance & {
    intervalId: string
    birthStep: number
    deathStepExclusive: number | null
    samples: { timeIndex: number; components: { componentId: string; memberIds: string[] }[] }[]
    events: { timeIndex: number; kind: 'merge' | 'split'; fromComponentIds: string[]; toComponentIds: string[] }[]
  }
  snapshots: WindowProvenance & {
    timeIndex: number; nodes: string[]; edges: Edge[]; windowContactNodeCount: number
  }
  recommendations: {
    canteenId: string
    periodId: string | null
    generatedAt: string
    targetStartTime: string
    targetEndTime: string
    methodVersion: string
    basis: { table: 'traffic' | 'occupancy' | 'queues'; timeIndex: number; floorId: string }[]
    message: string
  }
}

export type TableName = keyof Rows
export type DataTable<K extends TableName> = Identity & {
  kind: K
  origin: K extends 'resolutions' | 'barcodes' | 'snapshots' | 'recommendations' ? 'computed' : 'observations'
  rows: Rows[K][]
}
