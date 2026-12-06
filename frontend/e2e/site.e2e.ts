import { expect, test } from '@playwright/test'
import fixture from '../../tests/data/fixtures/minimal/manifest.json' with { type: 'json' }

test('loads all routes and the fixture under the repository base', async ({ page }) => {
  await page.route('**/smart-canteen-vis/data/manifest.json', route => route.fulfill({ status: 404 }))
  await page.route('**/smart-canteen-vis/data/experiments/**', route => route.fulfill({ contentType: 'text/html', body: '' }))
  await page.route('**/smart-canteen-vis/data/survey/**', route => route.fulfill({ contentType: 'text/html', body: '' }))
  const errors: string[] = []
  page.on('pageerror', error => errors.push(error.message))
  page.on('console', message => {
    const expectedMissingManifest = message.location().url.endsWith('/data/manifest.json')
      && message.text().includes('404')
    if (message.type() === 'error' && !expectedMissingManifest) errors.push(message.text())
  })
  await page.goto('')
  const primary = page.getByRole('navigation', { name: '主导航' })
  const studentServices = page.getByRole('navigation', { name: '学生服务' })
  await studentServices.getByRole('link', { name: /食堂探索/ }).click()
  await expect(page.getByRole('heading', { name: '食堂探索', level: 1 })).toBeVisible()
  await primary.getByRole('link', { name: '首页', exact: true }).click()
  await studentServices.getByRole('link', { name: /错峰就餐/ }).click()
  await expect(page.getByRole('heading', { name: '错峰就餐', level: 1 })).toBeVisible()
  await page.getByRole('link', { name: '查看食堂客流' }).click()
  await expect(page.getByRole('heading', { name: '食堂探索', level: 1 })).toBeVisible()

  const studentPages = [
    { link: '首页', path: '/', heading: '智慧首页' },
    { link: '食堂探索', path: '/canteen', heading: '食堂探索' },
    { link: '错峰就餐', path: '/assistant', heading: '错峰就餐' },
  ]
  for (const { link, path, heading } of studentPages) {
    const title = page.getByRole('heading', { name: heading, level: 1, exact: true })
    await primary.getByRole('link', { name: link, exact: true }).click()
    await expect(title).toBeVisible()
    await page.goto(`#${path}`)
    await expect(title).toBeVisible()
    await page.reload()
    await expect(title).toBeVisible()
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual((await page.viewportSize())!.width)
  }

  await expect(page.getByRole('region', { name: '推荐就餐时段' }).getByRole('article')).toBeVisible()
  await primary.getByRole('link', { name: '食堂探索' }).click()
  await expect(page.getByRole('region', { name: '数据来源' }).getByText('提案演示数据')).toBeVisible()
  for (const name of ['客流趋势', '拥挤情况', '座位占用', '窗口排队']) {
    await expect(page.getByRole('heading', { name, level: 2 })).toBeVisible()
  }
  await primary.getByRole('link', { name: '人群分析' }).click()
  const secondary = page.getByRole('navigation', { name: '人群分析子导航' })
  for (const heading of ['多尺度探索', '技术探索', '人群演化']) {
    await secondary.getByRole('link', { name: heading }).click()
    await expect(page.getByRole('heading', { name: heading, level: 1, exact: true })).toBeVisible()
    if (heading === '技术探索') await expect(page.getByRole('heading', { name: '已有数学验证' })).toBeVisible()
    else await expect(page.getByText('待开发', { exact: true })).toBeVisible()
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual((await page.viewportSize())!.width)
  }
  await expect(page.getByRole('region', { name: '数据来源' }).getByRole('status')).toHaveText('暂无已发布数据集。')
  await page.getByRole('link', { name: '加载接口测试样例' }).click()
  await expect(page.getByText('接口测试样例', { exact: true })).toBeVisible()
  await expect(page.getByRole('status')).toHaveText('已读取 1 个样例食堂。当前样例没有接触记录。')
  await page.reload()
  await expect(page.getByRole('status')).toContainText('已读取 1 个样例食堂')
  expect(errors).toEqual([])
})

test('shows the loading and error states for a failed manifest request', async ({ page }) => {
  let unblock = () => {}
  const pending = new Promise<void>(resolve => { unblock = resolve })
  await page.route('**/smart-canteen-vis/data/manifest.json', async route => {
    await pending
    await route.fulfill({ status: 503, body: 'Service unavailable' })
  })
  await page.goto('#/analysis')
  try {
    await expect(page.getByRole('status')).toHaveText('正在读取数据清单…')
  } finally {
    unblock()
  }
  await expect(page.getByRole('alert')).toHaveText('读取失败 · HTTP 503')
})

test('rejects HTTP 200 with an invalid time grid after leaving a working dataset', async ({ page }) => {
  const errors: Error[] = []
  page.on('pageerror', error => errors.push(error))
  const published = { ...fixture, source: 'synthetic', generationStatus: 'generated', seed: 42 }
  let nextManifest = { ...published, endTime: '2026-01-01T10:59:00+08:00' }
  await page.route('**/smart-canteen-vis/data/manifest.json', route => route.fulfill({ json: nextManifest }))
  await page.goto('#/analysis?data=fixture')
  await expect(page.getByRole('status')).toContainText('已读取 1 个样例食堂')
  await page.getByRole('link', { name: '返回发布数据' }).click()
  await expect(page.getByRole('alert')).toHaveText('读取失败 · 起止时间与采样边界不一致')
  await expect(page.getByText('数据版本')).toHaveCount(0)
  await expect(page.getByText('接口测试样例', { exact: true })).toHaveCount(0)
  nextManifest = { ...published, datasetVersion: '2.0.0' }
  await page.getByRole('link', { name: '加载接口测试样例' }).click()
  await expect(page.getByRole('status')).toContainText('已读取 1 个样例食堂')
  await page.getByRole('link', { name: '返回发布数据' }).click()
  await expect(page.getByRole('status')).toHaveText('已读取数据清单。')
  await expect(page.getByText('2.0.0', { exact: true })).toBeVisible()
  expect(errors).toEqual([])
})
