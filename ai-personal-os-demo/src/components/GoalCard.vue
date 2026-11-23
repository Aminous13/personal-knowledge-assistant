<script setup lang="ts">
import { computed } from 'vue';
import { ArrowUpRight, Circle } from 'lucide-vue-next';
import GoalProgressCard from './GoalProgressCard.vue';
import { store } from '../store';
import type { Goal } from '../domain';
import { useWorkspaceGlass } from '../appearance';
const glass = useWorkspaceGlass('panel');
const props = defineProps<{ goal: Goal }>();
defineEmits<{ open: [id: string] }>();
const next = computed(() => store.tasks.filter(t => t.goalId === props.goal.id && !['done', 'cancelled'].includes(t.status)).slice().sort((a, b) => a.date.localeCompare(b.date))[0]);
</script>
<template>
  <button v-glass="glass" class="card goal-card ka-workspace-glass" @click="$emit('open', goal.id)">
    <div class="goal-card-top"><span><i :style="{ background: goal.color }" />{{ goal.status }}</span><ArrowUpRight :size="16" /></div>
    <h2>{{ goal.name }}</h2><p>{{ goal.description }}</p>
    <GoalProgressCard :goal="goal" />
    <div class="goal-next"><small>下一项任务</small><span v-if="next"><Circle :size="13" />{{ next.title }}</span><span v-else>{{ store.tasks.some(task => task.goalId === goal.id) ? '所有关联任务已完成' : '还没有关联任务' }}</span></div>
  </button>
</template>
