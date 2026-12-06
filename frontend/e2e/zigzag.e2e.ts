import { expect, test, type Locator, type Page } from '@playwright/test'
import { readFile } from 'node:fs/promises'
import { resolve } from 'node:path'
import type { Rows } from '../src/types/data'
import type { ZigzagAnalysis, ZigzagBarcodes, ZigzagEvents, ZigzagResolutions, ZigzagSnapshots } from '../src/types/zigzag'

async function json<T>(name: string): Promise<T> {
  return JSON.parse(await readFile(resolve('public/data', name), 'utf8'))
}

async function released() {
  const { analyses } = await json<{ analyses: ZigzagAnalysis[] }>('zigzag/index.json')
  const analysis = analyses.find(a => a.datasetId === 'class_release' && a.canteenId === 'sim-c1' && a.nodeMode === 'paper')!
  const path = `zigzag/${analysis.analysisId}/${analysis.resultVersion}`
  const source = `${analysis.datasetId}/${analysis.datasetVersion}`
  const [barcodes, snapshots, scores, events, contacts, traffic] = await Promise.all([
    json<ZigzagBarcodes>(`${path}/barcodes.json`), json<ZigzagSnapshots>(`${path}/snapshots.json`),
    json<ZigzagResolutions>(`${path}/resolutions.json`), json<ZigzagEvents>(`${path}/events.json`),
    json<{ rows: Rows['contacts'][] }>(`${source}/contacts.json`), json<{ rows: Rows['preview'][] }>(`${source}/preview.json`),
  ])
  const peak = traffic.rows.filter(row => row.canteenId === analysis.canteenId).reduce((a, b) => a.presentCount >= b.presentCount ? a : b)
  return { analysis, barcodes, snapshots, scores, events, contacts: contacts.rows, peak }
}

function screenshot(target: Locator, file: string) {
  if (!process.env.CANTEEN_STAGE04_SCREENSHOTS) return Promise.resolve()
  return target.screenshot({ path: resolve('../screenshots/stage04', file), animations: 'disabled' })
}

async function chooseBand(page: Page, canvas: Locator, time: number, bar: string) {
  await canvas.scrollIntoViewIfNeeded()
  const point = await canvas.evaluate(async (element, { time, bar }) => {
    const box = element.getBoundingClientRect()
    const [left, right] = element.getAttribute('data-range')!.split(',').map(Number)
    const x = box.left + 22 + (box.width - 44) * (time - left) / (right - left)
    for (let offset = 42; offset < box.height - 43; offset += 1) {
      const y = box.top + offset
      element.dispatchEvent(new PointerEvent('pointermove', { clientX: x, clientY: y, bubbles: true }))
      await Promise.resolve()
      if (element.parentElement!.querySelector('output')?.textContent?.includes(bar)) return { x, y }
    }
    return null
  }, { time, bar })
  expect(point).not.toBeNull()
  await page.mouse.click(point!.x, point!.y)
}

async function auditNetwork(graph: Locator, data: Awaited<ReturnType<typeof released>>, r: number, time: number) {
  const frame = data.snapshots.scales.find(s => s.steps === r)!.frames.find(f => f.timeIndex === time)!
  await expect(graph).toHaveAttribute('data-nodes', String(frame.nodeCount))
  await expect(graph).toHaveAttribute('data-edges', String(frame.edgeCount))
  const sourceEdges = new Set(data.contacts.filter(e => e.canteenId === data.analysis.canteenId &&
    e.timeIndex >= frame.windowStartIndex && e.timeIndex <= frame.windowEndIndex)
    .map(e => [e.sourceId, e.targetId].sort().join(':')))
  const drawn = (await graph.getAttribute('data-edge-ids'))!.split(' ').filter(Boolean)
  expect(new Set(drawn)).toEqual(sourceEdges)
  expect(await graph.locator('g > path').evaluateAll(paths => paths
    .reduce((sum, path) => sum + (path.getAttribute('d')?.match(/M/g)?.length ?? 0), 0))).toBe(sourceEdges.size)
  return frame
}

