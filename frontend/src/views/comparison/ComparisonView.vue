<script setup lang="ts">
import { onMounted, onUnmounted, ref } from 'vue'
import DataStatus from '../../components/common/DataStatus.vue'
import SitePlaceholder from '../../components/common/SitePlaceholder.vue'
import ZigzagWorkbench from '../../components/visualization/ZigzagWorkbench.vue'
import { loadManifest } from '../../services/data'

const controller = new AbortController()
const state = ref<'loading' | 'empty' | 'ready' | 'error'>('loading')
const message = ref('正在读取数据清单…')
onMounted(async () => {
  const result = await loadManifest('published', controller.signal)
  if (controller.signal.aborted) return
  state.value = result.status === 'ready' && !result.data.simulation ? 'empty' : result.status
  if (result.status === 'error') message.value = `读取失败 · ${result.message}`
})
onUnmounted(() => controller.abort())
</script>

<template>
  <SitePlaceholder v-if="state === 'empty'" title="多尺度探索" module="多尺度探索" />
  <template v-else>
    <section class="page-heading">
      <h1>多尺度探索</h1>
      <p>在同一校园时刻，对比两种时间跨度下的人群结构。</p>
    </section>
    <ZigzagWorkbench v-if="state === 'ready'" comparison />
    <DataStatus v-else :status="state" :message="message" />
  </template>
</template>
