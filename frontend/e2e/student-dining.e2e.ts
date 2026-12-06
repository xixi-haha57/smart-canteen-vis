import { expect, test } from '@playwright/test'
import sample from '../src/services/fixtures/student-dining/manifest.json' with { type: 'json' }
import canteens from '../src/services/fixtures/student-dining/canteens.json' with { type: 'json' }
import traffic from '../src/services/fixtures/student-dining/traffic.json' with { type: 'json' }
import type { Rows } from '../src/types/data'

test('shows the same sample observation on the homepage and canteen page', async ({ page }) => {
  await page.route('**/data/manifest.json', route => route.fulfill({ status: 404 }))
  await page.goto('#/')
  await expect(page.getByText('提案演示数据', { exact: true })).toBeVisible()
  await expect(page.getByText('暂无已发布数据。')).toHaveCount(0)
  await expect(page.getByRole('link', { name: '加载接口测试样例' })).toHaveCount(0)
  const huixian = page.getByRole('article').filter({ has: page.getByRole('heading', { name: '荟贤', exact: true }) })
  await expect(huixian.getByText('46 人在场')).toBeVisible()
  await expect(page.getByRole('heading', { name: '聚雅', exact: true })).toBeVisible()
  await huixian.getByRole('link', { name: /查看详情/ }).click()

  const crowded = page.getByRole('region', { name: '拥挤情况' })
  const queues = page.getByRole('region', { name: '窗口排队' })
  await expect(page.getByLabel('食堂', { exact: true })).toHaveValue('huixian')
  await expect(crowded.getByText('46 人在场')).toBeVisible()
  await expect(queues.getByText('预计等待 · 暂无估计')).toBeVisible()
  await expect(page.getByRole('region', { name: '座位占用' }).getByText('余 43 席')).toBeVisible()
  await expect(page.getByRole('img', { name: /在场人数随时间变化/ })).toBeVisible()

  await page.getByLabel('时段', { exact: true }).selectOption('peak')
  await expect(page.getByLabel('采样时刻', { exact: true })).toHaveValue('3')
  await page.getByLabel('采样时刻', { exact: true }).selectOption('2')
  await expect(crowded.getByText('132 人在场')).toBeVisible()
  await page.getByLabel('楼层', { exact: true }).selectOption('huixian-2')
  await expect(crowded.getByText('33 人在场')).toBeVisible()
  await expect(queues.getByText('轻食窗口')).toBeVisible()
  await expect(queues.getByText('家常菜窗口')).toHaveCount(0)

  await page.getByLabel('食堂', { exact: true }).selectOption('juya')
  await expect(page.getByLabel('楼层', { exact: true })).toHaveValue('')
  await page.getByLabel('时段', { exact: true }).selectOption('')
  await expect(crowded.getByText('0 人在场')).toBeVisible()
  await expect(queues.getByText('预计等待 · 0 分钟')).toBeVisible()
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual((await page.viewportSize())!.width)
})

test('filters sample recommendations and links back to the evidence observation', async ({ page }) => {
  await page.route('**/data/manifest.json', route => route.fulfill({ status: 404 }))
  await page.goto('#/assistant')
  await expect(page.getByText('提案演示数据', { exact: true })).toBeVisible()
  await expect(page.getByRole('heading', { name: '12:05–12:20' })).toBeVisible()
  await page.getByText('查看推荐依据', { exact: true }).click()
  await expect(page.getByText('42 人在场')).toBeVisible()
  await expect(page.getByText('已记录区域占用 31 席')).toBeVisible()
  await expect(page.getByText('已记录窗口共 7 人排队')).toBeVisible()

  await page.getByLabel('食堂', { exact: true }).selectOption('juya')
  await expect(page.getByText('暂无符合所选条件的错峰建议。')).toBeVisible()
  await page.getByLabel('食堂', { exact: true }).selectOption('huixian')
  await expect(page.getByRole('heading', { name: '12:05–12:20' })).toBeVisible()
  await page.getByLabel('时段', { exact: true }).selectOption('peak')
  await expect(page.getByText('暂无符合所选条件的错峰建议。')).toBeVisible()
  await page.getByLabel('时段', { exact: true }).selectOption('after-peak')
  await expect(page.getByRole('heading', { name: '12:05–12:20' })).toBeVisible()
  await page.getByRole('link', { name: '查看食堂客流' }).click()
  await expect(page.getByLabel('楼层', { exact: true })).toHaveValue('huixian-1')
  await expect(page.getByLabel('采样时刻', { exact: true })).toHaveValue('4')
  await expect(page.getByRole('region', { name: '拥挤情况' }).getByText('42 人在场')).toBeVisible()
})

