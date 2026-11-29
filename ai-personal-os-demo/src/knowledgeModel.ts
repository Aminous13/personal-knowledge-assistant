import { shallowRef } from 'vue'
import type { AnswerBlock, Citation } from './knowledge'
import type { Goal, Task } from './domain'

type NativeWindow = Window & {
  chrome?: { webview?: {
    postMessage: (value: object) => void
    addEventListener: (type: 'message', listener: (event: MessageEvent) => void) => void
  } }
  personalOsKnowledgeEnabled?: boolean
  PersonalOsHost?: { requestKnowledge?: (id: string, body: string) => void }
  __personalOsKnowledgeReply?: (id: string, reply: string) => void
}

const host = window as NativeWindow
const windows = host.personalOsKnowledgeEnabled ? host.chrome?.webview : undefined
const android = host.PersonalOsHost
export const modelAvailable = Boolean(windows || typeof android?.requestKnowledge === 'function')
export const channelModels = {
  embedding: ['qwen3.7-text-embedding', 'text-embedding-v4'],
  answer: ['qwen3.7-plus', 'qwen3.7-max', 'qwen3.7-flash', 'qwen3.8-flash'],
  planning: ['qwen3.7-plus', 'qwen3.7-max', 'qwen3.7-flash', 'qwen3.8-flash'],
} as const
export type ModelChannel = keyof typeof channelModels
export const modelChannels: ModelChannel[] = ['embedding','answer','planning']
type ModelStatus = Record<ModelChannel, { model: string; source: 'saved' | 'workspace' | 'answer' | 'missing' }>
type Operation = 'status' | 'save' | 'clear' | 'embed' | 'answer' | 'plan' | 'test'
export const modelStatus = shallowRef<ModelStatus>()
let readingStatus: Promise<ModelStatus> | undefined

type Reply = { status: number; body: string }
let pending: { id: string; resolve: (reply: string) => void } | undefined

windows?.addEventListener('message', event => {
  const { type, id, reply } = event.data ?? {}
  if (type === 'knowledge-request' && pending?.id === id && typeof reply === 'string') pending?.resolve(reply)
})
if (modelAvailable && !windows) {
  host.__personalOsKnowledgeReply = (id, reply) => {
    if (pending?.id === id) pending.resolve(reply)
  }
}

async function callModel<T>(operation: Operation, data: object): Promise<T> {
  if (!modelAvailable) throw new Error('MODEL_UNAVAILABLE')
  if (pending) throw new Error('MODEL_BUSY')
  const id = crypto.randomUUID()
  const body = JSON.stringify({ operation, body: data })
  let timer: ReturnType<typeof setTimeout> | undefined
  try {
    const reply = await new Promise<string>((resolve, reject) => {
      pending = { id, resolve }
      timer = setTimeout(() => reject(new Error('AI_TIMEOUT')), 130_000)
      if (windows) windows.postMessage({ type: 'knowledge-request', id, body })
      else android?.requestKnowledge?.(id, body)
    })
    const envelope: Reply = JSON.parse(reply)
    const result = JSON.parse(envelope.body)
    if (envelope.status !== 200) throw new Error(result.code ?? 'MODEL_UNAVAILABLE')
    return result as T
  } finally {
    clearTimeout(timer)
    pending = undefined
  }
}

export function readModelStatus() {
  readingStatus ??= callModel<ModelStatus>('status', {}).then(status => {
    modelStatus.value = status
    return status
  }).finally(() => { readingStatus = undefined })
  return readingStatus
}

export async function updateModel(channel: ModelChannel, model?: string, key?: string) {
  const result = await callModel<Partial<ModelStatus>>(
    model === undefined ? 'clear' : 'save', model === undefined ? { channel } : { channel, model, ...(key ? { key } : {}) },
  )
  if (modelStatus.value) modelStatus.value = { ...modelStatus.value, ...result }
  else await readModelStatus()
}

export async function testModel(channel: ModelChannel) {
  return callModel<{ connected: boolean }>('test', { channel })
}

export async function planGoal(goal: Goal, tasks: Task[], capacities: Record<string, number>, today: string, instruction: string) {
  return callModel<{ items: { title: string; date: string; hours: number; reason: string }[] }>('plan', {
    goal: { id: goal.id, name: goal.name, description: goal.description, date: goal.date },
    tasks: tasks.map(({ id, title, date, hours, status, priority, parentId, dependsOn }) =>
      ({ id, title, date, hours, status, priority, parentId, dependsOn })),
    capacities, today, instruction,
  })
}

export async function askModel(question: string, citations: Citation[]): Promise<AnswerBlock[]> {
  const result = await callModel<{ blocks: AnswerBlock[] }>('answer', {
    question, passages: citations.map(({ title, excerpt }) => ({ title, excerpt })),
  })
  if (!Array.isArray(result.blocks) || result.blocks.some(block =>
    !block || typeof block.text !== 'string' || !block.text.trim() || !Array.isArray(block.citations)
    || !block.citations.length || block.citations.some(number => !Number.isInteger(number) || number < 1 || number > citations.length)
  )) throw new Error('AI_OUTPUT_INVALID')
  return result.blocks
}

export const embeddingDimensions = 1024

export async function embedTexts(texts: string[], textType: 'document' | 'query', model: string) {
  const result = await callModel<{ model: string; dimensions: number; vectors: string[] }>('embed', {
    model, texts, text_type: textType,
  })
  if (result.model !== model || result.dimensions !== embeddingDimensions
    || !Array.isArray(result.vectors) || result.vectors.length !== texts.length) throw new Error('AI_OUTPUT_INVALID')
  return result.vectors.map(encoded => {
    const bytes = Uint8Array.from(atob(encoded), char => char.charCodeAt(0))
    if (bytes.length !== embeddingDimensions * 4) throw new Error('AI_OUTPUT_INVALID')
    const view = new DataView(bytes.buffer)
    return Float32Array.from({ length: embeddingDimensions }, (_, index) => view.getFloat32(index * 4, true))
  })
}
