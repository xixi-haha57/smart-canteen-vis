<script setup lang="ts">
import { computed } from 'vue'

const props = defineProps<{
  label: string
  unit: string
  rows: { label: string; values: number[]; note?: string }[]
  colors?: string[]
}>()
const maximum = computed(() => Math.max(1, ...props.rows.flatMap(row => row.values)))
const palette = ['#4d9773', '#c28750']
const number = new Intl.NumberFormat('zh-CN', { maximumFractionDigits: 2 })
</script>

<template>
  <figure :aria-label="label" class="range-chart">
    <figcaption>{{ label }} <small>（{{ unit }}）</small></figcaption>
    <div v-for="row in rows" :key="row.label" class="range-row">
      <span>{{ row.label }}</span>
      <div class="series">
        <div v-for="(value, i) in row.values" :key="i" class="series-row">
          <span class="track"><i :style="{ inlineSize: `${value / maximum * 100}%`, background: colors?.[i] ?? palette[i] }" /></span>
          <b>{{ number.format(value) }}</b>
        </div>
      </div>
      <small v-if="row.note" class="note">{{ row.note }}</small>
    </div>
  </figure>
</template>

<style scoped>
figure { margin: .5rem 0 .8rem; }
figcaption { font-weight: 650; font-size: .9rem; margin-bottom: .3rem; }
small { color: #52695d; font-weight: 400; }
.range-row { display: grid; grid-template-columns: minmax(4.25rem, 22%) minmax(0, 1fr);
  align-items: center; gap: 0 .65rem; padding-block: .24rem; font-size: .79rem; }
.series { display: grid; gap: .18rem; }
.series-row { display: grid; grid-template-columns: minmax(0, 1fr) minmax(3.8rem, auto); align-items: center; gap: .45rem; }
.series-row b { text-align: end; font-variant-numeric: tabular-nums; }
.track { min-width: 0; block-size: .55rem; background: #edf2e9; border-radius: 3px; }
i { display: block; block-size: 100%; border-radius: inherit; }
.note { grid-column: 2; justify-self: end; }
</style>