test('links three real networks to the barcode, filters by grade and component, and displays true flows', async ({ page }, info) => {
  test.setTimeout(80_000)
  if (info.project.name === 'desktop') await page.setViewportSize({ width: 1680, height: 1170 })
  const data = await released()
  const errors: string[] = []
  page.on('pageerror', e => errors.push(e.message))
  page.on('console', m => { if (m.type() === 'error') errors.push(m.text()) })
  await page.goto('#/analysis')
  const workbench = page.getByRole('region', { name: '人群演化工作台' })
  const time = workbench.getByRole('slider', { name: '观察时刻' })
  const markers = workbench.getByRole('button', { name: /拖动时间标记/ })
  const graphs = workbench.getByTestId('contact-network')
  const canvas = workbench.getByRole('img', { name: '彩色条形码' })
  await expect(graphs).toHaveCount(3)
  await expect(time).toHaveValue(String(data.peak.timeIndex))
  await expect(page.getByTestId('linked-present')).toContainText(String(data.peak.presentCount))
  const defaultR = data.scores.recommendations.find(p => data.barcodes.colored.some(s =>
    s.steps === p.rightSteps && s.status === 'verified'))!.rightSteps
  await expect(workbench.getByLabel('时间分辨率')).toHaveValue(String(defaultR))
  await auditNetwork(graphs.nth(1), data, defaultR, data.peak.timeIndex)
  if (info.project.name === 'desktop') {
    await screenshot(page.locator('body'), '01-evolution.png')
    await screenshot(workbench, '02-barcode-three-networks.png')
    await screenshot(page.locator('main'), '07-student-mode.png')
  } else {
    await screenshot(page.locator('main'), '10-mobile.png')
  }
  await workbench.getByRole('button', { name: '一年级' }).click()
  const highlighted = graphs.nth(1).locator('circle[data-selected="true"]')
  expect(await highlighted.count()).toBeGreaterThan(0)
  expect(await highlighted.evaluateAll(nodes => nodes.every(node => node.getAttribute('data-grade') === 'year1'))).toBe(true)
  await expect(graphs.nth(1).locator('circle[data-grade="year1"][data-selected="false"]')).toHaveCount(0)
  if (info.project.name === 'desktop') await screenshot(workbench, '03-grade-highlight.png')

  await workbench.getByLabel('选择方式').selectOption('component')
  await workbench.getByLabel('时间分辨率').selectOption('32')
  await time.fill('275')
  const sample = data.barcodes.colored.find(s => s.steps === 32)!.paths.find(p => p.barId === 'b-32-55')!
    .samples.find(p => p.timeIndex === 275)!
  await chooseBand(page, canvas, 275, 'b-32-55')
  await expect(workbench.getByTestId('selection')).toContainText('b-32-55')
  const actualIds = await highlighted.evaluateAll(nodes => nodes.map(n => n.getAttribute('data-node')).sort())
  expect(actualIds).toEqual([...sample.memberIds].sort())
  if (info.project.name === 'desktop') await screenshot(workbench, '04-component-highlight.png')
  await workbench.getByRole('button', { name: '清除选择' }).click()
  await graphs.nth(1).getByRole('button', { name: sample.memberIds[0], exact: true }).press('Enter')
  await expect(workbench.getByTestId('selection')).toContainText(sample.memberIds[0])
  await expect(highlighted).toHaveCount(1)
  await expect(highlighted).toHaveAttribute('data-bar', 'b-32-55')
  await workbench.getByRole('button', { name: '选中所在分量' }).click()
  await expect(highlighted).toHaveCount(sample.size)

  await workbench.getByRole('button', { name: '清除选择' }).click()
  await workbench.getByRole('checkbox', { name: '合并与分裂流向' }).check()
  const events = data.events.scales.find(s => s.steps === 32)!.events
  expect(new Set(events.map(e => e.kind))).toEqual(new Set(['merge', 'split']))
  await expect(workbench.getByRole('button', { name: /合并 \d/ })).toBeVisible()
  await expect(workbench.getByRole('button', { name: /分裂 \d/ })).toBeVisible()
  expect(Number(await canvas.getAttribute('data-flow-count'))).toBeGreaterThan(0)
  if (info.project.name === 'desktop') await screenshot(workbench, '05-merge-and-split.png')

  await workbench.getByRole('button', { name: '恢复视图' }).click()
  const marker0 = markers.nth(0)
  const markerBefore = await marker0.getAttribute('data-index')
  const marker1Before = await markers.nth(1).getAttribute('data-index')
  if (info.project.name === 'desktop') {
    await marker0.scrollIntoViewIfNeeded()
    const box = (await marker0.boundingBox())!
    await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2)
    await page.mouse.down()
    await page.mouse.move(box.x + box.width / 2 - 44, box.y + box.height / 2, { steps: 5 })
    await page.mouse.up()
  } else {
    await marker0.press('ArrowLeft')
  }
  await expect(marker0).not.toHaveAttribute('data-index', markerBefore!)
  await expect(markers.nth(1)).toHaveAttribute('data-index', marker1Before!)
  const next = Number(await marker0.getAttribute('data-index'))
  await auditNetwork(graphs.nth(0), data, 32, next)

  await workbench.getByLabel('倍速').selectOption('4')
  await workbench.getByRole('button', { name: '播放', exact: true }).click()
  await expect(marker0).not.toHaveAttribute('data-index', String(next))
  await workbench.getByRole('button', { name: '暂停', exact: true }).click()
  const paused = await marker0.getAttribute('data-index')
  await expect.poll(async () => {
    await new Promise(resolve => setTimeout(resolve, 330))
    return marker0.getAttribute('data-index')
  }).toBe(paused)
  await workbench.getByRole('button', { name: '跳转客流峰值' }).click()
  await expect(markers.nth(1)).toHaveAttribute('data-index', String(data.peak.timeIndex))
  if (info.project.name === 'desktop') {
    await canvas.scrollIntoViewIfNeeded()
    const box = (await canvas.boundingBox())!
    await page.mouse.dblclick(box.x + 22 + (box.width - 44) * 180 / 540.5, box.y + 90)
    await expect(markers.nth(0)).toHaveAttribute('data-index', '170')
    await expect(markers.nth(1)).toHaveAttribute('data-index', '180')
    await expect(markers.nth(2)).toHaveAttribute('data-index', '190')
    await workbench.getByRole('button', { name: '跳转客流峰值' }).click()
  }
  const zoomTarget = info.project.name === 'desktop' ? workbench : workbench.getByRole('region', { name: '观察窗口 1' })
  const zoomButton = zoomTarget.getByRole('button', { name: info.project.name === 'desktop' ? '全屏' : '放大网络', exact: true })
  await zoomButton.click()
  await expect.poll(() => zoomTarget.evaluate(el => document.fullscreenElement === el || el.classList.contains('expanded'))).toBe(true)
  await zoomButton.click()
  await expect.poll(() => zoomTarget.evaluate(el => document.fullscreenElement === el || el.classList.contains('expanded'))).toBe(false)

  await workbench.getByRole('button', { name: '专业模式' }).click()
  await expect(time).toHaveValue(String(data.peak.timeIndex))
  await expect(page.getByRole('heading', { name: '时间分辨率推荐曲线' })).toBeVisible()
  await expect(workbench.getByText('r=32', { exact: true })).toBeVisible()
  if (info.project.name === 'desktop') await screenshot(page.locator('main'), '08-professional-mode.png')
  await workbench.getByLabel('时间分辨率').selectOption('14')
  await expect(workbench.getByRole('img', { name: '数学条形码' })).toBeVisible()
  await expect(workbench.getByText(/条带成员尚未验证/)).toBeVisible()
  await auditNetwork(graphs.nth(1), data, 14, data.peak.timeIndex)
  await workbench.getByLabel('时间分辨率').selectOption('10')
  await expect(canvas).toBeVisible()
  await auditNetwork(graphs.nth(1), data, 10, data.peak.timeIndex)
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(page.viewportSize()!.width)
  expect(errors).toEqual([])
})

