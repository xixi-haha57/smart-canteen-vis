import { afterEach, describe, expect, it, vi } from 'vitest'
import fixture from '../../../tests/data/fixtures/minimal/manifest.json'
import contacts from '../../../tests/data/fixtures/minimal/contacts.json'
import { dataUrl, loadManifest, loadTable } from './data'

afterEach(() => vi.unstubAllGlobals())

function serve(...responses: Response[]) {
  const fetchMock = vi.fn()
  for (const response of responses) fetchMock.mockResolvedValueOnce(response)
  vi.stubGlobal('fetch', fetchMock)
  return fetchMock
}

describe('dataset service', () => {
  it('resolves published data under a repository base', () => {
    expect(dataUrl('manifest.json', '/smart-canteen-vis/')).toBe('/smart-canteen-vis/data/manifest.json')
  })

  it('loads the fixture and handles a declared empty table', async () => {
    const fetchMock = serve(Response.json(fixture), Response.json(contacts))
    const manifest = await loadManifest('fixture')
    expect(manifest).toMatchObject({ status: 'ready', data: { source: 'fixture' } })
    if (manifest.status !== 'ready') throw Error('Missing fixture')
    await expect(loadTable(manifest.data, 'contacts')).resolves.toEqual({ status: 'empty', reason: 'no-rows' })
    await expect(loadTable(manifest.data, 'queues')).resolves.toEqual({ status: 'empty', reason: 'missing' })
    expect(fetchMock).toHaveBeenCalledTimes(2)
  })

  it('treats a missing published manifest as empty', async () => {
    serve(new Response(null, { status: 404 }))
    await expect(loadManifest()).resolves.toEqual({ status: 'empty', reason: 'missing' })
  })

  it('handles an HTML development fallback', async () => {
    serve(new Response('<html></html>', { headers: { 'Content-Type': 'text/html' } }))
    await expect(loadManifest()).resolves.toEqual({ status: 'empty', reason: 'missing' })
  })

  it('reports HTTP, network and schema errors', async () => {
    const fetchMock = serve(new Response(null, { status: 503 }), Response.json({ bad: true }))
    fetchMock.mockRejectedValueOnce(new Error('offline'))
    await expect(loadManifest()).resolves.toMatchObject({ status: 'error', message: 'HTTP 503' })
    await expect(loadManifest()).resolves.toMatchObject({ status: 'error', message: expect.stringContaining('格式') })
    await expect(loadManifest()).resolves.toMatchObject({ status: 'error', message: 'offline' })
  })

  it('rejects fixtures on the published endpoint', async () => {
    serve(Response.json(fixture))
    await expect(loadManifest()).resolves.toMatchObject({ status: 'error' })
  })

  it.each([
    ['reversed', { endTime: '2026-01-01T10:59:00+08:00' }],
    ['invalid calendar date', { startTime: '2026-02-30T11:00:00+08:00' }],
    ['invalid time zone', { timeZone: 'UTC' }],
    ['invalid offset', { startTime: '2026-01-01T11:00:00Z' }],
    ['zero interval', { sampleIntervalSeconds: 0 }],
    ['negative interval', { sampleIntervalSeconds: -60 }],
    ['unaligned range', { endTime: '2026-01-01T11:01:01+08:00' }],
    ['sub-millisecond misalignment', { endTime: '2026-01-01T11:01:00.000001+08:00' }],
    ['out-of-range period', { periods: [{ id: 'lunch', label: 'Lunch', startIndex: 0, endIndex: 2 }] }],
    ['reversed period', { periods: [{ id: 'lunch', label: 'Lunch', startIndex: 1, endIndex: 0 }] }],
    ['duplicate period ID', { periods: [
      { id: 'lunch', label: 'Lunch', startIndex: 0, endIndex: 0 },
      { id: 'lunch', label: 'Lunch', startIndex: 1, endIndex: 1 },
    ] }],
  ])('rejects HTTP 200 manifests with %s', async (_, overrides) => {
    serve(Response.json({ ...fixture, source: 'synthetic', generationStatus: 'generated', ...overrides }))
    await expect(loadManifest()).resolves.toMatchObject({ status: 'error' })
  })

  it('accepts the new optional event table and rejects a different schema in a published table', async () => {
    const fetchMock = serve(
      Response.json({ ...fixture, schemaVersion: '1.1.0', source: 'synthetic', generationStatus: 'generated',
        seed: 42, availableTables: ['diningEvents', 'contacts'] }),
      Response.json({ schemaVersion: '1.1.0', datasetId: fixture.datasetId, datasetVersion: fixture.datasetVersion,
        kind: 'diningEvents', origin: 'observations', rows: [] }),
      Response.json(contacts),
    )
    const manifest = await loadManifest()
    if (manifest.status !== 'ready') throw Error('Missing 1.1 manifest')
    await expect(loadTable(manifest.data, 'diningEvents')).resolves.toEqual({ status: 'empty', reason: 'no-rows' })
    await expect(loadTable(manifest.data, 'contacts')).resolves.toMatchObject({ status: 'error', message: expect.stringContaining('版本') })
    expect(fetchMock.mock.calls[1][0]).toBe(dataUrl('fixture-minimal/1.0.0/diningEvents.json'))
  })

  it('rejects duplicate keys even when a key is escaped', async () => {
    const body = JSON.stringify({ ...fixture, source: 'synthetic', generationStatus: 'generated' })
      .replace('"seed":null', '"seed":42,"\\u0073eed":null')
    serve(new Response(body))
    await expect(loadManifest()).resolves.toEqual({ status: 'error', message: 'JSON 对象包含重复字段' })
  })

  it('rejects a missing declared table and a version mismatch', async () => {
    const fetchMock = serve(Response.json({ ...fixture, source: 'synthetic', generationStatus: 'generated' }),
      new Response(null, { status: 404 }), Response.json({ ...contacts, datasetVersion: '2.0.0' }))
    const manifest = await loadManifest()
    if (manifest.status !== 'ready') throw Error('Missing manifest')
    await expect(loadTable(manifest.data, 'contacts')).resolves.toMatchObject({ status: 'error', message: expect.stringContaining('缺少') })
    await expect(loadTable(manifest.data, 'contacts')).resolves.toMatchObject({ status: 'error', message: expect.stringContaining('版本') })
    expect(fetchMock.mock.calls[1][0]).toBe(dataUrl('fixture-minimal/1.0.0/contacts.json'))
  })
})
