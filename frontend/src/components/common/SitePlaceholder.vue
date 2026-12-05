<script setup lang="ts">
defineProps<{ title: string; module: string }>()
</script>

<template>
  <section class="page-heading"><h1>{{ title }}</h1></section>
  <section class="panel">
    <h2>待开发</h2>
    <p>{{ module }}模块已预留页面入口。</p>
    <RouterLink v-if="module === '首页'" class="button" to="/analysis">进入人群分析</RouterLink>
  </section>
</template>
