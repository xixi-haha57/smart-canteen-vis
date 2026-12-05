import type { Manifest } from '../types/data'

const campusOffset = new Intl.DateTimeFormat('en', { timeZone: 'Asia/Shanghai', timeZoneName: 'longOffset' })

function campusMicros(timestamp: string): bigint {
  const match = /^(\d{4}-\d{2}-\d{2})T(\d{2}:\d{2}:\d{2})(?:\.(\d+))?\+08:00$/i.exec(timestamp)
  if (!match || match[1].startsWith('0000-')) throw new RangeError('校园时间戳无效')
  const [, date, clock, fraction = ''] = match
  const localSeconds = `${date}T${clock}`
  const localMs = Date.parse(`${localSeconds}Z`)
  if (!Number.isFinite(localMs) || new Date(localMs).toISOString().slice(0, 19) !== localSeconds) {
    throw new RangeError('校园时间戳无效')
  }
  const utcMs = localMs - 8 * 60 * 60 * 1000
  if (!campusOffset.formatToParts(utcMs).some(part => part.type === 'timeZoneName' && part.value === 'GMT+08:00')) {
    throw new RangeError('时间偏移与校园时区不一致')
  }
  return BigInt(utcMs) * 1000n + BigInt(fraction.slice(0, 6).padEnd(6, '0'))
}

function samplingGrid(manifest: Manifest) {
  if (manifest.timeZone !== 'Asia/Shanghai') throw new RangeError('校园时区无效')
  if (!Number.isSafeInteger(manifest.sampleIntervalSeconds) || manifest.sampleIntervalSeconds <= 0) {
    throw new RangeError('采样间隔必须为正整数秒')
  }
  const start = campusMicros(manifest.startTime)
  const span = campusMicros(manifest.endTime) - start
  const step = BigInt(manifest.sampleIntervalSeconds) * 1_000_000n
  if (span < 0n || span % step !== 0n) throw new RangeError('起止时间与采样边界不一致')
  return { start, step, lastIndex: Number(span / step) }
}

export function validateManifestTime(manifest: Manifest) {
  const { lastIndex } = samplingGrid(manifest)
  const ids = new Set<string>()
  for (const { id, startIndex, endIndex } of manifest.periods) {
    if (ids.has(id)) throw new RangeError('时段 ID 重复')
    if (!Number.isSafeInteger(startIndex) || !Number.isSafeInteger(endIndex) ||
        startIndex < 0 || startIndex > endIndex || endIndex > lastIndex) {
      throw new RangeError('时段索引超出采样范围')
    }
    ids.add(id)
  }
}

export function timeAt(manifest: Manifest, timeIndex: number): Date {
  const { start, step, lastIndex } = samplingGrid(manifest)
  if (!Number.isSafeInteger(timeIndex) || timeIndex < 0 || timeIndex > lastIndex) {
    throw new RangeError('采样索引超出数据集范围')
  }
  const micros = start + BigInt(timeIndex) * step
  const millis = micros / 1000n - (micros % 1000n < 0n ? 1n : 0n)
  return new Date(Number(millis))
}

export function durationInMinutes(seconds: number): number {
  return seconds / 60
}
