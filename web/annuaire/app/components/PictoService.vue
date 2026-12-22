<script setup lang="ts">
defineProps<{ code: string }>()
</script>

<template>
  <svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path :d="DESSINS[code]" /></svg>
</template>
