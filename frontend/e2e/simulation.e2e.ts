import { expect, test } from '@playwright/test'
import type { Rows } from '../src/types/data'

test('switches the four published scenes, updates linked metrics and loads only the active scope', async ({ page }) => {
  test.setTimeout(70_000)
  const errors: string[] = []
  const heavy: string[] = []
  page.on('pageerror', error => errors.push(error.message))
  page.on('console', message => {
    if (message.type() === 'error') errors.push(message.text())
  })
  page.on('request', request => {
    if (/\/(contacts|spatialFrames|diningEvents)\.json$/.test(request.url())) heavy.push(request.url())
  })
  const workbench = page.getByRole('region', { name: '人群演化工作台' })
  const scenarios = workbench.getByRole('combobox', { name: '场景', exact: true })
  const defaultPreview = page.waitForResponse(r => r.url().includes('/class_release/') && r.url().endsWith('/preview.json'))
  await page.goto('#/analysis')
  await expect(workbench.getByTestId('contact-network')).toHaveCount(3)
  await defaultPreview
  for (const name of ['class_release', 'normal_lunch', 'window_closure', 'staggered_lunch']) {
    await expect(scenarios.locator(`option[value="${name}"]`)).toHaveCount(1)
  }
  expect(heavy.every(url => url.includes('/class_release/'))).toBeTruthy()
  const canteens = workbench.getByRole('combobox', { name: '食堂', exact: true })
  await expect(canteens.locator('option')).toHaveText(['全部食堂', '聚雅', '荟贤'])
  await expect(canteens.locator('option:checked')).toHaveText('聚雅')
  await canteens.selectOption('')
  await expect(canteens.locator('option:checked')).toHaveText('全部食堂')
  await expect(workbench.getByTestId('contact-network')).toHaveCount(3)
  await canteens.selectOption('sim-c2')
  await expect(canteens.locator('option:checked')).toHaveText('荟贤')
  await expect(workbench.getByTestId('contact-network')).toHaveCount(3)
  await expect(workbench.getByLabel('分析对象').locator('option[value="paper"]')).toBeDisabled()
  for (const name of ['normal_lunch', 'window_closure', 'staggered_lunch']) {
    const preview = page.waitForResponse(r => r.url().includes('/' + name + '/') && r.url().endsWith('/preview.json'))
    await scenarios.selectOption(name)
    const response = await preview
    expect(response.ok()).toBeTruthy()
    const { rows, datasetId }: { rows: Rows['preview'][]; datasetId: string } = await response.json()
    expect(datasetId).toBe(name)
    const slider = workbench.getByRole('slider', { name: '观察时刻' })
    await slider.fill('180')
    const actual = rows.find(row => row.canteenId === 'sim-c2' && row.timeIndex === 180)!
    await expect(workbench.getByText('12:00:00', { exact: true }).first()).toBeVisible()
    await expect(page.getByTestId('linked-present')).toHaveText(`${actual.presentCount} 人`)
    await expect(page.getByRole('img', { name: '在场与排队人数趋势' })).toBeVisible()
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(page.viewportSize()!.width)
  }
  await workbench.getByRole('button', { name: '专业模式' }).click()
  await expect(page.getByTestId('no-peak')).toBeVisible()
  await expect(page.getByRole('button', { name: /选择推荐尺度/ })).toHaveCount(0)
  await workbench.getByLabel('时间分辨率').selectOption('2')
  await expect(workbench.getByRole('img', { name: '数学条形码' })).toBeVisible()
  expect(heavy.some(url => url.endsWith('/diningEvents.json'))).toBe(false)
  expect(errors).toEqual([])
})

test('rejects a mixed-version or empty preview and removes the previous scope', async ({ page }) => {
  const workbench = page.getByRole('region', { name: '人群演化工作台' })
  await page.goto('#/analysis')
  const scope = workbench.getByRole('combobox', { name: '场景', exact: true })
  await expect(scope.locator('option[value="class_release"]')).toHaveCount(1)
  await expect(page.getByTestId('linked-present')).toBeVisible()
  await page.route('**/normal_lunch/*/preview.json', async route => {
    const response = await route.fetch()
    await route.fulfill({ json: { ...await response.json(), datasetId: 'class_release' } })
  })
  await scope.selectOption('normal_lunch')
  await expect(workbench.getByRole('alert')).toContainText('版本不一致')
  await expect(workbench.getByTestId('contact-network')).toHaveCount(0)
  await expect(page.getByTestId('linked-present')).toHaveCount(0)
  await page.route('**/window_closure/*/preview.json', async route => {
    const response = await route.fetch()
    await route.fulfill({ json: { ...await response.json(), rows: [] } })
  })
  await scope.selectOption('window_closure')
  await expect(workbench.getByRole('alert')).toContainText('缺少客流采样')
  await expect(workbench.getByTestId('contact-network')).toHaveCount(0)
  await scope.selectOption('class_release')
  await expect(workbench.getByTestId('contact-network')).toHaveCount(3)
  const modes = workbench.getByLabel('分析对象')
  await modes.selectOption('paper')
  await expect(workbench.getByRole('img', { name: '彩色条形码' })).toBeVisible()
  await modes.selectOption('presence')
  await expect(workbench.getByTestId('contact-network')).toHaveCount(3)
  await expect(modes).toHaveValue('presence')
})
