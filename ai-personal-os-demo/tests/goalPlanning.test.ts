import {expect,it} from 'vitest'
import {proposalsForGoal} from '../src/goalPlanning'
import type {Proposal,Task} from '../src/domain'
const base:Proposal={id:'p',type:'新建',goalId:'g1',title:'任务',date:'2026-11-29',hours:1,reason:'规划',decision:'pending',applied:false}
const task:Task={id:'t',goalId:'g2',title:'任务',date:'2026-11-29',hours:1,status:'todo',priority:'中'}
it('uses task ownership for changes and retains detached history in the all-goals view',()=>{
  const rows:Proposal[]=[base,{...base,id:'change',type:'调期',taskId:'t'},{...base,id:'old',goalId:undefined,applied:true,decision:'accepted'}]
  expect(proposalsForGoal(rows,[task],'g1').map(p=>p.id)).toEqual(['p'])
  expect(proposalsForGoal(rows,[task],'g2').map(p=>p.id)).toEqual(['change'])
  expect(proposalsForGoal(rows,[task],'')).toEqual(rows)
})
it('retains historical task ownership from the before snapshot after the task was removed',()=>{
  const applied:Proposal={...base,type:'修改',taskId:'t',goalId:undefined,before:task,applied:true,decision:'accepted'}
  expect(proposalsForGoal([applied],[],'g2')).toEqual([applied])
})
