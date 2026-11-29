<script setup lang="ts">
import { useWorkspaceGlass } from '../appearance'
import { computed, nextTick, onBeforeUnmount, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { NSelect, NModal, useDialog, useMessage } from 'naive-ui'
import {
  ArrowDownRight, ArrowRight, ArrowUp, ArrowUpRight, BookOpen, FileText,
  Check, ChevronDown, History, LibraryBig, Plus, Search, Settings2, Sparkles, Target, X,
} from 'lucide-vue-next'
import KnowledgeEditor from '../components/KnowledgeEditor.vue'
import ReminderPanel from '../components/ReminderPanel.vue'
import ImminentTasks from '../components/ImminentTasks.vue'
import InlineExpansion from '../components/InlineExpansion.vue'
import { rectangleFrame, SurfaceAnimator } from '../surfaceMotion'
import { day } from '../domain'
import { findCitations, knowledge, sourceChunks, type Citation, type Source } from '../knowledge'
import { askModel, modelAvailable, modelStatus as connections, readModelStatus } from '../knowledgeModel'
import { combineCitations, forgetVectorIndex, hasVectorIndex, indexSource, semanticCitations } from '../knowledgeVectors'
import { store } from '../store'
import { preferences } from '../preferences'
import { apiSettingsLocation } from '../navigation'

const route = useRoute()
const router = useRouter()
const dialog = useDialog()
const message = useMessage()
const props = defineProps<{ view: 'home' | 'library' }>()
// Route props keep the leaving page stable while the next route fades in.
const library = computed(() => props.view === 'library')
const isActiveView = () => route.path === (library.value ? '/library' : '/')
const editOpen = ref(false)
const editing = ref<Source>()
const sourceOpen = ref(false)
const activeSourceId = ref('')
const activeCitation = ref<Citation>()
const search = ref('')
const scope = ref('')
const scopeOpen = ref(false)
const scopeSearch = ref('')
const scopeTrigger = ref<HTMLButtonElement>()
const scopeSurface = ref<HTMLElement>()
const scopeMorphing = ref(false)
let scopeAnimator: SurfaceAnimator | undefined
let scopeMotionElement: HTMLElement | undefined
let scopeKeyboard = false
function openScopeKeyboard() { scopeKeyboard = true; scopeOpen.value = true }
function scopeKey(event: KeyboardEvent) {
  if (event.key !== 'Tab' || !scopeSurface.value) return
  const controls=Array.from(scopeSurface.value.querySelectorAll<HTMLElement>('input,button:not([disabled])'))
  const first=controls[0],last=controls.at(-1)
  if(event.shiftKey && document.activeElement===first){event.preventDefault();last?.focus()}
  else if(!event.shiftKey && document.activeElement===last){event.preventDefault();first?.focus()}
}
const historyOpen = ref(false)
const expandedCitation = ref<number | null>(null)
const question = ref('')
const currentId = ref('')
const useModel = ref(modelAvailable && preferences.defaultAI)
const asking = ref(false)
function openApiSettings(){sourceOpen.value=false;void router.push(apiSettingsLocation)}
const indexingId = ref('')
const indexProgress = ref('')
const sourceIndexed = ref(false)
const modelBusy = computed(() => asking.value || !!indexingId.value)
const modelStatus = ref({ id: '', message: '' })
const planOpen = ref(false)
const planGoal = ref('')
const planTitle = ref('')
const planDate = ref(day())
const planHours = ref(0.5)
const current = computed(() => knowledge.history.find(exchange => exchange.id === currentId.value))
const planSources = computed(() => {
  const exchange = current.value
  if (!exchange) return []
  const citations = exchange.answer?.length
    ? exchange.answer.flatMap(block => block.citations.map(number => exchange.citations[number - 1]))
    : exchange.citations
  return [...new Set(citations.map(citation => citation.sourceId)
    .filter(id => knowledge.sources.some(source => source.id === id)))]
})
const activeSource = computed(() => knowledge.sources.find(source => source.id === activeSourceId.value))
const activeChunks = computed(() => activeSource.value ? sourceChunks(activeSource.value) : [])
const activeParagraphs = computed(() => activeChunks.value.map(chunk => chunk.excerpt))
const currentCitation = computed(() => activeCitation.value && activeParagraphs.value[activeCitation.value.paragraph - 1] === activeCitation.value.excerpt)
const sorted = computed(() => [...knowledge.sources].sort((a, b) => b.updated - a.updated))
const scopeLabel = computed(() => knowledge.sources.find(source => source.id === scope.value)?.title ?? '全部资料')
const scopeChoices = computed(() => sorted.value.filter(source =>
  [source.title, source.category].some(value => value.toLowerCase().includes(scopeSearch.value.trim().toLowerCase()))))
watch(currentId, () => { expandedCitation.value = null })
watch(() => knowledge.sources.map(source => source.id), ids => {
  if (scope.value && !ids.includes(scope.value)) scope.value = ''
})

function chooseScope(id: string) {
  scope.value = id
  scopeOpen.value = false
  scopeSearch.value = ''
  scopeTrigger.value?.focus()
}

function closeScope() {
  scopeOpen.value = false
  scopeTrigger.value?.focus()
}

function positionScope(element: Element) {
  const trigger = scopeTrigger.value
  if (!trigger || !(element instanceof HTMLElement)) return
  const rect = trigger.getBoundingClientRect()
  const width = Math.min(308, window.innerWidth - 24)
  const left = Math.max(12, Math.min(rect.right - width, window.innerWidth - width - 12))
  const top = Math.max(12, rect.top)
  element.style.left = left + 'px'
  element.style.top = top + 'px'
  element.style.width = width + 'px'
  element.style.maxHeight = Math.max(80, window.innerHeight - top - 12) + 'px'
  element.style.setProperty('--scope-trigger-width', rect.width + 'px')
  element.style.setProperty('--scope-trigger-height', rect.height + 'px')
  scopeMorphing.value = true
}

function cancelScopeAnimation() { scopeAnimator?.cancel() }
function resetScopeAnimation() { scopeAnimator?.reset() }
onBeforeUnmount(resetScopeAnimation)
function morphScope(element: Element, done: () => void, opening: boolean) {
  const trigger = scopeTrigger.value
  if (!trigger || !(element instanceof HTMLElement)) { done(); return }
  if (scopeMotionElement !== element) { scopeAnimator?.reset(); scopeAnimator = new SurfaceAnimator(element); scopeMotionElement = element }
  scopeAnimator!.cancel()
  const compact = rectangleFrame(trigger.getBoundingClientRect(), getComputedStyle(trigger).borderRadius)
  const full = rectangleFrame(element.getBoundingClientRect(), getComputedStyle(element).borderRadius)
  const content = element.querySelector<HTMLElement>('.ka-scope-panel')
  scopeAnimator!.play(compact, full, opening, content ? [content] : [], done)
}

watch(scopeOpen, (open, _, onCleanup) => {
  if (!open) return
  if(scopeKeyboard)void nextTick(()=>{if(scopeOpen.value)scopeSurface.value?.querySelector('input')?.focus();scopeKeyboard=false})
  function onScroll(event: Event) {
    if (event.target instanceof Node && scopeSurface.value?.contains(event.target)) return
    closeScope()
  }
  window.addEventListener('resize', closeScope)
  window.addEventListener('scroll', onScroll, true)
  onCleanup(() => {
    window.removeEventListener('resize', closeScope)
    window.removeEventListener('scroll', onScroll, true)
  })
})
const sources = computed(() => {
  const query = search.value.trim().toLowerCase()
  return library.value ? sorted.value.filter(source => [source.title, source.category, source.body]
    .some(value => value.toLowerCase().includes(query))) : sorted.value.slice(0, 3)
})
const prompts = ['如何做每周复盘？', '刻意练习有哪些步骤？', '怎样把目标拆成任务？']
const today = new Intl.DateTimeFormat('zh-CN', { month: 'long', day: 'numeric', weekday: 'long' }).format(new Date())

watch([sourceOpen, activeSource, connections, indexingId], ([open, source, status, indexing], _, onCleanup) => {
  sourceIndexed.value = false
  if (!open || !source || indexing || !status || status.embedding.source === 'missing') return
  let current = true
  onCleanup(() => { current = false })
  void hasVectorIndex(source, status.embedding.model).then(indexed => {
    if (current) sourceIndexed.value = indexed
  }).catch(() => {})
})

watch(() => route.query.add, value => {
  if (!isActiveView()) return
  if (value === '1') {
    add()
    void router.replace({ path: route.path, query: { ...route.query, add: undefined } })
  }
}, { immediate: true })

watch(() => [route.query.source, route.path], ([id, path]) => {
  if (!isActiveView()) return
  if (typeof id !== 'string') return
  if (path === '/library') openSource(id)
  else scope.value = id
  void router.replace({ path: route.path, query: { ...route.query, source: undefined } })
}, { immediate: true })

function add(source?: Source) {
  editing.value = source
  editOpen.value = true
}

function openSource(sourceId: string, citation?: Citation) {
  activeSourceId.value = sourceId
  activeCitation.value = citation
  sourceOpen.value = true
}
function sendOnEnter(event: KeyboardEvent) {
  if (event.isComposing || event.shiftKey || event.ctrlKey || event.metaKey || event.altKey) return
  event.preventDefault()
  ask()
}

async function ask(text = question.value) {
  const trimmed = text.trim()
  if (!trimmed || modelBusy.value) return
  scopeOpen.value = false
  const selectedId = scope.value
  const selectedSources = knowledge.sources.filter(source => !selectedId || source.id === selectedId)
  const citations = findCitations(trimmed, selectedSources)
  const exchange = {
    id: crypto.randomUUID(),
    question: trimmed,
    citations,
  }
  knowledge.history = [exchange, ...knowledge.history].slice(0, 40)
  currentId.value = exchange.id
  question.value = ''
  if (!modelAvailable || !useModel.value || !selectedSources.length) return

  asking.value = true
  modelStatus.value = { id: exchange.id, message: '正在检索相关原文…' }
  let searchNotice = ''
  try {
    let semantic: Citation[] = []
    try {
      const config = connections.value ?? await readModelStatus()
      if (config.embedding.source !== 'missing') {
        semantic = await semanticCitations(trimmed, selectedSources, config.embedding.model)
      }
    } catch {
      searchNotice = '向量检索暂不可用，已使用关键词检索。'
    }
    const saved = knowledge.history.find(item => item.id === exchange.id)
    if (!saved) return
    const candidates = combineCitations(semantic, citations)
    const evidenceSources = selectedSources.filter(source => candidates.some(citation => citation.sourceId === source.id))
    if (evidenceSources.some(source => !knowledge.sources.includes(source))) {
      saved.citations = findCitations(trimmed, knowledge.sources, selectedId)
      modelStatus.value.message = '资料已变动，已重新检索。可再次提问生成回答。'
      return
    }
    saved.citations = candidates
    if (!candidates.length) {
      modelStatus.value.message = searchNotice
      return
    }
    modelStatus.value.message = '正在根据资料生成回答…'
    const answer = await askModel(trimmed, candidates)
    if (evidenceSources.some(source => !knowledge.sources.includes(source))) {
      saved.citations = findCitations(trimmed, knowledge.sources, selectedId)
      modelStatus.value.message = '资料已变动，已重新检索。可再次提问生成回答。'
      return
    }
    saved.answer = answer
    modelStatus.value.message = searchNotice
  } catch (error) {
    const code = error instanceof Error ? error.message : ''
    modelStatus.value.message = code === 'AI_CONFIGURATION_ERROR'
      ? '请在设置 → API 与模型中配置问答 Key。当前已保留原文检索结果。'
      : code === 'AI_TIMEOUT'
        ? '百炼响应超时，当前已展示本地检索结果。'
        : 'AI 回答暂不可用，当前已展示本地检索结果。'
    if (currentId.value === exchange.id && !question.value) question.value = trimmed
  } finally {
    asking.value = false
  }
}

function startIndex(source: Source) {
  if (modelBusy.value || sourceIndexed.value) return
  if (connections.value?.embedding.source === 'missing') {
    sourceOpen.value = false
    openApiSettings()
    return
  }
  dialog.info({
    title: '为这份资料建立向量索引？',
    content: '将把这份资料的正文分段发送给百炼向量接口。向量索引保存在这个设备上。',
    positiveText: '开始建立',
    negativeText: '取消',
    onPositiveClick: () => { void buildIndex(source) },
  })
}

async function buildIndex(source: Source) {
  if (modelBusy.value) return
  indexingId.value = source.id
  indexProgress.value = '正在准备向量索引…'
  try {
    const config = await readModelStatus()
    if (config.embedding.source === 'missing') {
      sourceOpen.value = false
      openApiSettings()
      message.info('先配置向量模型的 API Key。')
      return
    }
    const count = await indexSource(
      source, config.embedding.model, () => knowledge.sources.includes(source),
      (done, total) => { indexProgress.value = `已向量化 ${done} / ${total} 段` },
    )
    message.success(`向量索引已建立，共 ${count} 段`)
  } catch (error) {
    const code = error instanceof Error ? error.message : ''
    message.error(code === 'AI_AUTHENTICATION_ERROR'
      ? '百炼拒绝了向量 Key 或模型权限。请核对向量通道。'
      : code === 'SOURCE_CHANGED' ? '资料已变动。请重新建立向量索引。' : '向量索引未建立，请检查模型设置或稍后重试。')
  } finally {
    indexingId.value = ''
    indexProgress.value = ''
  }
}

function askSource(source: Source) {
  scope.value = source.id
  sourceOpen.value = false
  void router.push({ path: '/', query: { source: source.id } })
}

function remove(source: Source) {
  dialog.warning({
    title: '删除这份资料？',
    content: '资料将从知识库和后续检索中移除，相关 AI 回答也会清除。历史问答保留来源标题和段落编号。',
    positiveText: '删除',
    negativeText: '取消',
    onPositiveClick: () => {
      knowledge.sources = knowledge.sources.filter(item => item.id !== source.id)
      if (modelAvailable) void forgetVectorIndex(source.id).catch(() => message.warning('本地向量索引暂时无法清理。'))
      for (const exchange of knowledge.history) {
        if (exchange.citations.some(citation => citation.sourceId === source.id)) delete exchange.answer
        for (const citation of exchange.citations) {
          if (citation.sourceId === source.id) citation.excerpt = ''
        }
      }
      if (scope.value === source.id) scope.value = ''
      sourceOpen.value = false
      message.success('资料已删除')
    },
  })
}

function openPlan() {
  if (!current.value || !planSources.value.length) return
  planGoal.value = store.goals[0]?.id ?? ''
  planTitle.value = '整理行动项 · ' + current.value.question.slice(0, 55)
  planDate.value = day()
  planHours.value = 0.5
  planOpen.value = true
}

function savePlan() {
  if (!current.value || !planSources.value.length || !planTitle.value.trim() || !store.goals.some(goal => goal.id === planGoal.value)
    || !planDate.value || !Number.isFinite(planHours.value) || planHours.value <= 0 || planHours.value > 24) return
  store.proposals.unshift({
    id: crypto.randomUUID(), type: '新建', title: planTitle.value.trim(),
    goalId: planGoal.value, date: planDate.value, hours: planHours.value,
    reason: '来自知识问答：' + current.value.question,
    sourceIds: [...planSources.value],
    decision: 'pending', applied: false,
  })
  planOpen.value = false
  void router.push({path:'/goals',query:{goal:planGoal.value,view:'planning'}})
}
const glass = useWorkspaceGlass('panel')
</script>

<template>
  <div class="ka-page">
    <p v-if="knowledge.storageError" class="ka-error" role="alert">{{ knowledge.storageError }}</p>

    <template v-if="!library">
      <div class="ka-home-intro">
        <section class="ka-hero">
          <div class="ka-hero-inner">
            <p class="ka-hero-date">{{ today }}</p>
            <h1>个人知识助手</h1>
            <p class="ka-hero-description">收集资料，带着问题阅读，再把想法变成行动。</p>
            <RouterLink to="/library" class="ka-hero-link">打开知识库 <ArrowUpRight :size="16" /></RouterLink>
          </div>
        </section>
        <ImminentTasks />
      </div>

      <div class="ka-workbench">
        <section v-glass="glass" class="ka-panel ka-workspace-glass ka-ask" aria-label="知识问答">
          <header class="ka-panel-head">
            <span class="ka-icon ka-icon-blue"><Sparkles :size="18" /></span>
            <div><h2>向知识库提问</h2><p>{{ useModel ? '根据相关原文生成带引用的回答' : '在本地资料中查找相关原文' }}</p></div>
            <button ref="scopeTrigger" class="ka-scope-trigger" :class="{ 'ka-scope-origin-hidden': scopeMorphing }" :aria-expanded="scopeOpen"
              aria-controls="knowledge-scope" :aria-label="'检索范围：' + scopeLabel" :title="scopeLabel"
              @keydown.esc.stop="closeScope" @keydown.down.prevent="openScopeKeyboard"
              @click="scopeOpen = !scopeOpen"><span>{{ scopeLabel }}</span><ChevronDown :size="14" /></button>
          </header>
          <Teleport to="body">
            <div v-if="scopeOpen" class="ka-scope-backdrop" @pointerdown="closeScope" />
            <Transition :css="false" @before-enter="positionScope"
              @enter="(element, done) => morphScope(element, done, true)"
              @leave="(element, done) => morphScope(element, done, false)"
              @enter-cancelled="cancelScopeAnimation" @leave-cancelled="cancelScopeAnimation"
              @after-leave="resetScopeAnimation(); scopeMorphing = false">
            <div v-if="scopeOpen" id="knowledge-scope" ref="scopeSurface" class="ka-scope-surface"
              role="dialog" aria-label="检索范围" @keydown="scopeKey" @keydown.esc.stop="closeScope">
              <div class="ka-scope-surface-head">
                <button class="ka-scope-trigger" aria-label="收起检索范围" aria-expanded="true"
                  @click="closeScope"><span>{{ scopeLabel }}</span><ChevronDown :size="14" /></button>
              </div>
              <div class="ka-scope-panel">
              <label class="ka-scope-search"><Search :size="14" /><input v-model="scopeSearch" aria-label="搜索检索资料" placeholder="搜索资料名称或分类…" /></label>
              <div class="ka-scope-options" role="group" aria-label="选择检索范围">
                <button class="ka-scope-option" :aria-pressed="scope === ''" @click="chooseScope('')">
                  <LibraryBig :size="16" /><span><strong>全部资料</strong><small>{{ sorted.length }} 份资料</small></span><Check v-if="!scope" :size="15" />
                </button>
                <button v-for="source in scopeChoices" :key="source.id" class="ka-scope-option"
                  :aria-pressed="scope === source.id" @click="chooseScope(source.id)">
                  <FileText :size="16" /><span><strong>{{ source.title }}</strong><small>{{ source.category }} · {{ source.kind }}</small></span><Check v-if="scope === source.id" :size="15" />
                </button>
                <p v-if="!scopeChoices.length && scopeSearch" class="ka-scope-empty">没有找到匹配的资料。</p>
              </div>
              </div>
            </div>
            </Transition>
          </Teleport>
          <form class="ka-composer" @submit.prevent="ask()">
            <textarea v-model="question" aria-label="你的问题" placeholder="输入你想弄清楚的问题…" rows="2" maxlength="500" @keydown.enter="sendOnEnter" />
            <button class="ka-send" type="submit" aria-label="发送问题" :disabled="modelBusy || !question.trim()"><ArrowUp :size="20" /></button>
          </form>
          <div v-if="modelAvailable" class="ka-model-mode">
            <label><input v-model="useModel" type="checkbox" :disabled="asking" /> AI 问答</label>
            <button type="button" class="ka-model-settings" :disabled="modelBusy" @click="openApiSettings"><Settings2 :size="14" /> API 设置</button>
            <span v-if="useModel">已建索引的资料参与语义检索。问题和至多 4 段引用原文交给百炼生成回答。</span>
            <span v-if="indexingId" role="status">{{ indexProgress }}</span>
          </div>
          <div v-if="!current" class="ka-prompts">
            <button v-for="prompt in prompts" :key="prompt" :disabled="modelBusy" @click="ask(prompt)">{{ prompt }}<ArrowUpRight :size="12" /></button>
          </div>
          <Transition name="ka-reveal">
            <section v-if="current" :key="current.id" class="ka-answer" aria-live="polite">
              <div class="ka-answer-heading"><h3>{{ current.question }}</h3><button class="ka-icon-button" aria-label="关闭当前结果" @click="currentId = ''"><X :size="16" /></button></div>
              <p v-if="modelStatus.id === current.id && modelStatus.message" class="ka-model-status" role="status">{{ modelStatus.message }}</p>
              <p v-if="!current.citations.length" class="ka-empty">当前资料中未检索到相关原文。试试资料中的关键词，或添加新的资料。</p>
              <template v-else>
                <template v-if="current.answer">
                  <div v-if="current.answer.length" class="ka-generated-answer">
                    <p v-for="(block, index) in current.answer" :key="index">
                      {{ block.text }}
                      <button v-for="number in block.citations" :key="number" class="ka-citation-number"
                        :aria-label="'查看引用 ' + number" @click="openSource(current.citations[number - 1].sourceId, current.citations[number - 1])">{{ number }}</button>
                    </p>
                  </div>
                  <p v-else class="ka-model-status">模型未能依据本次检索片段生成回答。可展开下方引用核对内容，缩小资料范围后重新提问。</p>
                </template>
                <div v-for="(citation, index) in current.citations" :key="citation.sourceId + ':' + citation.paragraph" class="ka-citation">
                  <button class="ka-citation-toggle" :aria-expanded="expandedCitation === index"
                    :aria-controls="'citation-detail-' + index" @click="expandedCitation = expandedCitation === index ? null : index">
                    <span><BookOpen :size="14" /> [{{ index + 1 }}] {{ citation.title }} · {{ citation.page ? '第 ' + citation.page + ' 页 · ' : '' }}片段 {{ citation.paragraph }}</span>
                    <ChevronDown :size="14" />
                  </button>
                  <InlineExpansion :id="'citation-preview-' + index" :open="expandedCitation !== index">
                    <p class="ka-citation-preview">{{ citation.excerpt || '该资料已删除。' }}</p>
                  </InlineExpansion>
                  <InlineExpansion :id="'citation-detail-' + index" :open="expandedCitation === index">
                    <div class="ka-citation-body">
                      <p>{{ citation.excerpt || '该资料已删除。' }}</p>
                      <button class="ka-citation-original" @click="openSource(citation.sourceId, citation)">打开原文 <ArrowUpRight :size="13" /></button>
                    </div>
                  </InlineExpansion>
                </div>
                <button v-if="planSources.length" class="ka-button ka-plan" @click="openPlan"><Target :size="15" /> 转为规划草案</button>
              </template>
            </section>
          </Transition>
          <section v-if="knowledge.history.length" class="ka-history">
            <button class="ka-history-toggle" :aria-expanded="historyOpen" aria-controls="knowledge-history"
              @click="historyOpen = !historyOpen"><History :size="14" /> 查询记录 <ChevronDown :size="13" /></button>
            <InlineExpansion id="knowledge-history" :open="historyOpen">
              <div class="ka-history-items">
                <button v-for="exchange in knowledge.history" :key="exchange.id" :aria-pressed="currentId === exchange.id"
                  @click="currentId = exchange.id">{{ exchange.question }}</button>
              </div>
            </InlineExpansion>
          </section>
        </section>
        <ReminderPanel compact />
      </div>
    </template>

    <div v-if="library" class="ka-library-title">
      <div><h1>知识库</h1><p>整理你的笔记与原始资料。</p></div>
      <button class="ka-button ka-primary" @click="add()"><Plus :size="17" /> 添加资料</button>
    </div>

    <section v-glass="glass" class="ka-panel ka-workspace-glass ka-library" aria-label="资料列表">
      <header class="ka-panel-head">
        <span class="ka-icon ka-icon-violet"><LibraryBig :size="18" /></span>
        <div><h2>{{ library ? '全部资料' : '最近资料' }}</h2><p>{{ knowledge.sources.length }} 份已收藏</p></div>
        <RouterLink v-if="!library" to="/library" class="ka-view-all">查看全部 <ArrowRight :size="15" /></RouterLink>
        <label v-else class="ka-search"><Search :size="16" /><input v-model="search" placeholder="搜索资料" aria-label="搜索资料" /></label>
      </header>
      <ul v-if="sources.length" class="ka-source-list">
        <li v-for="source in sources" :key="source.id">
          <button class="ka-source-row" @click="openSource(source.id)">
            <span class="ka-file-icon" :data-kind="source.kind"><FileText :size="19" /></span>
            <span class="ka-file-name"><strong>{{ source.title }}</strong><small>{{ source.category }} · {{ source.kind }}</small></span>
            <span class="ka-file-excerpt">{{ source.body }}</span>
            <ArrowUpRight :size="16" class="ka-file-arrow" />
          </button>
        </li>
      </ul>
      <p v-else class="ka-empty">{{ search ? '没有找到匹配的资料。' : '添加一份资料，开始建立你的知识库。' }}</p>
      <button v-if="!library" class="ka-add-inline" @click="add()"><Plus :size="16" /> 添加资料</button>
    </section>

    <KnowledgeEditor v-model:show="editOpen" :source="editing" @saved="message.success('资料已保存')" />

    <NModal :internal-appear="true" transform-origin="mouse" v-model:show="sourceOpen" preset="card" :title="activeSource?.title ?? activeCitation?.title ?? '查看资料'" class="ka-dialog">
      <template v-if="activeSource">
        <p class="ka-source-meta">{{ activeSource.category }} · {{ activeSource.kind }}</p>
        <p v-if="activeCitation && !currentCitation" class="ka-error">资料已更新。原引用片段如下。</p>
        <blockquote v-if="activeCitation && !currentCitation">{{ activeCitation.excerpt }}</blockquote>
        <div class="ka-source-content">
          <p v-for="(block, index) in activeParagraphs" :key="index" :class="{ 'ka-highlight': currentCitation && activeCitation?.paragraph === index + 1 }"><small v-if="activeChunks[index]?.page" class="ka-pdf-page">第 {{ activeChunks[index].page }} 页 · </small>{{ block }}</p>
        </div>
        <p v-if="indexingId === activeSource.id" class="ka-model-status" role="status">{{ indexProgress }}</p>
        <p v-else-if="sourceIndexed" class="ka-model-status">已建立向量索引</p>
        <div class="ka-form-actions">
          <button type="button" class="ka-button ka-delete-source" :disabled="indexingId === activeSource.id" @click="remove(activeSource)">删除</button>
          <button type="button" class="ka-button" :disabled="indexingId === activeSource.id" @click="add(activeSource); sourceOpen = false">编辑</button>
          <button v-if="modelAvailable && !sourceIndexed" type="button" class="ka-button" :disabled="modelBusy" @click="startIndex(activeSource)">建立向量索引</button>
          <button type="button" class="ka-button ka-primary" @click="askSource(activeSource)">只问这份资料 <ArrowDownRight :size="15" /></button>
        </div>
      </template>
      <p v-else class="ka-empty">这份资料已删除。</p>
    </NModal>

    <NModal transform-origin="mouse" v-model:show="planOpen" preset="card" title="转为规划草案" class="ka-dialog">
      <form class="ka-form" @submit.prevent="savePlan">
        <label>关联目标<NSelect v-model:value="planGoal" aria-label="关联目标" placeholder="请选择目标" :options="store.goals.map(goal => ({label:goal.name,value:goal.id}))" /></label>
        <label>任务名称<input v-model="planTitle" required maxlength="100" /></label>
        <div class="ka-form-grid">
          <label>安排日期<input v-model="planDate" type="date" required /></label>
          <label>预计用时（小时）<input v-model.number="planHours" type="number" min="0.25" max="24" step="0.25" required /></label>
        </div>
        <div class="ka-form-actions">
          <button type="button" class="ka-button" @click="planOpen = false">取消</button>
          <button type="submit" class="ka-button ka-primary">加入规划审核</button>
        </div>
      </form>
    </NModal>
  </div>
</template>

