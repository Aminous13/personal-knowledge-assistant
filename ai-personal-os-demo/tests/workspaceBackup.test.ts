vi.mock('../src/knowledgeVectors', () => ({ clearVectorIndexes: vi.fn() }))
import { describe, expect, it, vi } from 'vitest'
import { createWorkspaceBackup, parseWorkspaceBackup, restoreWorkspaceBackup } from '../src/workspaceBackup'
import { seed } from '../src/data'
function fixture() { const b = createWorkspaceBackup(); const {tasks, goals} = seed(); b.workspace = {tasks, goals, proposals: [], capacities: {}}; b.knowledge = {sources: [], history: [], dismissed: []}; return parseWorkspaceBackup(JSON.stringify(b)) }
const parse = (b: unknown) => parseWorkspaceBackup(JSON.stringify(b))
describe('workspace backups', () => {
  it('restores old appearance as glass and preserves both reference themes',()=>{
    const b:any=fixture();delete b.appearance.theme;expect(parse(b).appearance.theme).toBe('glass')
    for(const theme of ['paper','bold']){b.appearance.theme=theme;expect(parse(b).appearance.theme).toBe(theme)}
    b.appearance.theme='unknown';expect(()=>parse(b)).toThrow()
  })
  it('round trips PDF page provenance and rejects invalid page metadata', () => {
    const b=fixture(); b.knowledge.sources=[{id:'pdf',title:'报告',body:'第二页',kind:'PDF',category:'测试',updated:1,pdfPages:['','第二页']}]
    b.knowledge.history=[{id:'pdf-q',question:'q',citations:[{sourceId:'pdf',title:'报告',paragraph:1,page:2,excerpt:'第二页'}]}]
    expect(parse(b)).toEqual(b)
    b.knowledge.history[0].citations[0].page=0;expect(()=>parse(b)).toThrow()
    b.knowledge.history[0].citations[0].page=2;b.knowledge.sources[0].body='被改动的正文';expect(()=>parse(b)).toThrow()
    b.knowledge.sources[0].body='第二页';b.knowledge.sources[0].pdfPages=[42 as any];expect(()=>parse(b)).toThrow()
  })
  it('round trips previous version exports and accepts empty workspaces', () => { const b = fixture(); expect(parse(b)).toEqual(b); b.workspace.tasks = []; b.workspace.goals = []; expect(parse(b)).toEqual(b) })
  it('rejects unsupported versions, unknown fields, duplicate IDs and impossible dates', () => {
    const b = fixture(); expect(() => parse({...b, version: 2})).toThrow(); expect(() => parse({...b, apiKey: 'secret'})).toThrow(); b.workspace.tasks.push({...b.workspace.tasks[0]}); expect(() => parse(b)).toThrow(); b.workspace.tasks.pop(); b.workspace.tasks[0].date = '2026-02-30'; expect(() => parse(b)).toThrow()
  })
  it('rejects broken goals, parent and dependency cycles', () => { const b = fixture(); b.workspace.tasks[0].goalId = 'missing'; expect(() => parse(b)).toThrow(); b.workspace.tasks[0].goalId = b.workspace.tasks[1].goalId; b.workspace.tasks[0].dependsOn = b.workspace.tasks[1].id; b.workspace.tasks[1].dependsOn = b.workspace.tasks[0].id; expect(() => parse(b)).toThrow() })
  it('validates history citation numbers while retaining detached snapshots', () => { const b = fixture(); b.knowledge.history = [{id:'h', question:'q', citations:[{sourceId:'deleted',title:'old',paragraph:1,excerpt:'old'}], answer:[{text:'a',citations:[1]}]}]; expect(parse(b)).toEqual(b); b.knowledge.history[0].answer![0].citations=[2]; expect(() => parse(b)).toThrow() })
  it('supports old preferences and strictly validates new reminder settings', () => { const b: any = fixture(); delete b.preferences.systemNotifications; expect(parse(b).preferences).toMatchObject({systemNotifications:false}); b.preferences.systemNotifications = 'yes'; expect(() => parse(b)).toThrow(); b.preferences.systemNotifications = true; b.workspace.tasks[0].dueTime = '25:00'; expect(() => parse(b)).toThrow(); b.workspace.tasks[0].dueTime = '10:00'; b.workspace.tasks[0].remindAt = b.workspace.tasks[0].date + 'T11:00'; expect(() => parse(b)).toThrow() })
  it('rejects malformed JSON and oversized inputs', () => { expect(() => parseWorkspaceBackup('{')).toThrow(); expect(() => parseWorkspaceBackup(' '.repeat(20*1024*1024+1))).toThrow() })
  it('writes only whitelisted data keys and excludes keys and vectors', async () => { const values = new Map<string,string>(); await restoreWorkspaceBackup(fixture(), {getItem:k => values.get(k)??null, setItem:(k,v)=>{values.set(k,v)}, removeItem:k=>{values.delete(k)}}, async()=>{}); expect([...values.keys()].sort()).toEqual(['personal-os-v1','personal-os-knowledge-v1','personal-os-appearance-v1','personal-os-preferences-v1'].sort()) })
  it.each(['write','indexes'])('rolls all persistent values back after %s failure', async failure => {
    const values = new Map([['personal-os-v1','old'],['unrelated','untouched']]); let calls=0
    await expect(restoreWorkspaceBackup(fixture(), {getItem:k=>values.get(k)??null, setItem:(k,v)=>{if(failure==='write' && ++calls===2)throw Error('quota'); values.set(k,v)},removeItem:k=>{values.delete(k)}},async()=>{if(failure==='indexes')throw Error('indexedDB')})).rejects.toThrow()
    expect([...values.entries()]).toEqual([['personal-os-v1','old'],['unrelated','untouched']])
  })
})


