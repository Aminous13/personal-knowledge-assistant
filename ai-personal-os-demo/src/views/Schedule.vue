<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { NModal, useMessage } from 'naive-ui'
import { CalendarClock, Plus, TriangleAlert, Clock3 } from 'lucide-vue-next'
import { store, openTask, saveTask } from '../store'
import { day, validDate, capacity, statusLabel, type Task } from '../domain'
import { useCalendarDate } from '../deadlines'
import { scheduleDates, rescheduleTask } from '../schedule'
import InlineExpansion from '../components/InlineExpansion.vue'
import { useWorkspaceGlass } from '../appearance'
const message = useMessage()
const glass = useWorkspaceGlass('panel')
const today = useCalendarDate()
const anchor = ref(today.value)
const mode = ref<'week' | 'day'>('week')
const moveOpen = ref(false)
const movingId = ref('')
const moveDate = ref('')
const shiftReminder = ref(true)
const moveError = ref('')
const acknowledged = ref(false)
const moving = computed(() => store.tasks.find(task => task.id === movingId.value))
const goalName = (id: string) => store.goals.find(goal => goal.id === id)?.name ?? '未关联目标'
const dates = computed(() => scheduleDates(anchor.value, mode.value).map(date => ({
  date, weekday: new Date(date + 'T12:00:00').toLocaleDateString('zh-CN', { weekday: 'short' }),
  tasks: store.tasks.filter(task => task.date === date && !['done', 'cancelled'].includes(task.status))
    .sort((a, b) => Number(a.status === 'done') - Number(b.status === 'done') || (a.dueTime || '24:00').localeCompare(b.dueTime || '24:00')),
  load: capacity(store.tasks, date),
})))
const total = computed(() => dates.value.reduce((sum, date) => sum + date.load, 0))
const overdue = computed(() => store.tasks.filter(task => task.date < today.value && !['done', 'cancelled'].includes(task.status)).sort((a,b) => a.date.localeCompare(b.date)))
const expanded = ref(false)
watch(today, (to, from) => { if (anchor.value === from) anchor.value = to })
function beginMove(task: Task, date = task.date) {
  movingId.value = task.id; moveDate.value = date; shiftReminder.value = true
  moveError.value = ''; acknowledged.value = false; moveOpen.value = true
}
const warnings = computed(() => {
  const task = moving.value, date = moveDate.value
  if (!task || !validDate(date) || date === task.date) return []
  const notes: string[] = []
  const goal = store.goals.find(goal => goal.id === task.goalId)
  if (goal && date > goal.date) notes.push('新日期晚于目标截止日 ' + goal.date + '。')
  if (date < today.value) notes.push('新日期已经过去，任务仍会逾期。')
  const dependency = store.tasks.find(item => item.id === task.dependsOn)
  if (dependency && dependency.status !== 'done' && date < dependency.date) notes.push('新日期早于前置任务「' + dependency.title + '」的日期。')
  if (store.tasks.some(item => item.dependsOn === task.id && !['done','cancelled'].includes(item.status) && item.date < date)) notes.push('后续任务早于新日期，请检查依赖顺序。')
  return notes
})
watch([moveDate, shiftReminder, warnings], () => { acknowledged.value = false; moveError.value = '' })
function applyMove() {
  if (!moving.value) { moveError.value = '任务已不存在'; return }
  if (warnings.value.length && !acknowledged.value) return
  try { saveTask(rescheduleTask(moving.value, moveDate.value, shiftReminder.value)); moveOpen.value = false; message.success('任务日期已调整') }
  catch (error) { moveError.value = (error as Error).message }
}
function dropped(date: string, event: DragEvent) {
  const id = event.dataTransfer?.getData('application/x-personalos-task')
  const task = store.tasks.find(item => item.id === id)
  if (task && task.date !== date && !['done','cancelled'].includes(task.status)) beginMove(task, date)
}
function dragTask(task: Task, event: DragEvent) {
  event.dataTransfer?.setData('application/x-personalos-task', task.id)
  if (event.dataTransfer) event.dataTransfer.effectAllowed = 'move'
}
</script>
<template>
  <div class="ka-page sc-page">
    <div class="ka-library-title"><div><h1>日程</h1><p>查看任务安排，为每天留出合适的时间。</p></div><button class="ka-button ka-primary" @click="openTask('', anchor)"><Plus :size="16" />新建任务</button></div>
    <section v-glass="glass" class="ka-panel ka-workspace-glass sc-summary" aria-label="任务总时长">
      <div class="sc-summary-primary" aria-live="polite"><span>{{ mode === 'week' ? '本周任务总时长' : '当日任务总时长' }}</span><strong>{{ total }}<small> h</small></strong></div>
      <div class="sc-switch" role="group" aria-label="日程视图"><button :aria-pressed="mode === 'week'" @click="mode = 'week'">周</button><button :aria-pressed="mode === 'day'" @click="mode = 'day'">日</button></div>
    </section>
    <section v-if="overdue.length" v-glass="glass" class="ka-panel ka-workspace-glass sc-overdue" aria-label="逾期待安排任务"><header><TriangleAlert :size="16" /><strong>{{ overdue.length }} 项逾期任务待安排</strong><small>调整日期后进入对应日程</small></header><div v-for="task in overdue.slice(0,4)" :key="task.id" class="sc-overdue-row"><button @click="openTask(task.id)"><strong>{{ task.title }}</strong><small>{{ task.date }} · {{ goalName(task.goalId) }}</small></button><button class="ka-button" @click="beginMove(task, anchor)"><CalendarClock :size="14" />重新安排</button></div><InlineExpansion id="schedule-more-overdue" :open="expanded"><div v-for="task in overdue.slice(4)" :key="task.id" class="sc-overdue-row"><button @click="openTask(task.id)"><strong>{{ task.title }}</strong><small>{{ task.date }} · {{ goalName(task.goalId) }}</small></button><button class="ka-button" @click="beginMove(task, anchor)"><CalendarClock :size="14" />重新安排</button></div></InlineExpansion><button v-if="overdue.length > 4" class="sc-clear" :aria-expanded="expanded" aria-controls="schedule-more-overdue" @click="expanded = !expanded">{{ expanded ? '收起' : '展开全部逾期任务' }}</button></section>
    <div class="sc-calendar" :class="{ 'sc-day-view': mode === 'day' }">
      <section v-for="date in dates" :key="date.date" v-glass="glass" class="ka-panel ka-workspace-glass sc-day" :class="{ 'is-today': date.date === today }" :aria-label="date.date + '日程'" @dragover.prevent @drop.prevent="dropped(date.date, $event)">
        <header class="sc-day-heading"><button :aria-label="'查看 ' + date.date + ' 单日'" @click="anchor = date.date; mode = 'day'"><span>{{ date.date === today ? '今天' : date.weekday }}</span><strong>{{ date.date.slice(5).replace('-', ' / ') }}</strong></button><span class="sc-count">{{ date.tasks.length }} 项</span></header>

        <div class="sc-day-tasks"><article v-for="task in date.tasks" :key="task.id" class="sc-task" :class="{ 'is-done': task.status === 'done' }" :draggable="task.status !== 'done'" :style="{ borderLeftColor: store.goals.find(goal => goal.id === task.goalId)?.color }" @dragstart="dragTask(task, $event)"><button class="sc-task-main" @click="openTask(task.id)"><small>{{ goalName(task.goalId) }}</small><strong>{{ task.parentId ? '↳ ' : '' }}{{ task.title }}</strong><span><Clock3 :size="12" />{{ task.dueTime || '全天' }} · {{ task.hours }}h<em v-if="task.status !== 'todo'">{{ statusLabel[task.status] }}</em></span></button><button v-if="task.status !== 'done'" class="sc-move" :aria-label="'调整日期：' + task.title" @click="beginMove(task)"><CalendarClock :size="14" /></button></article><p v-if="!date.tasks.length" class="sc-empty">这天还没有安排</p></div>
        <button class="sc-add" :aria-label="'在 ' + date.date + ' 新建任务'" @click="openTask('', date.date)"><Plus :size="14" />添加任务</button>
      </section>
    </div>
    <p class="sc-footnote">时长统计当前周／日内的未完成任务，父子任务分别计时。点击日期查看单日，拖动任务或点击调期图标可调整日期。</p>
    <NModal transform-origin="mouse" v-model:show="moveOpen" preset="card" title="调整任务日期" class="ka-dialog"><form class="ka-form" @submit.prevent="applyMove"><template v-if="moving"><p>{{ moving.title }}</p><p class="sc-footnote">原日期 {{ moving.date }}{{ moving.dueTime ? ' ' + moving.dueTime : '' }} · {{ moving.hours }}h</p><label>新日期<input v-model="moveDate" type="date" required aria-label="任务新日期" /></label><label v-if="moving.remindAt" class="sc-checkbox"><input v-model="shiftReminder" type="checkbox" />提醒时间同步移动相同天数</label><p v-if="moving.remindAt" class="sc-footnote">原提醒 {{ moving.remindAt.replace('T', ' ') }}；具体时刻保持不变。</p><div v-if="warnings.length" class="sc-move-warnings"><p v-for="warning in warnings" :key="warning">{{ warning }}</p><label class="sc-checkbox"><input v-model="acknowledged" type="checkbox" />我已了解，仍要调整</label></div></template><p v-else class="ka-error">任务已不存在，请关闭后重试。</p><p v-if="moveError" class="ka-error" role="alert">{{ moveError }}</p><div class="ka-form-actions"><button type="button" class="ka-button" @click="moveOpen = false">取消</button><button type="submit" class="ka-button ka-primary" :disabled="!moving || !validDate(moveDate) || moveDate === moving.date || (warnings.length > 0 && !acknowledged)">确认调整</button></div></form></NModal>
  </div>
