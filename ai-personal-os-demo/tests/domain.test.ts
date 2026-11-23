import { describe, it, expect } from 'vitest';
import { validateTask, applyProposals, day, capacity } from '../src/domain';
const task:any={id:'a',title:'原任务',goalId:'g1',status:'todo',priority:'中',date:'2026-11-18',hours:2};
describe('本地规划安全边界',()=>{
 it('拒绝空标题与无效工时',()=>{expect(validateTask({...task,title:' '},[task])).toBeTruthy();expect(validateTask({...task,hours:-1},[task])).toBeTruthy()});
 it('只允许两级且不能以自己为父项',()=>{expect(validateTask({...task,parentId:'a'},[task])).toBeTruthy();expect(validateTask({...task,id:'c',parentId:'b'},[task,{...task,id:'b',parentId:'a'}])).toBeTruthy()});
 it('只应用接受项且不修改输入',()=>{const p:any=[{id:'p',type:'修改',taskId:'a',title:'新标题',date:task.date,hours:1,decision:'accepted',applied:false},{id:'q',type:'取消',taskId:'a',decision:'rejected'}];const result=applyProposals([task],p);expect(result[0].title).toBe('新标题');expect(task.title).toBe('原任务')});
 it('已应用草案不能重复新建',()=>{expect(applyProposals([task],[{id:'p',type:'新建',applied:true,decision:'accepted'}] as any)).toHaveLength(1)});
 it('依赖未完成时拒绝完成',()=>{expect(validateTask({...task,id:'b',status:'done',dependsOn:'a'},[task])).toBeTruthy()});
 it('容量仅统计未完成工作',()=>{expect(capacity([task,{...task,id:'b',status:'done'}],task.date)).toBe(2)});
 it('日期跨月保持本地日历',()=>{expect(day(1,new Date(2026,10,30))).toBe('2026-12-01')});
});
