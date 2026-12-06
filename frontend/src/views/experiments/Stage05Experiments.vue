<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref, shallowRef } from 'vue'
import { loadExperiments, type LoadResult } from '../../services/data'
import { metrics, scopeLabels, type Metric, type NetworkExperiments, type StaggerExperiments } from '../../types/experiments'
import DataStatus from '../../components/common/DataStatus.vue'
import ExperimentBars from '../../components/visualization/ExperimentBars.vue'
import ExperimentCurve from '../../components/visualization/ExperimentCurve.vue'
import PeriodComparison from '../../components/visualization/PeriodComparison.vue'
import { canteenName, simulationDataNotice } from '../../utils/canteenDisplay'

const network = shallowRef<LoadResult<NetworkExperiments>>()
const stagger = shallowRef<LoadResult<StaggerExperiments>>()
const controller = new AbortController()
onMounted(async () => {
  await Promise.all([
    loadExperiments('networks', controller.signal).then(result => { network.value = result }),
    loadExperiments('stagger', controller.signal).then(result => { stagger.value = result }),
  ])
})
onUnmounted(() => controller.abort())
const networks = computed(() => network.value?.status === 'ready' ? network.value.data : undefined)
const pairs = computed(() => stagger.value?.status === 'ready' ? stagger.value.data : undefined)
const number = new Intl.NumberFormat('zh-CN', { maximumFractionDigits: 2 })
const fmt = (value: number) => number.format(value)
const scopeMetric = ref<'instantNodes' | 'contactRecords' | 'bars' | 'seconds' | 'components'>('contactRecords')
const dimensions = {
  instantNodes: ['全时段接触端点', '人'], contactRecords: ['逐帧接触记录', '条'],
  bars: ['持续区间数（r=32）', '条'], seconds: ['精确 H₀ 与距离扫描', '秒'],
  components: ['窗口平均连通分量（r=32）', '个'],
}
const gradeRows = computed(() => (networks.value?.grades ?? []).map(row => ({
  label: scopeLabels[row.label],
  values: [scopeMetric.value === 'components' ? row.windowStats.components.mean : row[scopeMetric.value]],
})))
const gradeInsights = computed(() => {
  const rows = networks.value?.grades.filter(r => /^year[1-4]$/.test(r.label)) ?? []
  if (!rows.length) return
  const richest = rows.reduce((a, b) => a.contactRecords >= b.contactRecords ? a : b)
  const sparsest = rows.reduce((a, b) => a.contactRecords <= b.contactRecords ? a : b)
  return { richest, sparsest, global: networks.value!.grades[0] }
})
const modeMetric = ref<'nodes' | 'isolated' | 'components' | 'edges' | 'durations' | 'bars' | 'timing'>('nodes')
const modeLabels = {
  nodes: ['平均节点', '人'], isolated: ['平均孤立节点', '人'], components: ['平均连通分量', '个'],
  edges: ['平均接触边', '条'], durations: ['持续区间时长中位数', '秒'],
  bars: ['持续区间数量', '条'], timing: ['全候选扫描耗时', '秒'],
}
const modeRows = computed(() => (networks.value?.nodeModes ?? []).map(row => ({
  label: row.label === 'global' ? '接触端点' : '完整在场',
  values: [modeMetric.value === 'durations' ? row.durations.medianSeconds ?? 0 : modeMetric.value === 'bars' ? row.bars
    : modeMetric.value === 'timing' ? row.seconds : row.windowStats[modeMetric.value].mean],
})))
const modeCurves = computed(() => (networks.value?.nodeModes ?? []).map((row, i) => ({
  label: i ? '完整在场' : '接触端点', color: i ? '#b6733e' : '#173e32',
  points: row.points, peaks: row.recommendations.map(r => r.rightSteps),
})))
const durations = ['0–1 分', '1–5 分', '5–15 分', '15–30 分', '≥30 分']
const modeDurations = computed(() => durations.map((label, i) => ({
  label, values: networks.value?.nodeModes.map(row => row.durations.bins[i]) ?? [],
})))
const zeroRows = computed(() => networks.value?.zeroScoreAudit.filter(a => a.peakScoreSeconds === 0) ?? [])
const zeroRaw = computed(() => [...new Set(zeroRows.value.flatMap(a => a.rawSeconds))].sort((a, b) => a - b))
const zeroShift = computed(() => [...new Set(zeroRows.value.flatMap(a => a.shiftSeconds))].sort((a, b) => a - b))
const modeAudit = computed(() => zeroRows.value.find(a => a.datasetId === 'class_release' && a.canteenId === 'sim-c1'))

