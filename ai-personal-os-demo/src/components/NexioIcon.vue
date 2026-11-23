<script setup lang="ts">
import { computed } from 'vue'
import symbols from '../assets/nexio-icons.json'

const props = withDefaults(defineProps<{ name: keyof typeof symbols; size?: number }>(), { size: 20 })
const symbol = computed(() => symbols[props.name])
</script>

<template>
  <svg :width="size" :height="size" :viewBox="symbol.viewBox" aria-hidden="true" focusable="false" fill="currentColor">
    <path :d="symbol.path" :transform="symbol.flip || undefined" :fill-rule="symbol.evenOdd ? 'evenodd' : 'nonzero'" />
  </svg>
</template>

