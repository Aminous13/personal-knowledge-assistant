import { reactive, watch } from 'vue'

export interface Source {
  id: string
  title: string
  body: string
  kind: 'TXT' | 'MD' | 'PDF' | '笔记'
  pdfPages?: string[]
  category: string
  updated: number
}

export interface Citation {
  sourceId: string
  title: string
  paragraph: number
  excerpt: string
  page?: number
}

export interface AnswerBlock {
  text: string
  citations: number[]
}

export interface Exchange {
  id: string
  question: string
  citations: Citation[]
  answer?: AnswerBlock[]
}

const storageKey = 'personal-os-knowledge-v1'
let readError = ''
function validKnowledge(data: any) {
  if (!data || !Array.isArray(data.sources) || !Array.isArray(data.history) || !Array.isArray(data.dismissed)) return false
  if (!data.sources.every((source: any) => source && typeof source.id === 'string' && source.id
    && ['title', 'body', 'category'].every(key => typeof source[key] === 'string')
    && ['TXT', 'MD', 'PDF', '笔记'].includes(source.kind) && Number.isFinite(source.updated)
    && (source.pdfPages === undefined || (source.kind === 'PDF' && Array.isArray(source.pdfPages)
      && source.pdfPages.length > 0 && source.pdfPages.length <= 300 && source.pdfPages.every((page: unknown) => typeof page === 'string')
      && source.body === source.pdfPages.filter(Boolean).join('\n\n'))))) return false
  if (new Set(data.sources.map((source: Source) => source.id)).size !== data.sources.length) return false
  if (!data.dismissed.every((id: unknown) => typeof id === 'string')) return false
  if (!data.history.every((entry: any) => entry && typeof entry.id === 'string' && entry.id && typeof entry.question === 'string'
    && Array.isArray(entry.citations) && entry.citations.every((citation: any) => citation
      && ['sourceId', 'title', 'excerpt'].every(key => typeof citation[key] === 'string')
      && Number.isInteger(citation.paragraph) && citation.paragraph > 0
      && (citation.page === undefined || (Number.isInteger(citation.page) && citation.page > 0 && citation.page <= 300)))
    && (entry.answer === undefined || (Array.isArray(entry.answer) && entry.answer.every((block: any) => block
      && typeof block.text === 'string' && Array.isArray(block.citations)
      && block.citations.every((index: unknown) => typeof index === 'number' && Number.isInteger(index) && index >= 1 && index <= entry.citations.length)))))) return false
  return new Set(data.history.map((entry: Exchange) => entry.id)).size === data.history.length
}
function restore() {
  try {
    const raw = localStorage.getItem(storageKey)
    if (raw !== null) {
      const data = JSON.parse(raw)
      if (!validKnowledge(data)) throw Error('Invalid knowledge data')
      return data as { sources: Source[]; history: Exchange[]; dismissed: string[] }
    }
  } catch {
    readError = '知识库数据无法读取，原始内容已保留。请从设置导入有效备份恢复；恢复前的新改动仅保留在本次打开期间。'
  }
  return { sources: [] as Source[], history: [] as Exchange[], dismissed: [] as string[] }
}

const restored = restore()
export const knowledge = reactive({ ...restored, storageError: readError })
watch(() => [knowledge.sources, knowledge.history, knowledge.dismissed], () => {
  if (readError) { knowledge.storageError = readError; return }
  try {
    const { sources, history, dismissed } = knowledge
    localStorage.setItem(storageKey, JSON.stringify({ sources, history, dismissed }))
    knowledge.storageError = ''
  } catch {
    knowledge.storageError = '浏览器无法保存新改动。请在关闭页面前复制需要保留的内容。'
  }
}, { deep: true })

export function saveSource(source: Source) {
  const index = knowledge.sources.findIndex(item => item.id === source.id)
  if (index === -1) knowledge.sources.push(source)
  else knowledge.sources[index] = source
}

export function paragraphs(body: string) {
  return body.trim().split(/\n\s*\n/u).flatMap(block => block.length > 400
    ? block.match(/[\s\S]{1,320}/gu) ?? []
    : [block]).filter(Boolean)
}

export function sourceChunks(source: Source): { paragraph: number; excerpt: string; page?: number }[] {
  const chunks = source.kind === 'PDF' && source.pdfPages
    ? source.pdfPages.flatMap((body, index) => paragraphs(body).map(excerpt => ({ excerpt, page: index + 1 })))
    : paragraphs(source.body).map(excerpt => ({ excerpt }))
  return chunks.map((chunk, index) => ({ ...chunk, paragraph: index + 1 }))
}

const normalize = (text: string) => text.normalize('NFKC').toLowerCase()

function* tokenize(text: string, singleHan: boolean) {
  // Keep language names such as C++ and C# distinct from plain C (and SVG c).
  const words = text.match(/\p{Script=Han}+|[\p{Script=Latin}\p{N}]+(?:\+\+|#)?/gu) ?? []
  for (const word of words) {
    if (!/^\p{Script=Han}/u.test(word)) {
      yield word
      continue
    }
    const letters = Array.from(word)
    for (let index = 0; index < letters.length; index++) {
      if (singleHan || letters.length === 1) yield letters[index]
      if (index + 1 < letters.length) yield letters[index] + letters[index + 1]
    }
  }
}

export function findCitations(question: string, sources: Source[], selectedId = ''): Citation[] {
  const search = normalize(question).replace(/如何|什么|怎么|帮我|一下|可以|哪些|请问|总结/gu, ' ')
  const query = new Set(tokenize(search, false))
  if (!query.size) return []
  const singleHan = [...query].some(term => /^\p{Script=Han}$/u.test(term))
  const frequency = new Map<string, number>()
  let totalLength = 0
  let documentCount = 0
  const hits = sources.filter(source => !selectedId || source.id === selectedId).flatMap(source => {
    const titleTerms = new Set(tokenize(normalize(source.title), singleHan))
    return sourceChunks(source).flatMap(({ excerpt, paragraph, page }) => {
      const terms = new Map<string, number>()
      let length = 0
      for (const term of tokenize(normalize(excerpt), singleHan)) {
        length++
        if (query.has(term)) terms.set(term, (terms.get(term) ?? 0) + 1)
      }
      documentCount++
      totalLength += length
      if (!terms.size) return []
      for (const term of terms.keys()) frequency.set(term, (frequency.get(term) ?? 0) + 1)
      return [{ citation: { sourceId: source.id, title: source.title, paragraph, excerpt, ...(page ? { page } : {}) }, terms, length, titleTerms }]
    })
  })
  if (!hits.length) return []

  const averageLength = totalLength / documentCount
  const ranked = hits.map(({ citation, terms, length, titleTerms }) => {
    let score = 0
    // BM25 ranks rare query terms above common terms and normalizes for passage length.
    const lengthWeight = 1.2 * (0.25 + 0.75 * length / averageLength)
    for (const [term, count] of terms) {
      const foundIn = frequency.get(term) ?? 0
      const inverseFrequency = Math.log1p((documentCount - foundIn + 0.5) / (foundIn + 0.5))
      score += inverseFrequency * (count * 2.2 / (count + lengthWeight) + (titleTerms.has(term) ? 0.4 : 0))
    }
    return { citation, score }
  }).sort((a, b) => b.score - a.score)
  const seen = new Set<string>()
  return ranked.filter(({ citation }) => {
    if (seen.has(citation.excerpt)) return false
    seen.add(citation.excerpt)
    return true
  }).slice(0, 4).map(({ citation }) => citation)
}

