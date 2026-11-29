import { reactive, watch } from 'vue'
import { day, validateTask, validateReminder, validDate, applyProposals, type Task, type Proposal, type Goal } from './domain'

type Workspace = { tasks: Task[]; goals: Goal[]; proposals: Proposal[]; capacities: Record<string, number> }
const empty = (): Workspace => ({ tasks: [], goals: [], proposals: [], capacities: {} })
let saved: Workspace = empty()
let failure = ''
try {
  const raw = localStorage.getItem('personal-os-v1')
  if (raw) {
    const data = JSON.parse(raw)
    if (!Array.isArray(data.tasks) || !Array.isArray(data.goals) || !Array.isArray(data.proposals)
      || data.tasks.some((task: Task) => !task.id || !task.goalId || !['todo', 'doing', 'blocked', 'done', 'cancelled'].includes(task.status) || validateTask(task, data.tasks) || validateReminder(task))) throw Error('invalid')
    saved = { tasks: data.tasks, goals: data.goals, proposals: data.proposals, capacities: data.capacities ?? {} }
  }
} catch {
  failure = '本地数据无法读取。请保留浏览器数据并尝试从导出文件恢复。'
}
export const store = reactive({
  ...saved, storageError: failure, createDate: day(), drawer: false, selectedId: '',
  searchOpen: false, collapsed: false,
})
watch(() => [store.tasks, store.goals, store.proposals, store.capacities], () => {
  // Preserve unreadable data verbatim until the user imports a validated backup.
  if (failure) { store.storageError = failure; return }
  try {
    localStorage.setItem('personal-os-v1', JSON.stringify({
      tasks: store.tasks, goals: store.goals, proposals: store.proposals, capacities: store.capacities,
    }))
    store.storageError = ''
  } catch {
    store.storageError = '当前设备无法保存修改，请导出数据后再关闭应用。'
  }
}, { deep: true })

export function openTask(id = '', date = day()) {
  store.createDate = date
  store.selectedId = id
  store.drawer = true
}
export function saveTask(task: Task) {
  const error = validateTask(task, store.tasks) || validateReminder(task)
  if (error) throw Error(error)
  if (!store.goals.some(goal => goal.id === task.goalId)) throw Error('请选择目标')
  const index = store.tasks.findIndex(item => item.id === task.id)
  const next = store.tasks.filter(item => item.id !== task.id).concat({ ...task })
  for (const item of next) {
    const invalid = validateTask(item, next) || validateReminder(item)
    if (invalid) throw Error(item.id === task.id ? invalid : '此修改会影响「' + item.title + '」：' + invalid + '，请先调整关联任务')
  }
  if (task.status === 'done' && store.tasks[index]?.status !== 'done') task.completedDate = day()
  if (task.status !== 'done') task.completedDate = undefined
  if (index < 0) store.tasks.push({ ...task })
  else store.tasks[index] = { ...task }
}
export function removeTask(id: string) {
  if (store.tasks.some(task => task.parentId === id)) throw Error('请先删除或移出子任务')
  if (store.tasks.some(task => task.dependsOn === id)) throw Error('请先解除其他任务对该任务的依赖')
  store.tasks = store.tasks.filter(task => task.id !== id)
  store.proposals = store.proposals.filter(proposal => proposal.applied || (proposal.taskId !== id && proposal.dependsOn !== id))
  store.drawer = false
}
export function saveGoal(goal: Goal) {
  if (!goal.name.trim()) throw Error('请填写目标名称')
  if (!validDate(goal.date)) throw Error('请选择有效的目标截止日期')
  const value = { ...goal, name: goal.name.trim(), description: goal.description.trim() }
  const index = store.goals.findIndex(item => item.id === goal.id)
  if (index < 0) store.goals.push(value)
  else store.goals[index] = value
}
export function removeGoal(id: string) {
  if (store.tasks.some(task => task.goalId === id)) throw Error('请先删除或转移此目标下的任务')
  store.goals = store.goals.filter(goal => goal.id !== id)
  store.proposals = store.proposals.filter(proposal => proposal.applied || proposal.goalId !== id)
}
export function applyAccepted(ids?: readonly string[]) {
  const selected = ids === undefined ? store.proposals : store.proposals.filter(item=>ids.includes(item.id))
  if(ids && (new Set(ids).size !== selected.length || selected.some(item=>item.decision!=='accepted'))) throw Error('草案状态已变化，请重新审核')
  const ready = selected.filter(item => item.decision === 'accepted' && !item.applied)
  if(!ready.length)return
  for (const proposal of ready) {
    if (proposal.type === '新建' && !store.goals.some(goal => goal.id === proposal.goalId)) throw Error('草案关联的目标已不存在，请重新选择目标')
    validateProposalWindow(proposal)
  }
  const next = applyProposals(store.tasks, ready)
  for (const task of next) {
    const error = validateReminder(task)
    if (error) throw Error(error)
  }
  store.tasks = next
  ready.forEach(proposal => { proposal.applied = true })
}
export function validateProposalWindow(proposal: Proposal) {
  if (proposal.type === '取消') return
  const goalId = proposal.type === '新建' ? proposal.goalId : store.tasks.find(task => task.id === proposal.taskId)?.goalId
  const goal = store.goals.find(item => item.id === goalId)
  if (!goal) throw Error('草案关联的目标已不存在，请重新选择目标')
  if (!validDate(proposal.date) || proposal.date < day() || proposal.date > goal.date) throw Error('草案日期应在今天至当前目标截止日期之间，请调整后再应用')
}
export function reset() { Object.assign(store, empty()) }
export const available = (date: string) => store.capacities[date] ?? 4