test('compares two real windows at one time, synchronizes zoom and links selected members', async ({ page }, info) => {
  test.setTimeout(55_000)
  if (info.project.name === 'desktop') await page.setViewportSize({ width: 1680, height: 1200 })
  const data = await released()
  await page.goto('#/analysis/comparison')
  const workbench = page.getByRole('region', { name: '多尺度工作台' })
  const time = workbench.getByRole('slider', { name: '共同观察时刻' })
  const left = workbench.getByLabel('左侧分辨率'), right = workbench.getByLabel('右侧分辨率')
  const graphs = workbench.getByTestId('contact-network')
  const barcodes = workbench.getByRole('img', { name: '彩色条形码' })
  await expect(left).toHaveValue('10')
  await expect(right).toHaveValue('32')
  await expect(time).toHaveValue(String(data.peak.timeIndex))
  await left.selectOption('32')
  await right.selectOption('36')
  await time.fill('275')
  for (const [i, r] of [32, 36].entries()) {
    const stats = await auditNetwork(graphs.nth(i), data, r, 275)
    await expect(workbench.getByTestId('network-stats').nth(i)).toContainText(`${stats.componentCount} 连通分量`)
    await expect(barcodes.nth(i).locator('..').getByRole('button', { name: /拖动时间标记/ })).toHaveAttribute('data-index', '275')
  }
  if (info.project.name === 'desktop') await screenshot(workbench, '06-dual-scale.png')
  const band = data.barcodes.colored.find(s => s.steps === 32)!.paths.find(p => p.barId === 'b-32-55')!
  const sample = band.samples.find(s => s.timeIndex === 275)!
  await chooseBand(page, barcodes.nth(0), 275, band.barId)
  await expect(graphs.nth(0)).toHaveAttribute('data-highlighted', String(sample.size))
  expect(await graphs.nth(0).locator('circle[data-selected="true"]').evaluateAll(nodes =>
    nodes.map(n => n.getAttribute('data-node')).sort())).toEqual([...sample.memberIds].sort())
  if (info.project.name === 'desktop') {
    await screenshot(workbench, '11-band-to-network.png')
    await barcodes.nth(0).hover()
    await page.mouse.wheel(0, -240)
    await expect(barcodes.nth(0)).not.toHaveAttribute('data-range', '0,540.5')
    await expect(barcodes.nth(1)).toHaveAttribute('data-range', (await barcodes.nth(0).getAttribute('data-range'))!)
    const zoomed = await barcodes.nth(0).getAttribute('data-range')
    const box = (await barcodes.nth(0).boundingBox())!
    await page.mouse.move(box.x + box.width / 2, box.y + 57)
    await page.mouse.down()
    await page.mouse.move(box.x + box.width / 2 - 70, box.y + 57, { steps: 5 })
    await page.mouse.up()
    await expect(barcodes.nth(0)).not.toHaveAttribute('data-range', zoomed!)
    await expect(barcodes.nth(1)).toHaveAttribute('data-range', (await barcodes.nth(0).getAttribute('data-range'))!)
  }
  await workbench.getByRole('button', { name: '交换尺度' }).click()
  await expect(left).toHaveValue('36')
  await expect(right).toHaveValue('32')
  await expect(time).toHaveValue('275')
  await page.getByRole('link', { name: '技术探索' }).click()
  await expect(page.getByRole('heading', { name: '已有数学验证' })).toBeVisible()
  if (info.project.name === 'desktop') await screenshot(page.locator('main'), '09-technology.png')
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(page.viewportSize()!.width)
})
