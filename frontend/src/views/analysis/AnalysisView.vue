<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import DataStatus from '../../components/common/DataStatus.vue'
import SimulationPreview from './SimulationPreview.vue'
import ZigzagPreview from '../../components/visualization/ZigzagPreview.vue'
import { loadManifest, loadTable } from '../../services/data'
import { useAnalysisStore } from '../../stores/analysis'
import type { Manifest } from '../../types/data'

const route = useRoute()
const store = useAnalysisStore()
const mode = computed(() => route.query.data === 'fixture' ? 'fixture' : 'published')
const status = ref<'loading' | 'ready' | 'empty' | 'error'>('loading')
const message = ref('正在读取数据清单…')
const manifest = ref<Manifest>()
const sourceLabels = { fixture: '接口测试样例', synthetic: '仿真数据', 'anonymous-statistics': '真实匿名统计' }

watch(mode, async (value, previousMode, onCleanup) => {
  const controller = new AbortController()
  onCleanup(() => controller.abort())
  status.value = 'loading'
  message.value = '正在读取数据清单…'
  manifest.value = undefined
  if (previousMode !== undefined) store.setDataset(null)
  const result = await loadManifest(value, controller.signal)
  if (controller.signal.aborted) return
  if (result.status !== 'ready') {
    store.setDataset(null)
    status.value = result.status
    message.value = result.status === 'empty' ? '暂无已发布数据集。' : `读取失败 · ${result.message}`
    return
  }
  if (value === 'published') {
    manifest.value = result.data
    store.setDataset({ id: result.data.datasetId, version: result.data.datasetVersion })
    status.value = 'ready'
    message.value = '已读取数据清单。'
    return
  }
  message.value = '正在读取样例数据…'
  const [canteens, contacts] = await Promise.all([
    loadTable(result.data, 'canteens', controller.signal),
    loadTable(result.data, 'contacts', controller.signal),
  ])
  if (controller.signal.aborted) return
  if (canteens.status !== 'ready' || contacts.status === 'error') {
    store.setDataset(null)
    status.value = 'error'
    message.value = '样例数据不完整或读取失败。'
    return
  }
  manifest.value = result.data
  store.setDataset({ id: result.data.datasetId, version: result.data.datasetVersion })
  status.value = 'ready'
  const contactSummary = contacts.status === 'ready'
    ? `包含 ${contacts.data.rows.length} 条接触记录。`
    : '当前样例没有接触记录。'
  message.value = `已读取 ${canteens.data.rows.length} 个样例食堂。${contactSummary}`
}, { immediate: true })
</script>

<template>
  <section class="page-heading">
    <h1>人群演化</h1>
    <p>查看就餐人群关系如何随时间变化。</p>
  </section>
  <SimulationPreview v-if="manifest?.simulation" :initial="manifest" />
  <ZigzagPreview v-if="manifest?.simulation" />
  <div class="analysis-grid">
    <section class="panel chart-panel" aria-labelledby="chart-heading">
      <h2 id="chart-heading">人群演化图</h2>
      <div class="chart-placeholder"><strong>待开发</strong><span>人群演化图与人群关系图将在后续阶段接入。</span></div>
    </section>
    <section class="panel" aria-labelledby="data-heading">
      <h2 id="data-heading">数据来源</h2>
      <dl v-if="manifest && !manifest.simulation" class="data-meta">
        <dt>来源类型</dt><dd>{{ sourceLabels[manifest.source] }}</dd>
        <dt>数据版本</dt><dd>{{ manifest.datasetVersion }}</dd>
        <dt>采样间隔</dt><dd>{{ manifest.sampleIntervalSeconds }} 秒</dd>
      </dl>
      <DataStatus :status="status" :message="message" />
      <RouterLink v-if="mode === 'published'" class="button" :to="{ query: { data: 'fixture' } }">加载接口测试样例</RouterLink>
      <RouterLink v-else class="button" :to="{ query: {} }">返回发布数据</RouterLink>
    </section>
  </div>
</template>
