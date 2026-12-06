import { expect, test } from '@playwright/test'
import type { NetworkExperiments, StaggerExperiments } from '../src/types/experiments'
import type { ZigzagAnalysis, ZigzagSnapshots } from '../src/types/zigzag'

test('loads published grade and period scopes, with separate results and clipped windows', async ({ page }, info) => {
  if (info.project.name === 'desktop') await page.setViewportSize({ width: 1600, height: 1150 })
  const catalog = page.waitForResponse(r => r.url().includes('/experiments/') && r.url().endsWith('/zigzag/index.json'))
  await page.goto('#/analysis')
  const { analyses }: { analyses: ZigzagAnalysis[] } = await (await catalog).json()
  const workbench = page.getByRole('region', { name: '人群演化工作台' })
  const graphs = workbench.getByTestId('contact-network')
  await expect(graphs).toHaveCount(3)
  await workbench.getByText('数据预筛选', { exact: true }).click()
  const selector = workbench.getByRole('combobox', { name: '预计算范围' })
  await expect(selector.getByRole('option')).toHaveCount(10)
  const grade = analyses.find(a => a.grades.join() === 'year1')!
  const newSnapshots = page.waitForResponse(r => r.url().includes(grade.analysisId) && r.url().endsWith('/snapshots.json'))
  await selector.selectOption(grade.analysisId)
  const snapshots: ZigzagSnapshots = await (await newSnapshots).json()
  await expect(graphs).toHaveCount(3)
  const r = Number(await workbench.getByRole('combobox', { name: '时间分辨率' }).inputValue())
  const index = Number(await workbench.getByRole('slider', { name: '观察时刻' }).inputValue())
  await expect(graphs.nth(1)).toHaveAttribute('data-nodes', String(snapshots.scales.find(s => s.steps === r)!.frames[index].nodeCount))
  await expect(graphs.locator('circle:not([data-grade="year1"])')).toHaveCount(0)
  expect(await graphs.locator('circle[data-grade="year1"]').count()).toBeGreaterThan(0)
  await expect(page.getByText('食堂整体 · 全部年级')).toBeVisible()
  if (info.project.name === 'desktop') await page.locator('main').screenshot({ path: '../screenshots/stage05/01-grade-scope.png' })
  await page.getByRole('link', { name: '多尺度探索', exact: true }).click()
  const comparison = page.getByRole('region', { name: '多尺度工作台' })
  await expect(comparison.getByTestId('contact-network')).toHaveCount(2)
  await page.getByText('全局与分时段尺度推荐', { exact: true }).click()
  const peak = analyses.filter(a => !a.grades.length).sort((a, b) => a.startIndex - b.startIndex)[1]
  const reply = page.waitForResponse(r => r.url().includes(peak.analysisId) && r.url().endsWith('/snapshots.json'))
  await page.getByRole('button', { name: '载入高峰期' }).click()
  const peakSnapshots: ZigzagSnapshots = await (await reply).json()
  const time = comparison.getByRole('slider', { name: '共同观察时刻' })
  await expect(time).toHaveAttribute('min', String(peak.startIndex))
  await expect(time).toHaveAttribute('max', String(peak.endIndex))
  await time.fill(String(peak.startIndex))
  const left = Number(await comparison.getByRole('combobox', { name: '左侧分辨率' }).inputValue())
  const first = peakSnapshots.scales.find(s => s.steps === left)!.frames[0]
  expect(first.windowStartIndex).toBe(peak.startIndex)
  await expect(comparison.getByTestId('contact-network').first()).toHaveAttribute('data-edges', String(first.edgeCount))
  await expect(page.getByText('无显著峰值 · 可手选尺度')).toBeVisible()
  if (info.project.name === 'desktop') {
    await comparison.screenshot({ path: '../screenshots/stage05/02-peak-workbench.png' })
    await page.locator('.period-disclosure').screenshot({ path: '../screenshots/stage05/03-period-curves.png' })
  }
  await comparison.getByRole('combobox', { name: '食堂', exact: true }).selectOption('sim-c2')
  await comparison.getByText('数据预筛选', { exact: true }).click()
  await expect(comparison.getByRole('combobox', { name: '预计算范围' })).toBeDisabled()
  await expect(comparison.getByText(/尚未计算额外筛选组合/)).toBeVisible()
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(page.viewportSize()!.width)
})

test('shows the published experimental statistics and switches the chart metrics', async ({ page }, info) => {
  if (info.project.name === 'desktop') await page.setViewportSize({ width: 1600, height: 1060 })
  const errors: string[] = []
  page.on('pageerror', e => errors.push(e.message))
  page.on('console', e => { if (e.type() === 'error') errors.push(e.text()) })
  const networkReply = page.waitForResponse(r => r.url().endsWith('/experiments/1.0.0/networks.json'))
  const pairReply = page.waitForResponse(r => r.url().endsWith('/experiments/1.0.0/stagger.json'))
  await page.goto('#/analysis/technology')
  const network: NetworkExperiments = await (await networkReply).json()
  const paired: StaggerExperiments = await (await pairReply).json()
  const number = new Intl.NumberFormat('zh-CN', { maximumFractionDigits: 2 })
  const filters = page.getByRole('article', { name: '预筛选如何改变计算规模' })
  await expect(filters.getByText(number.format(network.grades[0].contactRecords), { exact: true })).toBeVisible()
  await filters.getByRole('combobox').selectOption('bars')
  await expect(filters.getByText(String(network.grades[0].bars), { exact: true })).toBeVisible()
  const modes = page.getByRole('article', { name: '保留孤立学生之后' })
  await modes.getByRole('checkbox', { name: '原始瓶颈距离' }).check()
  await expect(modes.getByRole('img', { name: '原始瓶颈距离曲线' })).toBeVisible()
  await modes.getByText('查看持续时间分布', { exact: true }).click()
  const seeds = page.getByRole('article', { name: '五组配对种子的错峰仿真' })
  await expect(seeds.getByText(/种子 \d+$/)).toHaveCount(5)
  await seeds.getByRole('combobox').selectOption('peakPresent')
  const first = paired.pairs[0]
  await expect(seeds.getByText(`差值 ${first.difference.peakPresent} 人`.replace('\u00a0', ' '), { exact: true })).toBeVisible()
  if (info.project.name === 'desktop') {
    await page.locator('body').screenshot({ path: '../screenshots/stage05/04-technology.png' })
    await seeds.screenshot({ path: '../screenshots/stage05/05-paired-seeds.png' })
  } else {
    await page.locator('#experiments').screenshot({ path: '../screenshots/stage05/06-mobile-experiments.png' })
  }
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(page.viewportSize()!.width)
  expect(errors).toEqual([])
})
