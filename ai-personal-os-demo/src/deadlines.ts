import { computed, onMounted, onUnmounted, ref } from 'vue'
import { day, taskDueAt, type Task } from './domain'

export function useCalendarDate() {
  const now = useReminderClock()
  return computed(() => day(0, now.value))
}

export function useReminderClock() {
  const now = ref(new Date())
  const refresh = () => { now.value = new Date() }
  let timer: ReturnType<typeof setInterval>
  onMounted(() => {
    timer = setInterval(refresh, 30_000)
    window.addEventListener('focus', refresh)
  })
  onUnmounted(() => {
    clearInterval(timer)
    window.removeEventListener('focus', refresh)
  })
  return now
}

export function remainingTaskTime(task: Task, now: Date) {
  if (task.status === 'done' || task.status === 'cancelled') return null
  const remaining = taskDueAt(task).getTime() - now.getTime()
  if (!Number.isFinite(remaining) || remaining <= 0 || remaining >= 86_400_000) return null
  return remaining
}

export function taskDeadline(task: Task, today: string, now = new Date()) {
  const dateLabel = task.date.slice(5).replace('-', '/') + (task.dueTime ? ' ' + task.dueTime : '')
  const days = (Date.parse(task.date) - Date.parse(today)) / 86_400_000
  if (task.status !== 'done' && task.status !== 'cancelled') {
    if (days < 0) return { level: 'overdue', label: `已逾期 ${-days} 天`, dateLabel } as const
    if (days === 0 && task.dueTime && day(0, now) === today && taskDueAt(task).getTime() <= now.getTime()) return { level: 'overdue', label: '已逾期', dateLabel } as const
    if (days === 0) return { level: 'today', label: '今天到期', dateLabel } as const
    if (days === 1) return { level: 'tomorrow', label: '明天到期', dateLabel } as const
  }
  return { level: 'normal', label: dateLabel, dateLabel } as const
}

export function attentionTasks(tasks: Task[], today: string) {
  return tasks.filter(task => taskDeadline(task, today).level !== 'normal')
    .sort((a, b) => a.date.localeCompare(b.date))
}
