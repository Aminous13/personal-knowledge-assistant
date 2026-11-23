<script setup lang="ts">
import { computed } from 'vue'
import { Check, Clock3, Flag, CornerDownRight } from 'lucide-vue-next'
import { NEmpty, useDialog, useMessage } from 'naive-ui'
import { store, openTask, saveTask } from '../store'
import { day, statusLabel, type Task } from '../domain'
import { taskDeadline } from '../deadlines'

const props = defineProps<{ tasks: Task[]; compact?: boolean; today?: string; animate?: boolean }>()
const dialog = useDialog()
const message = useMessage()
const rows = computed(() => {
  const date = props.today ?? day()
  return props.tasks.map(task => ({ task, deadline: taskDeadline(task, date) }))
})

function complete(task: Task) {
  if (task.status === 'done') {
    openTask(task.id)
    return
  }
  dialog.info({
    title: '确认完成任务？',
    content: task.title,
    positiveText: '确认完成',
    negativeText: '暂不完成',
    onPositiveClick: () => {
      try {
        saveTask({ ...task, status: 'done' })
        message.success('任务已完成')
      } catch (error) {
        message.error((error as Error).message)
      }
    },
  })
}
</script>

<template>
  <div class="task-list">
    <div v-if="!compact" class="task-columns">
      <span>任务名称</span><span>状态</span><span>优先级</span><span>截止日期</span><span>工时</span>
    </div>
    <TransitionGroup tag="div" class="task-rows" name="deadline-row" :css="animate">
      <div v-for="{ task, deadline } in rows" :key="task.id" class="task-row"
        :class="{ child: task.parentId, finished: task.status === 'done' }" :data-deadline="deadline.level">
        <div class="task-name">
          <button class="task-check" :class="task.status" :aria-label="'完成 ' + task.title" @click.stop="complete(task)">
            <Check v-if="task.status === 'done'" :size="12" />
          </button>
          <button class="task-title" @click="openTask(task.id)">
            <span><CornerDownRight v-if="task.parentId" :size="13" />{{ task.title }}</span>
            <small><i :style="{ background: store.goals.find(goal => goal.id === task.goalId)?.color }"></i>{{ store.goals.find(goal => goal.id === task.goalId)?.name }}</small>
            <small class="task-date-mobile">
              <time :datetime="task.date" :class="{ 'deadline-badge': deadline.level !== 'normal' }">{{ deadline.label }}</time>
            </small>
          </button>
        </div>
        <button class="status-pill" :class="task.status" @click="openTask(task.id)"><i></i>{{ statusLabel[task.status] }}</button>
        <span class="priority" :class="{ high: task.priority === '高' }"><Flag :size="12" />{{ task.priority }}</span>
        <span class="due">
          <time :datetime="task.date" :title="task.date" :class="{ 'deadline-badge': deadline.level !== 'normal' }">{{ deadline.label }}</time>
        </span>
        <span class="hours"><Clock3 :size="12" />{{ task.hours }}h</span>
      </div>
    </TransitionGroup>
    <NEmpty v-if="!tasks.length" description="这里暂时没有任务。换个筛选条件，或创建第一项任务。" class="empty" />
  </div>
</template>
