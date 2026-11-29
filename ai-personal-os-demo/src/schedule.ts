import { day, validDate, validateReminder, type Task } from './domain'
export function scheduleDates(anchor: string, mode: 'week' | 'day'): string[] {
  if (!validDate(anchor)) throw Error('请选择有效日期')
  if (mode === 'day') return [anchor]
  const base = new Date(anchor + 'T12:00:00'), offset = (base.getDay() + 6) % 7
  return Array.from({ length: 7 }, (_, index) => day(index - offset, base))
}
export function validateCapacity(value: unknown) {
  return typeof value === 'number' && Number.isFinite(value) && value >= 0 && value <= 24 ? '' : '每日容量须为 0 至 24 小时'
}
export function rescheduleTask(task: Task, date: string, shiftReminder = true): Task {
  if (!validDate(date) || !validDate(task.date)) throw Error('请选择有效日期')
  if (['done', 'cancelled'].includes(task.status)) throw Error('已完成或已取消的任务不能调期')
  const next = { ...task, date }
  if (shiftReminder && task.remindAt) {
    const days = Math.round((Date.parse(date) - Date.parse(task.date)) / 86400000)
    next.remindAt = day(days, new Date(task.remindAt.slice(0, 10) + 'T12:00:00')) + task.remindAt.slice(10)
  }
  const error = validateReminder(next)
  if (error) throw Error(error)
  return next
}
