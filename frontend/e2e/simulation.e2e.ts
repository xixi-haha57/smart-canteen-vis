import { expect, test } from '@playwright/test'

test('switches real published scenarios, canteens and time without loading heavy tables', async ({ page }) => {
  const errors: string[] = []
  const heavy: string[] = []
  page.on('pageerror', error => errors.push(error.message))
  page.on('console', message => {
    if (message.type() === 'error') errors.push(message.text())
  })
  page.on('request', request => {
    if (/\/(contacts|spatialFrames|diningEvents)\.json$/.test(request.url())) heavy.push(request.url())
  })
  await page.goto('#/analysis')
  await expect(page.getByText('校园场景仿真数据，非学校实时监测数据。')).toBeVisible()
  const simulation = page.getByRole('region', { name: '校园食堂仿真预览' })
  const scenarios = simulation.getByLabel('仿真场景')
  await expect(scenarios.locator('option')).toHaveCount(4)
  for (const name of ['normal_lunch', 'class_release', 'window_closure', 'staggered_lunch']) {
    const preview = page.waitForResponse(r => r.url().includes('/' + name + '/') && r.url().endsWith('/preview.json'))
    // Load the default afresh on the first iteration and switch on the others.
    if (name === 'normal_lunch') await page.reload()
    else await scenarios.selectOption(name)
    const response = await preview
    expect(response.ok()).toBeTruthy()
    const { rows, datasetId } = await response.json()
    expect(datasetId).toBe(name)
    const canteens = simulation.getByLabel('模拟食堂')
    await expect(canteens.locator('option')).toHaveCount(2)
    await canteens.selectOption('sim-c2')
    const slider = page.getByRole('slider', { name: '仿真时间' })
    await slider.fill('180')
    const actual = rows.find((row: { canteenId: string; timeIndex: number }) => row.canteenId === 'sim-c2' && row.timeIndex === 180)
    await expect(simulation.getByText('12:00:00', { exact: true })).toBeVisible()
    await expect(page.getByTestId('present-count')).toHaveText(String(actual.presentCount))
    await expect(page.getByRole('img', { name: '当前食堂就餐人数随仿真时间变化' })).toBeVisible()
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(page.viewportSize()!.width)
  }
  expect(heavy).toEqual([])
  expect(errors).toEqual([])
})

test('clears preview when an alternate scenario delivers an incompatible or empty table', async ({ page }) => {
  await page.goto('#/analysis')
  const select = page.getByLabel('仿真场景')
  await expect(select.locator('option')).toHaveCount(4)
  await expect(page.getByTestId('present-count')).toBeVisible()
  await page.route('**/class_release/*/preview.json', async route => {
    const response = await route.fetch()
    await route.fulfill({ json: { ...await response.json(), datasetId: 'normal_lunch' } })
  })
  await select.selectOption('class_release')
  await expect(page.getByRole('alert')).toContainText('场景数据读取失败')
  await expect(page.getByTestId('present-count')).toHaveCount(0)
  await page.route('**/window_closure/*/preview.json', async route => {
    const response = await route.fetch()
    await route.fulfill({ json: { ...await response.json(), rows: [] } })
  })
  await select.selectOption('window_closure')
  await expect(page.getByText('该场景暂无仿真采样。')).toBeVisible()
  await expect(page.getByTestId('present-count')).toHaveCount(0)
})
