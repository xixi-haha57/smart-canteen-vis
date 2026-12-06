<script setup lang="ts">
import { Utensils } from '@lucide/vue'
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import { analysisLinks, primaryLinks } from '../router'

const route = useRoute()
const inAnalysis = computed(() => route.path === '/analysis' || route.path.startsWith('/analysis/'))
const shellVariant = computed(() => inAnalysis.value ? 'shell--wide' : undefined)
</script>

<template>
  <header class="site-header">
    <div class="shell header-inner" :class="shellVariant">
      <RouterLink to="/" class="brand" aria-label="食序首页">
        <span class="brand-mark"><Utensils :size="21" aria-hidden="true" /></span>
        <span><strong>食序</strong><small>Smart Canteen Vis</small></span>
      </RouterLink>
      <nav class="nav" aria-label="主导航">
        <RouterLink
          v-for="item in primaryLinks" :key="item.path" :to="item.path"
          :class="{ 'section-active': item.path === '/analysis' && inAnalysis }"
        >{{ item.label }}</RouterLink>
      </nav>
    </div>
  </header>
  <main class="shell main-content" :class="shellVariant">
    <nav v-if="inAnalysis" class="nav subnav" aria-label="人群分析子导航">
      <RouterLink v-for="item in analysisLinks" :key="item.path" :to="item.path">{{ item.label }}</RouterLink>
    </nav>
    <RouterView />
  </main>
  <footer class="site-footer"><div class="shell" :class="shellVariant">让就餐更有序，让等待少一点。</div></footer>
</template>
