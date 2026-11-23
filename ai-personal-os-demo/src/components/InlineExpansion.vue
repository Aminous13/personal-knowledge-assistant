<script setup lang="ts">
defineProps<{ open: boolean; id: string }>()
</script>

<template>
  <div :id="id" class="ka-inline-expansion" :class="{ 'is-open': open }" :inert="!open">
    <div class="ka-inline-expansion-inner"><slot /></div>
  </div>
</template>
