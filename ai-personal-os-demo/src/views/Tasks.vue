<script setup lang="ts">
import { ref, computed } from 'vue'
import { NInput, NSelect } from 'naive-ui'
import { Search, Plus, ListFilter, Clock3, ChevronLeft } from 'lucide-vue-next'
import TaskList from '../components/TaskList.vue'
import { store, openTask } from '../store'
import { statusLabel } from '../domain'
import { attentionTasks, useCalendarDate } from '../deadlines'
import { homeReminders } from '../navigation'

const q = ref('')
const status = ref<string | null>(null)
const priority = ref<string | null>(null)
const goal = ref<string | null>(null)
const group = ref('none')
const today = useCalendarDate()
const filtered = computed(() => store.tasks.filter(task => task.title.includes(q.value)
  && (!status.value || task.status === status.value)
  && (!priority.value || task.priority === priority.value)
  && (!goal.value || task.goalId === goal.value)))
const urgent = computed(() => group.value === 'none' ? attentionTasks(filtered.value, today.value) : [])
const groups = computed(() => {
  if (group.value === 'none') {
    const pinned = new Set(urgent.value.map(task => task.id))
    return [{ name: '全部任务', tasks: filtered.value.filter(task => !pinned.has(task.id)) }]
  }
  const labels = group.value === 'status'
    ? Object.entries(statusLabel).map(([id, name]) => ({ id, name }))
    : store.goals
  return labels.map(({ id, name }) => ({
    name, tasks: filtered.value.filter(task => (group.value === 'status' ? task.status : task.goalId) === id),
  })).filter(section => section.tasks.length)
})

function clearFilters() {
  q.value = ''
  status.value = priority.value = goal.value = null
  group.value = 'none'
}
</script>

<template>
  <div class="ka-page">
  <RouterLink class="ka-tasks-back" :to="homeReminders" replace><ChevronLeft :size="16" />待办提醒</RouterLink>
  <div class="page-title">
    <div><h1>任务管理 <span>{{ store.tasks.length }}</span></h1><p>查看、筛选和更新所有任务。</p></div>
    <button class="primary" @click="openTask()"><Plus :size="16" />新建任务</button>
  </div>
  <section class="card">
    <div class="filters">
      <NInput v-model:value="q" placeholder="搜索任务名称" clearable style="width: 240px"><template #prefix><Search :size="15" /></template></NInput>
      <NSelect v-model:value="status" clearable placeholder="全部状态" :options="Object.entries(statusLabel).map(([value, label]) => ({ label, value }))" />
      <NSelect v-model:value="priority" clearable placeholder="全部优先级" :options="['高', '中', '低'].map(value => ({ label: value + '优先级', value }))" />
      <NSelect v-model:value="goal" clearable placeholder="全部目标" :options="store.goals.map(goal => ({ label: goal.name, value: goal.id }))" />
      <NSelect v-model:value="group" :options="[{ label: '到期优先', value: 'none' }, { label: '按状态分组', value: 'status' }, { label: '按目标分组', value: 'goal' }]" />
    </div>
    <div class="list-summary"><ListFilter :size="14" />显示 {{ filtered.length }} 项任务 <button @click="clearFilters">清除筛选</button></div>
    <Transition name="deadline-panel" appear>
      <section v-if="urgent.length" class="deadline-focus" aria-labelledby="deadline-focus">
        <h2 id="deadline-focus" class="deadline-focus-title"><Clock3 :size="15" />需要关注 <small>{{ urgent.length }} 项</small></h2>
        <TaskList :tasks="urgent" :today="today" compact animate />
      </section>
    </Transition>
    <div v-for="section in groups" v-show="!urgent.length || section.tasks.length" :key="section.name" class="deadline-remainder">
      <div v-if="group !== 'none'" class="group-label">{{ section.name }} · {{ section.tasks.length }}</div>
      <h2 v-else-if="urgent.length && section.tasks.length" class="deadline-focus-title">其他任务</h2>
      <TaskList :tasks="section.tasks" :today="today" />
    </div>
    <TaskList v-if="!groups.length" :tasks="[]" :today="today" />
  </section>
  <p class="helper">点击任务名称查看详情 · 点击左侧圆圈确认完成 · 缩进表示二级任务</p>
  </div>
</template>
