import { createRouter, createWebHashHistory } from 'vue-router'
import HomeView from '../views/home/HomeView.vue'
import CanteenView from '../views/canteen/CanteenView.vue'
import AssistantView from '../views/assistant/AssistantView.vue'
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
    { path: '/', name: 'home', component: HomeView },
    { path: '/canteen', name: 'canteen', component: CanteenView },
    { path: '/assistant', name: 'assistant', component: AssistantView },
    { path: '/analysis', name: 'analysis', component: AnalysisView },
    { path: '/analysis/comparison', name: 'comparison', component: ComparisonView },
    { path: '/analysis/technology', name: 'technology', component: TechnologyView },
    { path: '/:pathMatch(.*)*', redirect: '/' },
  ],
  scrollBehavior: () => ({ top: 0 }),
})
