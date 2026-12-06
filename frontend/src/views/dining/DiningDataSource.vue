<script setup lang="ts">
import { Database, FlaskConical } from '@lucide/vue'
import DataStatus from '../../components/common/DataStatus.vue'
import type { LoadResult } from '../../services/data'
import type { Manifest } from '../../types/data'
import { formatDate, formatSample, lastSample, sourceLabels } from './data'

defineProps<{
  result: LoadResult<Manifest> | { status: 'loading' }
}>()

defineEmits<{ retry: [] }>()
</script>

<template>
  <section class="panel dining-source" aria-label="数据来源">
    <div v-if="result.status === 'ready'" class="source-info">
      <span class="source-label" :class="{ 'sample-label': result.data.source === 'fixture' }">
        <FlaskConical v-if="result.data.source === 'fixture'" :size="17" aria-hidden="true" />
        <Database v-else :size="17" aria-hidden="true" />
        {{ sourceLabels[result.data.source] }}
      </span>
      <span class="source-range">
        <template v-if="result.data.startTime.slice(0, 10) === result.data.endTime.slice(0, 10)">
          {{ formatDate(Date.parse(result.data.startTime)) }}
        </template>
        {{ formatSample(result.data, 0) }}–{{ formatSample(result.data, lastSample(result.data)) }}
        <small>校园时间</small>
      </span>
    </div>
    <DataStatus v-else-if="result.status === 'loading'" status="loading" message="正在读取数据…" />
    <DataStatus v-else-if="result.status === 'empty'" status="empty" message="暂无可用数据。" />
    <DataStatus v-else status="error" :message="`读取数据失败 · ${result.message}`" />

    <button v-if="result.status === 'error'" type="button" class="dining-secondary" @click="$emit('retry')">重试</button>
  </section>
</template>

<style scoped>
.dining-source {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-1) var(--space-2);
  padding: .65rem var(--space-2);
}

.source-info,
.source-label {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--space-1);
}

.source-info { color: var(--muted); font-size: .875rem; }
.source-label { color: var(--forest); font-weight: 700; }
.sample-label { background: #f8e8d5; padding: .15rem .5rem; border-radius: .5rem; }
.source-range small { margin-inline-start: .25rem; }
.dining-source .data-status { margin: 0; }
</style>
