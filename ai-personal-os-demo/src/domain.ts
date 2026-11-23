export type Status='todo'|'doing'|'blocked'|'done'|'cancelled';
export interface Task{id:string;title:string;goalId:string;status:Status;priority:string;date:string;hours:number;parentId?:string;dependsOn?:string;description?:string;completedDate?:string;sourceIds?:string[];dueTime?:string;remindAt?:string}
export interface Goal{id:string;name:string;description:string;color:string;date:string;status:string}
export interface Proposal{id:string;type:'新建'|'修改'|'调期'|'取消';taskId?:string;goalId?:string;sourceIds?:string[];title:string;date:string;hours:number;reason:string;dependsOn?:string;decision:'pending'|'accepted'|'rejected';applied:boolean;before?:Task}
export function day(offset=0,base=new Date()){const d=new Date(base);d.setDate(d.getDate()+offset);return `${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,'0')}-${String(d.getDate()).padStart(2,'0')}`}
export function validDate(value: string) {
  return /^\d{4}-\d{2}-\d{2}$/.test(value) && Number.isFinite(Date.parse(value))
    && day(0, new Date(value + 'T12:00:00')) === value
}
export function taskDueAt(task: Task) {
  const due = new Date(task.date + 'T' + (task.dueTime || '00:00') + ':00')
  if (!task.dueTime) due.setDate(due.getDate() + 1)
  return due
}
export function validateReminder(task: Task) {
  if (task.dueTime && !/^([01]\d|2[0-3]):[0-5]\d$/.test(task.dueTime)) return '请选择有效的截止时间'
  if (!task.remindAt) return ''
  if (!/^\d{4}-\d{2}-\d{2}T([01]\d|2[0-3]):[0-5]\d$/.test(task.remindAt)
    || !validDate(task.remindAt.slice(0, 10)) || !Number.isFinite(Date.parse(task.remindAt))) return '请选择有效的提醒时间'
  if (new Date(task.remindAt).getTime() > taskDueAt(task).getTime()) return '提醒时间应在截止时间之前'
  return ''
}
export const statusLabel:Record<Status,string>={todo:'待开始',doing:'进行中',blocked:'已阻塞',done:'已完成',cancelled:'已取消'};
export function validateTask(t:Task,tasks:Task[]){if(!t.title.trim())return '请填写任务标题';if(!/^\d{4}-\d{2}-\d{2}$/.test(t.date)||Number.isNaN(Date.parse(t.date))||day(0,new Date(t.date+'T12:00:00'))!==t.date)return '请选择有效日期';if(!Number.isFinite(t.hours)||t.hours<=0||t.hours>24)return '预计工时须大于 0 且不超过 24 小时';if(t.parentId){const parent=tasks.find(x=>x.id===t.parentId);if(!parent||parent.parentId||parent.id===t.id||tasks.some(x=>x.parentId===t.id))return '任务最多两级，不能以自己或子任务为父项';if(parent.goalId!==t.goalId)return '父子任务须属于同一个目标'}if(tasks.some(x=>x.parentId===t.id&&x.goalId!==t.goalId))return '修改后父子任务不属于同一目标，请先调整子任务';const seen=new Set([t.id]);let dependency=t.dependsOn;while(dependency){if(seen.has(dependency))return '任务依赖不能形成循环';seen.add(dependency);dependency=tasks.find(x=>x.id===dependency)?.dependsOn;}if(t.dependsOn&&!tasks.some(x=>x.id===t.dependsOn))return '依赖任务不存在';if(t.status==='done'&&t.dependsOn&&tasks.find(x=>x.id===t.dependsOn)?.status!=='done')return '请先完成依赖任务';if(t.status==='done'&&tasks.some(x=>x.parentId===t.id&&!['done','cancelled'].includes(x.status)))return '请先完成子任务';return ''}
export function capacity(tasks:Task[],date:string){return tasks.filter(t=>t.date===date&&!['done','cancelled'].includes(t.status)).reduce((s,t)=>s+t.hours,0)}
export function applyProposals(tasks:Task[],proposals:Proposal[]){const next=tasks.map(t=>({...t}));for(const p of proposals.filter(p=>p.decision==='accepted'&&!p.applied)){if(p.type==='新建')next.push({id:'ai-'+p.id,title:p.title,goalId:p.goalId??'g3',sourceIds:p.sourceIds,date:p.date,hours:p.hours,priority:'中',status:'todo',dependsOn:p.dependsOn});else{const t=next.find(t=>t.id===p.taskId);if(!t)throw Error('原任务已不存在，请重新生成草案');if(p.type==='取消'){if(next.some(x=>x.parentId===t.id&&!['done','cancelled'].includes(x.status)))throw Error('请先处理子任务');t.status='cancelled'}else{t.title=p.title;t.date=p.date;t.hours=p.hours}}}for(const t of next){const error=validateTask(t,next);if(error)throw Error(error)}return next}
