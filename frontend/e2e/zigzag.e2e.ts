import { expect, test } from '@playwright/test'

test('reads published neighborhood scales on both analysis routes', async ({ page }) => {
  const errors: string[] = []
  page.on('pageerror', e => errors.push(e.message))
  const heavy: string[] = []
  page.on('request', r => {
    if (/\/(barcodes|contacts|spatialFrames)\.json$/.test(r.url())) heavy.push(r.url())
  })
  const response = page.waitForResponse(res => res.url().includes('/zigzag/') && res.url().endsWith('/snapshots.json'))
  await page.goto('#/analysis')
  const snapshots = await (await response).json()
  const region = page.getByRole('region', { name: '观察时间范围' })
  await expect(region).toContainText('45 个候选观察跨度')
  await expect(region.getByRole('img')).toBeVisible()
  const span = snapshots.scales.find((row: { steps: number }) => row.steps === 90)
  await region.getByRole('combobox', { name: '观察跨度' }).selectOption('90')
  await region.getByRole('slider', { name: '网络时刻' }).fill('180')
  const frame = span.frames[180]
  await expect(region.getByTestId('zigzag-frame')).toHaveText(
    `节点 ${frame.nodeCount} · 接触边 ${frame.edgeCount} · 分量 ${frame.componentCount}`,
  )
  await expect(region).toContainText('成员归属已校验')
  await expect(page.getByRole('heading', { name: '校园食堂仿真预览' })).toBeVisible()
  await page.getByRole('link', { name: '多尺度探索' }).click()
  await expect(region.getByTestId('zigzag-frame')).toBeVisible()
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(page.viewportSize()!.width)
  expect(heavy).toEqual([])
  expect(errors).toEqual([])
})
