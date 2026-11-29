import { day, validateTask, validateReminder, type Task, type Goal, type Proposal } from './domain'
import { knowledge, type Source, type Exchange } from './knowledge'
import { store } from './store'
import { appearance, isInterfaceTheme, type Appearance } from './appearance'
import { preferenceValues } from './preferences'
import { isWallpaperId } from './wallpapers'
import { clearVectorIndexes } from './knowledgeVectors'

export const maxBackupBytes = 20 * 1024 * 1024
export interface WorkspaceBackup {
  format: 'personal-os-export'; version: 1; exportedAt: string
  knowledge: { sources: Source[]; history: Exchange[]; dismissed: string[] }
  workspace: { tasks: Task[]; goals: Goal[]; proposals: Proposal[]; capacities: Record<string, number> }
  appearance: Appearance; preferences: ReturnType<typeof preferenceValues>
}
function check(value: unknown, label: string): asserts value { if (!value) throw new Error('备份校验失败：' + label) }
function record(value: any, label: string) { check(value && typeof value === 'object' && !Array.isArray(value), label); return value as Record<string, any> }
function fields(value: any, required: string[], optional: string[] = []) { record(value, '对象结构'); check(required.every(k => Object.hasOwn(value, k)) && Object.keys(value).every(k => [...required, ...optional].includes(k)), '字段缺失或包含未知字段') }
function text(value: any, label = '文本', empty = true) { check(typeof value === 'string' && (empty || value.trim().length > 0), label) }
function date(value: any) { check(typeof value === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(value) && Number.isFinite(Date.parse(value)) && day(0, new Date(value + 'T12:00:00')) === value, '日期无效') }
function number(value: any, min: number, max = Number.MAX_SAFE_INTEGER) { check(typeof value === 'number' && Number.isFinite(value) && value >= min && value <= max, '数值超出范围') }
function list(value: any): any[] { check(Array.isArray(value), '应为数组'); return value }
function uniqueIds(value: any) { const ids = new Set<string>(); for (const item of list(value)) { record(item, '列表项'); text(item.id, '编号', false); check(!ids.has(item.id), '编号重复'); ids.add(item.id) } return ids }
function strings(value: any) { const items = list(value); items.forEach(v => text(v, '编号', false)); check(new Set(items).size === items.length, '编号重复'); return items }
export function parseWorkspaceBackup(raw: string): WorkspaceBackup {
  check(new TextEncoder().encode(raw).length <= maxBackupBytes, '文件超过 20 MB')
  let b: any
  try { b = JSON.parse(raw) } catch { throw new Error('请选择有效的 JSON 备份文件') }
  fields(b, ['format', 'version', 'exportedAt', 'knowledge', 'workspace', 'appearance', 'preferences'])
  check(b.format === 'personal-os-export' && b.version === 1, '不支持的备份格式或版本')
  check(typeof b.exportedAt === 'string' && /^\d{4}-\d{2}-\d{2}T/.test(b.exportedAt) && Number.isFinite(Date.parse(b.exportedAt)), '导出时间无效'); date(b.exportedAt.slice(0, 10))
  fields(b.knowledge, ['sources', 'history', 'dismissed']); fields(b.workspace, ['tasks', 'goals', 'proposals', 'capacities'])
  const { sources, history, dismissed } = b.knowledge
  const { tasks, goals, proposals, capacities } = b.workspace
  const sourceIds = uniqueIds(sources), goalIds = uniqueIds(goals), taskIds = uniqueIds(tasks)
  uniqueIds(history); uniqueIds(proposals); strings(dismissed)
  const refs = (value: any) => { if (value !== undefined) for (const id of strings(value)) check(sourceIds.has(id), '关联资料不存在') }
  for (const s of sources) {
    fields(s, ['id', 'title', 'body', 'kind', 'category', 'updated'], ['pdfPages']); text(s.title, '资料标题', false); text(s.body); text(s.category); check(['TXT', 'MD', 'PDF', '笔记'].includes(s.kind), '资料类型'); number(s.updated, 0)
    if (s.pdfPages !== undefined) { check(s.kind === 'PDF', 'PDF 页码信息'); const pages=list(s.pdfPages); check(pages.length > 0 && pages.length <= 300, 'PDF 页数'); pages.forEach(page=>text(page, 'PDF 页面正文')); check(s.body === pages.filter(Boolean).join('\n\n'), 'PDF 正文与页码不一致') }
  }
  for (const h of history) {
    fields(h, ['id', 'question', 'citations'], ['answer']); text(h.question, '问题', false)
    for (const c of list(h.citations)) { fields(c, ['sourceId', 'title', 'paragraph', 'excerpt'], ['page']); text(c.sourceId, '引用资料编号', false); text(c.title); text(c.excerpt); check(Number.isInteger(c.paragraph) && c.paragraph > 0, '引用段落编号'); if(c.page !== undefined) check(Number.isInteger(c.page) && c.page > 0 && c.page <= 300, 'PDF 引用页码') }
    // History retains snapshots even when the original source was edited or deleted.
    if (h.answer !== undefined) for (const a of list(h.answer)) { fields(a, ['text', 'citations']); text(a.text); const nums = list(a.citations); check(new Set(nums).size === nums.length && nums.every(n => Number.isInteger(n) && n >= 1 && n <= h.citations.length), '回答引用编号越界') }
  }
  for (const g of goals) { fields(g, ['id', 'name', 'description', 'color', 'date', 'status']); text(g.name, '目标名称', false); text(g.description); text(g.color, '目标颜色', false); text(g.status, '目标状态', false); date(g.date) }
  const taskShape = (t: any) => {
    fields(t, ['id', 'title', 'goalId', 'status', 'priority', 'date', 'hours'], ['parentId', 'dependsOn', 'description', 'completedDate', 'sourceIds', 'dueTime', 'remindAt'])
    text(t.id, '任务编号', false); text(t.title, '任务标题', false); check(goalIds.has(t.goalId), '任务目标不存在'); check(['todo', 'doing', 'blocked', 'done', 'cancelled'].includes(t.status), '任务状态'); check(['高', '中', '低'].includes(t.priority), '任务优先级'); date(t.date); number(t.hours, Number.MIN_VALUE, 24)
    for (const k of ['parentId', 'dependsOn', 'description', 'dueTime', 'remindAt']) if (t[k] !== undefined) text(t[k]); if (t.completedDate !== undefined) date(t.completedDate); refs(t.sourceIds)
  }
  tasks.forEach(taskShape)
  for (const t of tasks) { const error = validateReminder(t); check(!error, error) }
  for (const t of tasks) { const error = validateTask(t, tasks); check(!error, error) }
  for (const p of proposals) {
    fields(p, ['id', 'type', 'title', 'date', 'hours', 'reason', 'decision', 'applied'], ['taskId', 'goalId', 'sourceIds', 'dependsOn', 'before'])
    check(['新建', '修改', '调期', '取消'].includes(p.type), '草案类型'); check(['pending', 'accepted', 'rejected'].includes(p.decision) && typeof p.applied === 'boolean' && (!p.applied || p.decision === 'accepted'), '草案决策'); text(p.title, '草案标题', false); text(p.reason); date(p.date); number(p.hours, Number.MIN_VALUE, 24); refs(p.sourceIds)
    if (p.goalId !== undefined) check(goalIds.has(p.goalId), '草案目标不存在'); if (p.taskId !== undefined) check(taskIds.has(p.taskId), '草案任务不存在'); if (p.type !== '新建') check(taskIds.has(p.taskId), '草案缺少原任务'); if (p.dependsOn) check(taskIds.has(p.dependsOn), '草案依赖不存在'); if (p.before !== undefined) { taskShape(p.before); check(p.before.id === p.taskId, '草案原任务不匹配') }
  }
  record(capacities, '每日容量'); for (const [key, value] of Object.entries(capacities)) { date(key); number(value, 0, 24) }
  fields(b.appearance, ['material', 'blur', 'brightness', 'progressive', 'wallpaper'], ['theme']); if(b.appearance.theme===undefined)b.appearance.theme='glass'; check(isInterfaceTheme(b.appearance.theme), '界面主题'); check(['soft', 'frosted', 'solid'].includes(b.appearance.material) && typeof b.appearance.progressive === 'boolean' && isWallpaperId(b.appearance.wallpaper), '外观设置'); number(b.appearance.blur, 8, 42); number(b.appearance.brightness, 55, 115)
  fields(b.preferences, ['imminentEnabled', 'imminentHours', 'bubbleMotion', 'defaultAI'], ['systemNotifications']); if (b.preferences.systemNotifications === undefined) b.preferences.systemNotifications = false; check(typeof b.preferences.systemNotifications === 'boolean', '系统提醒偏好'); check(['imminentEnabled', 'bubbleMotion', 'defaultAI'].every(k => typeof b.preferences[k] === 'boolean') && [6, 12, 24].includes(b.preferences.imminentHours), '偏好设置')
  return b as WorkspaceBackup
}
export function createWorkspaceBackup(): WorkspaceBackup {
  return JSON.parse(JSON.stringify({ format: 'personal-os-export', version: 1, exportedAt: new Date().toISOString(), knowledge: { sources: knowledge.sources, history: knowledge.history, dismissed: knowledge.dismissed }, workspace: { tasks: store.tasks, goals: store.goals, proposals: store.proposals, capacities: store.capacities }, appearance: { ...appearance }, preferences: preferenceValues() }))
}
export async function restoreWorkspaceBackup(backup: WorkspaceBackup, storage: Pick<Storage, 'getItem' | 'setItem' | 'removeItem'> = localStorage, clearIndexes: () => Promise<unknown> = clearVectorIndexes) {
  const b = parseWorkspaceBackup(JSON.stringify(backup))
  const entries: [string, unknown][] = [['personal-os-v1', b.workspace], ['personal-os-knowledge-v1', b.knowledge], ['personal-os-appearance-v1', b.appearance], ['personal-os-preferences-v1', b.preferences]]
  const previous = entries.map(([key]) => [key, storage.getItem(key)] as const)
  try {
    for (const [key, value] of entries) storage.setItem(key, JSON.stringify(value))
    await clearIndexes()
  } catch (error) {
    const failures: unknown[] = []
    for (const [key, value] of previous) { try { if (value === null) storage.removeItem(key); else storage.setItem(key, value) } catch (failure) { failures.push(failure) } }
    if (failures.length) throw new Error('恢复失败，旧数据回写受设备存储限制。请保留备份并重试，暂勿关闭应用。')
    throw error
  }
}