</template>
<style scoped>
.sc-page { gap:18px; }
.sc-switch { display:flex; padding:3px; border:1px solid #cee4ff26; border-radius:10px; gap:2px; flex:none; }
.sc-switch button { border:0; border-radius:7px; background:transparent; color:#b5c8de; padding:6px 13px; font:inherit; font-size:12px; cursor:pointer; }
.sc-switch button[aria-pressed=true] { background:#d9eaff1c; color:#fff; }
.sc-checkbox { display:flex; align-items:center; gap:8px; }
.sc-navigation { flex:1; flex-wrap:wrap; }
.sc-icon { display:grid; place-items:center; flex:none; border:0; border-radius:8px; background:transparent; color:#c7d8ed; cursor:pointer; padding:5px; }
.sc-icon:hover { background:#ffffff15; }
.sc-date { color:#c6d9ec; }
.sc-date input,.sc-filter input:not([type=checkbox]),.sc-filter select { border:1px solid #d2e7ff23; border-radius:9px; background:#2035474d; color:#dfedfc; padding:7px 9px; font:inherit; font-size:12px; min-width:0; color-scheme:dark; }
.sc-range { color:#aebfd3; font-size:11px; }
.sc-switch { display:flex; padding:3px; border:1px solid #cee4ff26; border-radius:10px; gap:2px; }
.sc-switch button { border:0; border-radius:7px; background:transparent; color:#b5c8de; padding:6px 15px; font:inherit; cursor:pointer; }
.sc-switch button[aria-pressed=true] { background:#d9eaff1c; color:#fff; }
.sc-filter { width:100%; flex-wrap:wrap; border-top:1px solid #ffffff13; padding-top:12px; color:#b9cbe0; }
.sc-filter input:not([type=checkbox]) { width:160px; }
.sc-filter select { max-width:200px; }
.sc-filter select option { background:#233647; }
.sc-checkbox { font-size:12px; color:#c0d0e2; }
.sc-checkbox input { accent-color:#a9c8e8; }
.sc-clear { background:transparent; border:0; color:#c3d9ed; font:inherit; font-size:11px; padding:5px 0; cursor:pointer; }
.sc-summary { display:flex; align-items:center; justify-content:space-between; gap:16px; padding:13px 17px; }
.sc-summary-primary { display:flex; align-items:baseline; gap:12px; min-width:0; }
.sc-summary-primary>span { color:#b8ccdf; font-size:12px; }
.sc-summary-primary>strong { color:#e8f2ff; font-size:27px; font-weight:500; letter-spacing:-.6px; white-space:nowrap; }
.sc-summary-primary small { font-size:12px; font-weight:400; color:#acbfd5; }
.sc-calendar { display:grid; grid-template-columns:repeat(7,minmax(0,1fr)); gap:9px; align-items:start; }
.sc-day { border-radius:15px; overflow:hidden; min-height:315px; display:flex; flex-direction:column; }
.sc-day.is-today { border-color:#bbd8ff69; }
.sc-day-heading { display:flex; align-items:center; justify-content:space-between; padding:13px 10px 10px; gap:4px; }
.sc-day-heading>button { text-align:left; padding:0; border:0; background:transparent; color:#d4e3f6; cursor:pointer; }
.sc-day-heading span { display:block; font-size:10px; color:#afc2d8; }
.sc-day-heading strong { display:block; font-size:15px; font-weight:500; margin-top:5px; white-space:nowrap; }
.sc-day-heading .sc-count { font-size:10px; white-space:nowrap; }
.sc-day-tasks { padding:9px 7px; flex:1; display:flex; flex-direction:column; gap:8px; }
.sc-task { position:relative; border:1px solid #d5e7ff19; border-left:2px solid #b2c8e8; border-radius:9px; background:#ffffff05; }
.sc-task:hover { background:#ffffff0c; }
.sc-task-main { display:block; width:100%; padding:9px 8px 26px; border:0; text-align:left; background:transparent; color:#dce9f9; cursor:pointer; }
.sc-task-main small { display:block; font-size:10px; color:#b2c2d7; overflow-wrap:anywhere; }
.sc-task-main strong { display:block; font-size:12px; font-weight:500; line-height:1.7; margin:6px 0 9px; overflow-wrap:anywhere; }
.sc-task-main span { display:flex; flex-wrap:wrap; gap:4px; align-items:center; font-size:10px; color:#b8cadf; }
.sc-task-main em { font-size:10px; font-style:normal; color:#d7c5ab; }
.sc-move { position:absolute; bottom:4px; right:4px; background:transparent; border:0; border-radius:5px; padding:5px; color:#afc7df; cursor:pointer; }
.sc-move:hover { background:#ffffff14; color:#fff; }
.sc-task.is-done { opacity:.55; }
.sc-task.is-done strong { text-decoration:line-through; }
.sc-empty { text-align:center; color:#9fb4cb; font-size:11px; margin:20px 0; }
.sc-add { display:flex; align-items:center; justify-content:center; gap:5px; background:transparent; border:0; border-top:1px solid #ffffff0b; padding:12px 5px; color:#b7ccdf; cursor:pointer; font:inherit; font-size:11px; }
.sc-add:hover { background:#ffffff08; color:#fff; }
.sc-overdue { padding:15px 18px; }
.sc-overdue header { display:flex; align-items:center; flex-wrap:wrap; gap:8px; color:#dfc19e; margin-bottom:8px; }
.sc-overdue header strong { font-size:12px; font-weight:500; }
.sc-overdue header small { font-size:11px; color:#acbfd3; }
.sc-overdue-row { display:flex; align-items:center; gap:14px; padding:8px 0; border-top:1px solid #ffffff10; }
.sc-overdue-row>button:first-child { flex:1; text-align:left; min-width:0; border:0; background:transparent; color:#dce8f8; cursor:pointer; }
.sc-overdue-row strong { display:block; font-size:12px; font-weight:500; overflow-wrap:anywhere; }
.sc-overdue-row small { display:block; font-size:10px; color:#aebfd2; margin-top:4px; }
.sc-footnote { color:#a9bdd4; font-size:11px; line-height:1.9; margin:0; }
.sc-move-warnings { padding:10px 12px; border:1px solid #e2bf8e38; border-radius:10px; background:#d4a56f08; color:#e6c89f; font-size:12px; line-height:1.8; }
.sc-day-view { grid-template-columns:1fr; }
.sc-day-view .sc-day-tasks { display:grid; grid-template-columns:repeat(auto-fill,minmax(210px,1fr)); align-content:start; }
.sc-day-view .sc-day { min-height:290px; }
@media(max-width:1300px) { .sc-calendar:not(.sc-day-view) { grid-template-columns:repeat(4,minmax(0,1fr)); } }
@media(max-width:800px) { .sc-calendar:not(.sc-day-view) { grid-template-columns:repeat(2,minmax(0,1fr)); } }
@media(max-width:450px) { .sc-calendar:not(.sc-day-view) { grid-template-columns:1fr; } .sc-day { min-height:220px; } .sc-summary { gap:10px; padding:12px 14px; } .sc-summary-primary { gap:8px; } .sc-summary-primary>span { font-size:11px; } .sc-summary-primary>strong { font-size:25px; } }
</style>
