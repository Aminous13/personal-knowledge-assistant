import { beforeEach, describe, expect, it, vi } from 'vitest'
import { nextTick } from 'vue'
import { day, type Task } from '../src/domain'

let data: Map<string, string>
beforeEach(() => {
  vi.resetModules()
  data = new Map()
  vi.stubGlobal('localStorage', {
    getItem: (key: string) => data.get(key) ?? null,
    setItem: (key: string, value: string) => data.set(key, value),
  })
})
const goal = () => ({ id: 'g', name: '学习计划', description: '', color: '#fff', date: day(3), status: '进行中' })
const task = (): Task => ({ id: 't', title: '复习', goalId: 'g', status: 'todo', priority: '中', date: day(), hours: 1 })
describe('工作区完整操作', () => {
  it('按当前范围应用草案，不连带其他目标且重复应用不产生重复任务',async()=>{
    const api=await import('../src/store');api.saveGoal(goal());api.saveGoal({...goal(),id:'other'})
    const sample={id:'one',type:'新建' as const,goalId:'g',title:'行动',date:day(),hours:1,reason:'拆分',decision:'accepted' as const,applied:false}
    api.store.proposals=[sample,{...sample,id:'two',goalId:'other',date:day(10)}]
    api.applyAccepted(['one']);api.applyAccepted(['one'])
    expect(api.store.tasks.map(task=>task.goalId)).toEqual(['g'])
    expect(api.store.proposals.find(proposal=>proposal.id==='two')?.applied).toBe(false)
    expect(()=>api.applyAccepted(['missing'])).toThrow()
    expect(api.store.tasks).toHaveLength(1)
  })
  it('重新打开前置任务不能破坏已完成的后续任务', async () => {
    const api = await import('../src/store')
    api.saveGoal(goal()); api.saveTask({ ...task(), status: 'done' })
    api.saveTask({ ...task(), id: 'next', dependsOn: 't', status: 'done' })
    expect(() => api.saveTask({ ...task(), status: 'todo' })).toThrow()
    expect(api.store.tasks.every(task => task.status === 'done')).toBe(true)
  })
  it('已完成父任务的子任务重开必须先调整父任务', async () => {
    const api = await import('../src/store')
    api.saveGoal(goal()); api.saveTask(task())
    api.saveTask({ ...task(), id: 'child', parentId: 't', status: 'done' })
    api.saveTask({ ...task(), status: 'done' })
    expect(() => api.saveTask({ ...task(), id: 'child', parentId: 't' })).toThrow()
    expect(api.store.tasks.every(task => task.status === 'done')).toBe(true)
  })
  it.each(['{broken', JSON.stringify({ sources: [{id:'bad'}], history: [], dismissed: [] })])('保留损坏的知识库原始内容并显示错误', async raw => {
    data.set('personal-os-knowledge-v1', raw)
    const api = await import('../src/knowledge')
    expect(api.knowledge.storageError).toBeTruthy()
    api.saveSource({ id:'new', title:'新笔记', body:'正文', kind:'笔记', category:'未分类', updated:1 })
    await nextTick()
    expect(data.get('personal-os-knowledge-v1')).toBe(raw)
  })
  it('首次使用为空，创建目标与任务后持久保存', async () => {
    const api = await import('../src/store')
    expect(api.store.tasks).toEqual([])
    api.saveGoal(goal()); api.saveTask(task())
    await nextTick()
    expect(JSON.parse(data.get('personal-os-v1')!).tasks[0].title).toBe('复习')
  })
  it('阻止破坏目标、子任务及依赖关系的删除', async () => {
    const api = await import('../src/store')
    api.saveGoal(goal()); api.saveTask(task()); api.saveTask({ ...task(), id: 'child', parentId: 't' })
    expect(() => api.removeTask('t')).toThrow('子任务')
    expect(() => api.removeGoal('g')).toThrow('任务')
    api.removeTask('child'); api.removeTask('t'); api.removeGoal('g')
    expect(api.store.goals).toHaveLength(0)
  })
  it('草案审核后应用一次，过期或超出目标的草案整批拒绝', async () => {
    const api = await import('../src/store')
    api.saveGoal(goal())
    const proposal = { id: 'p', type: '新建' as const, goalId: 'g', title: '行动', date: day(), hours: 1, reason: '目标拆分', decision: 'accepted' as const, applied: false }
    api.store.proposals = [proposal]
    api.applyAccepted(); api.applyAccepted()
    expect(api.store.tasks).toHaveLength(1)
    api.store.proposals.push({ ...proposal, id: 'q', date: day(4), applied: false })
    expect(() => api.applyAccepted()).toThrow('截止日期')
    expect(api.store.tasks).toHaveLength(1)
  })
  it('读取损坏数据后不覆盖原始存储', async () => {
    data.set('personal-os-v1', '{broken')
    const api = await import('../src/store')
    api.saveGoal(goal())
    await nextTick()
    expect(data.get('personal-os-v1')).toBe('{broken')
    expect(api.store.storageError).toBeTruthy()
  })
})