const metric = ref<Metric>('queueMeanSeconds')
const metricInfo = computed(() => metrics.find(item => item[0] === metric.value)!)
const measured = (value: number) => metric.value === 'maxSeatRate' ? value * 100 : value
const differenceUnit = computed(() => metric.value === 'maxSeatRate' ? '百分点' : metricInfo.value[2])
const pairRows = computed(() => pairs.value?.pairs.map(pair => ({
  label: `种子 ${pair.seed}`,
  values: [measured(pair.classRelease[metric.value]), measured(pair.staggered[metric.value])],
  note: `差值 ${pair.difference[metric.value] > 0 ? '+' : ''}${fmt(measured(pair.difference[metric.value]))} ${differenceUnit.value}`,
})) ?? [])
const summary = computed(() => pairs.value?.summary[metric.value])
const metricMean = (key: Metric) => pairs.value?.summary[key].difference.mean ?? 0
const reduction = (key: Metric) => {
  const baseline = pairs.value?.summary[key].classRelease.mean ?? 0
  return baseline ? fmt(-100 * metricMean(key) / baseline) : '—'
}
const measuredStats = (row: { mean: number; sd: number | null }) =>
  `${fmt(measured(row.mean))} ± ${row.sd === null ? '—' : fmt(measured(row.sd))}`
</script>

<template>
  <section id="experiments" class="findings" aria-labelledby="experiments-title">
    <div class="findings-heading">
      <h2 id="experiments-title">创新与对照实验</h2>
      <p>{{ simulationDataNotice }} 观察相同条件下，输入人群、观察窗口和到达安排如何改变结果。</p>
    </div>
    <div class="findings-grid">
      <article v-if="networks" class="panel" aria-labelledby="filter-heading">
        <h3 id="filter-heading">预筛选如何改变计算规模</h3>
        <p>以集中下课、{{ canteenName(networks.grades[0]?.canteenId) }}为例，先筛选接触端点，再重新扫描 {{ networks.candidates.length }} 个候选尺度。</p>
        <label>查看指标<select v-model="scopeMetric">
          <option v-for="(label, key) in dimensions" :key="key" :value="key">{{ label[0] }}</option>
        </select></label>
        <ExperimentBars :label="dimensions[scopeMetric][0]" :unit="dimensions[scopeMetric][1]" :rows="gradeRows" />
        <p v-if="gradeInsights">单年级中，{{ scopeLabels[gradeInsights.richest.label] }}有 {{ fmt(gradeInsights.richest.contactRecords) }} 条同年级接触记录，
          {{ scopeLabels[gradeInsights.sparsest.label] }}有 {{ fmt(gradeInsights.sparsest.contactRecords) }} 条。规模随所选人群变化，图表用于比较输入和结构。</p>
        <RouterLink to="/analysis">打开人群演化工作台</RouterLink>
      </article>
      <article v-if="networks" class="panel" aria-labelledby="period-heading">
        <h3 id="period-heading">同一餐段，不同观察尺度</h3>
        <PeriodComparison :data="networks" />
        <RouterLink to="/analysis/comparison">打开多尺度工作台</RouterLink>
      </article>
      <DataStatus v-if="!networks" :status="network?.status === 'error' ? 'error' : network ? 'empty' : 'loading'"
        :message="network?.status === 'error' ? network.message : network ? '暂无已发布的网络实验。' : '正在读取网络实验…'" />

      <article v-if="networks" class="panel" aria-labelledby="node-mode-heading">
        <h3 id="node-mode-heading">保留孤立学生之后</h3>
        <p>两组使用同一场景、食堂、时间范围和尺度。结构指标按 r=32 的每个窗口计算。</p>
        <label>查看指标<select v-model="modeMetric">
          <option v-for="(label, key) in modeLabels" :key="key" :value="key">{{ label[0] }}</option>
        </select></label>
        <ExperimentBars :label="modeLabels[modeMetric][0]" :unit="modeLabels[modeMetric][1]" :rows="modeRows" />
        <ExperimentCurve :series="modeCurves" :interval="networks.sampleIntervalSeconds" />
        <p>完整在场的 {{ zeroRows.length }} 组结果均无正峰。实际相邻距离为 {{ zeroRaw.map(fmt).join('、') }} 秒，
          归一化偏移为 {{ zeroShift.map(fmt).join('、') }} 秒。</p>
        <p v-if="modeAudit">示例中学生瞬时采样在场时长中位数为 {{ fmt(modeAudit.sampledLifetimeSeconds / 60) }} 分钟。
          r={{ modeAudit.windows[0].steps }} 到 r={{ modeAudit.windows.at(-1)!.steps }} 时，平均边数由
          {{ fmt(modeAudit.windows[0].stats.edges.mean) }} 变为 {{ fmt(modeAudit.windows.at(-1)!.stats.edges.mean) }}。
          这些观测支持区分距离曲线与图规模变化，成因仍待验证。</p>
        <details>
          <summary>查看持续时间分布</summary>
          <ExperimentBars label="接触端点（绿）与完整在场（橙）" unit="条" :rows="modeDurations" />
        </details>
      </article>

      <article v-if="pairs && summary" class="panel" aria-labelledby="stagger-heading">
        <h3 id="stagger-heading">五组配对种子的错峰仿真</h3>
        <p>五组仿真中，平均峰值在场从 {{ fmt(pairs.summary.peakPresent.classRelease.mean) }} 人降至
          {{ fmt(pairs.summary.peakPresent.staggered.mean) }} 人（下降 {{ reduction('peakPresent') }}%）。
          平均排队从 {{ fmt(pairs.summary.queueMeanSeconds.classRelease.mean) }} 秒降至
          {{ fmt(pairs.summary.queueMeanSeconds.staggered.mean) }} 秒（下降 {{ reduction('queueMeanSeconds') }}%）。</p>
        <label>查看指标<select v-model="metric">
          <option v-for="[key, label] in metrics" :key="key" :value="key">{{ label }}</option>
        </select></label>
        <ExperimentBars :label="`${metricInfo[1]} · 集中下课（绿）与错峰（橙）`" :unit="metricInfo[2]" :rows="pairRows" />
        <dl class="summary-values">
          <div><dt>集中下课</dt><dd>{{ measuredStats(summary.classRelease) }}</dd></div>
          <div><dt>错峰</dt><dd>{{ measuredStats(summary.staggered) }}</dd></div>
          <div><dt>配对差</dt><dd>{{ measuredStats(summary.difference) }}</dd></div>
        </dl>
        <p>两组的最高占座率均值分别为 {{ fmt(pairs.summary.maxSeatRate.classRelease.mean * 100) }}%
          和 {{ fmt(pairs.summary.maxSeatRate.staggered.mean * 100) }}%。配对统计用均值 ± 样本标准差表示。</p>
        <p>两组的学生、容量和服务参数一致，实际到达路径可以改变选窗与服务耗时。</p>
        <details>
          <summary>查看配对条件与其他场景参考</summary>
          <ul>
            <li v-for="row in pairs.pairs" :key="row.seed">种子 {{ row.seed }} · 错峰 {{ row.shiftedStudents }} 人 ·
              共同完成服务 {{ row.commonCompletedService }} 人，其中改选窗口 {{ row.changedWindows }} 人，服务耗时不同 {{ row.changedServiceSeconds }} 人</li>
            <li v-for="row in pairs.references" :key="row.datasetId">{{ row.datasetId === 'normal_lunch' ? '正常午餐' : '窗口临时关闭' }}
              · 种子 {{ row.seed }} · {{ metricInfo[1] }} {{ fmt(measured(row.metrics[metric])) }} {{ metricInfo[2] }}</li>
          </ul>
        </details>
      </article>
      <DataStatus v-if="!pairs" :status="stagger?.status === 'error' ? 'error' : stagger ? 'empty' : 'loading'"
        :message="stagger?.status === 'error' ? stagger.message : stagger ? '暂无已发布的配对仿真。' : '正在读取配对仿真…'" />
    </div>
  </section>