test('keeps published traffic visible when a registered table fails to load', async ({ page }) => {
  const version = '**/data/fixture-student-dining/1.0.0'
  await page.route('**/data/manifest.json', route => route.fulfill({
    json: { ...sample, source: 'synthetic', generationStatus: 'generated', seed: 42, availableTables: ['canteens', 'traffic', 'queues'] },
  }))
  await page.route(version + '/canteens.json', route => route.fulfill({ json: canteens }))
  await page.route(version + '/traffic.json', route => route.fulfill({ json: traffic }))
  await page.route(version + '/queues.json', route => route.fulfill({ status: 503 }))
  await page.goto('#/canteen')
  await expect(page.getByText('校园场景仿真数据')).toBeVisible()
  await expect(page.getByRole('region', { name: '拥挤情况' }).getByText('46 人在场')).toBeVisible()
  await expect(page.getByRole('region', { name: '窗口排队' }).getByRole('alert')).toHaveText('HTTP 503')
  await expect(page.getByRole('region', { name: '座位占用' }).getByRole('status')).toHaveText('暂无这个时刻的座位记录。')
})

test('uses the selected published scene across student pages', async ({ page }) => {
  test.skip(!process.env.CANTEEN_SIMULATION_E2E, 'Requires the published scenario pack')
  await page.goto('#/')
  const selector = page.getByRole('combobox', { name: '仿真场景' })
  await expect(selector.locator('option')).toHaveCount(5)
  await expect(page.getByRole('heading', { name: '聚雅', exact: true })).toBeVisible()
  await expect(page.getByRole('heading', { name: '荟贤', exact: true })).toBeVisible()
  const notice = '当前就餐数据为场景仿真数据，非食堂实时监测数据。'
  await expect(page.getByText(notice, { exact: true })).toBeVisible()
  const observations = page.waitForResponse(response =>
    response.url().endsWith('/survey_informed_lunch/1.0.1/traffic.json'))
  await selector.selectOption('survey_informed_lunch')
  const { rows }: { rows: Rows['traffic'][] } = await (await observations).json()
  const peak = Math.max(...rows.filter(row => row.canteenId === 'sim-c1' && row.floorId === null).map(row => row.presentCount))
  await expect(page.getByText('问卷引导仿真', { exact: true }).first()).toBeVisible()
  await expect(page.getByText(`${peak} 人在场`, { exact: true })).toBeVisible()
  await page.getByRole('link', { name: /查看详情/ }).click()
  await expect(page.getByLabel('食堂', { exact: true }).locator('option')).toHaveText(['聚雅'])
  await expect(page.getByRole('img', { name: /聚雅在场人数随时间变化/ })).toBeVisible()
  await expect(page.getByText(notice, { exact: true })).toBeVisible()
  await expect(page.getByRole('region', { name: '拥挤情况' }).getByText(`${peak} 人在场`)).toBeVisible()
  await expect(page).toHaveURL(/scene=survey_informed_lunch/)
  await page.goto('#/assistant?scene=survey_informed_lunch')
  await expect(page.getByLabel('食堂', { exact: true }).locator('option')).toHaveText(['全部食堂', '聚雅'])
  await expect(page.getByText(notice, { exact: true })).toBeVisible()
  await expect(page.getByText('暂无错峰建议。')).toBeVisible()
  await page.getByRole('link', { name: '查看推荐功能演示' }).click()
  await expect(page.getByText('提案演示数据')).toBeVisible()
  await expect(page.getByText('查看推荐依据')).toBeVisible()
})
