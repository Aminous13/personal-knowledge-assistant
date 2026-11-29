<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { NSelect, NModal, useDialog, useMessage } from 'naive-ui'
import { ArrowRight, Check, GitBranch, Pencil, RefreshCw, X } from 'lucide-vue-next'
import { store, applyAccepted, available, validateProposalWindow } from '../store'
import { knowledge } from '../knowledge'
import { day, capacity, applyProposals, validateTask, type Proposal, type Task } from '../domain'
import { modelAvailable, planGoal } from '../knowledgeModel'
import { apiSettingsLocation } from '../navigation'
import { proposalGoalId, proposalsForGoal } from '../goalPlanning'
const props=defineProps<{goalId?:string}>()
const filterGoal=ref('')
const goalScope=computed(()=>props.goalId ?? filterGoal.value)
const scoped=computed(()=>proposalsForGoal(store.proposals,store.tasks,goalScope.value))
watch(()=>store.goals.map(goal=>goal.id),ids=>{if(filterGoal.value && !ids.includes(filterGoal.value))filterGoal.value=''})

const dialog = useDialog()
const message = useMessage()
const filter = ref('all')
const editing = ref(false)
const draft = ref<Proposal>()
const generating = ref(false)
const generationOpen = ref(false)
const selectedGoal = ref('')
const instruction = ref('')
const generationError = ref('')
const accepted = computed(() => scoped.value.filter(proposal => proposal.decision === 'accepted' && !proposal.applied))
const shown = computed(() => scoped.value.filter(proposal => filter.value === 'all' || proposal.decision === filter.value))
const preview = computed(() => {
  try { return { tasks: applyProposals(store.tasks, scoped.value), error: '' } }
  catch (error) { return { tasks: store.tasks, error: (error as Error).message } }
})
const conflicts = computed(() => Array.from({ length: 7 }, (_, index) => day(index)).map(date => ({
  date, load: capacity(preview.value.tasks, date), cap: available(date),
})).filter(date => date.load > date.cap))
const tabs = [{ id: 'all', name: '全部建议' }, { id: 'pending', name: '待审核' }, { id: 'accepted', name: '已接受' }, { id: 'rejected', name: '已拒绝' }]

function openGeneration() {
  selectedGoal.value = goalScope.value || (store.goals.find(goal => goal.status === '进行中' && goal.date >= day())?.id ?? '')
  generationError.value = ''
  generationOpen.value = true
}
async function generate() {
  if (generating.value) return
  const goal = store.goals.find(item => item.id === selectedGoal.value)
  if (!goal) { generationError.value = '请选择一个目标。'; return }
  if (goal.date < day()) { generationError.value = '目标已经到期，请先调整截止日期。'; return }
  const related = store.tasks.filter(task => task.goalId === goal.id)
  if (related.length > 100) { generationError.value = '单次规划最多参考 100 项任务，请先整理目标下的任务。'; return }
  generating.value = true
  generationError.value = ''
  try {
    const lastDay = goal.date < day(365) ? goal.date : day(365)
    const capacities = Object.fromEntries(Array.from({ length: 366 }, (_, index) => day(index))
      .filter(date => date <= lastDay).map(date => [date, Math.max(0, available(date) - capacity(store.tasks, date))]))
    const result = await planGoal({ ...goal, date: lastDay }, related, capacities, day(), instruction.value.trim())
    if (!store.goals.some(item => item.id === goal.id)) throw Error('目标已删除，请重新选择目标。')
    if (!Array.isArray(result.items) || result.items.length > 8) throw Error('模型返回的草案格式无效。')
    const proposals: Proposal[] = result.items.map(item => {
      if (typeof item.reason !== 'string' || !item.reason.trim()) throw Error('草案缺少规划理由。')
      const task: Task = {
        id: crypto.randomUUID(), title: item.title, date: item.date, hours: item.hours,
        goalId: goal.id, priority: '中', status: 'todo',
      }
      const error = validateTask(task, store.tasks)
      if (error || item.date < day() || item.date > lastDay) throw Error(error || '草案日期超出目标范围。')
      return { id: task.id, type: '新建', title: task.title, date: task.date, hours: task.hours,
        goalId: goal.id, reason: item.reason, decision: 'pending', applied: false }
    })
    store.proposals.unshift(...proposals)
    generationOpen.value = false
    filter.value = 'pending'
    message.success(proposals.length ? '规划草案已生成，请逐项审核' : '当前目标暂无适合新增的任务建议')
  } catch (error) {
    const code = error instanceof Error ? error.message : ''
    generationError.value = code === 'AI_CONFIGURATION_ERROR' ? '请在设置 → API 与模型中配置规划模型，或配置可沿用的问答模型。'
      : code === 'AI_TIMEOUT' ? '模型响应超时，请稍后重试。'
      : code === 'MODEL_UNAVAILABLE' ? '请在 Windows 或 Android 应用中生成 AI 规划。'
      : '规划生成未完成，请检查目标日期、模型设置和网络后重试。'
  } finally { generating.value = false }
}
function edit(proposal: Proposal) {
  draft.value = { ...proposal, goalId: proposalGoalId(proposal,store.tasks) ?? props.goalId ?? store.goals[0]?.id }
  editing.value = true
}
function save() {
  if (!draft.value || !store.goals.some(goal => goal.id === draft.value?.goalId)) { message.error('请选择目标'); return }
  const sample: Proposal = { ...draft.value, decision: 'accepted', applied: false }
  try {
    validateProposalWindow(sample)
    applyProposals(store.tasks, [sample])
    const original = store.proposals.find(proposal => proposal.id === sample.id)
    if (!original) throw Error('这条草案已不存在')
    Object.assign(original, sample)
    editing.value = false
    message.success('已修改并接受，等待确认应用')
  } catch (error) { message.error((error as Error).message) }
}
function apply() {
  const ids=accepted.value.map(proposal=>proposal.id)
  dialog.warning({
    title: '应用 ' + accepted.value.length + ' 项建议？',
    content: conflicts.value.length ? '将更新已接受的任务建议，部分日期仍有容量冲突，可继续调整排期。' : '确认后会更新任务清单。',
    positiveText: '确认应用', negativeText: '继续审核',
    onPositiveClick: () => {
      try { applyAccepted(ids); message.success('规划已应用到任务') }
      catch (error) { message.error((error as Error).message); return false }
    },
  })
}
</script>

