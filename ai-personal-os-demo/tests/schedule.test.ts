import { describe, expect, it } from 'vitest'
import { scheduleDates, rescheduleTask, validateCapacity } from '../src/schedule'
import type { Task } from '../src/domain'
const task: Task = {id:'a', title:'复习', goalId:'g', status:'todo', priority:'中', date:'2026-12-01', hours:1, dueTime:'18:00', remindAt:'2026-12-01T17:30'}
describe('日程排期', () => {
  it('按周一到周日跨月显示，日视图仅显示选中日期', () => {
    expect(scheduleDates('2026-12-01','week')).toEqual(['2026-11-30','2026-12-01','2026-12-02','2026-12-03','2026-12-04','2026-12-05','2026-12-06'])
    expect(scheduleDates('2026-12-06','day')).toEqual(['2026-12-06'])
    expect(scheduleDates('2026-12-06','week')[0]).toBe('2026-11-30')
  })
  it('调期保留具体截止时间，按日历天同步提醒，不修改原任务', () => {
    expect(rescheduleTask(task,'2027-01-01')).toMatchObject({date:'2027-01-01',dueTime:'18:00',remindAt:'2027-01-01T17:30'})
    expect(task.date).toBe('2026-12-01')
    expect(rescheduleTask({...task,remindAt:'2026-11-30T17:30'},'2026-12-02').remindAt).toBe('2026-12-01T17:30')
  })
  it('允许保留原提醒，拒绝非法日期及已完成任务调期', () => {
    expect(rescheduleTask(task,'2026-12-02',false).remindAt).toBe(task.remindAt)
    expect(() => rescheduleTask(task,'2026-02-30')).toThrow()
    expect(() => rescheduleTask({...task,status:'done'},'2026-12-02')).toThrow()
    expect(() => rescheduleTask(task,'2026-11-29',false)).toThrow('提醒时间')
  })
  it('容量允许零小时，拒绝空值、非法数值和超过一天', () => {
    expect(validateCapacity(0)).toBe(''); expect(validateCapacity(4.5)).toBe('')
    for (const value of [NaN,Infinity,-1,25,null,'']) expect(validateCapacity(value)).toBeTruthy()
  })
})
