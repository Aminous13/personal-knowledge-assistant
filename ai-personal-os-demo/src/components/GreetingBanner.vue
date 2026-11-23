<script setup lang="ts">
import { ref, computed } from 'vue';
import { RefreshCw, CalendarDays } from 'lucide-vue-next';
import { store } from '../store';
import { greeting } from '../greetings';
const text = ref(greeting(store.tasks));
const date = computed(() => new Date().toLocaleDateString('zh-CN', { month: 'long', day: 'numeric', weekday: 'long' }));
</script>
<template>
  <section class="greeting">
    <div><h1>今天</h1><div class="greeting-line"><p data-testid="greeting">{{ text }}</p><button @click="text = greeting(store.tasks, true)" title="换一句"><RefreshCw :size="13" />换一句</button></div></div>
    <span class="greeting-date"><CalendarDays :size="15" />{{ date }}</span>
  </section>
</template>
