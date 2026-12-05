import { expect, it } from 'vitest'
import fixture from '../../../tests/data/fixtures/minimal/manifest.json'
import type { Manifest } from '../types/data'
import { durationInMinutes, timeAt } from './time'

it('converts sample indexes to instants and seconds to display minutes', () => {
  const manifest = fixture as Manifest
  expect(timeAt(manifest, 1).toISOString()).toBe('2026-01-01T03:01:00.000Z')
  expect(durationInMinutes(manifest.sampleIntervalSeconds)).toBe(1)
  expect(() => timeAt(manifest, 2)).toThrow(RangeError)
})
