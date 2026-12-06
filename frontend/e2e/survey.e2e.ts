import { expect, test } from '@playwright/test'
import type { CampusSurvey } from '../src/types/survey'

test('renders surveyed percentages and conditional denominators', async ({ page }, info) => {
  const response = page.waitForResponse(r => r.url().endsWith('/survey/campus_dining_survey_summary.json'))
  await page.goto('#/analysis/technology')
  const summary: CampusSurvey = await (await response).json()
  const survey = page.getByRole('region', { name: '真实校园调研' })
  await expect(survey.getByText(`${summary.sample_size} 份有效问卷`)).toBeVisible()
  await expect(survey.getByText(summary.survey_date, { exact: false }).first()).toBeVisible()
  await survey.getByRole('button', { name: '等待与消费' }).click()
  const waits = survey.locator('article').filter({ hasText: '各环节等待达到 10 分钟及以上' })
  for (const { count, denominator } of summary.questions.wait_at_least_10_min.items) {
    await expect(waits.getByText(`${count} / ${denominator} 人`)).toBeVisible()
  }
  await survey.getByRole('button', { name: '食堂与时段' }).click()
  await expect(survey.getByRole('heading', { name: '四处食堂楼层对照' })).toBeVisible()
  await expect(survey.getByRole('heading', { name: '午餐选择时段' })).toBeVisible()
  await expect(survey.getByRole('heading', { name: '晚餐选择时段' })).toBeVisible()
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(page.viewportSize()!.width)
  if (process.env.CANTEEN_SURVEY_SCREENSHOTS) {
    await survey.locator('header').scrollIntoViewIfNeeded()
    await survey.screenshot({ path: `../screenshots/stage06/survey-${info.project.name}.png` })
  }
})

test('opens the separately labeled synthetic scenario at verified scales', async ({ page }, info) => {
  for (const [route, networkCount] of [['analysis', 3], ['analysis/comparison', 2]] as const) {
    await page.goto(`#/${route}`)
    const workbench = page.locator('.workbench')
    await workbench.getByRole('combobox', { name: '场景', exact: true }).selectOption('survey_informed_lunch')
    await expect(workbench.getByText(/问卷引导仿真 · 合成学生与设施/)).toBeVisible()
    await expect(workbench.getByRole('img', { name: '彩色条形码' })).toHaveCount(networkCount === 3 ? 1 : 2)
    await expect(workbench.getByTestId('contact-network')).toHaveCount(networkCount)
    expect(await workbench.getByTestId('contact-network').evaluateAll(nodes =>
      nodes.every(n => Number(n.getAttribute('data-nodes')) > 0 && Number(n.getAttribute('data-edges')) > 0))).toBe(true)
    if (process.env.CANTEEN_SURVEY_SCREENSHOTS && info.project.name === 'desktop') {
      await workbench.screenshot({ path: `../screenshots/stage06/survey-${route.replace('/', '-')}.png` })
    }
  }
})
