import { describe, expect, it } from 'vitest'
import { taskDueAt, validateReminder, type Task } from '../src/domain'
import { remainingTaskTime, taskDeadline } from '../src/deadlines'

const task: Task = { id: 'a', title: '检查报告', goalId: 'g', date: '2026-12-01', hours: 1, status: 'todo', priority: '中' }
describe('具体截止时间与提醒', () => {
  it('未填写时兼容原先当天结束的截止语义', () => {
    expect(taskDueAt(task).getTime()).toBe(new Date(2026, 11, 2).getTime())
  })
  it('具体截止时间控制气泡，截止后不再列为即将到期', () => {
    const timed = { ...task, dueTime: '18:30' }
    expect(remainingTaskTime(timed, new Date(2026, 11, 1, 18))).toBe(30 * 60000)
    expect(remainingTaskTime(timed, new Date(2026, 11, 1, 18, 30))).toBeNull()
    expect(taskDeadline(timed, '2026-12-01', new Date(2026, 11, 1, 18, 30)).level).toBe('overdue')
  })
  it('拒绝不存在的提醒日期、错误时间和晚于截止的提醒', () => {
    expect(validateReminder({ ...task, dueTime: '24:30' })).toBeTruthy()
    expect(validateReminder({ ...task, remindAt: '2026-02-30T12:00' })).toBeTruthy()
    expect(validateReminder({ ...task, dueTime: '18:00', remindAt: '2026-12-01T18:01' })).toBeTruthy()
    expect(validateReminder({ ...task, dueTime: '18:00', remindAt: '2026-12-01T17:30' })).toBe('')
  })
})
