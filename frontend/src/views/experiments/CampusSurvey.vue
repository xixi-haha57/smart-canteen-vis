<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref, shallowRef } from 'vue'
import DataStatus from '../../components/common/DataStatus.vue'
import { loadCampusSurvey, type LoadResult } from '../../services/data'
import type { CampusSurvey } from '../../types/survey'

const controller = new AbortController()
const result = shallowRef<LoadResult<CampusSurvey>>()
onMounted(async () => { result.value = await loadCampusSurvey(controller.signal) })
onUnmounted(() => controller.abort())
const survey = computed(() => result.value?.status === 'ready' ? result.value.data : undefined)
const count = (key: string) => survey.value?.questions[key]?.items ?? []
const pct = (percent: number) => `${percent.toFixed(1)}%`
const tabs = [
  { label: '样本与拥堵', charts: [['grade', '样本年级结构'], ['crowding_frequency', '遇到拥堵或长队的频率'], ['dining_problems', '主要就餐问题']] },
  { label: '食堂与时段', charts: [['usual_locations', '常去食堂与楼层'], ['perceived_crowded_locations', '感到拥挤的区域'], ['lunch', '午餐选择时段'], ['dinner', '晚餐选择时段']] },
  { label: '等待与消费', charts: [['wait_at_least_10_min', '各环节等待达到 10 分钟及以上'], ['acceptable_total_wait', '可接受的最长等待'], ['window_preferences', '餐饮类型偏好'], ['meal_spending', '每餐消费金额'], ['choice_factors', '选餐时看重的因素']] },
  { label: '应对与需求', charts: [['crowding_response', '窗口拥堵时的常用做法'], ['adjustment_intentions', '掌握拥堵信息后的调整意愿'], ['platform_intention', '平台使用意愿'], ['feature_demands', '智慧食堂功能需求']] },
]
const selected = ref(0)
const items = (key: string) => key === 'lunch' ? count('dining_periods').slice(1, 7)
  : key === 'dinner' ? count('dining_periods').slice(7) : count(key)
const multi = (key: string) => ['lunch', 'dinner'].includes(key) || survey.value?.questions[key]?.type === 'multiple_choice'
const floors = computed(() => count('usual_locations').flatMap(usual => {
  const crowded = count('perceived_crowded_locations').find(row => row.label === usual.label)
  return crowded ? [{ usual, crowded }] : []
}))
const shift = computed(() => count('adjustment_intentions')[0])
const demand = computed(() => count('feature_demands').reduce<(typeof shift.value) | undefined>(
  (top, row) => !top || row.count > top.count ? row : top, undefined))
</script>

<template>
  <section class="campus-survey" aria-labelledby="survey-heading">
    <header class="survey-header">
      <div>
        <h2 id="survey-heading">真实校园调研</h2>
        <p>学生问卷自报 · 调查样本 · {{ survey?.survey_date ?? '调查日期读取中' }}</p>
      </div>
      <strong v-if="survey" class="sample">{{ survey.sample_size }} 份有效问卷</strong>
    </header>
    <DataStatus v-if="!survey" :status="result?.status === 'error' ? 'error' : result ? 'empty' : 'loading'"
      :message="result?.status === 'error' ? result.message : result ? '暂无问卷汇总。' : '正在读取脱敏问卷汇总…'" />
    <template v-else>
      <div class="survey-facts">
        <div v-for="key in ['frequent_crowding', 'willing_to_use', 'at_least_one_wait_10_min']" :key="key">
          <strong>{{ pct(survey.highlights[key].percent) }}</strong>
          <span>{{ survey.highlights[key].label }}</span>
          <small>{{ survey.highlights[key].count }} / {{ survey.highlights[key].denominator }} 人</small>
        </div>
        <div v-if="shift"><strong>{{ pct(shift.percent) }}</strong><span>愿意提前或推迟就餐</span><small>{{ shift.count }} / {{ shift.denominator }} 人 · 多选</small></div>
      </div>
      <p v-if="demand" class="survey-interpretation">最常被选中的功能是「{{ demand.label }}」（{{ demand.count }} 人）。
        项目据此优先展示窗口排队、座位和时段比较。调查反映受访样本的体验，实时客流和等待仍需实地监测。</p>
      <nav class="survey-tabs" aria-label="问卷图表分类">
        <button v-for="(tab, i) in tabs" :key="tab.label" type="button"
          :aria-pressed="i === selected" @click="selected = i">{{ tab.label }}</button>
      </nav>
      <div class="survey-grid">
        <article v-if="selected === 1" class="panel location-chart">
          <h3>四处食堂楼层对照</h3>
          <p>绿为常去，橙为高峰最拥挤的自报感受。两题均可多选。</p>
          <div v-for="{ usual, crowded } in floors" :key="usual.label" class="floor">
            <b>{{ usual.label }}</b>
            <div v-for="(row, i) in [usual, crowded]" :key="i" class="measure">
              <span class="track" aria-hidden="true"><i :class="{ warm: i > 0 }" :style="{ width: pct(row.percent) }" /></span>
              <span>{{ i ? '感到拥挤' : '常去' }} {{ pct(row.percent) }}</span>
            </div>
          </div>
        </article>
        <article v-for="[key, title] in tabs[selected].charts" :key="key" class="panel survey-chart">
          <h3>{{ title }}</h3>
          <p>{{ key === 'wait_at_least_10_min' ? '分母为各环节适用人数' : multi(key) ? '多选 · 以全部答卷为分母' : '单选 · 以全部答卷为分母' }}</p>
          <div v-for="row in items(key)" :key="row.label" class="survey-bar">
            <div><span>{{ row.label }}</span><b>{{ pct(row.percent) }}</b></div>
            <div class="measure"><span class="track" aria-hidden="true"><i :style="{ width: pct(row.percent) }" /></span>
              <small>{{ row.count }} / {{ row.denominator }} 人</small></div>
          </div>
        </article>
      </div>
      <details class="survey-notes">
        <summary>数据来源与统计口径</summary>
        <p>{{ survey.source_label }}，{{ survey.survey_date }}。</p>
        <ul><li v-for="note in survey.notes" :key="note">{{ note }}</li></ul>
      </details>
    </template>
  </section>
