import { createRouter, createWebHashHistory } from 'vue-router'
import SitePlaceholder from '../components/common/SitePlaceholder.vue'
import AnalysisView from '../views/analysis/AnalysisView.vue'
import ComparisonView from '../views/comparison/ComparisonView.vue'
import TechnologyView from '../views/experiments/TechnologyView.vue'

export const primaryLinks = [
  { path: '/', label: '首页' },
  { path: '/canteen', label: '食堂探索' },
  { path: '/assistant', label: '错峰就餐' },
  { path: '/analysis', label: '人群分析' },
]

export const analysisLinks = [
  { path: '/analysis', label: '人群演化' },
  { path: '/analysis/comparison', label: '多尺度探索' },
  { path: '/analysis/technology', label: '技术探索' },
]

export default createRouter({
  history: createWebHashHistory(import.meta.env.BASE_URL),
  routes: [
    { path: '/', name: 'home', component: SitePlaceholder, props: { title: '智慧首页', module: '首页' } },
    { path: '/canteen', name: 'canteen', component: SitePlaceholder, props: { title: '食堂探索', module: '食堂探索' } },
    { path: '/assistant', name: 'assistant', component: SitePlaceholder, props: { title: '错峰就餐', module: '错峰就餐' } },
    { path: '/analysis', name: 'analysis', component: AnalysisView },
    { path: '/analysis/comparison', name: 'comparison', component: ComparisonView },
    { path: '/analysis/technology', name: 'technology', component: TechnologyView },
    { path: '/:pathMatch(.*)*', redirect: '/' },
  ],
  scrollBehavior: () => ({ top: 0 }),
})
