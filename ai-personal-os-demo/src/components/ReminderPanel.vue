<script setup lang="ts">
import { useWorkspaceGlass } from '../appearance'
import { computed } from 'vue'
import { Bell, Check, ChevronRight } from 'lucide-vue-next'
import { attentionTasks, taskDeadline, useReminderClock } from '../deadlines'
import { imminentRemaining } from '../preferences'
import { day } from '../domain'
import { knowledge } from '../knowledge'
import { homeReminders } from '../navigation'
import { openTask, store } from '../store'

const props = defineProps<{ compact?: boolean }>()
const now = useReminderClock()
const date = computed(() => day(0, now.value))

const reminders = computed(() => attentionTasks(store.tasks, date.value)
  .map(task => ({
    task,
    id: [task.id, task.date, date.value].join(':'),
    deadline: taskDeadline(task, date.value),
  }))
  .filter(item => !props.compact || imminentRemaining(item.task, now.value) === null)
  .filter(item => !knowledge.dismissed.includes(item.id)))

const visible = computed(() => props.compact ? reminders.value.slice(0, 3) : reminders.value)
function dismiss(id: string) {
  knowledge.dismissed = [...knowledge.dismissed.filter(key => key.endsWith(date.value)), id]
}
const glass = useWorkspaceGlass('panel')
</script>

<template>
  <section v-glass="glass" class="ka-panel ka-workspace-glass ka-reminders"
    :class="{ 'ka-reminders-linked': compact }" :id="compact ? homeReminders.hash.slice(1) : undefined"
    :aria-label="compact ? '待办提醒' : '待处理提醒'">
    <RouterLink v-if="compact" class="ka-reminders-open" to="/tasks" aria-label="打开任务管理" />
    <header class="ka-panel-head">
      <span class="ka-icon ka-icon-amber"><Bell :size="17" /></span>
      <div><h2>{{ compact ? '待办提醒' : '待处理提醒' }}</h2><p>{{ reminders.length }} 项待处理</p></div>
      <ChevronRight v-if="compact" class="ka-reminders-chevron" :size="17" aria-hidden="true" />
    </header>
    <ul v-if="visible.length" class="ka-reminder-list">
      <li v-for="{ task, id, deadline } in visible" :key="id" :data-deadline="deadline.level">
        <component :is="compact ? 'div' : 'button'" class="ka-reminder-task" @click="!compact && openTask(task.id)">
          <strong>{{ task.title }}</strong>
          <small><span class="deadline-badge">{{ deadline.label }}</span><time :datetime="task.date">{{ deadline.dateLabel }}</time></small>
        </component>
        <button class="ka-icon-button ka-dismiss" :aria-label="'已读：' + task.title" title="今天已读" @click="dismiss(id)"><Check :size="15" /></button>
      </li>
    </ul>
    <p v-else class="ka-empty">当前没有新的到期提醒。</p>
  </section>
</template>

