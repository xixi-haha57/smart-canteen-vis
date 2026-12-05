<script setup lang="ts">
defineProps<{ status: 'loading' | 'ready' | 'empty' | 'error'; message: string }>()
</script>

<template>
  <p :role="status === 'error' ? 'alert' : 'status'" :class="['data-status', `data-status--${status}`]">
    {{ message }}
  </p>
</template>
