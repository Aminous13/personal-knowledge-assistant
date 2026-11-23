import { beforeEach, expect, it, vi } from 'vitest'
import type { Task } from '../src/domain'

const send = vi.fn()
beforeEach(() => {
  vi.resetModules(); send.mockReset()
  vi.stubGlobal('window', { PersonalOsHost: { syncReminders: send, reminderStatus: vi.fn() }, addEventListener: vi.fn() })
})
it('仅同步有效未完成任务，完成或关闭提醒会替换旧快照', async () => {
  const { syncNativeReminders } = await import('../src/nativeReminders')
  const task: Task = { id: 't', title: '行动', goalId: 'g', status: 'todo', priority: '中', date: '2026-12-01', hours: 1, remindAt: '2026-12-01T12:00' }
  syncNativeReminders([task, { ...task, id: 'done', status: 'done' }, { ...task, id: 'invalid', remindAt: '2026-02-30T12:00' }], true)
  expect(JSON.parse(send.mock.calls[0][0])).toEqual({ enabled: true, tasks: [{ id: 't', title: '行动', at: new Date(task.remindAt!).getTime() }] })
  syncNativeReminders([{ ...task, status: 'done' }], true)
  expect(JSON.parse(send.mock.calls[1][0]).tasks).toEqual([])
  syncNativeReminders([task], false)
  expect(JSON.parse(send.mock.calls[2][0]).enabled).toBe(false)
})
