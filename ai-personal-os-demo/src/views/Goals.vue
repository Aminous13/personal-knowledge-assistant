<script setup lang="ts">
import { computed, nextTick, onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { NSelect, NDrawer, NDrawerContent, NModal, useDialog, useMessage } from 'naive-ui'
import { Pencil, Plus, Sparkles } from 'lucide-vue-next'
import PlanningProposalReview from '../components/PlanningProposalReview.vue'
import GoalCard from '../components/GoalCard.vue'
import GoalProgressCard from '../components/GoalProgressCard.vue'
import TaskList from '../components/TaskList.vue'
import { day, type Goal } from '../domain'
import { removeGoal, saveGoal, store } from '../store'

const message = useMessage()
const dialog = useDialog()
const selected = ref('')
const route=useRoute()
const mounted=ref(false)
const detailTab=ref<'tasks'|'planning'>('tasks')
const show = ref(false)
const editor = ref(false)
const goal = computed(() => store.goals.find(item => item.id === selected.value))
const draft = ref<Goal>()
const colors = ['#a3c9ff', '#abe0d0', '#c8b1f9', '#f1c788']

function open(id: string) {
  selected.value = id
  detailTab.value='tasks'
  show.value = true
}
onMounted(()=>{mounted.value=true})
watch([()=>route.query.goal,()=>route.query.view,mounted],([id,view,ready])=>{
  if(!ready)return
  if(typeof id==='string' && store.goals.some(goal=>goal.id===id)){
    selected.value=id;detailTab.value=view==='planning'?'planning':'tasks';show.value=true
  }else if(view==='planning')void nextTick(()=>document.getElementById('goal-planning')?.scrollIntoView({block:'start',behavior:matchMedia('(prefers-reduced-motion: reduce)').matches?'auto':'smooth'}))
},{immediate:true})
watch(goal,value=>{if(!value)show.value=false})

function edit(source?: Goal) {
  draft.value = source ? { ...source } : {
    id: crypto.randomUUID(), name: '', description: '', color: colors[store.goals.length % colors.length]!,
    date: day(14), status: '进行中',
  }
  editor.value = true
}

function save() {
  if (!draft.value?.name.trim() || !draft.value.date) return
  try {
    saveGoal(draft.value)
    editor.value = false
    message.success('目标已保存')
  } catch (error) { message.error((error as Error).message) }
}
function remove(id: string) {
  dialog.warning({
    title: '删除这个目标？', content: '删除前请先转移或删除此目标下的全部任务。',
    positiveText: '删除目标', negativeText: '取消',
    onPositiveClick: () => {
      try { removeGoal(id); show.value = false; message.success('目标已删除') }
      catch (error) { message.error((error as Error).message); return false }
    },
  })
}
</script>

<template>
  <div class="ka-page">
    <div class="ka-library-title">
      <div><h1>目标与规划</h1><p>确定目标，用 AI 拆解行动，再审核安排到任务和日程。</p></div>
      <button class="ka-button ka-primary" @click="edit()"><Plus :size="17" /> 新建目标</button>
    </div>
    <div class="goal-grid"><GoalCard v-for="item in store.goals" :key="item.id" :goal="item" @open="open" /></div>
    <p v-if="!store.goals.length" class="card ka-empty">先创建一个目标，再把任务或知识草案加入其中。</p>
    <section id="goal-planning" class="ka-goal-planning"><PlanningProposalReview /></section>

    <NDrawer v-model:show="show" :width="900" style="max-width:100vw">
      <NDrawerContent v-if="goal" :title="goal.name" closable class="ka-goal-detail">
        <div class="goal-detail-intro">
          <span class="soft-tag">{{ goal.status }}</span>
          <p>{{ goal.description }}</p><p>截止日期 {{ goal.date }}</p>
          <button class="ka-button" @click="edit(goal); show = false"><Pencil :size="14" /> 编辑目标</button>
          <button class="ka-button" @click="detailTab='planning'"><Sparkles :size="14" /> AI 规划</button>
          <button class="ka-button" @click="remove(goal.id)">删除目标</button>
        </div>
        <GoalProgressCard :goal="goal" />
        <div class="ka-goal-tabs" role="group" aria-label="目标详情视图"><button :aria-pressed="detailTab==='tasks'" @click="detailTab='tasks'">关联任务</button><button :aria-pressed="detailTab==='planning'" @click="detailTab='planning'">AI 规划与审核</button></div>
        <Transition name="ka-reveal" mode="out-in"><div v-if="detailTab==='tasks'" key="tasks"><TaskList :tasks="store.tasks.filter(task => task.goalId === goal?.id)" /></div><PlanningProposalReview v-else :key="goal.id" :goal-id="goal.id" /></Transition>
      </NDrawerContent>
    </NDrawer>

    <NModal transform-origin="mouse" v-model:show="editor" preset="card" title="目标详情" class="ka-dialog">
      <form v-if="draft" class="ka-form" @submit.prevent="save">
        <label>目标名称<input v-model="draft.name" required maxlength="100" /></label>
        <label>完成标准<textarea v-model="draft.description" rows="4" maxlength="2000" /></label>
        <div class="ka-form-grid">
          <label>截止日期<input v-model="draft.date" type="date" required /></label>
          <label>状态<NSelect v-model:value="draft.status" aria-label="目标状态" :options="['进行中','暂停','已完成'].map(value => ({label:value,value}))" /></label>
        </div>
        <div class="ka-form-actions">
          <button type="button" class="ka-button" @click="editor = false">取消</button>
          <button type="submit" class="ka-button ka-primary">保存目标</button>
        </div>
      </form>
    </NModal>
  </div>
</template>

<style>
.ka-goal-planning { margin-top:8px;padding-top:22px;border-top:1px solid var(--ka-rim);scroll-margin-top:90px;min-width:0; }
.ka-goal-tabs { display:flex;gap:4px;border-bottom:1px solid var(--ka-rim);margin:20px 0;padding-bottom:8px; }
.ka-goal-tabs button { padding:9px 13px;border-radius:8px;color:var(--ka-muted); }
.ka-goal-tabs button[aria-pressed=true] { color:var(--ka-ink);background:var(--secondary-field-fill);border:1px solid var(--ka-rim); }
.ka-goal-detail .planning-layout { grid-template-columns:minmax(0,1fr); }
.ka-goal-detail .review-aside { order:-1; }
.ka-goal-detail .review-aside .card { margin:0; }
.ka-goal-detail .review-count { display:inline-flex;gap:8px;align-items:baseline; }
.ka-goal-detail .proposal-tabs { flex-wrap:wrap; }
.ka-goal-detail .goal-detail-intro .ka-button { margin:6px 8px 0 0; }
html:is([data-theme='paper'],[data-theme='bold']) .n-drawer :is(.ka-primary,.primary) { background:var(--theme-button);color:var(--theme-button-ink)!important;border-color:var(--theme-line); }
</style>

