<script setup lang="ts">
import { ref, watch, computed } from 'vue'
import { NDrawer, NDrawerContent, NInput, NInputNumber, NSelect, NButton, useMessage, useDialog } from 'naive-ui'
import { Target, GitBranch, CalendarDays, Clock3, Bell } from 'lucide-vue-next'
import { store, saveTask, removeTask } from '../store'
import { knowledge } from '../knowledge'
import { day, statusLabel, type Task, type Status } from '../domain'

const form = ref<Task>()
const message = useMessage()
const dialog = useDialog()
watch(() => [store.drawer, store.selectedId], () => {
  if (!store.drawer) return
  form.value = { ...(store.tasks.find(task => task.id === store.selectedId) ?? {
    id: crypto.randomUUID(), title: '', goalId: store.goals[0]?.id ?? '', status: 'todo' as Status,
    priority: '中', date: store.createDate, hours: 1, description: '',
  }) }
})
const parents = computed(() => store.tasks.filter(task =>
  !task.parentId && task.id !== form.value?.id && task.goalId === form.value?.goalId,
).map(task => ({ label: task.title, value: task.id })))
const dependencies = computed(() => store.tasks.filter(task => task.id !== form.value?.id)
  .map(task => ({ label: task.title, value: task.id })))
const children = computed(() => store.tasks.filter(task => task.parentId === form.value?.id))

function commit() {
  if (!form.value) return
  try {
    saveTask({ ...form.value, dueTime: form.value.dueTime || undefined, remindAt: form.value.remindAt || undefined })
    message.success('任务已保存')
    store.drawer = false
  } catch (error) { message.error((error as Error).message) }
}
function save() {
  const before = store.tasks.find(task => task.id === form.value?.id)
  if (form.value?.status === 'done' && before?.status !== 'done') {
    dialog.info({ title: '确认完成任务？', content: form.value.title, positiveText: '确认完成', negativeText: '暂不完成', onPositiveClick: commit })
  } else commit()
}
function remove() {
  if (!form.value) return
  const id = form.value.id
  dialog.warning({
    title: '删除这项任务？', content: form.value.title, positiveText: '删除任务', negativeText: '取消',
    onPositiveClick: () => {
      try { removeTask(id); message.success('任务已删除') }
      catch (error) { message.error((error as Error).message); return false }
    },
  })
}
</script>

<template>
  <NDrawer v-model:show="store.drawer" :width="440" style="max-width:100vw" placement="right" :auto-focus="true">
    <NDrawerContent :title="store.selectedId ? '任务详情' : '创建任务'" closable>
      <template v-if="form">
        <div class="drawer-eyebrow">{{ store.selectedId ? '任务详情' : '新任务' }}<span>保存到当前设备</span></div>
        <p v-if="!store.goals.length" class="ka-error">请先<RouterLink to="/goals" @click="store.drawer = false">创建目标</RouterLink>，再为目标添加任务。</p>
        <label class="field-label" for="task-title">任务标题</label>
        <NInput id="task-title" v-model:value="form.title" placeholder="输入任务标题" size="large" :maxlength="200" />
        <label class="field-label">任务说明</label>
        <NInput v-model:value="form.description" type="textarea" :rows="4" :maxlength="4000" placeholder="补充完成标准、想法或阻塞原因…" />
        <div class="drawer-fields">
          <label>状态</label><NSelect v-model:value="form.status" :options="Object.entries(statusLabel).map(([value, label]) => ({ label, value }))" />
          <label>优先级</label><NSelect v-model:value="form.priority" :options="['高', '中', '低'].map(value => ({ label: value, value }))" />
          <label><Target :size="14" />所属目标</label><NSelect v-model:value="form.goalId" :options="store.goals.map(goal => ({ label: goal.name, value: goal.id }))" @update:value="form.parentId = undefined" />
          <label><CalendarDays :size="14" />截止日期</label><input v-model="form.date" aria-label="截止日期" type="date" />
          <label><Clock3 :size="14" />截止时间</label><input v-model="form.dueTime" aria-label="截止时间" type="time" />
          <label><Bell :size="14" />提醒时间</label><input v-model="form.remindAt" aria-label="提醒时间" type="datetime-local" />
          <label>预计工时</label><NInputNumber v-model:value="form.hours" :min="0.25" :max="24" :step="0.25"><template #suffix>小时</template></NInputNumber>
          <label><GitBranch :size="14" />父任务</label><NSelect v-model:value="form.parentId" clearable placeholder="一级任务（无父任务）" :options="parents" />
          <label>依赖任务</label><NSelect v-model:value="form.dependsOn" clearable placeholder="无依赖" :options="dependencies" />
        </div>
        <div class="drawer-note">截止时间留空时按当天 24:00 计算。设置提醒时间后，可在设置页开启系统通知。任务最多两级，完成父任务前须完成子任务和依赖任务。</div>
        <button v-if="form.remindAt" class="ka-button" @click="form.remindAt = undefined">移除提醒时间</button>
        <div v-if="form.sourceIds?.length" class="child-links">
          <h3>参考资料</h3><div class="ka-related-links"><RouterLink v-for="id in form.sourceIds" :key="id" :to="{ path: '/library', query: { source: id } }" @click="store.drawer = false">{{ knowledge.sources.find(source => source.id === id)?.title ?? '资料已删除' }}</RouterLink></div>
        </div>
        <div v-if="children.length" class="child-links"><h3>关联子任务</h3><button v-for="task in children" :key="task.id" @click="store.selectedId = task.id">{{ task.title }} →</button></div>
      </template>
      <template #footer>
        <NButton v-if="store.selectedId" type="error" quaternary @click="remove">删除</NButton>
        <NButton @click="store.drawer = false">取消</NButton><NButton type="primary" :disabled="!store.goals.length" @click="save">保存任务</NButton>
      </template>
    </NDrawerContent>
  </NDrawer>
</template>
