import {describe,it,expect} from 'vitest';
import {validateTask,type Task} from '../src/domain';
const task:Task={id:'a',title:'任务',goalId:'g1',status:'todo',priority:'中',date:'2026-11-18',hours:1};
describe('任务关联完整性',()=>{
 it('拒绝让父子任务分属不同目标',()=>{expect(validateTask({...task,goalId:'g2'},[task,{...task,id:'b',parentId:'a'}])).toBeTruthy()});
 it('拒绝循环依赖导致任务无法完成',()=>{expect(validateTask({...task,dependsOn:'b'},[task,{...task,id:'b',dependsOn:'a'}])).toBeTruthy()});
});
