import { describe, expect, it } from 'vitest'
import { attentionTasks, remainingTaskTime, taskDeadline } from '../src/deadlines'
import type { Task } from '../src/domain'

const today = '2026-12-01'
function task(id: string, date: string, status: Task['status'] = 'todo'): Task {
  return { id, date, status, title: id, goalId: 'g1', priority: '中', hours: 1 }
}

describe('任务截止日期', () => {
  it('promotes only open tasks with less than 24 hours left until local end of day', () => {
    const now = new Date(2026, 11, 1, 18, 0)
    expect(remainingTaskTime(task('tonight', today), now)).toBe(6 * 60 * 60 * 1000)
    expect(remainingTaskTime(task('late', '2026-11-30'), now)).toBeNull()
    expect(remainingTaskTime(task('tomorrow', '2026-12-02'), now)).toBeNull()
    expect(remainingTaskTime(task('done', today, 'done'), now)).toBeNull()
    expect(remainingTaskTime(task('cancelled', today, 'cancelled'), now)).toBeNull()
    expect(remainingTaskTime(task('exact-day', today), new Date(2026, 11, 1, 0, 0))).toBeNull()
    expect(remainingTaskTime(task('expired', today), new Date(2026, 11, 2, 0, 0))).toBeNull()
  })

  it('uses calendar days across month boundaries', () => {
    expect(taskDeadline(task('late', '2026-11-29'), today).label).toBe('已逾期 2 天')
    expect(taskDeadline(task('now', today), today).label).toBe('今天到期')
    expect(taskDeadline(task('next', '2026-12-02'), today).label).toBe('明天到期')
  })

  it('pins open tasks from oldest due to tomorrow while completed and cancelled tasks stay in the main list', () => {
    const tasks = [
      task('tomorrow', '2026-12-02'), task('done', '2026-11-27', 'done'),
      task('today', today), task('overdue', '2026-11-30', 'blocked'),
      task('future', '2026-12-03'), task('cancelled', today, 'cancelled'),
    ]
    expect(attentionTasks(tasks, today).map(item => item.id)).toEqual(['overdue', 'today', 'tomorrow'])
    expect(taskDeadline(tasks[1], today)).toMatchObject({ level: 'normal', label: '11/27' })
  })
})
