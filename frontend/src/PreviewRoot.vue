<script setup lang="ts">
import { computed, defineAsyncComponent, onUnmounted, ref } from 'vue'
import App from './App.vue'
const OverviewPreview = defineAsyncComponent(() => import('./preview/OverviewPreview.vue'))
const OverviewC = defineAsyncComponent(() => import('./preview/OverviewC.vue'))
const hash = ref(location.hash)
const changed = () => { hash.value = location.hash }
window.addEventListener('hashchange', changed)
onUnmounted(() => window.removeEventListener('hashchange', changed))
const direction = computed(() => hash.value === '#preview-a' ? 'a' : hash.value === '#preview-b' ? 'b' : null)
</script>
<template><OverviewC v-if="hash === '#preview-c'" /><OverviewPreview v-else-if="direction" :direction="direction" /><App v-else /></template>