</template>

<style scoped>
.campus-survey { display: grid; gap: 1rem; min-width: 0; }
.survey-header { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: .6rem;
  border-radius: 14px; background: #173e32; color: #fffefa; padding: clamp(1rem, 3vw, 2rem); }
.survey-header h2 { font-size: 32px; }
.survey-header p { color: #e4eee4; font-size: 17px; }
.sample { background: #f2c695; color: #173e32; padding: .45rem .8rem; border-radius: 8px; font-size: 18px; }
.survey-facts, .survey-grid { display: grid; gap: .75rem; grid-template-columns: repeat(2, minmax(0, 1fr)); }
.survey-facts { grid-template-columns: repeat(4, minmax(0, 1fr)); }
.survey-facts > div { display: grid; align-content: start; padding: .85rem; border-radius: 10px; background: #e7efe4; border: 1px solid #d4e0d4; }
.survey-facts > div:nth-child(2n) { background: #faf0e1; border-color: #ebddca; }
.survey-facts strong { font-size: 30px; line-height: 1.2; margin-bottom: .3rem; font-variant-numeric: tabular-nums; }
.survey-facts small, .measure small { color: #4a6256; font-size: 14px; }
.survey-interpretation, .survey-chart p, .location-chart p { font-size: 16px; }
.survey-tabs { display: flex; flex-wrap: wrap; gap: .45rem; }
.survey-tabs button { min-height: 44px; padding: .4rem .8rem; font: inherit; font-size: 17px; color: #173e32;
  background: #fffefa; border: 1px solid #cddacf; border-radius: 8px; cursor: pointer; }
.survey-tabs button[aria-pressed="true"] { background: #173e32; color: white; }
.survey-chart, .location-chart { padding: 1rem; min-width: 0; }
.survey-grid h3 { margin: 0; font-size: 22px; }
.survey-bar, .floor { margin-top: .65rem; }
.survey-bar > div:first-child, .measure { display: flex; align-items: baseline; justify-content: space-between; gap: .65rem; }
.survey-bar b, .measure > :last-child { flex-shrink: 0; font-variant-numeric: tabular-nums; }
.measure { align-items: center; }
.track { display: block; flex: 1; height: .65rem; background: #edf2e9; border-radius: 5px; }
.track i { display: block; height: 100%; border-radius: inherit; background: #397e61; }
.track i.warm { background: #b26e3b; }
.location-chart { grid-column: 1 / -1; }
.survey-notes summary { cursor: pointer; min-height: 44px; padding-top: .5rem; font-weight: 650; }
@media (max-width: 760px) { .survey-facts { grid-template-columns: repeat(2,minmax(0,1fr)); } .survey-grid { grid-template-columns: minmax(0,1fr); } }
</style>
