<script setup lang="ts">
import { computed } from 'vue'
import symbols from '../assets/nexio-icons.json'

const props = withDefaults(defineProps<{ name: keyof typeof symbols; size?: number; selected?: boolean }>(), { size: 20, selected: false })
const symbol = computed(() => symbols[props.name])
// Retain the reference icon's exact silhouette, including the calendar whose
// outer contour follows its first (header-line) subpath.
const selectionFill = computed(() => {
  if (!['album', 'notes', 'favorites', 'weeks', 'alarm', 'settings'].includes(props.name)) return undefined
  return symbol.value.path.split(/(?<=Z)\s*(?=M)/)[props.name === 'weeks' ? 1 : 0]
})
</script>

<template>
  <svg :width="size" :height="size" :viewBox="symbol.viewBox" aria-hidden="true" focusable="false" fill="currentColor"
    :class="{ 'ka-icon-selected': selected }">
    <g class="ka-icon-form">
      <path v-if="selectionFill" class="ka-icon-selection-fill" :d="selectionFill" :transform="symbol.flip || undefined" />
      <path :d="symbol.path" :transform="symbol.flip || undefined" :fill-rule="symbol.evenOdd ? 'evenodd' : 'nonzero'" />
    </g>
  </svg>
</template>

<style scoped>
.ka-icon-form { transform-box:fill-box; transform-origin:center; transition:transform var(--ui-open,320ms) var(--ui-ease,ease); }
.ka-icon-selection-fill { opacity:0; transition:opacity var(--ui-close,230ms) var(--ui-ease,ease); }
.ka-icon-selected .ka-icon-form { transform:scale(1.1); }
.ka-icon-selected .ka-icon-selection-fill { opacity:.28; }
@media(prefers-reduced-motion:reduce) {
  .ka-icon-form,.ka-icon-selection-fill { transition:none; }
}
</style>