<template>
  <section class="ka-planning-review" aria-label="AI 规划草案">
    <header class="ka-planning-heading">
      <div><h2>{{ goalId ? 'AI 规划' : '规划草案' }}</h2><p>结合目标与已有任务生成建议，审核后加入任务和日程。</p></div>
      <button class="ka-button ka-primary" :disabled="generating || !store.goals.length" @click="openGeneration"><RefreshCw :size="16" />生成规划草案</button>
    </header>
    <label v-if="!goalId" class="ka-planning-scope">查看目标<NSelect v-model:value="filterGoal" aria-label="按目标筛选草案" :options="[{label:'全部目标',value:''},...store.goals.map(goal=>({label:goal.name,value:goal.id}))]" /></label>
    <p v-if="!store.goals.length" class="card ka-empty">先<RouterLink to="/goals">创建一个目标</RouterLink>，再生成规划。</p>
    <p v-else-if="!modelAvailable" class="card ka-empty">可在 Windows 或 Android 应用内配置模型并生成 AI 规划。知识问答转入的草案可在这里审核。</p>
    <div class="planning-layout">
      <div>
        <div class="proposal-tabs">
          <button v-for="tab in tabs" :key="tab.id" :class="{ active: filter === tab.id }" @click="filter = tab.id">{{ tab.name }}</button>
          <button class="accept-all" @click="scoped.forEach(proposal => { if (proposal.decision === 'pending' && !proposal.applied) proposal.decision = 'accepted' })">接受当前范围待审核</button>
        </div>
        <p v-if="preview.error" class="ka-error" role="alert">{{ preview.error }}</p>
        <article v-for="proposal in shown" :key="proposal.id" class="card proposal" :class="{ rejected: proposal.decision === 'rejected', applied: proposal.applied }">
          <div class="proposal-top"><span class="proposal-type">{{ proposal.type }}任务</span><span class="proposal-state">{{ proposal.applied ? '已应用' : proposal.decision === 'pending' ? '待审核' : proposal.decision === 'accepted' ? '已接受 · 待应用' : '已拒绝' }}</span></div>
          <h3>{{ proposal.title }}</h3>
          <div class="proposal-diff">
            <div><small>当前任务</small><p>{{ proposal.type === '新建' ? '待新建' : (proposal.before ?? store.tasks.find(task => task.id === proposal.taskId))?.title ?? '原任务已不存在' }}</p></div>
            <ArrowRight :size="18" />
            <div><small>建议安排</small><p>{{ proposal.title }}</p><span>{{ proposal.date }} · {{ proposal.hours }}h</span></div>
          </div>
          <div class="proposal-reason"><GitBranch :size="14" /><p>{{ proposal.reason }}</p></div>
          <div v-if="proposal.sourceIds?.length" class="ka-related-links"><RouterLink v-for="id in proposal.sourceIds" :key="id" :to="{ path: '/library', query: { source: id } }">{{ knowledge.sources.find(source => source.id === id)?.title ?? '资料已删除' }}</RouterLink></div>
          <div v-if="!proposal.applied" class="proposal-actions">
            <button @click="proposal.decision = 'rejected'"><X :size="14" />拒绝</button>
            <button v-if="proposal.decision !== 'pending'" @click="proposal.decision = 'pending'">撤回决定</button>
            <button @click="edit(proposal)"><Pencil :size="13" />修改后接受</button>
            <button class="accept" :disabled="proposal.decision === 'accepted'" @click="proposal.decision = 'accepted'"><Check :size="14" />接受建议</button>
          </div>
        </article>
        <p v-if="!shown.length" class="card ka-empty">这个分类还没有规划建议。</p>
      </div>
      <aside class="review-aside">
        <section class="card">
          <div class="section-head"><h2>应用预览</h2></div>
          <div class="review-count"><strong>{{ accepted.length }}</strong><span>项建议等待应用</span></div>
          <p>{{ conflicts.length ? '未来七天有 ' + conflicts.length + ' 天超出可用容量。' : '未来七天容量正常。' }}</p>
          <div v-for="item in conflicts" :key="item.date" class="review-stat"><span>{{ item.date }}</span><b>{{ item.load }} / {{ item.cap }}h</b></div>
          <button class="primary" :disabled="!accepted.length || !!preview.error" @click="apply"><Check :size="16" />应用已接受建议</button>
        </section>
      </aside>
    </div>
    <NModal transform-origin="mouse" v-model:show="generationOpen" preset="card" title="生成规划草案" class="ka-dialog" :closable="!generating" :mask-closable="!generating" :close-on-esc="!generating">
      <form class="ka-form" @submit.prevent="generate">
        <label>关联目标<NSelect v-model:value="selectedGoal" :disabled="generating || !!goalId" aria-label="关联目标" placeholder="请选择目标" :options="store.goals.map(goal => ({label:goal.name,value:goal.id}))" /></label>
        <label>规划偏好<textarea v-model="instruction" rows="3" maxlength="2000" placeholder="例如每天最多一小时，先复习基础知识" :disabled="generating" /></label>
        <p class="ka-model-status">使用独立的规划模型；未单独配置时沿用问答配置。<RouterLink v-if="!generating" :to="apiSettingsLocation" @click="generationOpen = false">管理 API Key</RouterLink></p>
        <p class="ka-model-status">会将目标、已有任务和每日可用容量发送给问答模型，单次最多生成 8 项建议，规划范围最长一年。</p>
        <p v-if="generationError" class="ka-error" role="alert">{{ generationError }}</p>
        <div class="ka-form-actions"><button type="button" class="ka-button" :disabled="generating" @click="generationOpen = false">取消</button><button class="ka-button ka-primary" type="submit" :disabled="generating || !modelAvailable">{{ generating ? '正在生成…' : '生成草案' }}</button></div>
      </form>
    </NModal>
    <NModal transform-origin="mouse" v-model:show="editing" preset="card" title="修改建议后接受" class="ka-dialog">
      <form v-if="draft" class="ka-form" @submit.prevent="save">
        <label>关联目标<NSelect v-model:value="draft.goalId" :disabled="!!goalId || draft.type !== '新建'" aria-label="关联目标" :options="store.goals.map(goal => ({label:goal.name,value:goal.id}))" /></label>
        <label>任务名称<input v-model="draft.title" required maxlength="200" /></label>
        <label>安排日期<input v-model="draft.date" type="date" required /></label>
        <label>预计工时<input v-model.number="draft.hours" type="number" min="0.25" max="24" step="0.25" required /></label>
        <label>依赖任务<NSelect :value="draft.dependsOn ?? null" @update:value="value => { if (draft) draft.dependsOn = value ?? undefined }" clearable aria-label="依赖任务" placeholder="无依赖" :options="store.tasks.filter(item => item.id !== draft?.taskId).map(task => ({label:task.title,value:task.id}))" /></label>
        <div class="ka-form-actions"><button type="button" class="ka-button" @click="editing = false">取消</button><button class="ka-button ka-primary" type="submit">保存并接受</button></div>
      </form>
    </NModal>
  </section>
</template>

<style scoped>
.ka-planning-review { display:grid;gap:16px;min-width:0; }
.ka-planning-heading { display:flex;align-items:center;justify-content:space-between;gap:16px;flex-wrap:wrap; }
.ka-planning-heading h2 { font-size:20px;line-height:1.3;margin:0; }
.ka-planning-heading p { color:var(--ka-muted);font-size:12px;line-height:1.6;margin:5px 0 0; }
.ka-planning-scope { display:flex;align-items:center;gap:12px;color:var(--ka-muted);font-size:12px; }
.ka-planning-scope .n-select { max-width:280px;min-width:150px; }
.ka-planning-review .card { border-radius:var(--theme-radius,20px);background:var(--theme-card,var(--card));border-color:var(--theme-line,var(--ka-rim)); }
.ka-planning-review .review-stat b { color:var(--ka-ink); }
.ka-planning-review .proposal-type { color:var(--theme-accent,#c8b1f9); }
.ka-planning-review .proposal-diff > div { background:var(--secondary-field-fill);border:1px solid var(--ka-rim); }
</style>