</template>

<style scoped>
.findings { display: grid; gap: .8rem; }
.findings-heading { background: #e8f0e4; border-radius: 12px; padding: .9rem 1.1rem; }
.findings-heading h2 { font-size: 1.35rem; }
.findings-grid { display: grid; grid-template-columns: repeat(2,minmax(0,1fr)); gap: .8rem; align-items: start; }
.findings-grid .panel { min-width: 0; padding: 1rem; }
h3 { font-size: 22px; margin: 0 0 .35rem; }
p, label, details { font-size: 16px; }
p { margin-bottom: .45rem; }
label { display: inline-flex; flex-wrap: wrap; align-items: center; gap: .4rem; margin-block: .35rem; }
select { min-height: 44px; font: inherit; color: inherit; border: 1px solid #c9d8cb; background: #fffefa; border-radius: 6px; padding: .25rem .4rem; }
.summary-values { display: grid; grid-template-columns: repeat(3,minmax(0,1fr)); gap: .45rem; margin: .6rem 0; }
.summary-values div { background: #eef4ea; border-radius: 6px; padding: .4rem .5rem; font-size: 16px; }
.summary-values dd { margin: 0; font-weight: 650; font-variant-numeric: tabular-nums; }
summary { cursor: pointer; color: #24513c; padding-block: .2rem; font-weight: 600; }
a { font-size: 16px; text-underline-offset: 3px; }
@media (max-width: 920px) { .findings-grid { grid-template-columns: minmax(0,1fr); } }
</style>
