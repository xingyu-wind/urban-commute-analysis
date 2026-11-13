<script setup lang="ts">
import { computed, onUnmounted, ref } from 'vue'
import App from './App.vue'
import OverviewPreview from './preview/OverviewPreview.vue'
import OverviewC from './preview/OverviewC.vue'
const hash = ref(location.hash)
const changed = () => { hash.value = location.hash }
window.addEventListener('hashchange', changed)
onUnmounted(() => window.removeEventListener('hashchange', changed))
const direction = computed(() => hash.value === '#preview-a' ? 'a' : hash.value === '#preview-b' ? 'b' : null)
</script>
<template><OverviewC v-if="hash === '#preview-c'" /><OverviewPreview v-else-if="direction" :direction="direction" /><App v-else /></template>
