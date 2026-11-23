<script setup lang="ts">
import { computed, ref } from 'vue'
import { NDrawer, NDrawerContent, NModal, useDialog, useMessage } from 'naive-ui'
import { Pencil, Plus } from 'lucide-vue-next'
import GoalCard from '../components/GoalCard.vue'
import GoalProgressCard from '../components/GoalProgressCard.vue'
import TaskList from '../components/TaskList.vue'
import { day, type Goal } from '../domain'
import { removeGoal, saveGoal, store } from '../store'

const message = useMessage()
const dialog = useDialog()
const selected = ref('')
const show = ref(false)
const editor = ref(false)
const goal = computed(() => store.goals.find(item => item.id === selected.value))
const draft = ref<Goal>()
const colors = ['#a3c9ff', '#abe0d0', '#c8b1f9', '#f1c788']

function open(id: string) {
  selected.value = id
  show.value = true
}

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
      <div><h1>目标</h1><p>跟踪目标进度和对应任务。</p></div>
      <button class="ka-button ka-primary" @click="edit()"><Plus :size="17" /> 新建目标</button>
    </div>
    <div class="goal-grid"><GoalCard v-for="item in store.goals" :key="item.id" :goal="item" @open="open" /></div>
    <p v-if="!store.goals.length" class="card ka-empty">先创建一个目标，再把任务或知识草案加入其中。</p>

    <NDrawer v-model:show="show" :width="760" style="max-width:100vw">
      <NDrawerContent v-if="goal" :title="goal.name" closable>
        <div class="goal-detail-intro">
          <span class="soft-tag">{{ goal.status }}</span>
          <p>{{ goal.description }}</p><p>截止日期 {{ goal.date }}</p>
          <button class="ka-button" @click="edit(goal); show = false"><Pencil :size="14" /> 编辑目标</button>
          <button class="ka-button" @click="remove(goal.id)">删除目标</button>
        </div>
        <GoalProgressCard :goal="goal" />
        <h3>关联任务</h3>
        <TaskList :tasks="store.tasks.filter(task => task.goalId === goal?.id)" />
      </NDrawerContent>
    </NDrawer>

    <NModal v-model:show="editor" preset="card" title="目标详情" class="ka-dialog">
      <form v-if="draft" class="ka-form" @submit.prevent="save">
        <label>目标名称<input v-model="draft.name" required maxlength="100" /></label>
        <label>完成标准<textarea v-model="draft.description" rows="4" maxlength="2000" /></label>
        <div class="ka-form-grid">
          <label>截止日期<input v-model="draft.date" type="date" required /></label>
          <label>状态<select v-model="draft.status"><option>进行中</option><option>暂停</option><option>已完成</option></select></label>
        </div>
        <div class="ka-form-actions">
          <button type="button" class="ka-button" @click="editor = false">取消</button>
          <button type="submit" class="ka-button ka-primary">保存目标</button>
        </div>
      </form>
    </NModal>
  </div>
</template>

