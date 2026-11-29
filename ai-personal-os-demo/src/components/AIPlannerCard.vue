<script setup lang="ts">
import { computed } from 'vue';
import { FileText, ArrowRight, CalendarClock } from 'lucide-vue-next';
import { store } from '../store';
import { day } from '../domain';
const pending = computed(() => store.proposals.filter(p => p.decision === 'pending').length);
const risk = computed(() => store.tasks.filter(t => t.date < day() && !['done', 'cancelled'].includes(t.status)).length);
const suggestion = computed(() => store.proposals.find(p => p.decision === 'pending' && p.type === '调期'));
</script>
<template>
  <section class="card ai-card">
    <div class="ai-heading"><FileText :size="17" /><h2>AI 规划助手</h2></div>
    <div class="ai-overview"><div><strong>{{ pending }}</strong><span>待审核建议</span></div><div><strong>{{ risk }}</strong><span>延期风险任务</span></div></div>
    <p>{{ pending ? '草案已准备好，可逐项查看变更。' : '当前没有待审核建议，可生成新的规划草案。' }}</p>
    <RouterLink :to="{path:'/goals',query:{view:'planning'}}" class="secondary">审阅草案 <ArrowRight :size="15" /></RouterLink>
    <div v-if="suggestion" class="ai-suggestion"><CalendarClock :size="15" /><div><strong>排期建议</strong><p>{{ suggestion.reason }}</p><RouterLink :to="{path:'/goals',query:{view:'planning'}}">查看变更详情 <ArrowRight :size="12" /></RouterLink></div></div>
    <small class="ai-footnote">确认应用后，才会更新正式任务。</small>
  </section>
</template>
